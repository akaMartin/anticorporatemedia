from django.contrib.auth import login
from django.contrib.auth.decorators import login_not_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from social import friendships

from .forms import SignupForm
from .models import Invite


@require_http_methods(["GET", "POST"])
def invites(request):
    """List your invite links and create new ones (no limit in Phase 1)."""
    if request.method == "POST":
        Invite.objects.create(created_by=request.user)
        return redirect("invites")
    return render(
        request,
        "accounts/invites.html",
        {"invites": Invite.objects.filter(created_by=request.user)},
    )


def _usable_invite_or_404(token, lock=False):
    queryset = Invite.objects.select_for_update() if lock else Invite.objects.all()
    invite = queryset.filter(token=token).first()
    if invite is None or not invite.is_usable:
        raise Http404("This invite link has expired or has already been used.")
    return invite


@login_not_required
@sensitive_post_parameters("date_of_birth", "password1", "password2")
@require_http_methods(["GET", "POST"])
def signup(request, token):
    if request.user.is_authenticated:
        return redirect("home")

    invite = _usable_invite_or_404(token)
    form = SignupForm(request.POST or None, inviter=invite.created_by)

    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            # Lock the invite row so two people can't use the same link at once.
            invite = _usable_invite_or_404(token, lock=True)
            user = form.save()
            invite.mark_used(user)
            if form.cleaned_data.get("befriend_inviter"):
                friendships.befriend_through_invite(invite.created_by, user)
        login(request, user)
        return redirect("home")

    return render(
        request, "accounts/signup.html", {"form": form, "inviter": invite.created_by}
    )
