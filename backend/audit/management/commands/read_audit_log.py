import json
from datetime import date, datetime, time
from uuid import UUID

from django.core.management.base import BaseCommand
from django.utils import timezone

from audit import services as audit
from audit.models import AuditEvent


def _start_of(day):
    return timezone.make_aware(datetime.combine(date.fromisoformat(day), time.min))


def _end_of(day):
    return timezone.make_aware(datetime.combine(date.fromisoformat(day), time.max))


class Command(BaseCommand):
    help = "Read the audit log, newest first. Reading it is itself logged."

    def add_arguments(self, parser):
        parser.add_argument("--target", type=UUID, help="Events about this record.")
        parser.add_argument("--actor", type=UUID, help="Events by this user.")
        parser.add_argument("--since", help="From this date, as YYYY-MM-DD.")
        parser.add_argument("--until", help="Up to and including this date, as YYYY-MM-DD.")
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        events = AuditEvent.objects.all()
        filters = {}
        if options["target"]:
            events = events.filter(target_id=options["target"])
            filters["target"] = str(options["target"])
        if options["actor"]:
            events = events.filter(actor_id=options["actor"])
            filters["actor"] = str(options["actor"])
        if options["since"]:
            events = events.filter(created_at__gte=_start_of(options["since"]))
            filters["since"] = options["since"]
        if options["until"]:
            events = events.filter(created_at__lte=_end_of(options["until"]))
            filters["until"] = options["until"]

        audit.record(None, "audit.read", detail=filters)
        for event in events[: options["limit"]]:
            self.stdout.write(
                json.dumps(
                    {
                        "at": event.created_at.isoformat(),
                        "church": str(event.church_id) if event.church_id else None,
                        "actor": str(event.actor_id) if event.actor_id else None,
                        "action": event.action,
                        "target_type": event.target_type,
                        "target": str(event.target_id) if event.target_id else None,
                        "fields": event.changed_fields,
                        "detail": event.detail,
                    },
                    ensure_ascii=False,
                )
            )
