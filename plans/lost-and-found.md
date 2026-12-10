# Plan: Campus Lost & Found

> Source PRD: `prd/lost-and-found.md`

## Architectural decisions

Durable decisions that apply across all phases:

- **Stack**: Python + Django, SQLite, Django templates + HTMX, Bootstrap 5 from a CDN (prototype variant D), pytest + pytest-django, Django built-in auth, ImageField media (Pillow).
- **Owning apps**:
  - `accounts`: custom User and manager, InviteCode, AccountReport, Notice, signup, suspension, admin report and suspension screens.
  - `items`: Item, Tag, listing + HTMX results partial, detail, create, edit, delete, claim, cancel/release, mark returned, faculty review queue, photo cleanup.
  - Shared base templates (sidebar layout) live in the project-level `templates/` directory.
- **URLs**: app-namespaced named URLs (`accounts:…`, `items:…`). Items are addressed by integer pk (`/items/<pk>/…`). The public listing is a single URL and view that serves both the full page and the HTMX results partial. Login and logout use Django's built-in auth views.
- **Models**:
  - `accounts.User(AbstractUser)`: `role` (Student/Faculty/Admin, default Student), `email` (required, unique), `suspended_until` (nullable datetime). `is_suspended` is true when `suspended_until` is in the future, and a permanent suspension is stored as a far-future datetime. Helper properties: "is faculty or above" and "is admin role". The custom manager's create-superuser path sets role = Admin. Set as `AUTH_USER_MODEL` **before the first migration**. The `is_active` flag is never used for suspension.
  - `accounts.InviteCode`: code (random default), created_by → User, used_by → User (nullable), used_at.
  - `accounts.Notice`: user → User, message, created, read flag.
  - `accounts.AccountReport`: reporter → User, reported → User, reason, status (Pending/Suspended/Dismissed), created, reviewed.
  - `items.Tag`: name. Initial tags (Electronics, Bags, Keys, Clothing, Wallet, Other) come from a **data migration**.
  - `items.Item`: type (Lost/Found), title, description, location (fixed choices), location details, date, photo (optional, year/month upload path), status (Pending/Open/Claimed/Returned), owner → User, claimed_by → User (nullable), claimed_at, claim_note (≤500), created/updated timestamps, tags ↔ Tag (M2M).
- **Authorization**: login required for every create, change, claim and report action. Transition and permission rules live in **model methods** (approve, reject, claim, release claim, mark returned, can-edit, …) and views stay thin. Suspension blocks exactly three things: create post, edit post, file report.
- **HTMX**: the CSRF token travels in a header set once on `<body>`. Every HTMX action also works as a normal form post or link.
- **Testing**: TDD. Shared helpers and fixtures build users by role and suspension state, and items by owner, status and tags. Logged-in client fixtures. No factory library and no JSON fixtures. Media tests use a temporary media root.

---

## Phase 1: Project skeleton, custom User, Student auth

**User stories**: 16, 19, 22, 23

### What to build

Create the Django project with the `accounts` and `items` apps, the custom User model and manager, and pytest configuration, all before the first migration. A visitor can register (username, unique email, password) and becomes a Student. Users can log in and out. `createsuperuser` produces a user with role Admin who can use the Django admin site. A shared base layout renders the dark sidebar, with Browse, Report an item, My posts, My claims and Notices links for logged-in users (placeholder targets are fine for now). Add the shared test helpers and role fixtures.

### Acceptance criteria

- [ ] Custom User is the project's user model and is part of the initial migration
- [ ] Signup creates a Student, and a duplicate email shows a form error
- [ ] Login and logout work with username and password
- [ ] `createsuperuser` yields role Admin with staff and superuser flags
- [ ] `is_suspended` is true only when `suspended_until` is in the future
- [ ] Sidebar base layout renders, with logged-in links shown only when authenticated
- [ ] pytest runs, and user-by-role fixtures exist

---

## Phase 2: Faculty invite codes

**User stories**: 17, 18, 20, 21

### What to build

InviteCode is registered in the Django admin. The admin can generate codes and see who used each one and when. The signup form gains an optional invite code field. Blank gives Student, a valid unused code gives Faculty and marks the code used, and an invalid or used code gives a form error.

### Acceptance criteria

- [ ] Codes are generated with a random default and managed in the admin site
- [ ] The admin list shows used_by and used_at
- [ ] Signup handles the blank, valid, used and invalid cases correctly (tested)
- [ ] A used code cannot be reused

---

## Phase 3: Create a post and see it Pending in My posts

**User stories**: 25, 29, 30, 36 (posting)

### What to build

Add the Item and Tag models, with the initial tags seeded by a data migration. A logged-in user fills the post form: type, title, description, location from the fixed list, optional location details, date, optional photo, and tag checkboxes with at least one required. The new item is saved as Pending, owned by the user. The My posts page lists the user's items with a clear Pending badge. An anonymous user who tries to post is sent to log in.

### Acceptance criteria

- [ ] The tag data migration creates the six initial tags, which are present in test databases
- [ ] A new post is saved with status Pending and owner set
- [ ] At least one tag is required
- [ ] My posts shows only the user's own posts, with status badges
- [ ] An anonymous request to create is redirected to login

---

## Phase 4: Date and photo validation, photo cleanup

**User stories**: 26, 27, 28, 35 (replace)

### What to build

The date field renders as an HTML date input. It rejects future dates, dates more than 365 days ago, and impossible dates. The photo accepts only JPEG, PNG, GIF and WebP files of 5 MB or less, with clear errors otherwise, and is stored under a year/month path. Replacing a photo deletes the old file.

### Acceptance criteria

- [ ] Date boundaries are tested: today and 365 days ago are OK, tomorrow and 366 days ago are rejected, an impossible date is rejected
- [ ] Photo type and size boundaries are tested (5 MB OK, over 5 MB rejected, non-image rejected)
- [ ] Replacing a photo removes the old file from media (tested with a temporary media root)

---

## Phase 5: Approve to publish (review queue, public listing, detail page)

**User stories**: 1, 12, 13, 15, 24, 37, 38, 39, 42

### What to build

Faculty and Admin get a review queue showing Pending posts as full cards (photo, description, tags, location, date, poster), oldest first, with their own posts excluded or shown with actions disabled. Approve is an HTMX POST that removes the card and makes the item Open. It also works as a plain POST. Self-approval is blocked in the model method. The sidebar shows a Moderation section with the pending count to Faculty and Admin only. Anyone can browse a public card grid of non-Pending items and open an item detail page.

### Acceptance criteria

- [ ] Only Faculty and Admin can reach the queue
- [ ] Approve changes Pending to Open, and a non-Pending item or the reviewer's own post is refused (tested)
- [ ] The HTMX approve returns a response that removes the card, and the non-HTMX approve redirects
- [ ] The public listing and detail page never show Pending items (tested)
- [ ] Cards show photo, type badge, title, location, date, tags and status
- [ ] The Moderation sidebar section and count are visible only to Faculty and Admin

---

## Phase 6: Reject with a reason, and notices

**User stories**: 40, 41, 43, 75, 76

### What to build

Add the Notice model and a small helper for creating notices. Faculty and Admin can reject a Pending post, with a required reason, through HTMX or a plain POST. The item (and its photo) is deleted and the poster receives a notice with the reason. The sidebar shows an unread notice count, and the notices page lists notices and marks them read.

### Acceptance criteria

- [ ] Reject requires a reason, is refused on the reviewer's own post, and works only on Pending items
- [ ] A rejected item and its photo file are deleted
- [ ] The poster gets a notice containing the reason
- [ ] The unread count appears in the sidebar and drops to zero after viewing notices

---

## Phase 7: Edit and delete a post

**User stories**: 31, 32, 33, 34, 35 (delete)

### What to build

The owner can edit a post while it is Pending or Open. Saving an Open post sends it back to Pending, and a Pending post stays Pending. Claimed and Returned posts are locked. The owner or an Admin can delete a post in any status, which also removes its photo file.

### Acceptance criteria

- [ ] Only the owner can edit, and only in Pending or Open (tested, including the locked cases)
- [ ] Editing an Open post makes it Pending again
- [ ] The owner or Admin can delete, and others are refused
- [ ] Deleting an item removes its photo file

---

## Phase 8: Listing search and filters over HTMX

**User stories**: 2, 3, 4, 5, 6, 9, 10, 11

### What to build

The listing's filter toolbar is a single GET form submitted with HTMX. It targets the results container, pushes the URL to history, and triggers on change and on search input after 300 ms. One queryset-building function applies free-text search (title, description, location label, location details), type, tags (match any, de-duplicated), location, and status: Active (Open + Claimed) by default, Open, Claimed, Returned, or All, with Pending never included. The view returns only the results partial for HTMX requests. Active filters show as removable chips plus "clear all". Chips are plain links that keep the other parameters.

### Acceptance criteria

- [ ] Each filter works on its own and in combination (tested)
- [ ] The multi-tag filter returns each matching item once
- [ ] The default status is Active, and All still excludes Pending
- [ ] An HTMX request returns the partial and a normal request returns the full page
- [ ] The URL reflects the filters, and refresh, back and shared links show the same results
- [ ] Chip removal and "clear all" work without JavaScript

---

## Phase 9: Listing sort and pagination

**User stories**: 7, 8

### What to build

Add sort options to the toolbar: newest (default), oldest, title A–Z, location A–Z. Results are paginated at 12 per page, with right-aligned pagination links that keep all active parameters.

### Acceptance criteria

- [ ] Each sort order is tested
- [ ] 12 items per page, and page links keep the filters and sort
- [ ] Pagination works through HTMX and without JavaScript

---

## Phase 10: Claiming and contact details

**User stories**: 14, 44, 45, 46, 47, 48, 49, 50, 51, 58

### What to build

Any logged-in user other than the owner can claim an Open item with a required note of up to 500 characters. The button reads "Claim" on Found posts and "I found this" on Lost posts. The item becomes Claimed with claimed_by, claimed_at and claim_note set, and the owner gets a notice. The owner's My posts shows a "Claimed, action needed" badge. On a Claimed or Returned item, the owner sees the claimant's name, email and note, the claimant sees the owner's email, and nobody else sees either. Public cards and detail pages show Claimed status. A My claims page lists the user's claims.

### Acceptance criteria

- [ ] Claim works only on Open items and is refused for the owner (tested)
- [ ] The note is required and capped at 500 characters
- [ ] The owner receives a notice on claim
- [ ] Contact details are visible only to the owner and claimant (tested for anonymous users, third parties, owner and claimant)
- [ ] The button label depends on the item type
- [ ] My claims lists the user's claimed items

---

## Phase 11: Cancel, release, mark Returned

**User stories**: 52, 53, 54, 55, 56, 57

### What to build

On a Claimed item, the claimant can cancel, and the owner or an Admin can release. Either action returns the item to Open, clears the claim fields, and sends a notice to the other party. The owner or an Admin can mark a Claimed item Returned.

### Acceptance criteria

- [ ] Cancel and release work only on Claimed items and only for permitted users (tested)
- [ ] Claim fields are cleared and the status is Open afterwards
- [ ] Cancel notifies the owner, and release notifies the claimant
- [ ] Mark Returned works only on Claimed items, for the owner or Admin

---

## Phase 12: Account reports and the admin report queue

**User stories**: 59, 60, 61, 62, 63, 64, 65, 66, 68

### What to build

Add the AccountReport model. A logged-in user can report a Student or Faculty account with a required reason. Reporting yourself or an Admin is refused, and so is a second pending report from the same reporter about the same person. The Admin gets a report queue of cards (reported user, reporter, reason) with an HTMX Suspend action (1 day, 7 days, 30 days, Permanent) and a Dismiss action. Each outcome applies to all pending reports about that user. Suspending sets `suspended_until` and sends the user a notice saying until when. Reports against already-suspended users are still queued.

### Acceptance criteria

- [ ] Self and Admin targets are refused, both when filing and when suspending (tested)
- [ ] Duplicate pending reports are refused
- [ ] Suspend sets the correct `suspended_until` for each duration, with Permanent stored as a far-future datetime
- [ ] Suspend and Dismiss resolve every pending report about that user
- [ ] The suspended user gets a notice
- [ ] Only the Admin can reach the queue, and the actions work through HTMX and plain POST

---

## Phase 13: Suspension enforcement, expiry, lifting

**User stories**: 67, 69, 70, 71, 72, 73, 74

### What to build

Suspended users are blocked from creating posts, editing posts and filing reports, enforced in code. They can still log in, browse, view and delete their own posts, claim items, cancel their own claims, release claims on their posts, and mark them Returned. Their existing posts are untouched. Suspension ends automatically when `suspended_until` passes. The Admin gets a "Currently suspended" page listing unexpired suspensions, with a Lift suspension action.

### Acceptance criteria

- [ ] Suspended users are blocked from create, edit and report (tested)
- [ ] Suspended users are allowed to claim, cancel, release, mark Returned and delete their own posts (tested)
- [ ] An expired suspension no longer blocks anything (tested with a past datetime)
- [ ] The Currently suspended page lists only active suspensions, and Lift clears `suspended_until`
- [ ] A suspended user's existing posts keep their status

---

## Phase 14: Demo seed command

**User stories**: 77

### What to build

A management command that reuses the test helpers to create sample users of every role (including a suspended one) and realistic items in every status, with tags, claims and notices, so the app can be demoed convincingly.

### Acceptance criteria

- [ ] The command runs on a fresh migrated database
- [ ] It creates Students, Faculty, an Admin and a suspended user
- [ ] It creates items in Pending, Open, Claimed and Returned, spread across types, tags and locations
- [ ] Running it twice does not crash
