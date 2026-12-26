import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError

pytestmark = pytest.mark.django_db


def test_project_uses_custom_user_model():
    User = get_user_model()
    assert User._meta.label == "accounts.User"


def test_email_is_required():
    User = get_user_model()
    user = User(username="ana", email="")
    user.set_password("a-long-test-password")
    with pytest.raises(ValidationError) as excinfo:
        user.full_clean()
    assert "email" in excinfo.value.message_dict


def test_email_is_unique_ignoring_case():
    User = get_user_model()
    User.objects.create_user(username="ana", email="ana@example.com", password="x")
    with pytest.raises(IntegrityError):
        User.objects.create_user(username="ana2", email="Ana@Example.com", password="x")
