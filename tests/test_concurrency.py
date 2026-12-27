"""Two actions on the same pair of people at the same moment must not fail
or leave a muddle (code review, phase1-friendships-blocking)."""

import threading

import pytest
from django.db import connection

from social import friendships
from social.models import Friendship, FriendRequest
from social.permissions import are_friends

# Real transactions are needed so the two threads use separate connections.
pytestmark = pytest.mark.django_db(transaction=True)


def _run_together(monkeypatch, *calls):
    """Run each call in its own thread. Every thread pauses at the same
    point inside send_request (the blocked check, before any reading or
    writing) until all have arrived, or for one second if the others are
    held up. Without locking, all threads pass the checks together."""
    barrier = threading.Barrier(len(calls))
    original = friendships.is_blocked

    def paused_is_blocked(a, b):
        try:
            barrier.wait(timeout=1)
        except threading.BrokenBarrierError:
            pass
        return original(a, b)

    monkeypatch.setattr(friendships, "is_blocked", paused_is_blocked)
    errors = []

    def run(fn, *args):
        try:
            fn(*args)
        except Exception as exc:  # noqa: BLE001 - record any failure
            errors.append(exc)
        finally:
            connection.close()

    threads = [threading.Thread(target=run, args=call) for call in calls]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return errors


def test_same_request_sent_twice_at_once(monkeypatch, make_user):
    ana, ben = make_user("ana"), make_user("ben")
    errors = _run_together(
        monkeypatch,
        (friendships.send_request, ana, ben),
        (friendships.send_request, ana, ben),
    )
    assert errors == []
    assert FriendRequest.objects.count() == 1


def test_crossing_requests_at_once_make_friends(monkeypatch, make_user):
    ana, ben = make_user("ana"), make_user("ben")
    errors = _run_together(
        monkeypatch,
        (friendships.send_request, ana, ben),
        (friendships.send_request, ben, ana),
    )
    assert errors == []
    assert are_friends(ana, ben)
    assert Friendship.objects.count() == 1
    assert not FriendRequest.objects.exists()
