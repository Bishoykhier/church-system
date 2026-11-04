import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import login as django_login
from django.contrib.auth.signals import user_logged_in
from django.core.signing import BadSignature, dumps, loads
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from knox.models import get_token_model

from accounts import emails
from accounts.models import LoginChallenge
from audit import services as audit

security_log = logging.getLogger("church.security")

CODE_LIFETIME = timedelta(minutes=10)
CODE_MAX_ATTEMPTS = 5
EMAIL_CHANGE_SALT = "accounts.email-change"
EMAIL_CHANGE_MAX_AGE = 60 * 60
SIGN_IN_BACKEND = "accounts.backends.EmailOrUsernameBackend"


def _hash_code(challenge_id, code):
    return salted_hmac("accounts.login-challenge", f"{challenge_id}:{code}").hexdigest()


def start_challenge(user, client):
    """Replace any earlier code for this user, then email a new one."""
    code = f"{secrets.randbelow(10**6):06d}"
    with transaction.atomic():
        user.login_challenges.all().delete()
        challenge = LoginChallenge(
            user=user, client=client, expires_at=timezone.now() + CODE_LIFETIME
        )
        challenge.code_hash = _hash_code(challenge.pk, code)
        challenge.save()
    emails.send_login_code(user, code)
    security_log.info("login.code_sent user=%s", user.pk)
    return challenge


def verify_challenge(challenge_id, code):
    """Return (user, client) for a correct code, or None. A code works only once."""
    with transaction.atomic():
        challenge = (
            LoginChallenge.objects.select_for_update(of=("self",))
            .select_related("user")
            .filter(pk=challenge_id)
            .first()
        )
        if challenge is None:
            return None
        if challenge.expires_at <= timezone.now() or challenge.attempts >= CODE_MAX_ATTEMPTS:
            challenge.delete()
            security_log.warning("login.code_rejected user=%s", challenge.user_id)
            return None
        if not constant_time_compare(challenge.code_hash, _hash_code(challenge.pk, code)):
            challenge.attempts += 1
            challenge.save(update_fields=["attempts", "updated_at"])
            security_log.warning("login.code_wrong user=%s", challenge.user_id)
            audit.record(challenge.user, "login.code_wrong", challenge.user)
            return None
        user, client = challenge.user, challenge.client
        challenge.delete()
    return (user, client) if user.is_active else None


def session_lifetime(user):
    if user.requires_email_code:
        return settings.AUTH_TTL_PRIVILEGED
    return settings.AUTH_TTL_MEMBER


def complete_login(request, user, client):
    """Give the website a session, or the app a token. Returns extra response fields."""
    lifetime = session_lifetime(user)
    if client == LoginChallenge.Client.WEB:
        django_login(request._request, user, backend=SIGN_IN_BACKEND)
        request._request.session.set_expiry(int(lifetime.total_seconds()))
        extra = {}
    else:
        instance, token = get_token_model().objects.create(user, expiry=lifetime)
        user_logged_in.send(sender=user.__class__, request=request._request, user=user)
        extra = {"token": token, "expiry": instance.expiry}
    security_log.info("login.success user=%s client=%s", user.pk, client)
    audit.record(user, "login.success", user, detail={"client": client})
    return extra


def revoke_tokens(user, keep=None):
    """End the app tokens of a user. Website sessions end when the password hash changes."""
    tokens = user.auth_token_set.all()
    if keep is not None:
        tokens = tokens.exclude(digest=keep.digest)
    tokens.delete()
    user.login_challenges.all().delete()


def make_email_change_token(user, new_email):
    # Holding the current email makes the link single-use: it no longer matches after the change.
    payload = {"user": str(user.pk), "old": user.email, "new": new_email}
    return dumps(payload, salt=EMAIL_CHANGE_SALT)


def read_email_change_token(token):
    try:
        return loads(token, salt=EMAIL_CHANGE_SALT, max_age=EMAIL_CHANGE_MAX_AGE)
    except BadSignature:
        return None
