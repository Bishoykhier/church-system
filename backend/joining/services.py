import hashlib
import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.utils.translation import gettext as _
from rest_framework.exceptions import NotFound

from accounts.emails import EMAIL_FAILURES
from accounts.services import security_log
from audit import services as audit
from joining import emails
from joining.models import ConsentRecord, ConsentWording, Invitation, JoinRequest, JoinSettings
from register.models import Person
from register.search import normalize_search
from register.services import Conflict

User = get_user_model()
Status = JoinRequest.Status

UNCONFIRMED_LIFETIME = timedelta(days=2)
REQUEST_LIFETIME = timedelta(days=30)
INVITATION_LIFETIME = timedelta(days=30)
OPEN_STATUSES = (Status.AWAITING_EMAIL, Status.AWAITING_VOUCH, Status.VOUCHED)
REMOVED_WHEN_CLOSED = {
    "name_ar": "",
    "name_en": "",
    "date_of_birth": None,
    "gender": "",
    "phone": "",
    "email": None,
    "address": "",
}
APPLICANT_FIELDS = ("name_ar", "name_en", "date_of_birth", "gender", "phone", "address")


def new_token():
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def settings_for(church):
    return JoinSettings.objects.get_or_create(church=church)[0]


def current_wording(church):
    return ConsentWording.objects.for_church(church).filter(is_current=True).first()


def send_safely(send, *args):
    """A failed email must not undo a decision, or reveal whether an address is known."""
    try:
        send(*args)
    except EMAIL_FAILURES:
        security_log.exception("joining.email_not_sent kind=%s", send.__name__)
        return False
    return True


def _applicant_values(data):
    return {
        "name_ar": data.get("name_ar", ""),
        "name_en": data.get("name_en", ""),
        "date_of_birth": data["date_of_birth"],
        "gender": data.get("gender", ""),
        "phone": data.get("phone", ""),
        "address": data.get("address", ""),
    }


def _close(request, status, actor=None):
    """Record the outcome and remove the applicant's details."""
    for field, empty in REMOVED_WHEN_CLOSED.items():
        setattr(request, field, empty)
    request.status = status
    request.decided_by = actor
    request.decided_at = timezone.now()
    request.save()


def _locked(queryset, pk):
    request = queryset.select_for_update(of=("self",)).filter(pk=pk).first()
    if request is None:
        raise NotFound
    return request


def _require_open(request, *statuses):
    if request.status not in statuses or request.expires_at <= timezone.now():
        raise Conflict(_("This request can no longer be changed."))


def _address_in_use(email):
    return (
        User.objects.filter(email=email).exists()
        or JoinRequest.objects.filter(email=email, status__in=OPEN_STATUSES).exists()
    )


# The public form


def submit_request(church, wording, data):
    """Every outcome looks the same to the sender, so this can't reveal who has an account."""
    email = data["email"]
    if _address_in_use(email):
        send_safely(emails.send_address_in_use, church, email)
        return
    token, token_hash = new_token()
    with transaction.atomic():
        request = JoinRequest.objects.create(
            church=church,
            status=Status.AWAITING_EMAIL,
            email=email,
            voucher=data["voucher"],
            token_hash=token_hash,
            expires_at=timezone.now() + UNCONFIRMED_LIFETIME,
            **_applicant_values(data),
        )
        ConsentRecord.objects.create(
            church=church,
            wording=wording,
            source=ConsentRecord.Source.ONLINE,
            join_request=request,
        )
        audit.record(None, "join.requested", request, church=church)
    send_safely(emails.send_confirm_request, church, email, token)


def _by_token(token):
    return JoinRequest.objects.select_related("church", "voucher").filter(
        token_hash=hash_token(token)
    )


def request_from_token(token):
    request = _by_token(token).first()
    if request is None:
        raise NotFound
    return request


def confirm_email(token):
    with transaction.atomic():
        request = _by_token(token).select_for_update(of=("self",)).first()
        if request is None:
            raise NotFound
        _require_open(request, Status.AWAITING_EMAIL)
        request.status = Status.AWAITING_VOUCH
        request.expires_at = timezone.now() + REQUEST_LIFETIME
        request.save(update_fields=["status", "expires_at", "updated_at"])
        audit.record(None, "join.email_confirmed", request, church=request.church)
    send_safely(emails.send_voucher_notice, request.church, request.voucher.email)
    return request


def cancel_request(token):
    with transaction.atomic():
        request = _by_token(token).select_for_update(of=("self",)).first()
        if request is None:
            raise NotFound
        _require_open(request, *OPEN_STATUSES)
        _close(request, Status.CANCELLED)
        audit.record(None, "join.cancelled", request, church=request.church)
    return request


# Vouching


def _reviewable(user):
    """Unconfirmed requests don't exist for staff: the address may not belong to the sender."""
    return JoinRequest.objects.for_church(user.church_id).exclude(status=Status.AWAITING_EMAIL)


def _my_requests_to_vouch(user):
    return _reviewable(user).filter(voucher=user)


def vouching_queue(user):
    return _my_requests_to_vouch(user).filter(
        status=Status.AWAITING_VOUCH, expires_at__gt=timezone.now()
    )


@transaction.atomic
def vouch(pk, user):
    request = _locked(_my_requests_to_vouch(user), pk)
    _require_open(request, Status.AWAITING_VOUCH)
    request.status = Status.VOUCHED
    request.vouched_by = user
    request.vouched_at = timezone.now()
    request.expires_at = timezone.now() + REQUEST_LIFETIME
    request.save()
    audit.record(user, "join.vouched", request)
    return request


def decline_as_voucher(pk, user):
    with transaction.atomic():
        request = _locked(_my_requests_to_vouch(user), pk)
        _require_open(request, Status.AWAITING_VOUCH)
        email = request.email
        _close(request, Status.DECLINED, user)
        audit.record(user, "join.declined_by_voucher", request)
    if email:
        send_safely(emails.send_request_closed, user.church, email)
    return request


# The office


def office_requests(user):
    return _reviewable(user).order_by("expires_at", "id")


def possible_duplicates(request):
    matches = Q(pk__in=[])
    key = normalize_search(f"{request.name_ar} {request.name_en}")
    if key:
        matches |= Q(search_text=key)
    if request.date_of_birth:
        matches |= Q(date_of_birth=request.date_of_birth)
    if request.email:
        matches |= Q(email=request.email)
    return Person.objects.for_church(request.church_id).filter(matches)[:10]


def _create_login(church, email, role=User.Role.MEMBER, password=None):
    return User.objects.create_user(
        church, email=email, password=password, role=role, status=User.Status.ACTIVE
    )


def approve(pk, user):
    with transaction.atomic():
        request = _locked(_reviewable(user), pk)
        _require_open(request, Status.VOUCHED)
        email = request.email
        if email and User.objects.filter(email=email).exists():
            raise Conflict(_("This email already has an account."))
        login = None if request.assisted or not email else _create_login(user.church, email)
        person = Person.objects.create(
            church_id=request.church_id,
            user=login,
            email=email,
            **{name: getattr(request, name) for name in APPLICANT_FIELDS},
        )
        request.consents.update(person=person, user=login)
        request.person = person
        _close(request, Status.APPROVED, user)
        audit.record(user, "join.approved", request, detail={"person": str(person.pk)})
    if login is None:
        return request, None
    uid = urlsafe_base64_encode(force_bytes(login.pk))
    token = default_token_generator.make_token(login)
    return request, send_safely(emails.send_account_ready, user.church, email, uid, token)


def decline_as_office(pk, user):
    with transaction.atomic():
        request = _locked(_reviewable(user), pk)
        _require_open(request, Status.AWAITING_VOUCH, Status.VOUCHED)
        email = request.email
        _close(request, Status.DECLINED, user)
        audit.record(user, "join.declined", request)
    if email:
        send_safely(emails.send_request_closed, user.church, email)
    return request


def reassign(pk, user, voucher):
    with transaction.atomic():
        request = _locked(_reviewable(user), pk)
        _require_open(request, Status.AWAITING_VOUCH)
        request.voucher = voucher
        request.save(update_fields=["voucher", "updated_at"])
        audit.record(user, "join.reassigned", request, fields=["voucher"])
    send_safely(emails.send_voucher_notice, user.church, voucher.email)
    return request


def create_assisted(user, wording, data):
    church = user.church
    with transaction.atomic():
        request = JoinRequest.objects.create(
            church=church,
            status=Status.AWAITING_VOUCH,
            assisted=True,
            email=data.get("email"),
            voucher=data["voucher"],
            expires_at=timezone.now() + REQUEST_LIFETIME,
            **_applicant_values(data),
        )
        ConsentRecord.objects.create(
            church=church,
            wording=wording,
            source=ConsentRecord.Source.PAPER,
            recorded_by=user,
            join_request=request,
        )
        audit.record(user, "join.assisted_created", request)
    send_safely(emails.send_voucher_notice, church, data["voucher"].email)
    return request


# Invitations


def create_invitation(church, inviter, email, role=User.Role.MEMBER, name_ar="", name_en=""):
    token, token_hash = new_token()
    with transaction.atomic():
        Invitation.objects.filter(email=email, accepted_at__isnull=True).delete()
        invitation = Invitation.objects.create(
            church=church,
            email=email,
            name_ar=name_ar,
            name_en=name_en,
            role=role,
            invited_by=inviter,
            token_hash=token_hash,
            expires_at=timezone.now() + INVITATION_LIFETIME,
        )
        audit.record(inviter, "join.invited", invitation, church=church)
    return invitation, send_safely(emails.send_invitation, church, email, token)


def _open_invitations(token):
    return Invitation.objects.select_related("church").filter(
        token_hash=hash_token(token), accepted_at__isnull=True, expires_at__gt=timezone.now()
    )


def invitation_from_token(token):
    invitation = _open_invitations(token).first()
    if invitation is None:
        raise NotFound
    return invitation


@transaction.atomic
def accept_invitation(token, wording, data):
    invitation = _open_invitations(token).select_for_update(of=("self",)).first()
    if invitation is None:
        raise NotFound
    if User.objects.filter(email=invitation.email).exists():
        raise Conflict(_("This email already has an account."))
    login = _create_login(
        invitation.church, invitation.email, invitation.role, password=data["password"]
    )
    person = Person.objects.create(
        church_id=invitation.church_id,
        user=login,
        email=invitation.email,
        **_applicant_values(data),
    )
    ConsentRecord.objects.create(
        church_id=invitation.church_id,
        wording=wording,
        source=ConsentRecord.Source.ONLINE,
        person=person,
        user=login,
    )
    invitation.accepted_at = timezone.now()
    invitation.save(update_fields=["accepted_at", "updated_at"])
    audit.record(login, "join.invitation_accepted", invitation)
    return login


# Expiry, run on a schedule


def expire_requests(now=None):
    now = now or timezone.now()
    due = JoinRequest.objects.filter(status__in=OPEN_STATUSES, expires_at__lte=now)
    removed = expired = 0
    for pk in list(due.values_list("pk", flat=True)):
        with transaction.atomic():
            request = (
                JoinRequest.objects.select_for_update(of=("self",))
                .select_related("church")
                .filter(pk=pk, status__in=OPEN_STATUSES, expires_at__lte=now)
                .first()
            )
            if request is None:
                continue
            church, email = request.church, request.email
            if request.status == Status.AWAITING_EMAIL:
                audit.record(None, "join.unconfirmed_removed", request, church=church)
                request.delete()
                removed += 1
                continue
            _close(request, Status.EXPIRED)
            audit.record(None, "join.expired", request, church=church)
            expired += 1
        if email:
            send_safely(emails.send_request_closed, church, email)
    invitations = Invitation.objects.filter(accepted_at__isnull=True, expires_at__lte=now)
    invitations_removed = invitations.delete()[0]
    return removed, expired, invitations_removed
