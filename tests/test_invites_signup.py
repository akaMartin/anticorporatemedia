"""Invite-only signup for adults (spec: Accounts; decision 0004; CLAUDE.md)."""

import datetime
import html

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


# --- The invite log survives account deletion ---------------------------------


def test_invite_log_keeps_inviter_after_their_account_is_deleted(client, invite, inviter):
    client.post(signup_url(invite), signup_data())
    inviter.delete()
    invite.refresh_from_db()
    assert invite.created_by is None
    assert invite.created_by_username == "ana"
    assert invite.used_by_username == "ben"


def test_invite_log_keeps_invited_user_after_their_account_is_deleted(client, invite):
    client.post(signup_url(invite), signup_data())
    get_user_model().objects.get(username="ben").delete()
    invite.refresh_from_db()
    assert invite.used_by is None
    assert invite.used_by_username == "ben"
    assert invite.created_by_username == "ana"
    assert invite.used_at is not None


def test_invite_cannot_be_reused_after_invited_user_is_deleted(client, invite):
    client.post(signup_url(invite), signup_data())
    get_user_model().objects.get(username="ben").delete()
    client.logout()
    response = client.post(signup_url(invite), signup_data(username="cy", email="cy@example.com"))
    assert response.status_code == 404
    assert not get_user_model().objects.filter(username="cy").exists()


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


# --- Becoming friends with the inviter (decision 0006) -----------------------


def test_signup_offers_friendship_with_inviter_pre_ticked(client, invite):
    form = client.get(signup_url(invite)).context["form"]
    assert "befriend_inviter" in form.fields
    assert form.fields["befriend_inviter"].initial is True
    assert "Be friends with Ana" in form.fields["befriend_inviter"].label


def test_invites_page_tells_inviter_it_offers_friendship(client, inviter):
    client.force_login(inviter)
    content = html.unescape(client.get(reverse("invites")).content.decode())
    assert "also offers your friendship" in content


def test_signup_page_names_the_inviter(client, invite):
    content = html.unescape(client.get(signup_url(invite)).content.decode())
    assert "Ana invited you" in content


def test_ticked_box_makes_new_member_friends_with_inviter(client, invite, inviter):
    from social.permissions import are_friends

    client.post(signup_url(invite), signup_data(befriend_inviter="on"))
    ben = get_user_model().objects.get(username="ben")
    assert are_friends(ben, inviter)


def test_unticked_box_means_no_friendship(client, invite, inviter):
    from social.permissions import are_friends

    client.post(signup_url(invite), signup_data())  # unticked boxes aren't sent
    ben = get_user_model().objects.get(username="ben")
    assert not are_friends(ben, inviter)


def test_no_friendship_offer_if_inviter_account_is_gone(client, invite, inviter):
    inviter.delete()
    form = client.get(signup_url(invite)).context["form"]
    assert "befriend_inviter" not in form.fields
    response = client.post(signup_url(invite), signup_data(befriend_inviter="on"))
    assert response.status_code == 302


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


def test_date_of_birth_is_not_kept_in_the_session(client, invite):
    # Session data is stored encoded, so the database search above can't see it.
    client.post(signup_url(invite), signup_data())
    session_values = str(dict(client.session.items()))
    assert ADULT_DOB.isoformat() not in session_values
    assert "date_of_birth" not in session_values


def test_expired_link_shows_the_friendly_not_found_page(client, invite):
    # Tests run with DEBUG off, as production does, so templates/404.html is used.
    invite.expires_at = timezone.now() - datetime.timedelta(seconds=1)
    invite.save()
    response = client.get(signup_url(invite))
    assert response.status_code == 404
    assert "ask them for a new link" in response.content.decode()


def test_username_differing_only_in_case_is_rejected(client, invite, inviter):
    response = client.post(signup_url(invite), signup_data(username="ANA"))
    assert response.status_code == 200
    assert "username" in response.context["form"].errors


def test_admin_can_add_invite_without_typing_an_expiry_date(client, inviter):
    admin_user = get_user_model().objects.create_superuser(
        username="admin", email="admin@example.com", password="x", display_name="Admin"
    )
    client.force_login(admin_user)
    response = client.post(reverse("admin:accounts_invite_add"), {"created_by": inviter.pk})
    assert response.status_code == 302, response.context["adminform"].form.errors
    invite = Invite.objects.get()
    assert invite.expires_at - invite.created_at == datetime.timedelta(days=14)


def test_admin_cannot_rewrite_the_invite_log(client, invite, inviter):
    client.post(signup_url(invite), signup_data())
    client.logout()
    ben = get_user_model().objects.get(username="ben")
    cy = get_user_model().objects.create_user(
        username="cy", email="cy@example.com", password="x", display_name="Cy"
    )
    admin_user = get_user_model().objects.create_superuser(
        username="admin", email="admin@example.com", password="x", display_name="Admin"
    )
    client.force_login(admin_user)
    client.post(
        reverse("admin:accounts_invite_change", args=[invite.pk]),
        {
            "created_by": cy.pk,
            "used_by": cy.pk,
            "used_at_0": "2020-01-01",
            "used_at_1": "00:00:00",
        },
    )
    invite.refresh_from_db()
    assert invite.created_by == inviter
    assert invite.created_by_username == "ana"
    assert invite.used_by == ben
    assert invite.used_by_username == "ben"
    assert invite.used_at.year != 2020


@pytest.fixture
def admin_client_with_used_invite(client, invite):
    client.post(signup_url(invite), signup_data())
    client.logout()
    admin_user = get_user_model().objects.create_superuser(
        username="admin", email="admin@example.com", password="x", display_name="Admin"
    )
    client.force_login(admin_user)
    return client


def test_admin_cannot_delete_a_used_invite(admin_client_with_used_invite, invite):
    client = admin_client_with_used_invite
    url = reverse("admin:accounts_invite_delete", args=[invite.pk])
    assert client.get(url).status_code == 403
    assert client.post(url, {"post": "yes"}).status_code == 403
    assert Invite.objects.filter(pk=invite.pk).exists()


def test_admin_bulk_delete_skips_used_invites(admin_client_with_used_invite, invite, inviter):
    client = admin_client_with_used_invite
    unused = Invite.objects.create(created_by=inviter)
    client.post(
        reverse("admin:accounts_invite_changelist"),
        {"action": "delete_selected", "_selected_action": [invite.pk, unused.pk], "post": "yes"},
    )
    assert Invite.objects.filter(pk=invite.pk).exists()


def test_admin_can_delete_an_unused_invite(admin_client_with_used_invite, inviter):
    client = admin_client_with_used_invite
    unused = Invite.objects.create(created_by=inviter)
    url = reverse("admin:accounts_invite_delete", args=[unused.pk])
    assert client.post(url, {"post": "yes"}).status_code == 302
    assert not Invite.objects.filter(pk=unused.pk).exists()


def test_date_of_birth_is_hidden_from_error_reports(client, invite):
    response = client.post(signup_url(invite), signup_data(display_name=""))
    hidden = response.wsgi_request.sensitive_post_parameters
    assert {"date_of_birth", "password1", "password2"} <= set(hidden)


def _all_objects():
    for model in apps.get_models():
        yield from model.objects.all()
