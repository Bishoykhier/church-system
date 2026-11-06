from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils.translation import gettext as _
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import requires
from accounts.policy import Action
from accounts.throttles import AuthIPThrottle, JoinEmailThrottle
from accounts.views import PublicView
from audit import services as audit
from joining import services
from joining.models import JoinRequest, JoinSettings, new_link_token
from joining.serializers import (
    AssistedRequestSerializer,
    InvitationAcceptSerializer,
    InvitationCreateSerializer,
    JoinRequestCreateSerializer,
    MyRequestSerializer,
    OfficeDetailSerializer,
    OfficeListSerializer,
    ReassignSerializer,
    TokenSerializer,
    VoucherOptionSerializer,
    VouchingRowSerializer,
    active_vouchers,
)
from register.services import Conflict

TOKEN_HEADER = "HTTP_X_JOIN_TOKEN"


class Pagination(PageNumberPagination):
    page_size = 50


def _validated(serializer_class, request, **context):
    serializer = serializer_class(data=request.data, context=context)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def _header_token(request):
    """Private tokens travel in a header, so they stay out of web server logs."""
    token = request.META.get(TOKEN_HEADER, "")
    if not token or len(token) > 128:
        raise NotFound
    return token


def _wording_or_conflict(church):
    wording = services.current_wording(church)
    if wording is None:
        raise Conflict(_("Requests to join aren't open at the moment."))
    return wording


def _wording_data(wording):
    if wording is None:
        return None
    return {"version": wording.version, "text_ar": wording.text_ar, "text_en": wording.text_en}


class StaffView(APIView):
    """One rule-table action for the whole view."""

    action = None

    def get_permissions(self):
        return [requires(self.action)()]


# The church link


class _ChurchLinkView(PublicView):
    throttle_classes = [AuthIPThrottle]

    def join_settings(self, link):
        found = JoinSettings.objects.select_related("church").filter(link_token=link).first()
        if found is None:
            raise NotFound
        return found

    def open_wording(self, found):
        if found.registrations_paused:
            return None
        return services.current_wording(found.church)


class PublicFormView(_ChurchLinkView):
    def get(self, request, link):
        found = self.join_settings(link)
        wording = self.open_wording(found)
        return Response(
            {
                "church": found.church.name,
                "open": wording is not None,
                "consent": _wording_data(wording),
            }
        )


class PublicVouchersView(_ChurchLinkView):
    def get(self, request, link):
        found = self.join_settings(link)
        if self.open_wording(found) is None:
            raise Conflict(_("Requests to join aren't open at the moment."))
        people = active_vouchers(found.church).select_related("person")
        return Response(VoucherOptionSerializer(people, many=True).data)


class PublicRequestView(_ChurchLinkView):
    throttle_classes = [AuthIPThrottle, JoinEmailThrottle]

    def post(self, request, link):
        found = self.join_settings(link)
        wording = self.open_wording(found)
        if wording is None:
            raise Conflict(_("Requests to join aren't open at the moment."))
        data = _validated(
            JoinRequestCreateSerializer, request, church=found.church, wording=wording
        )
        services.submit_request(found.church, wording, data)
        return Response(
            {"detail": _("Check your email to continue. The link expires in 2 days.")},
            status=status.HTTP_202_ACCEPTED,
        )


# The applicant's private link


class RequestConfirmView(PublicView):
    throttle_classes = [AuthIPThrottle]

    def post(self, request):
        services.confirm_email(_validated(TokenSerializer, request)["token"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyRequestView(PublicView):
    throttle_classes = [AuthIPThrottle]

    def get(self, request):
        found = services.request_from_token(_header_token(request))
        return Response(MyRequestSerializer(found).data)


class RequestCancelView(PublicView):
    throttle_classes = [AuthIPThrottle]

    def post(self, request):
        services.cancel_request(_validated(TokenSerializer, request)["token"])
        return Response(status=status.HTTP_204_NO_CONTENT)


# Invitations


class InvitationCreateView(StaffView):
    action = Action.JOIN_INVITE

    def post(self, request):
        data = _validated(InvitationCreateSerializer, request)
        _wording_or_conflict(request.user.church)
        invitation, sent = services.create_invitation(
            request.user.church,
            request.user,
            data["email"],
            name_ar=data.get("name_ar", ""),
            name_en=data.get("name_en", ""),
        )
        return Response(
            {"id": invitation.pk, "email_sent": sent}, status=status.HTTP_201_CREATED
        )


class InvitationAcceptView(PublicView):
    throttle_classes = [AuthIPThrottle]

    def get(self, request):
        invitation = services.invitation_from_token(_header_token(request))
        return Response(
            {
                "church": invitation.church.name,
                "email": invitation.email,
                "name_ar": invitation.name_ar,
                "name_en": invitation.name_en,
                "consent": _wording_data(services.current_wording(invitation.church)),
            }
        )

    def post(self, request):
        token = _header_token(request)
        invitation = services.invitation_from_token(token)
        wording = _wording_or_conflict(invitation.church)
        data = _validated(InvitationAcceptSerializer, request, wording=wording)
        try:
            validate_password(data["password"])
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": error.messages}) from error
        services.accept_invitation(token, wording, data)
        return Response(status=status.HTTP_201_CREATED)


# Vouching: only requests that name you


class VouchingListView(StaffView):
    action = Action.JOIN_VOUCH

    def get(self, request):
        queue = services.vouching_queue(request.user)
        audit.record(request.user, "join.vouching_listed", detail={"results": len(queue)})
        return Response(VouchingRowSerializer(queue, many=True).data)


class VouchView(StaffView):
    action = Action.JOIN_VOUCH

    def post(self, request, pk):
        services.vouch(pk, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class VoucherDeclineView(StaffView):
    action = Action.JOIN_VOUCH

    def post(self, request, pk):
        services.decline_as_voucher(pk, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


# The office


class OfficeRequestListView(StaffView):
    action = Action.JOIN_APPROVE

    def get(self, request):
        requests = services.office_requests(request.user)
        wanted = request.query_params.get("status")
        if wanted is not None:
            if wanted not in JoinRequest.Status.values:
                raise serializers.ValidationError({"status": _("Choose a valid status.")})
            requests = requests.filter(status=wanted)
        paginator = Pagination()
        page = paginator.paginate_queryset(requests, request, view=self)
        audit.record(
            request.user, "join.listed", detail={"results": paginator.page.paginator.count}
        )
        return paginator.get_paginated_response(OfficeListSerializer(page, many=True).data)


class OfficeRequestDetailView(StaffView):
    action = Action.JOIN_APPROVE

    def get(self, request, pk):
        found = services.office_requests(request.user).filter(pk=pk).first()
        if found is None:
            raise NotFound
        audit.record(request.user, "join.viewed", found)
        return Response(OfficeDetailSerializer(found).data)


class ApproveView(StaffView):
    action = Action.JOIN_APPROVE

    def post(self, request, pk):
        found, email_sent = services.approve(pk, request.user)
        return Response(
            {"status": found.status, "person": found.person_id, "email_sent": email_sent}
        )


class OfficeDeclineView(StaffView):
    action = Action.JOIN_APPROVE

    def post(self, request, pk):
        services.decline_as_office(pk, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReassignView(StaffView):
    action = Action.JOIN_MANAGE

    def post(self, request, pk):
        data = _validated(ReassignSerializer, request, church=request.user.church)
        services.reassign(pk, request.user, data["voucher"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class AssistedOptionsView(StaffView):
    """What the assisted form needs. Unlike the public form, it stays open during a pause."""

    action = Action.JOIN_MANAGE

    def get(self, request):
        church = request.user.church
        people = active_vouchers(church).select_related("person")
        return Response(
            {
                "vouchers": VoucherOptionSerializer(people, many=True).data,
                "consent": _wording_data(services.current_wording(church)),
            }
        )


class AssistedView(StaffView):
    action = Action.JOIN_MANAGE

    def post(self, request):
        church = request.user.church
        wording = _wording_or_conflict(church)
        data = _validated(AssistedRequestSerializer, request, church=church, wording=wording)
        found = services.create_assisted(request.user, wording, data)
        return Response({"id": found.pk}, status=status.HTTP_201_CREATED)


# Settings


def _settings_data(found):
    return {"link_token": found.link_token, "registrations_paused": found.registrations_paused}


class SettingsView(StaffView):
    action = Action.JOIN_MANAGE

    def get(self, request):
        return Response(_settings_data(services.settings_for(request.user.church)))


class RegistrationStateView(StaffView):
    """Priests can pause registrations, so they can see the state, but never the link."""

    action = Action.JOIN_PAUSE

    def get(self, request):
        found = services.settings_for(request.user.church)
        return Response({"registrations_paused": found.registrations_paused})


class ReplaceLinkView(StaffView):
    action = Action.JOIN_MANAGE

    def post(self, request):
        with transaction.atomic():
            found = services.settings_for(request.user.church)
            found.link_token = new_link_token()
            found.save(update_fields=["link_token", "updated_at"])
            audit.record(request.user, "join.link_replaced", found)
        return Response(_settings_data(found))


class _SetPausedView(StaffView):
    action = Action.JOIN_PAUSE
    paused = None
    event = None

    def post(self, request):
        with transaction.atomic():
            found = services.settings_for(request.user.church)
            found.registrations_paused = self.paused
            found.save(update_fields=["registrations_paused", "updated_at"])
            audit.record(request.user, self.event, found)
        return Response({"registrations_paused": found.registrations_paused})


class PauseView(_SetPausedView):
    paused = True
    event = "join.paused"


class ResumeView(_SetPausedView):
    paused = False
    event = "join.resumed"
