"""Sign in with Google (OAuth 2.0 authorization code flow + OpenID Connect userinfo)."""

import logging
import re
import secrets
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.db import transaction
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from .models import GoogleAccount, UserProfile

logger = logging.getLogger(__name__)

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
STATE_SESSION_KEY = "google_oauth_state"
NEXT_SESSION_KEY = "google_oauth_next"
REQUEST_TIMEOUT = 10


class GoogleAuthError(Exception):
    pass


def google_login_enabled():
    return bool(settings.GOOGLE_OAUTH_CLIENT_ID and settings.GOOGLE_OAUTH_CLIENT_SECRET)


def _redirect_uri(request):
    return settings.GOOGLE_OAUTH_REDIRECT_URI or request.build_absolute_uri(reverse("google_callback"))


def _safe_next(request, value):
    if value and url_has_allowed_host_and_scheme(
        value,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return value
    return ""


def google_login(request):
    if not google_login_enabled():
        messages.error(request, "Google sign-in is not available right now. Please use your username and password.")
        return redirect("login")

    state = secrets.token_urlsafe(32)
    request.session[STATE_SESSION_KEY] = state
    request.session[NEXT_SESSION_KEY] = _safe_next(request, request.GET.get("next", ""))
    params = {
        "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
        "redirect_uri": _redirect_uri(request),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    return redirect(f"{AUTH_URL}?{urlencode(params)}")


def _fetch_google_profile(request, code):
    try:
        token_response = requests.post(
            TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
                "client_secret": settings.GOOGLE_OAUTH_CLIENT_SECRET,
                "redirect_uri": _redirect_uri(request),
                "grant_type": "authorization_code",
            },
            timeout=REQUEST_TIMEOUT,
        )
        token_response.raise_for_status()
        access_token = token_response.json().get("access_token")
        if not access_token:
            raise GoogleAuthError("No access token in Google response.")
        info_response = requests.get(
            USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=REQUEST_TIMEOUT,
        )
        info_response.raise_for_status()
        return info_response.json()
    except (requests.RequestException, ValueError) as exc:
        raise GoogleAuthError(str(exc)) from exc


def _unique_username(email, name):
    User = get_user_model()
    base = re.sub(r"[^a-zA-Z0-9_.]", "", (email or "").split("@")[0]) or re.sub(r"[^a-zA-Z0-9]", "", name or "") or "traveler"
    base = base[:24].lower()
    candidate = base
    suffix = 1
    while User.objects.filter(username__iexact=candidate).exists():
        suffix += 1
        candidate = f"{base[:24]}{suffix}"
    return candidate


@transaction.atomic
def _user_for_google_profile(info):
    """Find the linked user, link by verified email, or create a new traveler account."""
    User = get_user_model()
    sub = str(info.get("sub") or "")
    email = (info.get("email") or "").strip()
    if not sub or not email or info.get("email_verified") is not True:
        raise GoogleAuthError("Google account has no verified email.")

    link = GoogleAccount.objects.select_related("user").filter(google_sub=sub).first()
    if link:
        user = link.user
        created = False
    else:
        matches = list(User.objects.filter(email__iexact=email)[:2])
        if len(matches) == 1:
            user = matches[0]
            created = False
        elif len(matches) > 1:
            raise GoogleAuthError("More than one account uses this email.")
        else:
            user = User(
                username=_unique_username(email, info.get("name")),
                email=email,
                first_name=(info.get("given_name") or "")[:150],
                last_name=(info.get("family_name") or "")[:150],
            )
            user.set_unusable_password()
            user.save()
            created = True
        link = GoogleAccount.objects.create(user=user, google_sub=sub, email=email)

    profile, _ = UserProfile.objects.get_or_create(user=user)
    changed = []
    if not profile.full_name and info.get("name"):
        profile.full_name = info["name"][:150]
        changed.append("full_name")
    if not profile.avatar_url and not profile.avatar_file and info.get("picture"):
        profile.avatar_url = info["picture"][:200]
        changed.append("avatar_url")
    if changed:
        profile.save(update_fields=changed)

    link.email = email
    link.last_login_at = timezone.now()
    link.save(update_fields=["email", "last_login_at"])
    return user, created


def google_callback(request):
    expected_state = request.session.pop(STATE_SESSION_KEY, None)
    next_url = request.session.pop(NEXT_SESSION_KEY, "")
    state = request.GET.get("state", "")
    code = request.GET.get("code", "")

    if request.GET.get("error"):
        messages.info(request, "Google sign-in was cancelled.")
        return redirect("login")
    if not google_login_enabled() or not expected_state or not code or not secrets.compare_digest(state, expected_state):
        messages.error(request, "Google sign-in could not be verified. Please try again.")
        return redirect("login")

    try:
        info = _fetch_google_profile(request, code)
        user, created = _user_for_google_profile(info)
    except GoogleAuthError as exc:
        logger.warning("google_login_failed", extra={"reason": str(exc)})
        messages.error(request, "We could not sign you in with Google. Please try again or use your password.")
        return redirect("login")

    if not user.is_active:
        messages.error(request, "This account is not active yet. Company accounts are enabled after verification.")
        return redirect("login")

    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    if created:
        messages.success(request, "Welcome to Cholo Bd! Please add your phone number to finish your profile.")

    profile = UserProfile.objects.get(user=user)
    if not profile.is_profile_complete:
        return redirect("profile")
    return redirect(_safe_next(request, next_url) or "home")
