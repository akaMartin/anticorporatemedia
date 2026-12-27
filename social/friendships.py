"""Every change to friendships, requests and blocks goes through here.

Each function runs in a database transaction, so a half-finished change
(e.g. a block that removed the friendship but not the requests) can't happen.
Actions on the same two people also take turns (see _one_pair_at_a_time).
"""

import functools

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import Block, Friendship, FriendRequest
from .permissions import DECLINE_WAIT, are_friends, is_blocked


class NotAllowed(Exception):
    """The action isn't possible. Views show this as "not found", so a
    blocked person can't tell they were blocked."""


def _one_pair_at_a_time(action):
    """Run `action(person, other_person, ...)` in a transaction that first
    locks both people's rows in the database.

    A second action on the same pair waits until the first has finished, so
    two requests arriving at once can't both pass the checks and then clash.
    Locking in id order means two actions can never wait on each other forever.
    """

    @functools.wraps(action)
    def wrapper(a, b, *args, **kwargs):
        with transaction.atomic():
            ids = sorted(person.pk for person in (a, b) if person is not None)
            list(
                get_user_model()
                .objects.select_for_update()
                .filter(pk__in=ids)
                .order_by("pk")
                .values_list("pk", flat=True)
            )
            return action(a, b, *args, **kwargs)

    return wrapper


def _make_friends(a, b):
    low, high = (a, b) if a.pk < b.pk else (b, a)
    Friendship.objects.get_or_create(user_a=low, user_b=high)
    FriendRequest.objects.filter(
        Q(from_user=a, to_user=b) | Q(from_user=b, to_user=a)
    ).delete()


@_one_pair_at_a_time
def send_request(sender, recipient):
    if sender.pk == recipient.pk or is_blocked(sender, recipient):
        raise NotAllowed
    if are_friends(sender, recipient):
        return

    # The other person already asked and is waiting: both want it.
    if FriendRequest.objects.filter(
        from_user=recipient, to_user=sender, declined_at__isnull=True
    ).exists():
        _make_friends(sender, recipient)
        return

    # The sender declined the other person earlier and is now asking
    # themselves: that old decline no longer matters.
    FriendRequest.objects.filter(from_user=recipient, to_user=sender).delete()

    existing = FriendRequest.objects.filter(from_user=sender, to_user=recipient).first()
    if existing is not None:
        decline_expired = (
            existing.declined_at is not None
            and existing.declined_at <= timezone.now() - DECLINE_WAIT
        )
        if not decline_expired:
            # Waiting, or declined within 14 days: show "Request sent" again
            # but send nothing new (decision 0006).
            if existing.withdrawn_at is not None:
                existing.withdrawn_at = None
                existing.save(update_fields=["withdrawn_at"])
            return
        existing.delete()

    FriendRequest.objects.create(from_user=sender, to_user=recipient)


@_one_pair_at_a_time
def accept_request(recipient, sender):
    """`recipient` accepts the request `sender` sent them."""
    request = FriendRequest.objects.filter(
        from_user=sender, to_user=recipient, declined_at__isnull=True
    ).first()
    if request is None or is_blocked(sender, recipient):
        raise NotAllowed
    _make_friends(sender, recipient)


@_one_pair_at_a_time
def decline_request(recipient, sender):
    updated = FriendRequest.objects.filter(
        from_user=sender, to_user=recipient, declined_at__isnull=True
    ).update(declined_at=timezone.now())
    if not updated:
        raise NotAllowed


@_one_pair_at_a_time
def cancel_request(sender, recipient):
    request = FriendRequest.objects.filter(from_user=sender, to_user=recipient).first()
    if request is None:
        return
    if request.declined_at is None:
        request.delete()
    else:
        # Keep the decline (and its 14-day wait); just stop showing it to
        # the sender as "Request sent".
        request.withdrawn_at = timezone.now()
        request.save(update_fields=["withdrawn_at"])


@_one_pair_at_a_time
def unfriend(user, other):
    low, high = (user, other) if user.pk < other.pk else (other, user)
    Friendship.objects.filter(user_a=low, user_b=high).delete()


@_one_pair_at_a_time
def befriend_through_invite(inviter, new_member):
    """The invite is the inviter's request; the ticked signup box accepts it
    (decision 0006)."""
    if inviter is None or inviter.pk == new_member.pk or is_blocked(inviter, new_member):
        return
    _make_friends(inviter, new_member)


@_one_pair_at_a_time
def block(blocker, blocked):
    if blocker.pk == blocked.pk:
        raise NotAllowed
    Block.objects.get_or_create(blocker=blocker, blocked=blocked)
    unfriend(blocker, blocked)
    FriendRequest.objects.filter(
        Q(from_user=blocker, to_user=blocked) | Q(from_user=blocked, to_user=blocker)
    ).delete()


@_one_pair_at_a_time
def unblock(blocker, blocked):
    """Only the person who blocked can undo it. Friendship isn't restored."""
    Block.objects.filter(blocker=blocker, blocked=blocked).delete()
