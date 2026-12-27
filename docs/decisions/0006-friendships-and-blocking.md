# 0006: Friendships, finding friends and blocking in Phase 1

- **Date:** 2026-12-27
- **Status:** Accepted by Martin (chosen from options presented in a Claude Code session, then confirmed after code review on 2026-12-27). Core rule 1 updated to match.
- **Implemented in:** _(link the PR that builds friendships and blocking)_

## Decision

### Becoming friends

- **A friendship is one record for the pair,** never two one-way records (core rule 1). It is created only when a request is accepted, or through an invite as below.
- **Invites count as a request** (core rule 1). The invites page tells the inviter that sending an invite also offers their friendship. Signing up through the link shows who sent it and a pre-ticked "Be friends with Ana" box. Leaving it ticked accepts the inviter's request; unticking it means no friendship.
- **Requests crossing each other:** if Ben asks Ana while Ana's request to Ben is waiting, they become friends at once, since both asked.
- **Unfriending** removes the friendship for both people. Either can send a new request later.
- **Unfriend and Block ask "Are you sure?" first,** on a page explaining what will happen. It works without JavaScript.

### Declined requests

- The recipient can accept or decline. A declined request disappears for the recipient.
- **The sender can't tell a decline from an unanswered request.** For 14 days after a decline, the sender still sees "Request sent". After that it clears quietly, and they can ask again.
- If the sender cancels a declined request within those 14 days and asks again, they see "Request sent" again, but nothing reaches the other person.
- Once the 14 days are over, the declined request is deleted (`python manage.py delete_old_declines`, run nightly in production), since we don't keep data we don't need.
### Finding people

There is no search, directory or suggestion list.

- **Each person's friends list is visible to their friends.** Names link to profiles, so people can find friends of friends but never strangers.
- **Profiles:**
  - **Friends** see the person's name and friends list (posts come with the posts feature).
  - **Anyone else logged in** sees a card with name, mutual friends and an "Add friend" button (core rule 7).
- New members reach others through their inviter.

### Blocking

- Either person can block the other from their profile, or from a friend request.
- Blocking removes any friendship and any requests in either direction, and prevents new requests both ways.
- **Neither person can see the other's profile,** and each is left out of the other's view of friends lists and mutual friends (core rule 8).
- The blocked person isn't told. To them, the blocker's profile looks like it doesn't exist.
- Blocks are listed on the blocker's Friends page, where they can be undone. Unblocking doesn't restore a friendship.

## Why

- **Invites as requests:** an invite already says "I want you here." Starting with one friend means a new member isn't stranded, and the checkbox keeps the choice theirs.
- **Friends lists:** the network grows through people who know each other, with no ranking or suggestions deciding who you see.
- **Hidden declines:** saying no shouldn't feel like a confrontation, and the 14-day wait stops repeated asking.

## Alternatives considered

- **No friendship from invites:** new members would start with nobody and no way to find anyone.
- **A pending request after signup:** one more step for something the person almost certainly wants.
- **Exact-username lookup:** lets people find someone whose username they were told. Not needed while friends lists exist; can be added if friends ask.
- **Declined requests vanish at once:** "Add friend" would come back, and being refused on the second try would reveal the decline.

## Tradeoffs

- Inviting someone makes you friends with them unless they untick the box. The inviter is told this on the invites page but has no separate opt-out; anyone who doesn't want the friendship can unfriend afterwards.
- Your friends can see who your other friends are.
- Anyone logged in who knows or guesses your username can see your name and mutual friends.
- A determined sender might guess a decline when "Request sent" clears after 14 days.
