"""Invite-only signup for adults (spec: Accounts; decision 0004; CLAUDE.md)."""

import datetime

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core import serializers
from django.urls import reverse
from django.utils import timezone

from accounts.forms import age_on
from accounts.models import Invite

pytestmark = pytest.mark.django_db

ADULT_DOB = datetime.date(1990, 5, 17)
PASSWORD = "a-long-test-password-123"


@pytest.fixture
def inviter():
    return get_user_model().objects.create_user(
        username="ana", email="ana@example.com", password="x", display_name="Ana"
    )


@pytest.fixture
def invite(inviter):
    return Invite.objects.create(created_by=inviter)


def signup_data(**overrides):
    data = {
        "username": "ben",
        "display_name": "Ben Okafor",
        "email": "ben@example.com",
        "date_of_birth": ADULT_DOB.isoformat(),
        "password1": PASSWORD,
        "password2": PASSWORD,
    }
    data.update(overrides)
    return data


def signup_url(invite):
    return reverse("signup", args=[invite.token])


# --- Creating invites -------------------------------------------------------


def test_logged_in_user_can_create_invite(client, inviter):
    client.force_login(inviter)
    response = client.post(reverse("invites"))
    assert response.status_code == 302
    invite = Invite.objects.get()
    assert invite.created_by == inviter
    assert invite.used_by is None


def test_invite_expires_after_14_days(invite):
    assert invite.expires_at - invite.created_at == datetime.timedelta(days=14)


def test_invite_tokens_are_long_and_unique(inviter):
    first = Invite.objects.create(created_by=inviter)
    second = Invite.objects.create(created_by=inviter)
    assert first.token != second.token
    assert len(first.token) >= 32


def test_invites_page_requires_login(client):
    response = client.get(reverse("invites"))
    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))


def test_invites_page_shows_only_your_own_invites(client, inviter, invite):
    other = get_user_model().objects.create_user(
        username="cy", email="cy@example.com", password="x", display_name="Cy"
    )
    others_invite = Invite.objects.create(created_by=other)
    client.force_login(inviter)
    content = client.get(reverse("invites")).content.decode()
    assert invite.token in content
    assert others_invite.token not in content


# --- Signing up -------------------------------------------------------------


def test_signup_page_is_public_with_valid_invite(client, invite):
    response = client.get(signup_url(invite))
    assert response.status_code == 200
    assert "date_of_birth" in response.content.decode()


def test_signup_creates_confirmed_adult_and_uses_invite(client, invite, inviter):
    response = client.post(signup_url(invite), signup_data())
    assert response.status_code == 302

    user = get_user_model().objects.get(username="ben")
    assert user.display_name == "Ben Okafor"
    assert user.adult_confirmed_at is not None

    invite.refresh_from_db()
    assert invite.used_by == user
    assert invite.used_at is not None
    assert invite.created_by == inviter  # who invited whom is recorded


def test_signup_logs_the_new_user_in(client, invite):
    client.post(signup_url(invite), signup_data())
    response = client.get(reverse("home"))
    assert response.status_code == 200
    assert response.context["user"].username == "ben"


def test_unknown_invite_token_is_rejected(client):
    response = client.get(reverse("signup", args=["not-a-real-token"]))
    assert response.status_code == 404


def test_expired_invite_is_rejected(client, invite):
    invite.expires_at = timezone.now() - datetime.timedelta(seconds=1)
    invite.save()
    assert client.get(signup_url(invite)).status_code == 404
    response = client.post(signup_url(invite), signup_data())
    assert response.status_code == 404
    assert not get_user_model().objects.filter(username="ben").exists()


def test_invite_works_only_once(client, invite):
    client.post(signup_url(invite), signup_data())
    client.logout()
    response = client.post(
        signup_url(invite), signup_data(username="cy", email="cy@example.com")
    )
    assert response.status_code == 404
    assert not get_user_model().objects.filter(username="cy").exists()


def test_logged_in_user_following_invite_does_not_use_it(client, invite, inviter):
    client.force_login(inviter)
    response = client.get(signup_url(invite))
    assert response.status_code == 302
    invite.refresh_from_db()
    assert invite.used_by is None


def test_display_name_is_required(client, invite):
    response = client.post(signup_url(invite), signup_data(display_name=""))
    assert response.status_code == 200
    assert "display_name" in response.context["form"].errors


def test_email_already_in_use_is_a_form_error_ignoring_case(client, invite, inviter):
    response = client.post(signup_url(invite), signup_data(email="ANA@example.com"))
    assert response.status_code == 200
    assert "email" in response.context["form"].errors


# --- Adults only ------------------------------------------------------------


def test_under_18_signup_is_rejected_and_invite_stays_unused(client, invite):
    today = timezone.localdate()
    dob = datetime.date(today.year - 17, 1, 1)
    response = client.post(signup_url(invite), signup_data(date_of_birth=dob.isoformat()))
    assert response.status_code == 200
    assert "date_of_birth" in response.context["form"].errors
    assert not get_user_model().objects.filter(username="ben").exists()
    invite.refresh_from_db()
    assert invite.used_by is None


def test_future_date_of_birth_is_rejected(client, invite):
    dob = timezone.localdate() + datetime.timedelta(days=1)
    response = client.post(signup_url(invite), signup_data(date_of_birth=dob.isoformat()))
    assert "date_of_birth" in response.context["form"].errors


@pytest.mark.parametrize(
    "dob, today, expected",
    [
        (datetime.date(2008, 12, 26), datetime.date(2026, 12, 26), 18),  # 18th birthday
        (datetime.date(2008, 12, 27), datetime.date(2026, 12, 26), 17),  # day before
        (datetime.date(2008, 2, 29), datetime.date(2026, 2, 28), 17),  # leap-day birthday
        (datetime.date(2008, 2, 29), datetime.date(2026, 3, 1), 18),
    ],
)
def test_age_on(dob, today, expected):
    assert age_on(dob, today) == expected


def test_date_of_birth_is_never_stored(client, invite):
    """Only 'confirmed 18+' and the confirmation date are kept (CLAUDE.md)."""
    client.post(signup_url(invite), signup_data())
    assert get_user_model().objects.filter(username="ben").exists()

    everything = serializers.serialize("json", _all_objects())
    for form in (ADULT_DOB.isoformat(), ADULT_DOB.strftime("%m/%d/%Y")):
        assert form not in everything


def test_date_of_birth_is_hidden_from_error_reports(client, invite):
    response = client.post(signup_url(invite), signup_data(display_name=""))
    hidden = response.wsgi_request.sensitive_post_parameters
    assert {"date_of_birth", "password1", "password2"} <= set(hidden)


def _all_objects():
    for model in apps.get_models():
        yield from model.objects.all()
