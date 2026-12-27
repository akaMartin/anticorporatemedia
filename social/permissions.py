"""The one place that answers "can this user see this?".

Every view, query and template goes through these functions (CLAUDE.md).
Blocking (core rule 8) is checked here and overrides everything else.
"""

import datetime

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone

from .models import Block, Friendship, FriendRequest

DECLINE_WAIT = datetime.timedelta(days=14)  # decision 0006


def _ordered(a, b):
    return (a, b) if a.pk < b.pk else (b, a)


def are_friends(a, b):
    if a.pk == b.pk:
        return False
    low, high = _ordered(a, b)
    return Friendship.objects.filter(user_a=low, user_b=high).exists()


def is_blocked(a, b):
    """True if either person has blocked the other."""
    return Block.objects.filter(
        Q(blocker=a, blocked=b) | Q(blocker=b, blocked=a)
    ).exists()


def friends_of(user):
    """All of `user`'s friends. For the user's own pages only."""
    return get_user_model().objects.filter(
        Q(pk__in=Friendship.objects.filter(user_a=user).values("user_b"))
        | Q(pk__in=Friendship.objects.filter(user_b=user).values("user_a"))
    ).order_by("display_name", "username")


def _hide_blocked(queryset, viewer):
    """Leave out everyone `viewer` has blocked or been blocked by."""
    return queryset.exclude(
        Q(pk__in=Block.objects.filter(blocker=viewer).values("blocked"))
        | Q(pk__in=Block.objects.filter(blocked=viewer).values("blocker"))
    )


def profile_access(viewer, owner):
    """What `viewer` may see of `owner`'s profile.

    "self", "friend" (full profile), "card" (name, mutual friends and a
    button, core rule 7), or None (blocked: the profile doesn't exist for them).
    """
    if viewer.pk == owner.pk:
        return "self"
    if is_blocked(viewer, owner):
        return None
    if are_friends(viewer, owner):
        return "friend"
    return "card"


def friends_visible_to(viewer, owner):
    """`owner`'s friends as `viewer` may see them, or an empty list if the
    viewer may not see the list at all. Never includes anyone blocked by or
    blocking the viewer (core rule 8)."""
    if profile_access(viewer, owner) not in ("self", "friend"):
        return get_user_model().objects.none()
    return _hide_blocked(friends_of(owner), viewer)


def mutual_friends(viewer, other):
    """Friends `viewer` and `other` share, leaving out anyone blocked by or
    blocking either of them."""
    if profile_access(viewer, other) is None:
        return get_user_model().objects.none()
    shared = friends_of(viewer) & friends_of(other)
    return _hide_blocked(_hide_blocked(shared, viewer), other)


def incoming_requests(user):
    """People waiting for `user` to accept or decline."""
    User = get_user_model()
    ids = FriendRequest.objects.filter(to_user=user, declined_at__isnull=True).values(
        "from_user"
    )
    return _hide_blocked(User.objects.filter(pk__in=ids), user).order_by("display_name")


def sent_requests(user):
    """People `user` has asked, as `user` sees it: declined requests still
    look sent for 14 days (decision 0006)."""
    User = get_user_model()
    ids = _visible_to_sender(FriendRequest.objects.filter(from_user=user)).values("to_user")
    return User.objects.filter(pk__in=ids).order_by("display_name")


def blocked_by(user):
    """People `user` has blocked, for their own Friends page."""
    User = get_user_model()
    ids = Block.objects.filter(blocker=user).values("blocked")
    return User.objects.filter(pk__in=ids).order_by("display_name")


def _visible_to_sender(requests):
    cutoff = timezone.now() - DECLINE_WAIT
    return requests.filter(withdrawn_at__isnull=True).filter(
        Q(declined_at__isnull=True) | Q(declined_at__gt=cutoff)
    )


def request_status(viewer, other):
    """The friendship state as `viewer` sees it: "friends", "sent",
    "received" or "none". A declined request reads "sent" to its sender
    and "none" to the person who declined it."""
    if are_friends(viewer, other):
        return "friends"
    if _visible_to_sender(FriendRequest.objects.filter(from_user=viewer, to_user=other)).exists():
        return "sent"
    if FriendRequest.objects.filter(
        from_user=other, to_user=viewer, declined_at__isnull=True
    ).exists():
        return "received"
    return "none"
