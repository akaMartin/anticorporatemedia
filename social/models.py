"""Friendships, friend requests and blocks.

Core rule 1: there is no one-way relationship. A friendship is a single
record for the pair, stored with the lower user id first, so the same two
people can never have two records or a "direction".

Change these only through social/friendships.py, and ask "can this user
see this?" only through social/permissions.py.
"""

from django.conf import settings
from django.db import models
from django.db.models import F, Q


class Friendship(models.Model):
    user_a = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="friendships_a"
    )
    user_b = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="friendships_b"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # Lower id first: rules out friending yourself and a reversed duplicate.
            models.CheckConstraint(
                condition=Q(user_a__lt=F("user_b")), name="friendship_lower_id_first"
            ),
            models.UniqueConstraint(fields=["user_a", "user_b"], name="one_friendship_per_pair"),
        ]

    def __str__(self):
        return f"{self.user_a} and {self.user_b}"


class FriendRequest(models.Model):
    """A request waiting for an answer, or one that was declined.

    A declined request is kept for 14 days so the sender keeps seeing
    "Request sent" and can't ask again in that time (decision 0006).
    """

    from_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="requests_sent"
    )
    to_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="requests_received"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    declined_at = models.DateTimeField(null=True, blank=True)
    # The sender cancelled after it was (unknown to them) declined.
    withdrawn_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~Q(from_user=F("to_user")), name="no_request_to_yourself"
            ),
            models.UniqueConstraint(fields=["from_user", "to_user"], name="one_request_per_direction"),
        ]

    def __str__(self):
        return f"{self.from_user} → {self.to_user}"


class Block(models.Model):
    """`blocker` blocked `blocked`. It hides each from the other (core rule 8)."""

    blocker = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocks_made"
    )
    blocked = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocks_received"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~Q(blocker=F("blocked")), name="no_blocking_yourself"),
            models.UniqueConstraint(fields=["blocker", "blocked"], name="one_block_per_direction"),
        ]

    def __str__(self):
        return f"{self.blocker} blocked {self.blocked}"
