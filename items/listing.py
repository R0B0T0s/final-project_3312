"""The public listing's filters: one GET form and one queryset-building function."""

from urllib.parse import urlencode

from django import forms
from django.db.models import Q
from django.db.models.functions import Lower

from .models import Item, Tag


class TagNamesField(forms.ModelMultipleChoiceField):
    """Tags chosen by name; unknown names are dropped instead of failing the whole field."""

    def clean(self, value):
        return self.queryset.filter(name__in=value or [])


S = Item.Status

# Each status filter choice and the statuses it shows. Pending is never among them.
STATUS_FILTERS = {
    "ACTIVE": ("Active", (S.OPEN, S.CLAIMED)),
    "OPEN": ("Open", (S.OPEN,)),
    "CLAIMED": ("Claimed", (S.CLAIMED,)),
    "RETURNED": ("Returned", (S.RETURNED,)),
    "ALL": ("All", (S.OPEN, S.CLAIMED, S.RETURNED)),
}
DEFAULT_STATUS = "ACTIVE"

# Each sort choice and its ordering; newest first breaks ties.
SORTS = {
    "newest": ("Newest", ("-created",)),
    "oldest": ("Oldest", ("created",)),
    "title": ("Title A–Z", (Lower("title"), "-created")),
    # Location codes sort in the same order as their labels.
    "location": ("Location A–Z", ("location", "-created")),
}
DEFAULT_SORT = "newest"


class ListingFilterForm(forms.Form):
    q = forms.CharField(required=False)
    type = forms.ChoiceField(choices=Item.Type.choices, required=False)
    location = forms.ChoiceField(choices=Item.Location.choices, required=False)
    tag = TagNamesField(
        queryset=Tag.objects.all(),
        to_field_name="name",
        required=False,
        widget=forms.CheckboxSelectMultiple(attrs={"class": "form-check-input"}),
    )
    status = forms.ChoiceField(
        choices=[(key, label) for key, (label, _) in STATUS_FILTERS.items()], required=False
    )
    sort = forms.ChoiceField(
        choices=[(key, label) for key, (label, _) in SORTS.items()], required=False
    )

    def filters(self):
        """The valid filter values; an invalid value is dropped rather than failing the page."""
        self.is_valid()
        return self.cleaned_data

    @property
    def current_status(self):
        return self.filters().get("status") or DEFAULT_STATUS

    def active_filters(self):
        """``(param, value, chip label)`` for each filter in effect, in toolbar order."""
        f = self.filters()
        active = []
        q = (f.get("q") or "").strip()
        if q:
            active.append(("q", q, f"“{q}”"))
        if f.get("type"):
            active.append(("type", f["type"], Item.Type(f["type"]).label))
        for tag in f.get("tag") or []:
            active.append(("tag", tag.name, tag.name))
        if f.get("location"):
            active.append(("location", f["location"], Item.Location(f["location"]).label))
        if self.current_status != DEFAULT_STATUS:
            label = STATUS_FILTERS[self.current_status][0].lower()
            active.append(("status", self.current_status, f"Status: {label}"))
        return active

    @property
    def current_sort(self):
        return self.filters().get("sort") or DEFAULT_SORT

    def _sort_param(self):
        return [] if self.current_sort == DEFAULT_SORT else [("sort", self.current_sort)]

    def chips(self):
        """Each active filter with the query string that keeps every *other* filter and the sort.

        Removing a filter changes the results, so the links start again at page 1.
        """
        active = self.active_filters()
        return [
            {
                "label": label,
                "query": urlencode(
                    [(k, v) for k, v, _ in active if (k, v) != (param, value)] + self._sort_param()
                ),
            }
            for param, value, label in active
        ]

    def clear_all_query(self):
        """ "Clear all" drops every filter but keeps the sort."""
        return urlencode(self._sort_param())

    def page_query(self, number):
        """The query string for page ``number``, keeping every filter and the sort."""
        params = [(k, v) for k, v, _ in self.active_filters()] + self._sort_param()
        if number != 1:
            params.append(("page", number))
        return urlencode(params)


def filter_items(queryset, filters):
    """Apply the listing's free-text search and filters to ``queryset``.

    The status filter (Active by default) always leaves out Pending posts.
    """
    _, statuses = STATUS_FILTERS[filters.get("status") or DEFAULT_STATUS]
    queryset = queryset.filter(status__in=statuses)
    q = (filters.get("q") or "").strip()
    if q:
        # Locations are stored as codes, so match the search against their display labels.
        locations = [code for code, label in Item.Location.choices if q.lower() in label.lower()]
        queryset = queryset.filter(
            Q(title__icontains=q)
            | Q(description__icontains=q)
            | Q(location_details__icontains=q)
            | Q(location__in=locations)
        )
    if filters.get("type"):
        queryset = queryset.filter(type=filters["type"])
    if filters.get("location"):
        queryset = queryset.filter(location=filters["location"])
    tags = filters.get("tag")
    if tags:
        # Match ANY selected tag; the join repeats items with several matches, so de-duplicate.
        queryset = queryset.filter(tags__in=tags).distinct()
    _, ordering = SORTS[filters.get("sort") or DEFAULT_SORT]
    return queryset.order_by(*ordering)
