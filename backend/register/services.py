from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError

from audit import services as audit
from register.models import ChangeRequest, Person, SacramentRecord
from register.serializers import ProposedValuesSerializer

REMOVED_ON_LEAVING = {
    "date_of_birth": None,
    "gender": "",
    "phone": "",
    "email": None,
    "address": "",
    "family": None,
}


class Conflict(APIException):
    status_code = 409
    default_code = "conflict"


def _locked_pending_request(request_id, reviewer):
    change = (
        ChangeRequest.objects.for_church(reviewer.church_id)
        .select_for_update(of=("self",))
        .select_related("person", "sacrament__person", "sacrament__spouse")
        .filter(pk=request_id)
        .first()
    )
    if change is None:
        raise NotFound
    if change.status != ChangeRequest.Status.PENDING:
        raise Conflict(_("This request has already been reviewed."))
    return change


def _is_involved(change, user):
    people = [change.person]
    if change.sacrament_id:
        people += [change.sacrament.person, change.sacrament.spouse]
    return change.requested_by_id == user.pk or any(
        person is not None and person.user_id == user.pk for person in people
    )


def _finish_review(change, reviewer, status):
    change.status = status
    change.reviewed_by = reviewer
    change.reviewed_at = timezone.now()
    change.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])


def _apply(change, values):
    if change.sacrament_id:
        record = change.sacrament
        fields = ["date", "place"]
        record.date, record.place = values["date"], values["place"]
        # A spouse linked by staff stays linked; a member's request can only change a typed name.
        if not record.spouse_id:
            record.spouse_name = values.get("spouse_name", "")
            fields.append("spouse_name")
        record.save(update_fields=[*fields, "updated_at"])
        return record
    return SacramentRecord.objects.create(
        church_id=change.church_id,
        person=change.person,
        kind=values["kind"],
        date=values["date"],
        place=values["place"],
        spouse_name=values.get("spouse_name", ""),
    )


@transaction.atomic
def approve_request(request_id, reviewer):
    change = _locked_pending_request(request_id, reviewer)
    if _is_involved(change, reviewer):
        raise PermissionDenied(_("Someone else must review a change to your own records."))
    if change.person.status != Person.Status.ACTIVE:
        raise Conflict(_("This person is no longer active in the register."))
    if change.sacrament_id and change.sacrament.updated_at != change.sacrament_updated_at:
        raise Conflict(_("The record has changed since this request was made."))

    values = ProposedValuesSerializer(data=change.proposed)
    if not values.is_valid():
        raise ValidationError(values.errors)
    record = _apply(change, values.validated_data)
    _finish_review(change, reviewer, ChangeRequest.Status.APPROVED)
    audit.record(reviewer, "change_request.approved", change, detail={"record": str(record.pk)})
    audit.record(reviewer, "sacrament.changed", record, fields=values.validated_data.keys())
    return change


@transaction.atomic
def decline_request(request_id, reviewer):
    change = _locked_pending_request(request_id, reviewer)
    _finish_review(change, reviewer, ChangeRequest.Status.DECLINED)
    audit.record(reviewer, "change_request.declined", change)
    return change


def _locked_active_person(person_id, actor):
    person = (
        Person.objects.for_church(actor.church_id)
        .select_for_update(of=("self",))
        .select_related("user")
        .filter(pk=person_id)
        .first()
    )
    if person is None:
        raise NotFound
    if person.status != Person.Status.ACTIVE:
        raise Conflict(_("This person is no longer active in the register."))
    return person


@transaction.atomic
def remove_person(person_id, actor):
    """Someone left or asked to be removed: only their names and sacrament entries remain."""
    person = _locked_active_person(person_id, actor)
    for field, empty in REMOVED_ON_LEAVING.items():
        setattr(person, field, empty)
    person.status = Person.Status.LEFT
    person.save()
    person.change_requests.filter(status=ChangeRequest.Status.PENDING).update(
        status=ChangeRequest.Status.CANCELLED, updated_at=timezone.now()
    )
    if person.user_id:
        person.user.remove_login_details()
    audit.record(actor, "person.removed", person, fields=REMOVED_ON_LEAVING)
    return person


@transaction.atomic
def mark_deceased(person_id, actor):
    """After a death, the account closes and the church records stay whole."""
    person = _locked_active_person(person_id, actor)
    person.status = Person.Status.DECEASED
    person.save(update_fields=["status", "updated_at"])
    person.change_requests.filter(status=ChangeRequest.Status.PENDING).update(
        status=ChangeRequest.Status.CANCELLED, updated_at=timezone.now()
    )
    if person.user_id:
        person.user.close()
    audit.record(actor, "person.deceased", person, fields=["status"])
    return person
