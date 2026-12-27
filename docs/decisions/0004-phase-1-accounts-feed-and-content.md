# 0004: Phase 1 accounts, feed and content rules

- **Date:** 2026-12-26
- **Status:** Accepted by Martin
- **Implemented in:** _(link each PR as the feature is built)_

## Decision

### Accounts and invites

- **Email is required at signup** and unique per account. Phase 1 sends no email, but password reset and export notices will need it.
- **Invite links** are single-use, expire after 14 days, and record who invited whom. In Phase 1 anyone can create invites, with no limit (per-user limits come in Phase 6).
- **The invite log is kept when an account is deleted** (amended 2026-12-27). Each invite saves the inviter's and the new member's usernames when it's created and used. Deleting either account empties the link to that account but keeps the usernames and dates, so admins can still trace invite chains.
- **The first account** is created by hand from the command line.
- **Profile photos** are visible to any logged-in user except where a block applies, because non-friend profile cards show a photo (core rule 7). Post photos stay friends-only (decision 0002).

### Friendships and blocking

- A declined request disappears for the sender; they aren't told it was declined.
- After a decline, the sender can't send another request to that person for 14 days.
- Blocking removes any existing friendship and any pending requests in either direction.
- Blocking overrides every other visibility rule, including rule 2 (core rule 8).

### Posts, comments and likes

- **Deleting is real deletion.** When a user deletes a post or comment, it's removed from the database and its photos from Spaces. Phase 2 moderation will add a separate "removed and preserved" state for content admins must keep as evidence (e.g. CSAM reporting obligations); Phase 1 doesn't build it.
- **Commenters can delete their own comments.** Post authors can delete any comment on their posts.
- **Likes show who liked a post, not a count.**
- **Link posts** are a URL plus optional text, with no preview card until Phase 6. Links open in a new tab with `rel="noopener"`. The destination site sees that the visitor came from noncorporatemedia.com, but not which page (referrer policy `strict-origin-when-cross-origin`).

### Feed

- **Your own posts appear in your feed.**
- **Pages hold 20 posts.** Page numbers are fixed from the moment you start browsing, so pages don't shift as new posts arrive.
- **A "Refresh" button** at the top of the feed starts a new browsing session and loads anything posted since the last one began. It shows no count of new posts, and the page never updates or checks for new posts on its own.
- **"You're all caught up" marker:** placed at the newest post you had seen when your previous session ended. A session ends after about an hour of inactivity.

## Why

- **Email:** collecting it later means chasing every existing user.
- **Invite records:** knowing who invited whom is the main tool for handling abuse through invite chains.
- **Silent declines and a waiting period:** declining shouldn't feel like a confrontation, and repeat requests shouldn't become pressure.
- **Names instead of like counts:** keeps the warmth of a like without turning posts into a scoreboard.
- **Referrer origin only:** people sharing their own writing can see that readers came from here, without revealing which post or whose page.
- **Fixed pages and a manual refresh:** older pages stay browsable without repeats or gaps, and nothing on the page pulls you back with "new posts" alerts.

## Alternatives considered

- **Like counts** (the original spec): familiar, but an engagement number.
- **No referrer at all** (`noreferrer`): more private, but writers posting their own links lose any sign of where readers came from.
- **Full referrer:** would reveal post and profile addresses to other sites.
- **Auto-updating feed or a "N new posts" badge:** convenient, but it's an attention hook.
- **30-day wait after a declined request:** longer than needed among friends.

## Tradeoffs

- Hard deletes can't be undone, and deleted content remains in backups until they expire.
- A deleted account's username stays in the invite log permanently. The privacy page must say so.
- Profile photos are visible beyond friends, so users should choose them knowing that.
- Self-declared date of birth is an attestation, not verification.
