from urllib.parse import urlencode

from django.conf import settings
from django.core.mail import send_mail
from django.utils import translation
from django.utils.translation import gettext as _


def _send(user, recipient, subject, body):
    with translation.override(user.church.default_language):
        send_mail(str(subject()), str(body()), None, [recipient])


def _link(path, **params):
    return f"{settings.FRONTEND_URL}{path}?{urlencode(params)}"


def send_login_code(user, code):
    _send(
        user,
        user.email,
        lambda: _("Your sign-in code"),
        lambda: _(
            "Your sign-in code is {code}. It expires in 10 minutes. "
            "If you did not try to sign in, change your password."
        ).format(code=code),
    )


def send_password_reset(user, uid, token):
    link = _link("/reset-password", uid=uid, token=token)
    _send(
        user,
        user.email,
        lambda: _("Reset your password"),
        lambda: _(
            "Use this link to reset your password. It expires in 1 hour: {link}\n"
            "If you did not ask for this, you can ignore this email."
        ).format(link=link),
    )


def send_email_change_link(user, new_email, token):
    link = _link("/confirm-email", token=token)
    _send(
        user,
        new_email,
        lambda: _("Confirm your new email address"),
        lambda: _(
            "Use this link to confirm your new email address. It expires in 1 hour: {link}\n"
            "If you did not ask for this, you can ignore this email."
        ).format(link=link),
    )


def send_email_changed_notice(user, old_email):
    _send(
        user,
        old_email,
        lambda: _("Your email address was changed"),
        lambda: _(
            "The email address for your account was changed. "
            "If this was not you, contact the church office right away."
        ),
    )
