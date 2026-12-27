"""Every page requires login unless it is explicitly marked public (CLAUDE.md)."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_home_redirects_anonymous_visitors_to_login(client):
    response = client.get(reverse("home"))
    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))


def test_home_loads_for_logged_in_user(client):
    user = get_user_model().objects.create_user(
        username="ana", email="ana@example.com", password="x"
    )
    client.force_login(user)
    response = client.get(reverse("home"))
    assert response.status_code == 200


def test_login_page_is_public(client):
    response = client.get(reverse("login"))
    assert response.status_code == 200
