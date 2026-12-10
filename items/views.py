from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import faculty_required

from .forms import ItemForm
from .models import Item


def is_htmx(request):
    return request.headers.get("HX-Request") == "true"


def item_list(request):
    items = Item.objects.public().prefetch_related("tags")
    return render(request, "items/item_list.html", {"items": items})


def item_detail(request, pk):
    item = get_object_or_404(Item.objects.visible_to(request.user), pk=pk)
    return render(request, "items/item_detail.html", {"item": item})


@login_required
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


@login_required
def my_posts(request):
    items = request.user.items.prefetch_related("tags")
    return render(request, "items/my_posts.html", {"items": items})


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
