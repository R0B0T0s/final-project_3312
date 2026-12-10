from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .decorators import admin_required, not_suspended_required
from .forms import ReportForm, SignupForm, SuspendForm
from .models import AccountReport, SuspensionDuration, User


def is_htmx(request):
    return request.headers.get("HX-Request") == "true"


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


def safe_next(request):
    """The ``next`` page to return to after reporting, if it is on this site."""
    target = request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return None


@not_suspended_required
def report_user(request, pk):
    reported = get_object_or_404(User, pk=pk)
    if not reported.can_be_reported_by(request.user):
        raise PermissionDenied
    form = ReportForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            AccountReport.file(request.user, reported, form.cleaned_data["reason"])
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(
                request, f"Thanks. Your report about {reported.username} was sent to the admin."
            )
            return redirect(safe_next(request) or "home")
    context = {"form": form, "reported": reported, "next": safe_next(request)}
    return render(request, "accounts/report_form.html", context)


@admin_required
def report_queue(request):
    context = {"entries": AccountReport.awaiting_review(), "durations": SuspensionDuration.choices}
    return render(request, "accounts/report_queue.html", context)


def resolved_response(request, message):
    """HTMX: no card in the body (the swap removes it) plus the sidebar count; else redirect."""
    if is_htmx(request):
        return render(request, "accounts/_report_count.html", {"oob": True})
    messages.success(request, message)
    return redirect("accounts:report_queue")


@require_POST
@admin_required
def suspend_user(request, pk):
    reported = get_object_or_404(User, pk=pk)
    form = SuspendForm(request.POST)
    if not form.is_valid():
        if is_htmx(request):
            entry = {
                "user": reported,
                "reports": list(
                    reported.reports_received.filter(status=AccountReport.Status.PENDING)
                ),
            }
            context = {
                "entry": entry,
                "durations": SuspensionDuration.choices,
                "suspend_error": "Choose a suspension length.",
            }
            return render(request, "accounts/_report_card.html", context)
        messages.error(request, f"{reported.username} was not suspended. Choose a length.")
        return redirect("accounts:report_queue")
    try:
        reported.suspend(request.user, form.cleaned_data["duration"])
    except ValidationError as error:
        raise PermissionDenied(error.messages[0]) from error
    return resolved_response(
        request, f"{reported.username} is suspended and their reports are closed."
    )


@require_POST
@admin_required
def dismiss_reports(request, pk):
    reported = get_object_or_404(User, pk=pk)
    reported.dismiss_reports(request.user)
    return resolved_response(request, f"Reports about {reported.username} were dismissed.")


@admin_required
def suspended_users(request):
    context = {"suspended_users": User.objects.currently_suspended()}
    return render(request, "accounts/suspended_users.html", context)


@require_POST
@admin_required
def lift_suspension(request, pk):
    suspended = get_object_or_404(User, pk=pk)
    suspended.lift_suspension(request.user)
    if is_htmx(request):
        # An empty body: htmx's outerHTML swap removes the row.
        return HttpResponse("")
    messages.success(request, f"{suspended.username}'s suspension was lifted.")
    return redirect("accounts:suspended_users")
