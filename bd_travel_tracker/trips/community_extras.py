"""Community moderation, answers, guidelines and the weekly email digest."""

import hmac
import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import (
    CommunityComment,
    CommunityCommentVote,
    CommunityNotification,
    CommunityPost,
    CommunityReport,
)
from .views import _safe_redirect_url, _should_create_notification

logger = logging.getLogger(__name__)

# A post or comment reported by this many different people is hidden until staff review it.
AUTO_HIDE_REPORTS = 3


def say(request, english, bangla):
    """Pick the message language the same way the templates do."""
    language = request.session.get("cholo_language") if hasattr(request, "session") else None
    profile = getattr(request.user, "profile", None) if request.user.is_authenticated else None
    if profile and profile.preferred_language:
        language = profile.preferred_language
    return bangla if language == "bn" else english


def _wants_json(request):
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


@login_required
@require_POST
def report_content(request, post_id, comment_id=None):
    post = get_object_or_404(CommunityPost, id=post_id)
    comment = None
    if comment_id:
        comment = get_object_or_404(CommunityComment, id=comment_id, post=post)
    target_owner = comment.user_id if comment else post.user_id
    next_url = _safe_redirect_url(request, "community")
    if target_owner == request.user.id:
        messages.info(request, say(request, "You cannot report your own post.", "নিজের পোস্ট রিপোর্ট করা যায় না।"))
        return redirect(next_url)

    reason = request.POST.get("reason", "")
    if reason not in dict(CommunityReport.REASON_CHOICES):
        reason = "other"
    details = (request.POST.get("details") or "").strip()[:500]
    try:
        with transaction.atomic():
            CommunityReport.objects.create(
                reporter=request.user, post=post, comment=comment, reason=reason, details=details
            )
    except IntegrityError:
        messages.info(request, say(request, "You already reported this. Our team will review it.", "আপনি আগেই রিপোর্ট করেছেন। আমাদের টিম দেখবে।"))
        return redirect(next_url)

    open_reports = CommunityReport.objects.filter(status="open", post=post)
    open_reports = open_reports.filter(comment=comment) if comment else open_reports.filter(comment__isnull=True)
    if not comment and open_reports.values("reporter").distinct().count() >= AUTO_HIDE_REPORTS:
        CommunityPost.objects.filter(id=post.id).update(is_hidden=True)
    messages.success(request, say(request, "Thanks for reporting. Our team will review it soon.", "রিপোর্টের জন্য ধন্যবাদ। আমাদের টিম শিগগিরই দেখবে।"))
    return redirect(next_url)


@staff_member_required
def moderation_queue(request):
    if request.method == "POST":
        report = get_object_or_404(CommunityReport.objects.select_related("post", "comment"), id=request.POST.get("report_id"))
        action = request.POST.get("action")
        if action == "hide":
            if report.comment_id:
                report.comment.delete()
            else:
                CommunityPost.objects.filter(id=report.post_id).update(is_hidden=True)
            status = "actioned"
        elif action == "restore":
            if report.post_id and not report.comment_id:
                CommunityPost.objects.filter(id=report.post_id).update(is_hidden=False)
            status = "dismissed"
        else:
            status = "dismissed"
        siblings = CommunityReport.objects.filter(post_id=report.post_id, status="open")
        siblings = siblings.filter(comment_id=report.comment_id) if report.comment_id else siblings.filter(comment__isnull=True)
        siblings.update(status=status, reviewed_at=timezone.now(), reviewed_by=request.user)
        messages.success(request, "Report updated.")
        return redirect("community_moderation")

    show = request.GET.get("show", "open")
    reports = CommunityReport.objects.select_related("reporter", "post", "post__user", "comment", "comment__user")
    if show != "all":
        reports = reports.filter(status="open")
    return render(
        request,
        "trips/community/moderation.html",
        {"reports": reports[:200], "show": show, "open_count": CommunityReport.objects.filter(status="open").count()},
    )


def community_guidelines(request):
    return render(request, "trips/community/guidelines.html")


@login_required
@require_POST
def toggle_resolved(request, post_id):
    post = get_object_or_404(CommunityPost, id=post_id)
    if post.user_id != request.user.id:
        return HttpResponseForbidden("Only the author can change this.")
    post.is_resolved = not post.is_resolved
    CommunityPost.objects.filter(id=post.id).update(is_resolved=post.is_resolved)
    if _wants_json(request):
        return JsonResponse({"resolved": post.is_resolved})
    return redirect(f"{_safe_redirect_url(request, 'community')}#post-{post.id}")


@login_required
@require_POST
def accept_answer(request, comment_id):
    comment = get_object_or_404(CommunityComment.objects.select_related("post", "user"), id=comment_id)
    post = comment.post
    if post.user_id != request.user.id:
        return HttpResponseForbidden("Only the author can choose the best answer.")
    accept = not comment.is_accepted
    with transaction.atomic():
        CommunityComment.objects.filter(post=post, is_accepted=True).update(is_accepted=False)
        if accept:
            CommunityComment.objects.filter(id=comment.id).update(is_accepted=True)
            CommunityPost.objects.filter(id=post.id).update(is_resolved=True)
    if accept and comment.user_id != request.user.id and _should_create_notification(comment.user, "comment_alerts"):
        CommunityNotification.objects.create(
            user=comment.user,
            actor=request.user,
            post=post,
            kind="accepted",
            message=f"{request.user.username} marked your reply as the best answer.",
        )
    return redirect(f"{_safe_redirect_url(request, 'community')}#comments-{post.id}")


@login_required
@require_POST
def vote_comment(request, comment_id):
    comment = get_object_or_404(CommunityComment, id=comment_id)
    if comment.user_id == request.user.id:
        voted = False
    else:
        vote, created = CommunityCommentVote.objects.get_or_create(comment=comment, user=request.user)
        if not created:
            vote.delete()
        voted = created
    count = CommunityCommentVote.objects.filter(comment=comment).count()
    if _wants_json(request):
        return JsonResponse({"voted": voted, "count": count})
    return redirect(f"{_safe_redirect_url(request, 'community')}#comments-{comment.post_id}")


# ---- Weekly digest -------------------------------------------------------


def top_posts_for_digest(since, limit=5):
    return list(
        CommunityPost.objects.filter(created_at__gte=since, is_hidden=False)
        .select_related("user", "district")
        .annotate(
            reply_count=Count("comments", distinct=True),
            reaction_count=Count("reactions", distinct=True),
        )
        .order_by("-reaction_count", "-reply_count", "-created_at")[:limit]
    )


def send_weekly_digest(base_url, *, now=None, dry_run=False):
    """Email the week's top posts to members who opted in. Returns how many emails were sent."""
    now = now or timezone.now()
    since = now - timezone.timedelta(days=7)
    posts = top_posts_for_digest(since)
    if not posts:
        return 0
    User = get_user_model()
    recipients = (
        User.objects.filter(is_active=True, community_membership__is_active=True, profile__receive_community_updates=True)
        .exclude(email="")
        .filter(Q(profile__last_digest_sent_at__isnull=True) | Q(profile__last_digest_sent_at__lt=now - timezone.timedelta(days=6)))
        .select_related("profile")
    )
    sent = 0
    for person in recipients:
        context = {
            "person": person,
            "posts": posts,
            "base_url": base_url.rstrip("/"),
            "community_url": base_url.rstrip("/") + reverse("community"),
            "settings_url": base_url.rstrip("/") + reverse("settings"),
            "bangla": person.profile.preferred_language == "bn",
        }
        subject = "এই সপ্তাহের সেরা ভ্রমণ পোস্ট | Cholo Bd" if context["bangla"] else "This week on Cholo Bd Community"
        body = render_to_string("emails/community_digest.txt", context)
        html = render_to_string("emails/community_digest.html", context)
        if dry_run:
            sent += 1
            continue
        try:
            send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [person.email], html_message=html)
        except Exception:  # one bad address must not stop the rest
            logger.exception("community_digest_failed", extra={"user_id": person.id})
            continue
        person.profile.last_digest_sent_at = now
        person.profile.save(update_fields=["last_digest_sent_at"])
        sent += 1
    return sent


def digest_cron(request):
    """Called weekly by Vercel Cron with ``Authorization: Bearer <CRON_SECRET>``."""
    secret = getattr(settings, "CRON_SECRET", "")
    supplied = request.headers.get("Authorization", "")
    if not secret or not hmac.compare_digest(supplied, f"Bearer {secret}"):
        return HttpResponseForbidden("forbidden")
    if not getattr(settings, "EMAIL_HOST", ""):
        return JsonResponse({"sent": 0, "detail": "Email is not configured (EMAIL_HOST is empty)."})
    sent = send_weekly_digest(request.build_absolute_uri("/"))
    return JsonResponse({"sent": sent})
