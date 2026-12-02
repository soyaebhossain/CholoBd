from .google_auth import google_login_enabled
from .models import CommunityNotification, UserProfile

LANGUAGE_SESSION_KEY = "cholo_language"
SUPPORTED_LANGUAGES = ("en", "bn")


def user_preferences(request):
    theme = "light"
    language = request.session.get(LANGUAGE_SESSION_KEY) if hasattr(request, "session") else None
    notification_unread_count = 0

    if request.user.is_authenticated:
        try:
            profile = request.user.profile
        except UserProfile.DoesNotExist:
            profile = UserProfile.objects.create(user=request.user)
        theme = profile.theme_mode or "light"
        language = profile.preferred_language or language
        notification_unread_count = CommunityNotification.objects.filter(
            user=request.user,
            is_read=False,
        ).count()

    if language not in SUPPORTED_LANGUAGES:
        language = "en"

    return {
        "active_theme": theme,
        "active_language": language,
        "notification_unread_count": notification_unread_count,
        "google_login_enabled": google_login_enabled(),
        "upcoming_trip_alert": _trip_alert(request),
    }


def _trip_alert(request):
    path = getattr(request, "path", "")
    if not request.user.is_authenticated or path.startswith(("/api/", "/admin/")):
        return None
    from .reminders import upcoming_trip_alert

    return upcoming_trip_alert(request.user)
