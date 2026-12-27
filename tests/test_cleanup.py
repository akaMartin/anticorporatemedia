"""Declined requests are deleted once their 14-day wait is over (decision 0006)."""

import datetime

import pytest
from django.core.management import call_command
from django.utils import timezone

from social import friendships
from social.models import FriendRequest

pytestmark = pytest.mark.django_db


def test_cleanup_deletes_only_finished_declines(make_user):
    ana, ben, cy, dee = (make_user(n) for n in ("ana", "ben", "cy", "dee"))
    friendships.send_request(ana, ben)
    friendships.decline_request(ben, ana)  # declined 14+ days ago: delete
    FriendRequest.objects.filter(from_user=ana).update(
        declined_at=timezone.now() - datetime.timedelta(days=14, seconds=1)
    )
    friendships.send_request(cy, ben)
    friendships.decline_request(ben, cy)  # declined just now: keep
    friendships.send_request(dee, ben)  # waiting: keep

    call_command("delete_old_declines")

    remaining = set(FriendRequest.objects.values_list("from_user__username", flat=True))
    assert remaining == {"cy", "dee"}
