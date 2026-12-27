"""Delete declined friend requests whose 14-day wait is over.

They no longer have any effect, and we don't keep data we don't need.
Run nightly in production (see issue #10).
"""

from django.core.management.base import BaseCommand
from django.utils import timezone

from social.models import FriendRequest
from social.permissions import DECLINE_WAIT


class Command(BaseCommand):
    help = "Delete declined friend requests older than 14 days."

    def handle(self, *args, **options):
        cutoff = timezone.now() - DECLINE_WAIT
        deleted, _ = FriendRequest.objects.filter(declined_at__lte=cutoff).delete()
        self.stdout.write(f"Deleted {deleted} old declined request(s).")
