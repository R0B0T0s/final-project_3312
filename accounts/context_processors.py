def notices(request):
    """Unread-notice count for the sidebar (logged-in users only)."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    return {"unread_notice_count": user.notices.filter(read=False).count()}
