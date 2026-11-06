from django.utils.translation import gettext as _

from accounts.emails import build_link, send_in_church_language


def send_confirm_request(church, email, token):
    link = build_link("/join/confirm", token=token)
    send_in_church_language(
        church,
        email,
        lambda: _("Confirm your request to join"),
        lambda: _(
            "Use this link to confirm your email and send your request. "
            "It expires in 2 days: {link}\n"
            "If you did not ask for this, you can ignore this email."
        ).format(link=link),
    )


def send_address_in_use(church, email):
    send_in_church_language(
        church,
        email,
        lambda: _("Someone tried to join with your email address"),
        lambda: _(
            "Someone asked to join using this address, which already has an account or a request. "
            "No new request was made. If this was you, sign in or reset your password."
        ),
    )


def send_voucher_notice(church, email):
    send_in_church_language(
        church,
        email,
        lambda: _("Someone named you on a request to join"),
        lambda: _("A request to join names you. Please sign in to review it."),
    )


def send_account_ready(church, email, uid, token):
    link = build_link("/reset-password", uid=uid, token=token)
    send_in_church_language(
        church,
        email,
        lambda: _("Your request to join was approved"),
        lambda: _(
            "Your request was approved. Use this link to set your password. "
            "It expires in 1 hour, and you can ask for a new one by resetting your password: "
            "{link}"
        ).format(link=link),
    )


def send_request_closed(church, email):
    send_in_church_language(
        church,
        email,
        lambda: _("Your request to join"),
        lambda: _(
            "Your request to join could not be completed, and your details have been removed. "
            "If you think this is a mistake, please contact the church office."
        ),
    )


def send_invitation(church, email, token):
    link = build_link("/join/invitation", token=token)
    send_in_church_language(
        church,
        email,
        lambda: _("You have been invited to join"),
        lambda: _(
            "Use this link to accept your invitation and set a password. "
            "It expires in 30 days: {link}\n"
            "If you were not expecting this, you can ignore this email."
        ).format(link=link),
    )
