# 0005: Birthdays, month and day only

- **Date:** 2026-12-26
- **Status:** Accepted by Martin
- **Implemented in:** _(after launch: link the PR that builds birthdays)_

## Decision

- **The age check is unchanged.** Signup asks for full date of birth, confirms the person is 18 or older, and discards it. Only "confirmed 18+" and the confirmation date are stored.
- **Birthdays are a separate, optional profile field:** month and day only, never the year. Off by default; each person chooses whether to add it.
- **Visible to friends only.** Non-friend profile cards (core rule 7) don't show it, and blocking hides it (core rule 8).
- **An unobtrusive list of friends' upcoming birthdays** that people see when they visit. No notifications of any kind: no in-app alerts, no emails, no badges.
- **Included in the data export** (core rule 9) and deleted with the account.
- **Ships after launch,** in the Phase 6 list. Adding the field later needs only a new migration, so nothing in Phase 1 depends on it.

## Why

Friends like knowing each other's birthdays, and a list you see when you visit fits the design test.

The full date of birth, combined with a name, is commonly used to verify identity, so storing it would make any data leak an identity-theft risk. Friends don't need the year to say happy birthday.

## Alternatives considered

- **Store the full birthdate from the age check:** no extra field to fill in, but it keeps identity-verification data for every user, including those who never wanted birthdays shown.
- **Birthday notifications** (in-app or email): the classic way to pull people back to a site. Rejected under the design test.
- **No birthdays feature:** simplest, but loses something friends value.

## Tradeoffs

- People who want birthdays shown enter the month and day again in their profile, separately from the signup age check.
- Friends can't see each other's ages.
