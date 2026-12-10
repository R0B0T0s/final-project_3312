from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import SignupForm


def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("home")
    return render(request, "accounts/signup.html", {"form": form})


@login_required
def notices(request):
    # Evaluate the list first so this page can still highlight what was new, then mark it read.
    notice_list = list(request.user.notices.all())
    request.user.notices.filter(read=False).update(read=True)
    return render(request, "accounts/notices.html", {"notice_list": notice_list})
