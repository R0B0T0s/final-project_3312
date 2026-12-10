from .models import Item


def moderation(request):
    """Pending-review count for the sidebar's Moderation section (Faculty and Admin only)."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or not user.is_faculty_or_above:
        return {}
    return {"pending_review_count": Item.objects.awaiting_review_by(user).count()}
