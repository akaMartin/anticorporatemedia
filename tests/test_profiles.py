"""Profiles and friends lists: core rule 7, decision 0006."""

import pytest
from django.urls import reverse

from social import friendships

pytestmark = pytest.mark.django_db


@pytest.fixture
def people(make_user):
    """Ana and Ben are friends. Ben and Cy are friends. Ana and Cy aren't."""
    ana, ben, cy = make_user("ana"), make_user("ben"), make_user("cy")
    for a, b in [(ana, ben), (ben, cy)]:
        friendships.send_request(a, b)
        friendships.accept_request(b, a)
    return ana, ben, cy


def profile(client, viewer, username):
    client.force_login(viewer)
    return client.get(reverse("profile", args=[username]))


def test_friends_see_each_others_friends_list(client, people):
    ana, ben, cy = people
    content = profile(client, ana, "ben").content.decode()
    assert "Cy" in content
    assert reverse("profile", args=["cy"]) in content


def test_non_friends_see_only_a_card(client, people, make_user):
    ana, ben, cy = people
    eve = make_user("eve")
    friendships.send_request(cy, eve)
    friendships.accept_request(eve, cy)
    response = profile(client, ana, "cy")
    content = response.content.decode()
    assert response.context["access"] == "card"
    assert "Cy" in content
    assert "Ben" in content  # mutual friend
    assert "Eve" not in content  # Cy's other friend: not shown to a non-friend
    assert reverse("send_request", args=["cy"]) in content


def test_you_see_your_own_friends_list(client, people):
    ana, ben, cy = people
    content = profile(client, ben, "ben").content.decode()
    assert "Ana" in content and "Cy" in content


def test_friends_page_lists_your_friends(client, people):
    ana, ben, cy = people
    client.force_login(ben)
    content = client.get(reverse("friends")).content.decode()
    assert "Ana" in content and "Cy" in content


def test_unknown_profile_is_not_found(client, people):
    ana, ben, cy = people
    assert profile(client, ana, "nobody").status_code == 404


def test_profiles_need_login(client, people):
    response = client.get(reverse("profile", args=["ana"]))
    assert response.status_code == 302


def test_profile_shows_the_right_button(client, people):
    ana, ben, cy = people
    assert reverse("unfriend", args=["ben"]) in profile(client, ana, "ben").content.decode()
    assert reverse("send_request", args=["cy"]) in profile(client, ana, "cy").content.decode()
    friendships.send_request(cy, ana)
    assert reverse("accept_request", args=["cy"]) in profile(client, ana, "cy").content.decode()
