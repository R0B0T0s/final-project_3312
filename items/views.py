from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import ItemForm
from .models import Item


def home(request):
    return render(request, "items/home.html")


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
