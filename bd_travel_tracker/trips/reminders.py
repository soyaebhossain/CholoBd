"""Trip reminder helpers: the "trip coming up" banner and calendar (.ics) export."""

from datetime import datetime, timedelta
from datetime import timezone as dt_timezone

from django.contrib.auth.decorators import login_required
from django.db import OperationalError, ProgrammingError
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone

from .guide_data import find_guide
from .models import TripReminder

BANNER_WINDOW_HOURS = 48


def reminder_datetime(reminder):
    return timezone.make_aware(
        datetime.combine(reminder.reminder_date, reminder.reminder_time),
        timezone.get_current_timezone(),
    )


def reminder_guide(reminder):
    if reminder.spot_id:
        return find_guide(reminder.spot.upazila.district.name)
    return find_guide(reminder.title.replace("Trip to ", "").replace(" ভ্রমণ", ""))


def upcoming_trip_alert(user):
    """The user's next active reminder if it is within the next 48 hours."""
    if not user.is_authenticated:
        return None
    now = timezone.localtime()
    horizon = now + timedelta(hours=BANNER_WINDOW_HOURS)
    try:
        reminder = (
            TripReminder.objects.filter(user=user, is_active=True, reminder_date__lte=horizon.date())
            .filter(Q(reminder_date__gt=now.date()) | Q(reminder_date=now.date(), reminder_time__gte=now.time()))
            .select_related("spot__upazila__district")
            .order_by("reminder_date", "reminder_time")
            .first()
        )
    except (OperationalError, ProgrammingError):
        return None
    if reminder is None:
        return None
    when = reminder_datetime(reminder)
    if when > horizon:
        return None
    guide = reminder_guide(reminder)
    hours_left = max(0, int((when - now).total_seconds() // 3600))
    return {
        "reminder": reminder,
        "when": when,
        "hours_left": hours_left,
        "is_today": when.date() == now.date(),
        "guide": guide,
        "ics_url": reverse("reminder_calendar", args=[reminder.id]),
    }


def _ics_escape(text):
    return (text or "").replace("\\", "\\\\").replace(";", "\;").replace(",", "\\,").replace("\n", "\\n")


def build_ics(reminder, request):
    start = reminder_datetime(reminder).astimezone(dt_timezone.utc)
    end = start + timedelta(hours=2)
    stamp = timezone.now().astimezone(dt_timezone.utc)
    fmt = "%Y%m%dT%H%M%SZ"
    place = ""
    if reminder.spot_id:
        place = f"{reminder.spot.name}, {reminder.spot.upazila.district.name}"
    description = reminder.note or "Have a great trip! Check the route and weather before you leave."
    url = request.build_absolute_uri(reverse("my_trips"))
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Cholo Bd//Trip reminder//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:cholobd-reminder-{reminder.id}@{request.get_host()}",
        f"DTSTAMP:{stamp.strftime(fmt)}",
        f"DTSTART:{start.strftime(fmt)}",
        f"DTEND:{end.strftime(fmt)}",
        f"SUMMARY:{_ics_escape(reminder.title)}",
        f"DESCRIPTION:{_ics_escape(description)}",
        f"URL:{url}",
    ]
    if place:
        lines.append(f"LOCATION:{_ics_escape(place)}")
    for trigger, text in (("-P1D", "Your trip is tomorrow. Pack and check tickets."), ("-PT2H", "Your trip starts in 2 hours.")):
        lines += ["BEGIN:VALARM", "ACTION:DISPLAY", f"TRIGGER:{trigger}", f"DESCRIPTION:{_ics_escape(text)}", "END:VALARM"]
    lines += ["END:VEVENT", "END:VCALENDAR", ""]
    return "\r\n".join(lines)


@login_required
def reminder_calendar(request, reminder_id):
    reminder = get_object_or_404(
        TripReminder.objects.select_related("spot__upazila__district"), id=reminder_id, user=request.user
    )
    response = HttpResponse(build_ics(reminder, request), content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="cholobd-trip-{reminder.id}.ics"'
    return response
