from io import StringIO
from types import SimpleNamespace

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.management import CommandError, call_command
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.views import APIView

from accounts.permissions import requires
from accounts.policy import RULES, Action, is_allowed, same_church
from churches.models import Church

User = get_user_model()
M, S, O, P = User.Role.MEMBER, User.Role.SERVANT, User.Role.OFFICE, User.Role.PRIEST  # noqa: E741
ALL_ROLES = {M, S, O, P}

# The stage 1 rows of the SPEC.md permissions table, written out separately from the rule table
# so a change to either one fails here.
EXPECTED = {
    Action.RECORD_VIEW_OWN: ALL_ROLES,
    Action.RECORD_EDIT_OWN_CONTACT: ALL_ROLES,
    Action.RECORD_VIEW_ANY: {O, P},
    Action.RECORD_EDIT_ANY: {O, P},
    Action.SACRAMENT_VIEW_OWN: ALL_ROLES,
    Action.SACRAMENT_REQUEST_CHANGE: ALL_ROLES,
    Action.SACRAMENT_VIEW_ANY: {O, P},
    Action.SACRAMENT_APPROVE_CHANGE: {O, P},
    Action.JOIN_VIEW_OWN: ALL_ROLES,
    Action.JOIN_VOUCH: {S, P},
    Action.JOIN_APPROVE: {O},
    Action.JOIN_INVITE: {O},
    Action.JOIN_MANAGE: {O},
    Action.JOIN_PAUSE: {O, P},
    Action.POST_READ: ALL_ROLES,
    Action.SCHEDULE_READ: ALL_ROLES,
    Action.POST_PUBLISH: {O, P},
    Action.SCHEDULE_EDIT: {O, P},
    Action.BIBLE_READ: ALL_ROLES,
}
PUBLISHER_ONLY = {Action.POST_PUBLISH, Action.SCHEDULE_EDIT}


def account(role, is_publisher=True, status=User.Status.ACTIVE, **fields):
    """An unsaved account. Named as a publisher, so only the role decides in most tests."""
    return User(role=role, is_publisher=is_publisher, status=status, **fields)


def test_every_action_has_a_rule_and_an_expected_result():
    assert set(RULES) == set(Action) == set(EXPECTED)


@pytest.mark.parametrize("role", sorted(ALL_ROLES))
@pytest.mark.parametrize("action", list(Action))
def test_every_role_against_every_rule(role, action):
    assert is_allowed(account(role), action) is (role in EXPECTED[action])


@pytest.mark.parametrize("role", [O, P])
@pytest.mark.parametrize("action", sorted(PUBLISHER_ONLY))
def test_publishing_needs_being_named(role, action):
    assert is_allowed(account(role, is_publisher=False), action) is False


@pytest.mark.parametrize("role", [M, S])
@pytest.mark.parametrize("action", sorted(PUBLISHER_ONLY))
def test_naming_a_member_or_servant_as_publisher_grants_nothing(role, action):
    assert is_allowed(account(role, is_publisher=True), action) is False


def test_unlisted_actions_are_denied():
    assert is_allowed(account(P), "something.else") is False


def test_superuser_gets_no_shortcut():
    assert is_allowed(account(M, is_superuser=True), Action.RECORD_VIEW_ANY) is False


@pytest.mark.parametrize(
    "status", [User.Status.PENDING, User.Status.SUSPENDED, User.Status.CLOSED]
)
def test_blocked_accounts_are_denied_everything(status):
    assert is_allowed(account(P, status=status), Action.POST_READ) is False


def test_anonymous_visitors_are_denied_everything():
    assert is_allowed(AnonymousUser(), Action.POST_READ) is False
    assert same_church(AnonymousUser(), SimpleNamespace(church_id="any")) is False


# The permission class, as an endpoint would use it


class FakeView(APIView):
    permission_classes = [requires(Action.RECORD_VIEW_ANY)]
    throttle_classes = []
    record = None

    def get(self, request):
        if self.record is not None:
            self.check_object_permissions(request, self.record)
        return Response({"ok": True})


def call_view(user, record=None):
    request = APIRequestFactory().get("/fake/")
    force_authenticate(request, user=user)
    return FakeView.as_view(record=record)(request)


def test_endpoint_refuses_a_role_without_the_rule(make_user):
    assert call_view(make_user()).status_code == 403


def test_endpoint_allows_a_role_with_the_rule(priest):
    assert call_view(priest).status_code == 200


def test_another_churchs_record_is_refused(priest, church):
    other = Church.objects.create(name="FAKE Other")
    assert call_view(priest, SimpleNamespace(church_id=other.pk)).status_code == 403
    assert call_view(priest, SimpleNamespace(church_id=church.pk)).status_code == 200


# Changing roles


def test_there_is_no_way_to_change_a_role_through_the_api(api, login, member):
    token = login(member.email).data["token"]
    api.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    response = api.patch("/api/auth/me/", {"role": "priest", "is_publisher": True})
    assert response.status_code == 405
    member.refresh_from_db()
    assert member.role == M


def test_set_role_command_changes_the_role(member):
    call_command("set_role", member.email, "priest", "--publisher", stdout=StringIO())
    member.refresh_from_db()
    assert member.role == P
    assert member.is_publisher is True


def test_set_role_clears_publisher_unless_named_again(make_user):
    user = make_user(email="pub@example.test", role=O, is_publisher=True)
    call_command("set_role", user.email, "office", stdout=StringIO())
    user.refresh_from_db()
    assert user.is_publisher is False


def test_set_role_refuses_a_member_publisher(member):
    with pytest.raises(CommandError):
        call_command("set_role", member.email, "member", "--publisher", stdout=StringIO())


def test_set_role_refuses_an_unknown_email(db):
    with pytest.raises(CommandError):
        call_command("set_role", "nobody@example.test", "priest", stdout=StringIO())
