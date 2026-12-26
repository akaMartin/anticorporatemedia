# 0002: Photo visibility, tagging and opt-in shares

- **Date:** 2026-12-26
- **Status:** Accepted by Martin, pending Tristan review
- **Implemented in:** _(Phase 1: link the PR that builds photo posts. Phase 6: link the PR that builds tagging and shares.)_

## Decision

A photo is visible only to its poster's friends. The only thing that widens that audience is an opt-in share by someone the poster tagged.

- **Only the original poster can tag people in a photo.** They can tag only their friends (core rule 6).
- **A tagged person can share the photo.** The share appears on their wall and in their friends' feeds, credited to the poster ("Ana's photo, shared by Ben"). It enters feeds at the time of sharing.
- **A share is a pointer, not a copy.** It is a record of (post, sharer, time shared). There is only ever one stored image, owned by the original post.
- **Shares depend on the original.** A share disappears when:
  - the poster deletes the post
  - the tag is removed, by the tagged person or by the poster
  - the sharer removes the share
  - the sharer can no longer see the post (unfriended or blocked by the poster)
- **Blocking always wins.** A viewer never sees the photo through a share if the viewer and the poster have blocked each other in either direction, or if the viewer and the sharer have.

### Who can see a photo

All of this lives in `social/permissions.py`, the one place visibility is decided. A viewer can see a photo if neither the viewer nor the poster has blocked the other, **and** one of these is true:

1. the viewer is the poster
2. the viewer is the poster's friend
3. the viewer is a friend of someone with a live share of the photo, and neither of them has blocked the other

Anyone who can see the photo sees everything attached to it: comments, tags and likes (core rule 2), still filtered by blocking (core rule 8).

### How images are served

- Photos are stored in a private Spaces bucket. No photo has a public URL.
- The app issues a short-lived signed URL (valid for a few minutes) only after the permission check passes. Feeds, walls, post pages and image links all go through the same check.
- Deleting a post deletes its tags, shares, comments and likes (database cascade) and deletes its image files from Spaces.

## Phasing

- **Phase 1** builds no tag or share tables. It does need to: tie each photo to a post with an author, serve images only through signed URLs after the permission check, delete files from Spaces when a post is deleted, and write the visibility check so clause 3 can be added later without changing anything that calls it.
- **Phase 6** adds the tag and share tables and clause 3.

## Why

Copying the photo for each share would mean the poster loses control of it the moment anyone shares it. Deleting their post would leave copies behind. With a pointer, the poster's delete is final everywhere at once.

Letting only the poster tag means every share traces back to the poster's own choice to tag that person. No third party can start someone else's photo spreading.

## Alternatives considered

- **Any viewer can tag friends in a photo:** more like other networks, but someone the poster never chose could push their photo to strangers.
- **Poster approves each share:** stronger control, but adds a request-and-approval step for every share. Tagging by the poster already expresses consent.
- **Shares appear on the sharer's wall only:** smaller reach, but most of the sharer's friends would never see it. Rule 5 keeps wall and feeds.
- **Public photo URLs with hard-to-guess names:** simpler and cacheable, but anyone holding a URL could see the photo forever, regardless of friendships or blocks.

## Tradeoffs

- A signed URL works for anyone who has it until it expires, so a link someone copies stays usable for a few minutes.
- Nothing can stop a viewer saving or screenshotting a photo while they can see it.
- Deleted photos remain in backups until those backups expire. The privacy page must say so.
- Signed URLs change on each page load, so browsers cache images less well. That's acceptable at this scale.
