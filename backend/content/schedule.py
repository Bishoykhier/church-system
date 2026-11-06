from datetime import datetime, timedelta

from django.utils import timezone

from content.models import ScheduleCancellation, ScheduleItem

UPCOMING_DAYS = 60


def occurs_on(item, day):
    if day < item.date or (item.last_date and day > item.last_date):
        return False
    if item.repeats_weekly:
        return (day - item.date).days % 7 == 0
    return day == item.date


def upcoming(church_id, now=None):
    """Every occurrence from now on, worked out on the server in Cairo time."""
    now = now or timezone.localtime()
    today = now.date()
    end = today + timedelta(days=UPCOMING_DAYS)
    items = ScheduleItem.objects.for_church(church_id).filter(date__lte=end)
    cancelled = set(
        ScheduleCancellation.objects.filter(item__in=items, date__gte=today).values_list(
            "item_id", "date"
        )
    )
    found = []
    for item in items:
        day = _first_on_or_after(item, today)
        while day is not None and day <= end:
            still_to_come = day > today or (item.end_time or item.start_time) >= now.time()
            if still_to_come and (item.pk, day) not in cancelled and occurs_on(item, day):
                found.append((day, item))
            day = day + timedelta(days=7) if item.repeats_weekly else None
    found.sort(key=lambda row: (row[0], row[1].start_time))
    return found


def _first_on_or_after(item, today):
    if item.date >= today:
        return item.date
    if not item.repeats_weekly:
        return None
    return item.date + timedelta(days=-((item.date - today).days // 7) * 7)


def occurrence_row(day, item):
    return {
        "item": item.pk,
        "date": day,
        "weekday": datetime(day.year, day.month, day.day).isoweekday(),
        "kind": item.kind,
        "title_ar": item.title_ar,
        "title_en": item.title_en,
        "start_time": item.start_time,
        "end_time": item.end_time,
        "place": item.place,
        "repeats_weekly": item.repeats_weekly,
    }
