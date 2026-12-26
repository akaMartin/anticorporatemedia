from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower


class User(AbstractUser):
    # Required and unique, ignoring case (decision 0004). Phase 1 sends no
    # email, but password reset and export notices will need it.
    email = models.EmailField("email address")

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("email"), name="unique_email_ignoring_case"),
        ]
