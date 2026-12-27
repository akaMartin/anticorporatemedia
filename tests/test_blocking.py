"""Core rule 8: blocking overrides visibility (decision 0006)."""

import pytest
from django.urls import reverse

from social import friendships
from social.models import FriendRequest
from social.permissions import (
    are_friends,
    friends_visible_to,
    incoming_requests,
    is_blocked,
    mutual_friends,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def ana(make_user):
    return make_user("ana")


@pytest.fixture
def ben(make_user):
    return make_user("ben")


@pytest.fixture
def cy(make_user):
    return make_user("cy")


def make_friends(a, b):
    friendships.send_request(a, b)
    friendships.accept_request(b, a)


# Every rule-8 test runs twice: once with Ana blocking Ben, once with Ben
# blocking Ana. Blocking must work the same whoever did it.
@pytest.fixture(params=["ana blocks ben", "ben blocks ana"])
def blocked_pair(request, ana, ben):
    if request.param == "ana blocks ben":
        friendships.block(ana, ben)
    else:
        friendships.block(ben, ana)
    return ana, ben


def test_block_counts_in_both_directions(blocked_pair):
    ana, ben = blocked_pair
    assert is_blocked(ana, ben)
    assert is_blocked(ben, ana)


def test_blocking_ends_a_friendship(ana, ben):
    make_friends(ana, ben)
    friendships.block(ben, ana)
    assert not are_friends(ana, ben)


@pytest.mark.parametrize("sender_is_blocker", [True, False])
def test_blocking_removes_requests_both_ways(ana, ben, sender_is_blocker):
    friendships.send_request(ana, ben)
    friendships.block(ana if sender_is_blocker else ben, ben if sender_is_blocker else ana)
    assert not FriendRequest.objects.exists()


def test_blocking_removes_declined_requests_too(ana, ben):
    friendships.send_request(ana, ben)
    friendships.decline_request(ben, ana)
    friendships.block(ben, ana)
    assert not FriendRequest.objects.exists()


def test_no_requests_either_way_while_blocked(blocked_pair):
    ana, ben = blocked_pair
    for sender, recipient in [(ana, ben), (ben, ana)]:
        with pytest.raises(friendships.NotAllowed):
            friendships.send_request(sender, recipient)
    assert list(incoming_requests(ana)) == []
    assert list(incoming_requests(ben)) == []


def test_neither_can_see_the_others_profile(client, blocked_pair):
    ana, ben = blocked_pair
    client.force_login(ana)
    assert client.get(reverse("profile", args=["ben"])).status_code == 404
    client.force_login(ben)
    assert client.get(reverse("profile", args=["ana"])).status_code == 404


def test_add_friend_button_does_nothing_while_blocked(client, blocked_pair):
    ana, ben = blocked_pair
    client.force_login(ana)
    assert client.post(reverse("send_request", args=["ben"])).status_code == 404
    assert not FriendRequest.objects.exists()


@pytest.mark.parametrize("ana_blocks", [True, False])
def test_blocked_people_vanish_from_a_shared_friends_list(ana, ben, cy, ana_blocks):
    # Cy is friends with both. Neither Ana nor Ben sees the other in Cy's list.
    make_friends(ana, cy)
    make_friends(ben, cy)
    friendships.block(*((ana, ben) if ana_blocks else (ben, ana)))
    assert ben not in friends_visible_to(ana, cy)
    assert ana not in friends_visible_to(ben, cy)
    assert ana in friends_visible_to(cy, cy)


def test_blocked_people_are_not_listed_as_mutual_friends(ana, ben, cy, make_user):
    dee = make_user("dee")
    make_friends(ana, cy)
    make_friends(dee, cy)
    make_friends(ana, ben)
    make_friends(dee, ben)
    # Ana and Dee aren't friends; Cy and Ben are their mutual friends.
    assert set(mutual_friends(ana, dee)) == {cy, ben}
    friendships.block(ben, ana)
    assert set(mutual_friends(ana, dee)) == {cy}


def test_unblocking_does_not_restore_a_friendship(ana, ben):
    make_friends(ana, ben)
    friendships.block(ana, ben)
    friendships.unblock(ana, ben)
    assert not is_blocked(ana, ben)
    assert not are_friends(ana, ben)
    friendships.send_request(ben, ana)
    assert list(incoming_requests(ana)) == [ben]


def test_only_the_blocker_can_unblock(ana, ben):
    friendships.block(ana, ben)
    friendships.unblock(ben, ana)  # Ben has no block to undo
    assert is_blocked(ana, ben)


def test_blocks_are_listed_only_for_the_blocker(client, ana, ben):
    friendships.block(ana, ben)
    client.force_login(ana)
    assert reverse("unblock", args=["ben"]) in client.get(reverse("friends")).content.decode()
    client.force_login(ben)
    content = client.get(reverse("friends")).content.decode()
    assert "Ana" not in content
    assert "block" not in content.lower()


def test_block_button_from_a_profile(client, ana, ben):
    make_friends(ana, ben)
    client.force_login(ana)
    response = client.post(reverse("block", args=["ben"]))
    assert response.status_code == 302
    assert is_blocked(ana, ben)
    assert not are_friends(ana, ben)


def test_blocked_person_cannot_tell_a_block_from_a_deleted_account(client, ana, ben, make_user):
    # Ana blocks Ben. To Ben, Ana must look exactly like an account that
    # doesn't exist, on every URL, including unblock.
    friendships.block(ana, ben)
    gone = make_user("gone")
    gone.delete()
    client.force_login(ben)
    for name in ["profile", "send_request", "unblock", "block", "unfriend"]:
        method = client.get if name == "profile" else client.post
        blocked = method(reverse(name, args=["ana"])).status_code
        deleted = method(reverse(name, args=["gone"])).status_code
        assert blocked == deleted == 404, name
    assert is_blocked(ana, ben)


def test_unblocking_someone_you_havent_blocked_is_not_found(client, ana, ben):
    client.force_login(ana)
    assert client.post(reverse("unblock", args=["ben"])).status_code == 404


def test_unblock_button(client, ana, ben):
    friendships.block(ana, ben)
    client.force_login(ana)
    client.post(reverse("unblock", args=["ben"]))
    assert not is_blocked(ana, ben)
