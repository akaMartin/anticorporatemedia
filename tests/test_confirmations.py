"""Unfriend and Block ask "Are you sure?" first (decision 0006)."""

import html

import pytest
from django.urls import reverse

from social import friendships
from social.permissions import are_friends, is_blocked

pytestmark = pytest.mark.django_db


@pytest.fixture
def friends_ana_ben(make_user, client):
    ana, ben = make_user("ana"), make_user("ben")
    friendships.send_request(ana, ben)
    friendships.accept_request(ben, ana)
    client.force_login(ana)
    return ana, ben


@pytest.mark.parametrize("action", ["unfriend", "block"])
def test_opening_the_page_only_asks(client, friends_ana_ben, action):
    ana, ben = friends_ana_ben
    response = client.get(reverse(action, args=["ben"]))
    assert response.status_code == 200
    content = response.content.decode()
    assert "Ben?" in content
    assert f'action="{reverse(action, args=["ben"])}"' in content
    assert are_friends(ana, ben)
    assert not is_blocked(ana, ben)


def test_block_confirmation_explains_what_happens(client, friends_ana_ben):
    # Django escapes apostrophes in HTML; compare the text as a reader sees it.
    content = html.unescape(client.get(reverse("block", args=["ben"])).content.decode())
    assert "They won't be told." in content


@pytest.mark.parametrize("action", ["unfriend", "block"])
def test_profile_links_to_the_question_instead_of_acting(client, friends_ana_ben, action):
    content = client.get(reverse("profile", args=["ben"])).content.decode()
    url = reverse(action, args=["ben"])
    assert f'href="{url}' in content
    assert f'action="{url}"' not in content


def test_friend_request_block_button_asks_first(client, make_user):
    ana, cy = make_user("ana"), make_user("cy")
    friendships.send_request(cy, ana)
    client.force_login(ana)
    content = client.get(reverse("friends")).content.decode()
    url = reverse("block", args=["cy"])
    assert f'href="{url}' in content
    assert f'action="{url}"' not in content


def test_confirming_does_it(client, friends_ana_ben):
    ana, ben = friends_ana_ben
    client.post(reverse("unfriend", args=["ben"]))
    assert not are_friends(ana, ben)


def test_cancel_goes_back_to_where_you_were(client, friends_ana_ben):
    page = reverse("profile", args=["ben"])
    response = client.get(reverse("block", args=["ben"]), {"next": page})
    assert f'href="{page}"' in response.content.decode()
    assert response.context["next"] == page


@pytest.mark.parametrize("target", ["https://evil.example/", "//evil.example/"])
def test_cancel_never_points_to_another_site(client, friends_ana_ben, target):
    response = client.get(reverse("block", args=["ben"]), {"next": target})
    assert response.context["next"] == reverse("friends")
    assert "evil.example" not in response.content.decode()


def test_cannot_open_the_block_page_for_someone_who_blocked_you(client, friends_ana_ben):
    ana, ben = friends_ana_ben
    friendships.block(ben, ana)
    assert client.get(reverse("block", args=["ben"])).status_code == 404
