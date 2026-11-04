from smtplib import SMTPException

from django.contrib.auth import authenticate, get_user_model, update_session_auth_hash
from django.contrib.auth import logout as django_logout
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils.decorators import method_decorator
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.utils.translation import gettext as _
from django.views.decorators.csrf import ensure_csrf_cookie
from knox.models import get_token_model
from rest_framework import serializers, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts import emails, services
from accounts.models import LoginChallenge, normalize_identifier
from accounts.serializers import (
    EmailChangeConfirmSerializer,
    EmailChangeSerializer,
    LoginSerializer,
    MeSerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetSerializer,
    VerifySerializer,
)
from accounts.services import security_log
from accounts.throttles import (
    AuthIPThrottle,
    LoginAccountThrottle,
    ResetAccountThrottle,
    SensitiveUserThrottle,
)
from audit import services as audit
from register.models import Person

User = get_user_model()

# What a broken or unreachable email service raises.
EMAIL_FAILURES = (SMTPException, OSError)


def _validated(serializer_class, request):
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def _check_new_password(password, user):
    try:
        validate_password(password, user)
    except DjangoValidationError as error:
        raise serializers.ValidationError({"new_password": error.messages}) from error


def _enforce_csrf_for_website(request, client):
    """A session cookie is about to be set, so stop other sites signing a visitor in."""
    if client == LoginChallenge.Client.WEB:
        SessionAuthentication().enforce_csrf(request)


def _signed_in_response(request, user, client):
    extra = services.complete_login(request, user, client)
    return Response({"user": MeSerializer(user).data, **extra})


class PublicView(APIView):
    """A view for people who are not signed in yet."""

    authentication_classes = []
    permission_classes = [AllowAny]


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(PublicView):
    def get(self, request):
        return Response(status=status.HTTP_204_NO_CONTENT)


class LoginView(PublicView):
    throttle_classes = [AuthIPThrottle, LoginAccountThrottle]

    def post(self, request):
        data = _validated(LoginSerializer, request)
        _enforce_csrf_for_website(request, data["client"])

        user = authenticate(
            request._request, username=data["identifier"], password=data["password"]
        )
        # A privileged account with no email could never receive its code, so it stays out.
        if user is None or (user.requires_email_code and not user.email):
            security_log.warning("login.failed")
            return Response(
                {"detail": _("The sign-in details are not correct.")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if user.requires_email_code:
            try:
                challenge = services.start_challenge(user, data["client"])
            except EMAIL_FAILURES:
                security_log.exception("login.code_not_sent user=%s", user.pk)
                return Response(
                    {"detail": _("We could not send your sign-in code. Try again shortly.")},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            return Response({"code_required": True, "challenge": challenge.pk})
        return _signed_in_response(request, user, data["client"])


class LoginVerifyView(PublicView):
    throttle_classes = [AuthIPThrottle]

    def post(self, request):
        data = _validated(VerifySerializer, request)
        result = self._check_code(request, data)
        if result is None:
            return Response(
                {"detail": _("The code is not correct or has expired.")},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user, client = result
        return _signed_in_response(request, user, client)

    def _check_code(self, request, data):
        challenge = LoginChallenge.objects.filter(pk=data["challenge"]).first()
        if challenge is None:
            return None
        _enforce_csrf_for_website(request, challenge.client)
        return services.verify_challenge(data["challenge"], data["code"])


class LogoutView(APIView):
    def post(self, request):
        user = request.user
        if isinstance(request.auth, get_token_model()):
            request.auth.delete()
        else:
            django_logout(request._request)
        security_log.info("logout user=%s", user.pk)
        audit.record(user, "logout", user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    def get(self, request):
        return Response(MeSerializer(request.user).data)


class PasswordChangeView(APIView):
    throttle_classes = [SensitiveUserThrottle]

    def post(self, request):
        data = _validated(PasswordChangeSerializer, request)
        user = request.user
        if not user.check_password(data["current_password"]):
            security_log.warning("password.change_rejected user=%s", user.pk)
            return Response(
                {"detail": _("The current password is not correct.")},
                status=status.HTTP_400_BAD_REQUEST,
            )
        _check_new_password(data["new_password"], user)

        is_token = isinstance(request.auth, get_token_model())
        with transaction.atomic():
            user.set_password(data["new_password"])
            user.save(update_fields=["password", "updated_at"])
            services.revoke_tokens(user, keep=request.auth if is_token else None)
            audit.record(user, "password.changed", user)
        if not is_token:
            update_session_auth_hash(request._request, user)
        security_log.info("password.changed user=%s", user.pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordResetView(PublicView):
    throttle_classes = [AuthIPThrottle, ResetAccountThrottle]

    def post(self, request):
        data = _validated(PasswordResetSerializer, request)
        email = normalize_identifier(data["email"])
        user = User.objects.filter(email=email, status=User.Status.ACTIVE).first()
        if user is not None:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            # A failure here must look the same as an unknown address.
            try:
                emails.send_password_reset(user, uid, default_token_generator.make_token(user))
                security_log.info("password.reset_sent user=%s", user.pk)
            except EMAIL_FAILURES:
                security_log.exception("password.reset_not_sent user=%s", user.pk)
        return Response(
            {"detail": _("If that address has an account, we have sent a reset link.")}
        )


class PasswordResetConfirmView(PublicView):
    throttle_classes = [AuthIPThrottle]

    def post(self, request):
        data = _validated(PasswordResetConfirmSerializer, request)
        user = self._user_from_uid(data["uid"])
        if (
            user is None
            or not user.is_active
            or not default_token_generator.check_token(user, data["token"])
        ):
            return Response(
                {"detail": _("This link is not valid or has expired.")},
                status=status.HTTP_400_BAD_REQUEST,
            )
        _check_new_password(data["new_password"], user)

        with transaction.atomic():
            user.set_password(data["new_password"])
            user.save(update_fields=["password", "updated_at"])
            services.revoke_tokens(user)
            audit.record(user, "password.reset", user)
        security_log.info("password.reset_done user=%s", user.pk)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _user_from_uid(self, uid):
        try:
            return User.objects.filter(pk=force_str(urlsafe_base64_decode(uid))).first()
        except (ValueError, TypeError, OverflowError, DjangoValidationError):
            return None


class EmailChangeView(APIView):
    throttle_classes = [SensitiveUserThrottle]

    def post(self, request):
        data = _validated(EmailChangeSerializer, request)
        user = request.user
        if not user.check_password(data["password"]):
            security_log.warning("email.change_rejected user=%s", user.pk)
            return Response(
                {"detail": _("The current password is not correct.")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # The same response either way, so this can't be used to discover other accounts.
        new_email = normalize_identifier(data["new_email"])
        if not User.objects.filter(email=new_email).exists():
            token = services.make_email_change_token(user, new_email)
            try:
                emails.send_email_change_link(user, new_email, token)
                security_log.info("email.change_requested user=%s", user.pk)
            except EMAIL_FAILURES:
                security_log.exception("email.change_not_sent user=%s", user.pk)
        return Response({"detail": _("Check the new address for a confirmation link.")})


class EmailChangeConfirmView(PublicView):
    throttle_classes = [AuthIPThrottle]

    def post(self, request):
        data = _validated(EmailChangeConfirmSerializer, request)
        payload = services.read_email_change_token(data["token"])
        user = User.objects.filter(pk=payload["user"]).first() if payload else None
        invalid = Response(
            {"detail": _("This link is not valid or has expired.")},
            status=status.HTTP_400_BAD_REQUEST,
        )
        if user is None or not user.is_active or user.email != payload["old"]:
            return invalid

        user.email = payload["new"]
        try:
            with transaction.atomic():
                user.save(update_fields=["email", "updated_at"])
                person = Person.objects.filter(user=user).first()
                if person is not None:
                    person.email = user.email
                    person.save(update_fields=["email", "updated_at"])
                audit.record(user, "email.changed", user, fields=["email"])
        except IntegrityError:
            return invalid
        security_log.info("email.changed user=%s", user.pk)
        if payload["old"]:
            try:
                emails.send_email_changed_notice(user, payload["old"])
            except EMAIL_FAILURES:
                security_log.exception("email.notice_not_sent user=%s", user.pk)
        return Response(status=status.HTTP_204_NO_CONTENT)
