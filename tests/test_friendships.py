"""Core rule 1: mutual friendship only (decision 0006)."""

import datetime
import re

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from social import friendships
from social.models import Friendship, FriendRequest
from social.permissions import are_friends, incoming_requests, request_status

pytestmark = pytest.mark.django_db


@pytest.fixture
def ana(make_user):
    return make_user("ana")


@pytest.fixture
def ben(make_user):
    return make_user("ben")


def _age_decline(sender, recipient, days):
    FriendRequest.objects.filter(from_user=sender, to_user=recipient).update(
        declined_at=timezone.now() - datetime.timedelta(days=days)
    )


# --- Mutual friendship only -------------------------------------------------


def test_a_request_alone_is_not_a_friendship(ana, ben):
    friendships.send_request(ana, ben)
    assert not are_friends(ana, ben)
    assert not are_friends(ben, ana)


def test_accepting_makes_both_people_friends(ana, ben):
    friendships.send_request(ana, ben)
    friendships.accept_request(ben, ana)
    assert are_friends(ana, ben)
    assert are_friends(ben, ana)


def test_friendship_is_one_record_for_the_pair(ana, ben):
    friendships.send_request(ana, ben)
    friendships.accept_request(ben, ana)
    assert Friendship.objects.count() == 1
    assert not FriendRequest.objects.exists()


def test_database_rejects_a_second_record_for_the_same_pair(ana, ben):
    friendships.send_request(ana, ben)
    friendships.accept_request(ben, ana)
    low, high = sorted([ana, ben], key=lambda u: u.pk)
    with pytest.raises(IntegrityError), transaction.atomic():
        Friendship.objects.create(user_a=high, user_b=low)
    with pytest.raises(IntegrityError), transaction.atomic():
        Friendship.objects.create(user_a=low, user_b=high)


def test_database_rejects_friendship_with_yourself(ana):
    with pytest.raises(IntegrityError), transaction.atomic():
        Friendship.objects.create(user_a=ana, user_b=ana)


def test_only_the_recipient_can_accept(ana, ben):
    friendships.send_request(ana, ben)
    with pytest.raises(friendships.NotAllowed):
        friendships.accept_request(ana, ben)  # Ana accepting her own request
    assert not are_friends(ana, ben)


def test_cannot_request_yourself(ana):
    with pytest.raises(friendships.NotAllowed):
        friendships.send_request(ana, ana)


def test_requests_crossing_each_other_make_friends(ana, ben):
    friendships.send_request(ana, ben)
    friendships.send_request(ben, ana)
    assert are_friends(ana, ben)
    assert not FriendRequest.objects.exists()


def test_request_to_an_existing_friend_changes_nothing(ana, ben):
    friendships.send_request(ana, ben)
    friendships.accept_request(ben, ana)
    friendships.send_request(ana, ben)
    assert are_friends(ana, ben)
    assert not FriendRequest.objects.exists()


def test_unfriending_ends_it_for_both(ana, ben):
    friendships.send_request(ana, ben)
    friendships.accept_request(ben, ana)
    friendships.unfriend(ben, ana)
    assert not are_friends(ana, ben)
    assert not are_friends(ben, ana)
    assert request_status(ana, ben) == "none"


# --- Cancelling and declining -----------------------------------------------


def test_cancelled_request_disappears_for_both(ana, ben):
    friendships.send_request(ana, ben)
    friendships.cancel_request(ana, ben)
    assert list(incoming_requests(ben)) == []
    assert request_status(ana, ben) == "none"


def test_declined_request_disappears_for_the_recipient(ana, ben):
    friendships.send_request(ana, ben)
    friendships.decline_request(ben, ana)
    assert list(incoming_requests(ben)) == []
    assert request_status(ben, ana) == "none"
    assert not are_friends(ana, ben)


def test_sender_cannot_tell_a_decline_from_a_waiting_request(ana, ben):
    friendships.send_request(ana, ben)
    assert request_status(ana, ben) == "sent"
    friendships.decline_request(ben, ana)
    assert request_status(ana, ben) == "sent"


def test_asking_again_within_14_days_of_a_decline_reaches_no_one(ana, ben):
    friendships.send_request(ana, ben)
    friendships.decline_request(ben, ana)
    _age_decline(ana, ben, days=13)
    friendships.cancel_request(ana, ben)
    assert request_status(ana, ben) == "none"
    friendships.send_request(ana, ben)
    assert request_status(ana, ben) == "sent"
    assert list(incoming_requests(ben)) == []


def test_decline_clears_after_14_days_and_sender_can_ask_again(ana, ben):
    friendships.send_request(ana, ben)
    friendships.decline_request(ben, ana)
    _age_decline(ana, ben, days=14)
    assert request_status(ana, ben) == "none"
    friendships.send_request(ana, ben)
    assert list(incoming_requests(ben)) == [ana]


def test_recipient_who_declined_can_still_send_their_own_request(ana, ben):
    friendships.send_request(ana, ben)
    friendships.decline_request(ben, ana)
    friendships.send_request(ben, ana)
    assert list(incoming_requests(ana)) == [ben]
    assert not are_friends(ana, ben)


# --- Pages and buttons --------------------------------------------------------


def test_friends_page_shows_incoming_requests(client, ana, ben):
    friendships.send_request(ana, ben)
    client.force_login(ben)
    content = client.get(reverse("friends")).content.decode()
    assert "Ana" in content
    assert reverse("accept_request", args=["ana"]) in content


def test_accept_button_makes_friends(client, ana, ben):
    friendships.send_request(ana, ben)
    client.force_login(ben)
    response = client.post(reverse("accept_request", args=["ana"]))
    assert response.status_code == 302
    assert are_friends(ana, ben)


def test_add_friend_button_sends_request(client, ana, ben):
    client.force_login(ana)
    client.post(reverse("send_request", args=["ben"]))
    assert list(incoming_requests(ben)) == [ana]


def test_button_goes_back_to_the_page_it_was_on(client, ana, ben):
    client.force_login(ana)
    page = reverse("profile", args=["ben"])
    response = client.post(reverse("send_request", args=["ben"]), {"next": page})
    assert response.url == page


@pytest.mark.parametrize(
    "target", ["https://evil.example/", "//evil.example/", "javascript:alert(1)"]
)
def test_button_never_redirects_to_another_site(client, ana, ben, target):
    client.force_login(ana)
    response = client.post(reverse("send_request", args=["ben"]), {"next": target})
    assert response.url == reverse("friends")


def test_friend_actions_need_post(client, ana, ben):
    client.force_login(ana)
    assert client.get(reverse("send_request", args=["ben"])).status_code == 405
    assert not FriendRequest.objects.exists()


def test_friend_actions_need_login(client, ana, ben):
    response = client.post(reverse("send_request", args=["ben"]))
    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))
    assert not FriendRequest.objects.exists()


def test_sender_sees_same_profile_whether_declined_or_waiting(client, ana, ben):
    client.force_login(ana)
    friendships.send_request(ana, ben)
    waiting = client.get(reverse("profile", args=["ben"])).content.decode()
    friendships.decline_request(ben, ana)
    declined = client.get(reverse("profile", args=["ben"])).content.decode()
    assert "Request sent" in waiting
    # CSRF tokens are re-randomised on every page load; ignore them.
    assert _without_csrf(waiting) == _without_csrf(declined)


def _without_csrf(html):
    return re.sub(r'name="csrfmiddlewaretoken" value="[^"]*"', "", html)
