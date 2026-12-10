from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render


def admin_required(view):
    """Logged-in Admin role only: anonymous users go to login, everyone else gets 403."""

    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_admin_role:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper


def faculty_required(view):
    """Logged-in Faculty or Admin only: anonymous users go to login, everyone else gets 403."""

    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_faculty_or_above:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper


def not_suspended_required(view):
    """Logged-in, unsuspended users only: anonymous users go to login, and a suspended user
    gets a 403 page that says until when. Guards creating posts, editing posts and reporting.
    """

    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if request.user.is_suspended:
            return render(request, "accounts/suspended.html", status=403)
        return view(request, *args, **kwargs)

    return wrapper
