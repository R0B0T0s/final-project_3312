def notices(request):
    """Unread-notice count for the sidebar (logged-in users only)."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    return {"unread_notice_count": user.notices.filter(read=False).count()}


def report_queue(request):
    """Count of people with pending reports, for the Admin's sidebar."""
    from .models import AccountReport

    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or not user.is_admin_role:
        return {}
    return {"pending_report_count": AccountReport.reported_user_count()}
