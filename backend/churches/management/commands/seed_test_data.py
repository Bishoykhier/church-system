import secrets
from datetime import date, time, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from bible.models import Translation
from churches.models import Church
from content.models import Post, ScheduleItem
from joining.models import ConsentRecord, ConsentWording, JoinSettings
from register.models import Family, Person, SacramentRecord

FAKE_CHURCHES = ["FAKE Test Church One", "FAKE Test Church Two"]
FAKE_USERS = [
    ("fake.member@example.test", "member", False, "مينا تجريبي", "FAKE Mina", date(1985, 3, 1)),
    ("fake.servant@example.test", "servant", False, "مريم تجريبية", "FAKE Mary", date(1987, 6, 15)),
    ("fake.office@example.test", "office", True, "أحمد تجريبي", "FAKE Ahmed", date(1975, 9, 20)),
    ("fake.priest@example.test", "priest", True, "أنطون تجريبي", "FAKE Anton", date(1965, 1, 7)),
]
FAKE_FAMILY = "FAKE Family"


def _next_sunday():
    today = timezone.localdate()
    return today + timedelta(days=(6 - today.weekday()) % 7)


class Command(BaseCommand):
    help = "Create obviously fake churches, users and records for local development."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_test_data only runs when DEBUG is on.")
        for name in FAKE_CHURCHES:
            _, created = Church.objects.get_or_create(name=name)
            self.stdout.write(f"{'Created' if created else 'Already exists'}: {name}")

        church = Church.objects.get(name=FAKE_CHURCHES[0])
        JoinSettings.objects.get_or_create(church=church)
        wording, _ = ConsentWording.objects.get_or_create(
            church=church,
            version=1,
            defaults={"text_ar": "نص موافقة تجريبي", "text_en": "FAKE consent wording"},
        )
        people = {}
        for email, role, is_publisher, name_ar, name_en, born in FAKE_USERS:
            user = self._user(church, email, role, is_publisher)
            people[role], _ = Person.objects.get_or_create(
                user=user,
                defaults={
                    "church": church,
                    "name_ar": name_ar,
                    "name_en": name_en,
                    "date_of_birth": born,
                    "email": email,
                    "phone": "+20 100 000 0000",
                    "address": "FAKE address",
                },
            )
            ConsentRecord.objects.get_or_create(
                user=user,
                defaults={
                    "church": church,
                    "wording": wording,
                    "source": ConsentRecord.Source.ONLINE,
                    "person": people[role],
                },
            )
        self._family_and_sacraments(church, people)
        self._schedule_and_posts(church, people)
        self._bible(church)

    def _schedule_and_posts(self, church, people):
        ScheduleItem.objects.get_or_create(
            church=church,
            title_en="FAKE Sunday Liturgy",
            defaults={
                "kind": ScheduleItem.Kind.LITURGY,
                "title_ar": "قداس الأحد التجريبي",
                "date": _next_sunday(),
                "start_time": time(8, 0),
                "end_time": time(10, 30),
                "place": "FAKE church",
                "repeats_weekly": True,
            },
        )
        Post.objects.get_or_create(
            church=church,
            title_en="FAKE welcome post",
            defaults={
                "title_ar": "خبر تجريبي للترحيب",
                "body_ar": "هذا خبر تجريبي لاختبار الموقع فقط.",
                "body_en": "This is a fake post for testing the site.",
                "published_by": people["office"].user,
            },
        )

    def _bible(self, church):
        for code in ("arb-vd", "eng-kjv"):
            if not Translation.objects.filter(code=code).exists():
                call_command("import_bible", code, stdout=self.stdout)
            call_command(
                "approve_bible",
                church.name,
                code,
                "--approved-by",
                "FAKE approval for local testing",
                stdout=self.stdout,
            )

    def _user(self, church, email, role, is_publisher):
        User = get_user_model()
        user = User.objects.filter(email=email).first()
        if user is not None:
            self.stdout.write(f"Already exists: {email}")
            return user
        password = secrets.token_urlsafe(18)
        user = User.objects.create_user(
            church,
            email=email,
            password=password,
            role=role,
            is_publisher=is_publisher,
            status=User.Status.ACTIVE,
        )
        self.stdout.write(f"Created: {email} with password {password}")
        return user

    def _family_and_sacraments(self, church, people):
        family, _ = Family.objects.get_or_create(church=church, name=FAKE_FAMILY)
        for person in (people["member"], people["servant"]):
            person.family = family
            person.save(update_fields=["family", "updated_at"])
        SacramentRecord.objects.get_or_create(
            church=church,
            person=people["member"],
            kind=SacramentRecord.Kind.BAPTISM,
            defaults={"date": date(1985, 4, 1), "place": "FAKE church"},
        )
        SacramentRecord.objects.get_or_create(
            church=church,
            person=people["member"],
            kind=SacramentRecord.Kind.MARRIAGE,
            defaults={
                "date": date(2010, 5, 1),
                "place": "FAKE church",
                "spouse": people["servant"],
            },
        )
