"""The stage 1 rows of the SPEC.md permissions table. Anything not listed here is denied.

These rules only check the role. Rules that also depend on a record, such as "own family" or
"vouch when named", are checked by the features that own those records: register and joining.
"""

from dataclasses import dataclass
from enum import StrEnum

from accounts.models import User

Role = User.Role
EVERYONE = frozenset(Role)
OFFICE_AND_PRIEST = frozenset({Role.OFFICE, Role.PRIEST})


class Action(StrEnum):
    RECORD_VIEW_OWN = "record.view_own"
    RECORD_EDIT_OWN_CONTACT = "record.edit_own_contact"
    RECORD_VIEW_ANY = "record.view_any"
    RECORD_EDIT_ANY = "record.edit_any"
    SACRAMENT_VIEW_OWN = "sacrament.view_own"
    SACRAMENT_REQUEST_CHANGE = "sacrament.request_change"
    SACRAMENT_VIEW_ANY = "sacrament.view_any"
    SACRAMENT_APPROVE_CHANGE = "sacrament.approve_change"
    JOIN_VIEW_OWN = "join.view_own"
    JOIN_VOUCH = "join.vouch"
    JOIN_APPROVE = "join.approve"
    JOIN_INVITE = "join.invite"
    JOIN_MANAGE = "join.manage"
    JOIN_PAUSE = "join.pause"
    POST_READ = "post.read"
    SCHEDULE_READ = "schedule.read"
    POST_PUBLISH = "post.publish"
    SCHEDULE_EDIT = "schedule.edit"
    BIBLE_READ = "bible.read"


@dataclass(frozen=True)
class Rule:
    roles: frozenset
    needs_publisher: bool = False


RULES = {
    Action.RECORD_VIEW_OWN: Rule(EVERYONE),
    Action.RECORD_EDIT_OWN_CONTACT: Rule(EVERYONE),
    Action.RECORD_VIEW_ANY: Rule(OFFICE_AND_PRIEST),
    Action.RECORD_EDIT_ANY: Rule(OFFICE_AND_PRIEST),
    Action.SACRAMENT_VIEW_OWN: Rule(EVERYONE),
    Action.SACRAMENT_REQUEST_CHANGE: Rule(EVERYONE),
    Action.SACRAMENT_VIEW_ANY: Rule(OFFICE_AND_PRIEST),
    Action.SACRAMENT_APPROVE_CHANGE: Rule(OFFICE_AND_PRIEST),
    Action.JOIN_VIEW_OWN: Rule(EVERYONE),
    Action.JOIN_VOUCH: Rule(frozenset({Role.SERVANT, Role.PRIEST})),
    Action.JOIN_APPROVE: Rule(frozenset({Role.OFFICE})),
    Action.JOIN_INVITE: Rule(frozenset({Role.OFFICE})),
    Action.JOIN_MANAGE: Rule(frozenset({Role.OFFICE})),
    Action.JOIN_PAUSE: Rule(OFFICE_AND_PRIEST),
    Action.POST_READ: Rule(EVERYONE),
    Action.SCHEDULE_READ: Rule(EVERYONE),
    Action.POST_PUBLISH: Rule(OFFICE_AND_PRIEST, needs_publisher=True),
    Action.SCHEDULE_EDIT: Rule(OFFICE_AND_PRIEST, needs_publisher=True),
    Action.BIBLE_READ: Rule(EVERYONE),
}


def is_allowed(user, action):
    """Superusers get no shortcut here: only the role and the rule table decide."""
    rule = RULES.get(action)
    if rule is None or not user.is_authenticated or not user.is_active:
        return False
    if rule.needs_publisher and not user.is_publisher:
        return False
    return user.role in rule.roles


def same_church(user, record):
    return user.is_authenticated and user.church_id == record.church_id
