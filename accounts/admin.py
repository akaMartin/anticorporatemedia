from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Invite, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "display_name", "email", "adult_confirmed_at", "is_staff")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Profile", {"fields": ("display_name", "adult_confirmed_at")}),
    )
    # Django's default "add user" form has no email field; email is required.
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "username",
                    "display_name",
                    "email",
                    "usable_password",
                    "password1",
                    "password2",
                ),
            },
        ),
    )


@admin.register(Invite)
class InviteAdmin(admin.ModelAdmin):
    list_display = (
        "created_by_username",
        "used_by_username",
        "created_at",
        "expires_at",
        "used_at",
    )
    search_fields = ("created_by_username", "used_by_username")

    def get_readonly_fields(self, request, obj=None):
        # The invite log can't be edited: expires_at is set by Invite.save(),
        # only a real signup marks an invite used, and the inviter can be
        # chosen only when an admin creates the invite.
        readonly = [
            "token",
            "created_at",
            "expires_at",
            "created_by_username",
            "used_by",
            "used_by_username",
            "used_at",
        ]
        if obj is not None:
            readonly.append("created_by")
        return readonly

    def has_delete_permission(self, request, obj=None):
        # Used invites are the who-invited-whom log and are never deleted.
        # Unused or expired ones can be cleaned up.
        if obj is not None and obj.is_used:
            return False
        return super().has_delete_permission(request, obj)
