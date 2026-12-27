import datetime
import secrets

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

INVITE_LIFETIME = datetime.timedelta(days=14)  # decision 0004


class User(AbstractUser):
    # Required and unique, ignoring case (decision 0004). Phase 1 sends no
    # email, but password reset and export notices will need it.
    email = models.EmailField("email address")
    # The name friends see on posts, e.g. "Ana Silva".
    display_name = models.CharField(max_length=100)
    # Set when the person confirmed at signup that they are 18 or older.
    # The date of birth itself is never stored (CLAUDE.md).
    adult_confirmed_at = models.DateTimeField(null=True, blank=True)

    REQUIRED_FIELDS = ["email", "display_name"]

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("email"), name="unique_email_ignoring_case"),
        ]

    def __str__(self):
        return self.display_name or self.username


def _new_invite_token():
    return secrets.token_urlsafe(32)


class Invite(models.Model):
    """A single-use signup link that expires after 14 days (decision 0004).

    Invites are also the log of who invited whom. The log is kept when either
    account is deleted: the links to the accounts become empty, but the
    usernames saved here remain (decision 0004).
    """

    token = models.CharField(max_length=64, unique=True, default=_new_invite_token, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="invites_sent",
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    expires_at = models.DateTimeField()
    used_by = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="invite_used",
    )
    used_at = models.DateTimeField(null=True, blank=True)
    # Usernames saved when the invite is created and used, so the log
    # survives account deletion.
    created_by_username = models.CharField(max_length=150, blank=True, editable=False)
    used_by_username = models.CharField(max_length=150, blank=True, editable=False)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if self.expires_at is None:
            self.expires_at = self.created_at + INVITE_LIFETIME
        if self.created_by is not None and not self.created_by_username:
            self.created_by_username = self.created_by.username
        super().save(*args, **kwargs)

    def mark_used(self, user):
        self.used_by = user
        self.used_by_username = user.username
        self.used_at = timezone.now()
        self.save(update_fields=["used_by", "used_by_username", "used_at"])

    @property
    def is_used(self):
        return self.used_at is not None

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    @property
    def is_usable(self):
        return not self.is_used and not self.is_expired
