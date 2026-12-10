from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.cache import patch_vary_headers
from django.views.decorators.http import require_POST

from accounts.decorators import faculty_required, not_suspended_required

from .forms import ClaimForm, ItemForm
from .listing import ListingFilterForm, filter_items
from .models import Item


def is_htmx(request):
    return request.headers.get("HX-Request") == "true"


PAGE_SIZE = 12


def pagination(form, page):
    """Previous, numbered and next links for ``page``; each query keeps the filters and sort.

    A numbered entry of ``None`` stands for a gap ("…") in a long page range.
    """
    paginator = page.paginator
    return {
        "previous": form.page_query(page.previous_page_number()) if page.has_previous() else None,
        "next": form.page_query(page.next_page_number()) if page.has_next() else None,
        "pages": [
            None if n == paginator.ELLIPSIS else {"number": n, "query": form.page_query(n)}
            for n in paginator.get_elided_page_range(page.number, on_each_side=2, on_ends=1)
        ],
    }


def item_list(request):
    form = ListingFilterForm(request.GET)
    items = filter_items(Item.objects.public(), form.filters()).prefetch_related("tags")
    # get_page clamps out-of-range numbers to the last page and junk to the first.
    page = Paginator(items, PAGE_SIZE).get_page(request.GET.get("page"))
    context = {"items": page, "page": page, "pagination": pagination(form, page), "form": form}
    # The toolbar swaps only #results; any other request (chip links, history) gets the page.
    if is_htmx(request) and request.headers.get("HX-Target") == "results":
        response = render(request, "items/_results.html", context)
    else:
        response = render(request, "items/item_list.html", context)
    # Same URL, different bodies: keep the browser cache from mixing them up.
    patch_vary_headers(response, ["HX-Request", "HX-Target"])
    return response


def item_detail(request, pk):
    item = get_object_or_404(
        Item.objects.visible_to(request.user).select_related("owner", "claimed_by"), pk=pk
    )
    return render(request, "items/item_detail.html", detail_context(request, item))


def detail_context(request, item, claim_form=None):
    can_claim = item.can_claim(request.user)
    return {
        "item": item,
        "contact_role": item.contact_role(request.user),
        "can_edit": item.can_edit(request.user),
        "can_delete": item.can_delete(request.user),
        "can_claim": can_claim,
        "can_release_claim": item.can_release_claim(request.user),
        "can_mark_returned": item.can_mark_returned(request.user),
        "can_report_owner": item.owner.can_be_reported_by(request.user),
        "can_report_claimant": item.claimed_by is not None
        and item.claimed_by.can_be_reported_by(request.user),
        "claim_form": claim_form or (ClaimForm() if can_claim else None),
    }


@not_suspended_required
def item_create(request):
    form = ItemForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.owner = request.user
        item.status = Item.Status.PENDING
        item.save()
        form.save_m2m()
        messages.success(request, "Your post was submitted and is waiting for faculty review.")
        return redirect("items:my_posts")
    return render(request, "items/item_form.html", {"form": form})


@not_suspended_required
def item_edit(request, pk):
    item = get_object_or_404(Item, pk=pk)
    if not item.can_edit(request.user):
        raise PermissionDenied
    # The form gets its own copy: a ModelForm writes valid fields onto its instance even when
    # other fields fail, and the page should keep showing the saved photo and status.
    form = ItemForm(request.POST or None, request.FILES or None, instance=Item.objects.get(pk=pk))
    if request.method == "POST" and form.is_valid():
        form.save(commit=False).save_edit(request.user)
        form.save_m2m()
        messages.success(request, "Your changes were saved and sent for faculty review.")
        return redirect("items:my_posts")
    return render(request, "items/item_form.html", {"form": form, "item": item})


@require_POST
@login_required
def item_delete(request, pk):
    item = get_object_or_404(Item, pk=pk)
    if not item.can_delete(request.user):
        raise PermissionDenied
    item.delete()
    messages.success(request, f"“{item.title}” was deleted.")
    if item.owner_id == request.user.pk:
        return redirect("items:my_posts")
    return redirect("home")


@login_required
def my_posts(request):
    items = request.user.items.prefetch_related("tags")
    return render(request, "items/my_posts.html", {"items": items})


@login_required
def my_claims(request):
    """Items the user has claimed (or said they found), including ones already Returned."""
    items = (
        request.user.claims.order_by("-claimed_at").select_related("owner").prefetch_related("tags")
    )
    return render(request, "items/my_claims.html", {"items": items})


@faculty_required
def review_queue(request):
    items = (
        Item.objects.awaiting_review_by(request.user)
        .select_related("owner")
        .prefetch_related("tags")
    )
    return render(request, "items/review_queue.html", {"items": items})


@require_POST
@faculty_required
def item_approve(request, pk):
    item = get_object_or_404(Item, pk=pk)
    item.approve(request.user)
    if is_htmx(request):
        # No card in the response, so htmx's outerHTML swap removes it; refresh the sidebar count.
        return render(request, "items/_pending_count.html", {"oob": True})
    messages.success(request, f"“{item.title}” is now public.")
    return redirect("items:review_queue")


REASON_REQUIRED = "A reason is required to reject a post."


@require_POST
@faculty_required
def item_reject(request, pk):
    item = get_object_or_404(Item, pk=pk)
    reason = request.POST.get("reason", "").strip()
    if not reason:
        # Apply the reviewer rules first, so a refused reviewer gets 403 rather than the card.
        item._check_reviewer(request.user)
        if is_htmx(request):
            context = {"item": item, "reject_error": REASON_REQUIRED}
            return render(request, "items/_review_card.html", context)
        messages.error(request, f"“{item.title}” was not rejected. {REASON_REQUIRED}")
        return redirect("items:review_queue")
    item.reject(request.user, reason)
    if is_htmx(request):
        # No card in the response, so htmx's outerHTML swap removes it; refresh the sidebar count.
        return render(request, "items/_pending_count.html", {"oob": True})
    messages.success(request, f"“{item.title}” was rejected and the poster was told why.")
    return redirect("items:review_queue")


@require_POST
@login_required
def item_claim(request, pk):
    item = get_object_or_404(Item, pk=pk)
    if not item.can_claim(request.user):
        raise PermissionDenied
    form = ClaimForm(request.POST)
    if not form.is_valid():
        # Show the item again with the note's error next to the claim box.
        return render(request, "items/item_detail.html", detail_context(request, item, form))
    item.claim(request.user, form.cleaned_data["note"])
    verb = "said you found" if item.type == Item.Type.LOST else "claimed"
    messages.success(
        request, f"You {verb} “{item.title}”. Contact the poster to arrange the hand-off."
    )
    return redirect("items:detail", pk=item.pk)


@require_POST
@login_required
def item_release_claim(request, pk):
    """The claimant cancels their claim, or the owner or an Admin releases it: back to Open."""
    item = get_object_or_404(Item, pk=pk)
    if not item.can_release_claim(request.user):
        raise PermissionDenied
    cancelled = item.claimed_by_id == request.user.pk
    item.release_claim(request.user)
    if cancelled:
        messages.success(request, f"You cancelled your claim on “{item.title}”.")
        return redirect("items:my_claims")
    messages.success(request, f"The claim on “{item.title}” was released. It is open again.")
    return redirect("items:detail", pk=item.pk)


@require_POST
@login_required
def item_mark_returned(request, pk):
    item = get_object_or_404(Item, pk=pk)
    if not item.can_mark_returned(request.user):
        raise PermissionDenied
    item.mark_returned(request.user)
    messages.success(request, f"“{item.title}” is marked as returned.")
    return redirect("items:detail", pk=item.pk)
