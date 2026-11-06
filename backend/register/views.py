from uuid import UUID

from django.db import transaction
from django.db.models import Q
from django.utils.translation import gettext as _
from rest_framework import generics, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import SAFE_METHODS
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import requires
from accounts.policy import Action
from audit import services as audit
from register import services
from register.models import ChangeRequest, Family, Person, SacramentRecord
from register.search import normalize_search
from register.serializers import (
    ChangeRequestCreateSerializer,
    ChangeRequestSerializer,
    FamilyDetailSerializer,
    FamilyMemberSerializer,
    FamilySerializer,
    MyRecordSerializer,
    MySacramentSerializer,
    PersonDetailSerializer,
    PersonListSerializer,
    SacramentSerializer,
)

SEARCH_MIN_LENGTH = 2
SEARCH_MAX_LENGTH = 100


class Pagination(PageNumberPagination):
    page_size = 50


class RuleBasedMixin:
    """Check the rule table: one action for reading and another for changing."""

    read_action = None
    write_action = None

    def get_permissions(self):
        action = self.read_action if self.request.method in SAFE_METHODS else self.write_action
        return [requires(action)()]


def _my_person(user):
    person = Person.objects.for_church(user.church_id).filter(user=user).first()
    if person is None:
        raise NotFound(_("You don't have a record in the register yet."))
    return person


def _changed_fields(instance, data):
    return [name for name, value in data.items() if getattr(instance, name) != value]


# What people can do with their own data


class MyRecordView(RuleBasedMixin, APIView):
    read_action = Action.RECORD_VIEW_OWN
    write_action = Action.RECORD_EDIT_OWN_CONTACT

    def get(self, request):
        return Response(MyRecordSerializer(_my_person(request.user)).data)

    def patch(self, request):
        person = _my_person(request.user)
        serializer = MyRecordSerializer(person, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        fields = _changed_fields(person, serializer.validated_data)
        with transaction.atomic():
            serializer.save()
            if fields:
                audit.record(request.user, "person.contact_changed", person, fields=fields)
        return Response(serializer.data)


class MyFamilyView(RuleBasedMixin, APIView):
    read_action = Action.RECORD_VIEW_OWN

    def get(self, request):
        person = _my_person(request.user)
        if person.family_id is None:
            return Response([])
        relatives = (
            Person.objects.for_church(request.user.church_id)
            .filter(family_id=person.family_id, status=Person.Status.ACTIVE)
            .exclude(pk=person.pk)
        )
        return Response(FamilyMemberSerializer(relatives, many=True).data)


def _sacraments_of(person):
    return SacramentRecord.objects.for_church(person.church_id).filter(
        Q(person=person) | Q(spouse=person)
    )


class MySacramentsView(RuleBasedMixin, APIView):
    read_action = Action.SACRAMENT_VIEW_OWN

    def get(self, request):
        records = _sacraments_of(_my_person(request.user)).select_related("spouse")
        return Response(MySacramentSerializer(records, many=True).data)


class MyChangeRequestsView(RuleBasedMixin, APIView):
    read_action = Action.SACRAMENT_VIEW_OWN
    write_action = Action.SACRAMENT_REQUEST_CHANGE

    def get(self, request):
        requests = ChangeRequest.objects.for_church(request.user.church_id).filter(
            person=_my_person(request.user)
        )
        return Response(ChangeRequestSerializer(requests, many=True).data)

    def post(self, request):
        person = _my_person(request.user)
        serializer = ChangeRequestCreateSerializer(
            data=request.data, own_records=_sacraments_of(person)
        )
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        record = data.pop("sacrament", None)
        with transaction.atomic():
            change = ChangeRequest.objects.create(
                church_id=person.church_id,
                person=person,
                sacrament=record,
                sacrament_updated_at=record.updated_at if record else None,
                proposed={**data, "date": data["date"].isoformat()},
                requested_by=request.user,
            )
            audit.record(request.user, "change_request.created", change, fields=data.keys())
        return Response(ChangeRequestSerializer(change).data, status=status.HTTP_201_CREATED)


# What office staff and priests can do


class ChurchRecordsMixin(RuleBasedMixin):
    """Only ever look inside the signed-in person's church, so others read as "not found"."""

    model = None

    def get_queryset(self):
        return self.model.objects.for_church(self.request.user.church_id)


class PersonListView(ChurchRecordsMixin, generics.ListCreateAPIView):
    model = Person
    read_action = Action.RECORD_VIEW_ANY
    write_action = Action.RECORD_EDIT_ANY
    pagination_class = Pagination

    def get_serializer_class(self):
        return PersonListSerializer if self.request.method == "GET" else PersonDetailSerializer

    def list(self, request, *args, **kwargs):
        term = request.query_params.get("q", "").strip()
        if len(term) > SEARCH_MAX_LENGTH or "\x00" in term:
            raise ValidationError({"q": _("This search can't be used.")})
        people = self.get_queryset().order_by("search_text", "id")
        if term:
            key = normalize_search(term)
            if len(key) < SEARCH_MIN_LENGTH:
                raise ValidationError({"q": _("Search for at least 2 characters.")})
            people = people.filter(search_text__contains=key)
        page = self.paginate_queryset(people)
        audit.record(
            request.user,
            "person.searched",
            detail={"term": term, "results": self.paginator.page.paginator.count},
        )
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    def perform_create(self, serializer):
        with transaction.atomic():
            person = serializer.save(church_id=self.request.user.church_id)
            audit.record(
                self.request.user, "person.created", person, fields=serializer.validated_data.keys()
            )


class PersonDetailView(ChurchRecordsMixin, generics.RetrieveUpdateAPIView):
    model = Person
    read_action = Action.RECORD_VIEW_ANY
    write_action = Action.RECORD_EDIT_ANY
    serializer_class = PersonDetailSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def retrieve(self, request, *args, **kwargs):
        person = self.get_object()
        if person.user_id != request.user.pk:
            audit.record(request.user, "person.viewed", person)
        return Response(self.get_serializer(person).data)

    def perform_update(self, serializer):
        person = serializer.instance
        if person.status != Person.Status.ACTIVE:
            raise services.Conflict(_("This person is no longer active in the register."))
        fields = _changed_fields(person, serializer.validated_data)
        with transaction.atomic():
            serializer.save()
            if fields:
                audit.record(self.request.user, "person.changed", person, fields=fields)


class PersonLeaveView(RuleBasedMixin, APIView):
    write_action = Action.RECORD_EDIT_ANY

    def post(self, request, pk):
        person = services.remove_person(pk, request.user)
        return Response(PersonListSerializer(person).data)


class PersonDeceasedView(RuleBasedMixin, APIView):
    write_action = Action.RECORD_EDIT_ANY

    def post(self, request, pk):
        person = services.mark_deceased(pk, request.user)
        return Response(PersonListSerializer(person).data)


class FamilyListView(ChurchRecordsMixin, generics.ListCreateAPIView):
    model = Family
    read_action = Action.RECORD_VIEW_ANY
    write_action = Action.RECORD_EDIT_ANY
    serializer_class = FamilySerializer
    pagination_class = Pagination

    def get_queryset(self):
        families = super().get_queryset().order_by("name", "id")
        term = self.request.query_params.get("q", "").strip()
        if len(term) > SEARCH_MAX_LENGTH or "\x00" in term:
            raise ValidationError({"q": _("This search can't be used.")})
        return families.filter(name__icontains=term) if term else families

    def perform_create(self, serializer):
        with transaction.atomic():
            family = serializer.save(church_id=self.request.user.church_id)
            audit.record(self.request.user, "family.created", family, fields=["name"])


class FamilyDetailView(ChurchRecordsMixin, generics.RetrieveUpdateAPIView):
    model = Family
    read_action = Action.RECORD_VIEW_ANY
    write_action = Action.RECORD_EDIT_ANY
    serializer_class = FamilyDetailSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def retrieve(self, request, *args, **kwargs):
        family = self.get_object()
        audit.record(request.user, "family.viewed", family)
        return Response(self.get_serializer(family).data)

    def perform_update(self, serializer):
        with transaction.atomic():
            family = serializer.save()
            audit.record(self.request.user, "family.changed", family, fields=["name"])


class SacramentListView(ChurchRecordsMixin, generics.ListCreateAPIView):
    model = SacramentRecord
    read_action = Action.SACRAMENT_VIEW_ANY
    write_action = Action.SACRAMENT_APPROVE_CHANGE
    serializer_class = SacramentSerializer

    def list(self, request, *args, **kwargs):
        # One person at a time, so nobody can pull the whole register in a single request.
        try:
            person_id = UUID(request.query_params.get("person", ""))
        except ValueError as error:
            raise ValidationError({"person": _("Choose a person.")}) from error
        person = Person.objects.for_church(request.user.church_id).filter(pk=person_id).first()
        if person is None:
            raise NotFound
        records = self.get_queryset().filter(Q(person=person) | Q(spouse=person))
        if person.user_id != request.user.pk:
            audit.record(request.user, "sacrament.listed", person)
        return Response(self.get_serializer(records, many=True).data)

    def perform_create(self, serializer):
        with transaction.atomic():
            record = serializer.save(church_id=self.request.user.church_id)
            audit.record(
                self.request.user,
                "sacrament.created",
                record,
                fields=serializer.validated_data.keys(),
            )


class SacramentDetailView(ChurchRecordsMixin, generics.RetrieveUpdateAPIView):
    model = SacramentRecord
    read_action = Action.SACRAMENT_VIEW_ANY
    write_action = Action.SACRAMENT_APPROVE_CHANGE
    serializer_class = SacramentSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def retrieve(self, request, *args, **kwargs):
        record = self.get_object()
        if record.person.user_id != request.user.pk:
            audit.record(request.user, "sacrament.viewed", record)
        return Response(self.get_serializer(record).data)

    def perform_update(self, serializer):
        fields = _changed_fields(serializer.instance, serializer.validated_data)
        with transaction.atomic():
            record = serializer.save()
            if fields:
                audit.record(self.request.user, "sacrament.changed", record, fields=fields)


class ChangeRequestListView(ChurchRecordsMixin, generics.ListAPIView):
    model = ChangeRequest
    read_action = Action.SACRAMENT_APPROVE_CHANGE
    serializer_class = ChangeRequestSerializer
    pagination_class = Pagination

    def get_queryset(self):
        pending = super().get_queryset().filter(status=ChangeRequest.Status.PENDING)
        return pending.order_by("created_at", "id")

    def list(self, request, *args, **kwargs):
        audit.record(request.user, "change_request.listed")
        return super().list(request, *args, **kwargs)


class ChangeRequestApproveView(RuleBasedMixin, APIView):
    write_action = Action.SACRAMENT_APPROVE_CHANGE

    def post(self, request, pk):
        change = services.approve_request(pk, request.user)
        return Response(ChangeRequestSerializer(change).data)


class ChangeRequestDeclineView(RuleBasedMixin, APIView):
    write_action = Action.SACRAMENT_APPROVE_CHANGE

    def post(self, request, pk):
        change = services.decline_request(pk, request.user)
        return Response(ChangeRequestSerializer(change).data)
