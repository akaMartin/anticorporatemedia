from django.contrib.auth import get_user_model
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods

from . import friendships, permissions


def _other_person(request, username):
    """The person named in the URL, or "not found" if they don't exist or
    either has blocked the other (core rule 8)."""
    other = get_object_or_404(get_user_model(), username=username)
    if permissions.profile_access(request.user, other) is None:
        raise Http404
    return other


def profile(request, username):
    owner = _other_person(request, username)
    access = permissions.profile_access(request.user, owner)
    context = {"owner": owner, "access": access}
    if access in ("self", "friend"):
        context["friends"] = permissions.friends_visible_to(request.user, owner)
    if access == "card":
        context["mutual_friends"] = permissions.mutual_friends(request.user, owner)
    if access != "self":
        context["status"] = permissions.request_status(request.user, owner)
    return render(request, "social/profile.html", context)


def friends(request):
    user = request.user
    return render(
        request,
        "social/friends.html",
        {
            "friends": permissions.friends_of(user),
            "incoming": permissions.incoming_requests(user),
            "sent": permissions.sent_requests(user),
            "blocked": permissions.blocked_by(user),
        },
    )


def _safe_next(request):
    """Where to go after a button: the page it was on, but only if that's
    on this site. Anything else would let a crafted form send people to
    another website."""
    data = request.POST if request.method == "POST" else request.GET
    target = data.get("next", "")
    if url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return reverse("friends")


def _person_you_blocked(request, username):
    """Only people the requester has blocked. Anyone else is "not found", so
    a blocked person can't use this URL to learn they were blocked."""
    return get_object_or_404(permissions.blocked_by(request.user), username=username)


def _action(fn, *, find_person=_other_person, confirm=None):
    """A button that runs `fn(request.user, other)` and goes back.

    With `confirm` (the page's wording), opening the URL shows an "Are you
    sure?" page, and only its POST button does the action.
    """

    @require_http_methods(["GET", "POST"] if confirm else ["POST"])
    def view(request, username):
        other = find_person(request, username)
        if request.method == "GET":
            return render(
                request,
                "social/confirm.html",
                {
                    "question": confirm["question"].format(other),
                    "explanation": confirm["explanation"],
                    "yes": confirm["yes"],
                    "action": request.path,
                    "next": _safe_next(request),
                },
            )
        try:
            fn(request.user, other)
        except friendships.NotAllowed:
            raise Http404
        return redirect(_safe_next(request))

    return view


send_request = _action(friendships.send_request)
cancel_request = _action(friendships.cancel_request)
accept_request = _action(friendships.accept_request)
decline_request = _action(friendships.decline_request)
unfriend = _action(
    friendships.unfriend,
    confirm={
        "question": "Unfriend {}?",
        "explanation": "You'll no longer be friends. Either of you can send a new "
        "friend request later.",
        "yes": "Yes, unfriend",
    },
)
block = _action(
    friendships.block,
    confirm={
        "question": "Block {}?",
        "explanation": "You'll be hidden from each other everywhere on the site, and "
        "any friendship or friend requests between you will end. They won't be told. "
        "You can unblock them later from your Friends page.",
        "yes": "Yes, block",
    },
)
unblock = _action(friendships.unblock, find_person=_person_you_blocked)
