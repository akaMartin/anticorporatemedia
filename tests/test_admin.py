import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_admin_add_user_form_requires_email(client):
    admin_user = get_user_model().objects.create_superuser(
        username="admin", email="admin@example.com", password="x"
    )
    client.force_login(admin_user)
    response = client.post(
        reverse("admin:accounts_user_add"),
        {
            "username": "ana",
            "email": "",
            "usable_password": "true",
            "password1": "a-long-test-password-123",
            "password2": "a-long-test-password-123",
        },
    )
    assert response.status_code == 200  # form redisplayed with an error
    assert "email" in response.context["adminform"].form.errors
    assert not get_user_model().objects.filter(username="ana").exists()
