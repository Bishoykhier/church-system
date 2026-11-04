from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

from accounts.models import normalize_identifier


class EmailOrUsernameBackend(ModelBackend):
    """Sign in by email or username, without revealing which accounts exist."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        identifier = normalize_identifier(username)
        if identifier is None or password is None:
            return None

        User = get_user_model()
        lookup = {"email": identifier} if "@" in identifier else {"username": identifier}
        user = User.objects.filter(**lookup).first()
        if user is None:
            # Hash anyway, so an unknown account takes about as long as a wrong password.
            User().set_password(password)
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
