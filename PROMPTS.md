# PROMPTS.md — AI Usage Log

This file is the record of AI use on this codebase. At the end of every
agent session, direct the agent to write the session log with this prompt:

> Append a session log to PROMPTS.md at the repo root, under today's date,
> newest entry at the top. Record every prompt I gave you this session, in
> order, including any corrections. End the entry with a short summary:
> the outcome, any places where I deviated from a recommended answer or
> asked follow-up questions, and anything that went sideways.

Two rules:

- Entries are added only by that prompt, never unprompted.
- New entries go at the top. Never rewrite or delete an old entry — the
  log is part of your work, and an honest log of a session that went
  sideways is worth more than a tidy one.

Each entry has this shape:

    ## YYYY-MM-DD — <one-line summary>

    ### Prompts
    1. ...

    ### Summary
    - **Outcome:** what was built and what was kept
    - **Deviations:** recommendations overridden, follow-up questions asked
    - **Sideways:** failures, wrong turns, and how they were caught

## 2026-12-10 — Restyled the site in maroon/white/charcoal with a dark mode toggle

### Prompts
1. `/prototype Can you please restyle the website to use #4A0012 #FFFFFF and #332C2C`
2. I really like A, but can you also include the underline from B? I also do not like the Found/Lost color change, please revert that back to it's original.
3. Could you also include an outline for the items so that they don't meld with the background.
4. Last change, can you add a toggleable dark mode.
5. Apply it.
6. update prompts

### Summary
- **Outcome:** Built `prototypes/palette-restyle.html`, which shows the Browse page with three ways to apply the palette: A, a maroon sidebar; B, a charcoal sidebar with maroon accents; C, a white sidebar with a maroon header band and badges limited to the three colours. The user chose A, then added B's maroon underline under page headings, thin outlines on item cards and the filter bar, and a dark mode toggle. "Apply it" moved this into the real site, mostly through a CSS block in `templates/base.html`. That block covers maroon buttons, links, focus rings, checkboxes, menu highlights and pagination, the maroon sidebar with a white pill for the current page, an outline on every card, and dark-mode colours. The **🌙 Dark mode** button sits in the sidebar, is remembered in `localStorage` and is applied before the page paints. Seven list/queue pages gained a `page-head` class for the underline. The Category filter count became maroon, and the sidebar Sign up button became white so it doesn't vanish on maroon. 181 tests pass. Nothing committed. The chosen direction was saved to Claude's memory.
- **Deviations:** The user rejected the prototype's recolouring of the Lost/Found badges (Lost maroon, Found charcoal) and asked for the original red/blue. To keep Found blue without editing the badge template, Claude left Bootstrap's `--bs-primary` blue and applied maroon component by component. Danger/success buttons (Delete, Reject, Approve) also kept Bootstrap's red and green. In dark mode, links, outline buttons and the heading underline use lighter maroon tints (`#e3a3b0`, `#9c2a44`), because `#4A0012` is unreadable on charcoal. The prototype's three variants mostly differ in where the colours go rather than in layout, which the prototype skill warns against. Here the question itself was about colour, so Claude accepted that.
- **Sideways:** Claude checked the real site with one headless-Chrome screenshot of the Browse page in light mode. Dark mode was never seen in the real app, because the headless browser couldn't set the saved theme, so that check was left to the user. Two bugs were caught by reading the CSS before any screenshot: hovering the current sidebar link would have turned its text white on its white pill, and tables and list groups would have shown a darker background than their cards in dark mode. Both were fixed before the screenshot. The prototype's dark mode was only tuned for variant A.

## 2026-12-10 — Implemented Phase 14: demo seed command

### Prompts
1. `/implement @prd/lost-and-found.md @plans/lost-and-found.md Implement phase 14`
2. I approve *(approved the two TDD behaviors: a fresh run creates every role, a suspended user and every item status; a second run neither crashes nor duplicates data)*
3. I approve *(approved the RED test for creating every role and status)*
4. Go ahead *(agreed the GREEN implements the behavior; move on to running it twice)*
5. I approve *(approved the second test, whose RED was an IntegrityError crash rather than an assertion failure, and the plan to skip when demo data already exists)*
6. Manual verification has passed

### Summary
- **Outcome:** Added `python manage.py seed_demo` (`items/management/commands/seed_demo.py`). It reuses `tests/helpers.py`, which gained a `password` option on `make_user` and colour, size and label options on `image_upload`. The command creates 8 demo users (Admin, 2 Faculty, 5 Students, one suspended), all with password `demo-pass-123!`. It also creates 21 items across both types, every location and every tag, 10 of them with generated photos. Statuses are reached through the real model methods (approve, claim, mark_returned, reject, suspend, AccountReport.file), so the notices and report outcomes are genuine. The command also adds a rejected spam post, a pending report for the admin queue, and used and unused invite codes. Everything runs in one transaction. If `demo_admin` already exists, a second run prints a message and does nothing. Two new tests, 181 passing, and the README documents the command.
- **Deviations:** None. Claude offered a `--reset` flag as an alternative for the second run; the user kept the simpler skip-if-seeded behavior.
- **Sideways:** The first draft of the test file had a leftover, unused fixture, which Claude removed before asking for approval. A `sed`/Python edit failed to insert the `# fmt: on` marker and was fixed by hand. The second test's RED was an `IntegrityError` rather than an assertion failure. Claude raised this as an exception to the TDD skill's rule instead of wrapping the call to fake an assertion. The skip check only looks at `demo_admin`, so a partly deleted demo set could still crash on a rerun. This was noted and accepted as a demo-only edge case.

## 2026-12-10 — Implemented Phase 13: suspension enforcement, expiry, lifting

### Prompts
1. `/implement @prd/lost-and-found.md @plans/lost-and-found.md Implement Phase 13`
2. Go ahead *(approved the three TDD behaviors: suspended users can't create, edit or report; an expired suspension blocks nothing; the Currently suspended page lists only active suspensions and Lift clears one)*
3. Go ahead *(approved the RED test for blocking create, edit and report)*
4. Go ahead *(agreed the GREEN implements the behavior; move on to expiry)*
5. Go ahead *(accepted the expiry test, which passed without a RED, after a temporary mutation check showed it can fail; move on to the Currently suspended page)*
6. Go ahead *(approved the RED test for the Currently suspended page and Lift)*
7. Manual verification has passed

### Summary
- **Outcome:** Added a `not_suspended_required` decorator on the create-post, edit-post and report-account views. Suspended users get a 403 "Your account is suspended until …" page (or "permanently"), which also lists what they can still do. The model rules enforce the same block: `Item.can_edit` / `save_edit` refuse suspended owners, `User.can_be_reported_by` returns False for a suspended reporter, and `AccountReport.file` raises `PermissionDenied`. As a result, the Edit buttons (detail page and My posts) and the "Report this user" links are hidden from suspended users. Added `User.is_permanently_suspended`, `User.objects.currently_suspended()` and `User.lift_suspension(admin)`. Added an Admin-only "Currently suspended" page (`accounts:suspended_users`), linked under Moderation, whose Lift suspension button removes the row over HTMX and redirects with a message as a plain POST. Suspended users see a red "Suspended until …" badge in the sidebar. Claim, cancel, release, mark Returned and delete still work while suspended, and suspending leaves existing posts' statuses alone (tested). 179 tests pass, ruff is clean, no migrations were needed.
- **Deviations:** None. All three TDD behaviors and both RED tests were approved as proposed. Claude kept the "Report an item" links visible to suspended users on purpose, so clicking one explains the suspension instead of hiding the option. Lifting a suspension sends no notice, because the PRD's notice list doesn't include one.
- **Sideways:** The expiry test passed straight away, since behavior 1 already relied on the time-based `is_suspended`. Claude said so, then temporarily broke `is_suspended` to confirm the test fails (403 instead of 302) before restoring it. One normal test failed at first because `admin_client` and `faculty_client` share the same `client`, so the second login replaced the first. The test was rewritten to log in one user at a time. A docstring line was too long for ruff and was shortened.

## 2026-12-10 — Implemented Phase 12: account reports and the admin report queue

### Prompts
1. `/implement @prd/lost-and-found.md @plans/lost-and-found.md Implement phase 12`
2. I approve *(approved the three TDD behaviors: `AccountReport.file` enforces the target rules; `User.suspend` sets `suspended_until` for each duration and resolves every pending report; `User.dismiss_reports` resolves only that user's pending reports)*
3. I approve *(approved the filing RED test: self, Admin, duplicate pending and blank reason refused; a new report allowed once the old one is resolved)*
4. I approve *(agreed the GREEN implements the behavior)*
5. I approve *(approved the suspend RED tests, including that a new suspension replaces a running one, counted from now)*
6. I approve *(agreed the GREEN implements the behavior)*
7. I approve *(approved the dismiss RED tests: only pending reports about that user change, the suspension is untouched, non-Admins refused)*
8. I approve *(agreed the GREEN implements the behavior; build the rest of the phase normally)*
9. Manual verification passed

### Summary
- **Outcome:** Added the `AccountReport` model (reporter, reported, reason ≤ 500, status Pending/Suspended/Dismissed, created, reviewed) and its migration. `AccountReport.file` refuses blank reasons, self and Admin targets (`check_target`, shared with suspending), and a second pending report from the same reporter. `User.suspend(admin, duration)` handles 1 day, 7 days, 30 days and Permanent (stored as 9999-01-01 UTC). In one transaction it resolves every pending report about the user and sends a notice with the end date. `User.dismiss_reports(admin)` resolves only that user's pending reports and leaves any suspension alone. Users can report from the item detail page: the poster via "Report this user", the claimant from the owner's contact box, never yourself or an Admin. The report form returns to a same-site `next` page. The Admin-only queue (`accounts:report_queue`) shows one card per reported person with all their pending reports. HTMX Suspend (duration select) and Dismiss remove the card and refresh an out-of-band sidebar count; plain POSTs redirect with a message. Added an `admin_required` decorator, an "Account reports" sidebar link for the Admin only, and `AccountReport` in the admin site. 166 tests pass, ruff is clean.
- **Deviations:** None. Every TDD behavior and RED test was approved as proposed. Claude flagged two choices that the user kept: a new suspension replaces the running one counted from now (so a shorter choice can shorten it), and the queue groups reports into one card per person instead of one card per report, because each decision resolves all of that person's reports. Blocking suspended users from reporting was left for Phase 13, as the plan says.
- **Sideways:** The first filing RED test failed with an `AttributeError` (the stub returned `None`), and the first timed suspend tests failed with a `TypeError` comparing against `None`; both were fixed (stub saves without rules, explicit `is not None` assertion) before being presented. While wiring the detail page, Claude briefly added a template line that tried to call `can_be_reported_by` with an argument, which Django templates can't do; it was replaced with `can_report_owner` and `can_report_claimant` context flags before any tests ran.

## 2026-12-10 — Implemented Phase 11: cancel, release, mark Returned

### Prompts
1. `/implement @prd/lost-and-found.md @plans/lost-and-found.md Implement phase 11`
2. I approve *(approved the three TDD behaviors: `release_claim` reopens the item for the claimant, owner or Admin only; the notice goes to the other party; `mark_returned` only for the owner or Admin on Claimed items)*
3. I approve *(approved the `release_claim` RED test: third party refused, permitted user reopens and clears claim fields, second release refused)*
4. I approve *(agreed the GREEN implements the behavior)*
5. I approve *(approved the notice RED test, including that an Admin release notifies only the claimant)*
6. I approve *(agreed the GREEN implements the behavior)*
7. I approve *(approved the `mark_returned` RED test)*
8. Go ahead *(build the rest of the phase normally)*
9. Manual verification passed

### Summary
- **Outcome:** Added `Item.release_claim` and `Item.can_release_claim` (Claimed only; claimant, owner or Admin; resets to Open and clears `claimed_by`, `claimed_at` and `claim_note`). A cancel by the claimant notifies the poster, and a release by the poster or an Admin notifies the claimant. Added `Item.mark_returned` and `Item.can_mark_returned` (Claimed only; owner or Admin; keeps the claimant on the record). Added POST-only `items:release_claim` and `items:mark_returned` views (403 for anyone else, login redirect for anonymous users). The detail page shows "Mark returned" and "Release claim" to the owner or Admin, and "Cancel my claim" to the claimant, each with a confirm dialog. My claims has a Cancel button on Claimed rows. Suspended owners and claimants can still finish or undo hand-offs. 142 tests pass, ruff is clean, and no migrations were needed.
- **Deviations:** None. Every TDD behavior and RED test was approved as proposed. Claude flagged that an Admin release notifies only the claimant, not the poster; the user kept it.
- **Sideways:** The first notice RED test failed with `Notice.DoesNotExist` instead of an assertion, so an explicit `count() == 1` assertion was added before it was presented. One page test first checked that the item title was absent from My claims after a cancel, but the success flash message contains the title; it was changed to check for the table row instead.

## 2026-12-10 — Implemented Phase 10: claiming and contact details

### Prompts
1. `/implement @prd/lost-and-found.md @plans/lost-and-found.md Implement phase 10`
2. GO ahead *(approved the three TDD behaviors: the `Item.claim` model method, contact details visible only to poster and claimant, the claim view's note validation and login redirect)*
3. go ahead *(approved the `claim` RED tests: success path, only Open items, owner and blank note refused)*
4. Move on
5. go ahead *(approved the contact-visibility RED test for Claimed and Returned items)*
6. move on
7. go ahead *(approved the claim-endpoint RED tests, including re-rendering the detail page on an invalid note)*
8. Go ahead *(build the rest of the phase normally)*
9. Manual verification has passed

### Summary
- **Outcome:** Added `Item.can_claim`, `Item.claim` (Open only, not the owner, note required, notifies the owner) and `Item.contact_role` (returns "owner" or "claimant" only for the two people in a Claimed or Returned hand-off). Added `ClaimForm` (required note, 500-character limit taken from the model), a POST-only `items:claim` view, and a shared `detail_context` helper, so an invalid note re-renders the detail page with the error. The detail page shows the claim box ("Claim" on Found posts, "I found this" on Lost posts), a "Log in to claim" link for visitors who aren't logged in, the claimant's name, email and note to the poster, and the poster's email to the claimant. My posts shows a "Claimed, action needed" badge. A new My claims page is linked from the sidebar. Suspended users can claim. 122 tests pass, ruff is clean, and no migrations were needed.
- **Deviations:** None. Every TDD behavior and RED test was approved as proposed.
- **Sideways:** The first draft of the detail template had a stray `{% with %}…{% endwith %}` line and Claimed-item text pointing users to the "report the account" feature, which isn't built until Phase 12. Both were removed before the tests ran. One test first used a `make_item.__globals__` hack to get `make_user` and was fixed to import it directly. Behavior 1 was covered by three test functions (success, non-Open statuses, owner and blank note) instead of one, which was noted when it was presented for approval.

## 2026-12-10 — Implemented Phase 9: listing sort and pagination

### Prompts
1. `/implement @prd/lost-and-found.md @plans/lost-and-found.md Implement phase 9`
2. I approve *(approved the three TDD behaviors: each sort order, 12 per page, page links keep the filters and sort)*
3. I approve *(approved the sort RED test, including case-insensitive title order and an unknown sort falling back to newest)*
4. yes, move on to behavior 2
5. I approve *(approved the pagination RED test, including out-of-range and junk page numbers)*
6. Move on
7. I approve *(approved the page-links RED test)*
8. Yes, continue with the rest of the phase
9. Manual verification passed

### Summary
- **Outcome:** Added a `sort` field and `SORTS` table to the listing form (newest default, oldest, title A–Z case-insensitive, location A–Z, newest breaking ties), applied last in `filter_items`. The listing view paginates 12 per page with `Paginator.get_page`, and a new `_pagination.html` renders right-aligned previous/numbered/next links (with elided ranges) as plain, HTMX-boosted hrefs built by `ListingFilterForm.page_query`, so they keep every filter and the sort with or without JavaScript. Added a "Sort:" select to the toolbar. Filter chips and "Clear all" now keep the sort and reset to page 1, and the count line shows the total plus "showing X–Y". Seven new tests in `items/tests/test_listing_sort_pagination.py`; 105 tests pass, ruff clean. The user verified the phase manually in the browser.
- **Deviations:** None. All three TDD tests were approved as written.
- **Sideways:** The first sort test used a non-existent `Location.PARKING_LOT` and a comment claiming codes and labels sort differently; checking the model showed they sort identically, so the test was repaired mechanically (assertions unchanged) and location sorting uses the stored code. A Python rewrite of `listing.py` failed once on Windows' default cp1252 encoding and was rerun with UTF-8. Pagination moved the result count from the page length to the total, which was caught before the template was finished. Ruff flagged two unused loop variables in the new tests, fixed automatically.

## 2026-12-10 — Implemented Phase 8: listing search and filters over HTMX

### Prompts
1. `/implement @prd/lost-and-found.md @plans/lost-and-found.md Ipmlement phase 8`
2. I approve *(approved the three TDD behaviors: search and filters combine (including matching location labels), multi-tag match-any with each item once, status defaults to Active and never includes Pending)*
3. Pass it *(approved the search/filters RED test, including unknown values being ignored)*
4. Move on
5. Pass it *(approved the tag-filter RED test, including an unknown tag name not cancelling the valid ones)*
6. Move on
7. Pass it *(approved the status RED test, including `status=PENDING` falling back to Active)*
8. Yes, finish the rest of the phase
9. Manual verification has passed

### Summary
- **Outcome:** New `items/listing.py` with `ListingFilterForm` (GET form for `q`, `type`, `tag` by name, `location`, `status`; invalid values are dropped field by field) and `filter_items`, the single queryset builder: free text over title, description, location details and the location's display label; type; tags match ANY with `.distinct()`; location; status from a `STATUS_FILTERS` map (Active default = Open + Claimed, Open, Claimed, Returned, All), none of which include Pending. The form also builds the chips, each with a query string that keeps every other filter. The listing page has the variant D toolbar (search, Lost/Found buttons, Category dropdown of tag checkboxes, location and status selects) as one GET form that HTMX submits on change and on search input after 300 ms, swapping `#results` and pushing the URL. The view returns `items/_results.html` only when htmx targets `#results`, otherwise the full page, and sets `Vary` on the htmx headers. Chip ✕ and "Clear all" links are plain links, boosted to swap the toolbar and results together. A filtered empty state offers "Clear all filters". 98 tests pass, ruff clean.
- **Deviations:** None from the recommended answers. Design choices flagged at the RED steps and approved: unknown filter values are ignored rather than returning an error, tags go in the URL by name, and one unknown tag doesn't cancel the valid ones (Django's default field would reject the whole selection). Sort and pagination were left for Phase 9.
- **Sideways:** Nothing broke. Two things were caught along the way. Chip links that only swapped `#results` would have left the toolbar showing removed filters, so chips refresh the whole `#listing` block and the view only returns the partial when htmx targets `#results`. htmx's history snapshots don't keep typed or ticked form values, so the back button now reloads from the server (`historyCacheSize: 0`, `refreshOnHistoryMiss`). A loose tag-checkbox test assertion was tightened before committing.

## 2026-12-10 — Implemented Phase 7: edit and delete a post

### Prompts
1. `/implement @prd/lost-and-found.md @plans/lost-and-found.md Implement phase 7`
2. yes, approved *(approved the three TDD behaviors: `Item.can_edit` rule, editing an Open post sends it back to Pending, delete allowed for owner or Admin only)*
3. yes, approved *(approved the `can_edit` RED test)*
4. Move on
5. yes, approved *(approved the edit-endpoint Open → Pending RED test)*
6. Move on
7. yes, approved *(approved the delete-permission RED test)*
8. Manual verification has passed

### Summary
- **Outcome:** Added `Item.can_edit` (owner only, Pending or Open only), `Item.save_edit` (saves and always returns the post to Pending), and `Item.can_delete` (owner or Admin, any status). New `items:edit` view reuses the post form in an edit mode (Open-post warning, current-photo preview, "Remove current photo" checkbox), and a POST-only `items:delete` view with a confirm dialog. The detail page and My posts show Edit/Delete only when allowed. Three TDD cycles plus regular tests for locked/third-party 403s, Pending staying Pending with tag changes, anonymous redirects to login, button visibility, delete requiring POST, and photo removal on delete; 88 tests pass, ruff clean.
- **Deviations:** None. Claude noted that blocking suspended users from editing belongs to Phase 13 and left it out; the user didn't ask to pull it forward. Faculty are refused delete (only owner or Admin, per the PRD).
- **Sideways:** The first draft of the edit view called `form.save_m2m()` without `save(commit=False)`; caught before running the tests and fixed. Also noticed that a ModelForm writes valid fields onto its instance even when the form fails, which would have made a failed edit preview an unsaved photo; the form now gets its own copy of the item.

## 2026-12-10 — Implemented Phase 6: reject with a reason, and notices

### Prompts
1. `/implement @prd/lost-and-found.md @plans/lost-and-found.md Implement phase 6`
2. Go ahead *(approved the three TDD behaviors: `Item.reject` rules, the reject endpoint's HTMX/plain-POST/blank-reason/403 responses, the unread notice count dropping to zero after viewing)*
3. Pass it *(approved the `Item.reject` RED tests)*
4. Move on
5. Pass it *(approved the reject-endpoint RED test, including the card coming back with an inline error on a blank HTMX reason)*
6. Move on
7. Pass it *(approved the unread-notice RED tests)*
8. Manual verification passed

### Summary
- **Outcome:** Added `accounts.Notice` (user, message, created, read) with a `notify(user, message)` helper, registered in the admin site. `Item.reject(reviewer, reason)` requires a non-blank reason (`ValueError`), reuses `_check_reviewer` (Faculty/Admin only, no self-review, Pending only), deletes the item and sends the owner a notice with the title and reason. `Item.delete()` now removes the photo file, ready for Phase 7. The review card moved into `items/_review_card.html` and gained a reason box and Reject button next to Approve. The `items:reject` view removes the card over HTMX (updating the pending count out of band), redirects with a message on a plain POST, and on a blank reason returns the card with an inline error (HTMX) or redirects with an error message. A context processor gives the sidebar a red unread-notice badge, shown only when the count is above zero. `/accounts/notices/` lists the user's notices, highlights the new ones on first view, and marks them read. 79 tests pass; three behaviors were built test-first, plus ordinary tests for the queue's reject form, the out-of-band count after rejecting, and GET being refused.
- **Deviations:** None from the recommended answers. Behavior 1 was split into three test functions instead of one, so a failure points at the exact rule; this was flagged at the RED step and approved. The endpoint's blank-reason design (return the card with an inline error rather than an error status) was flagged at its RED step and approved.
- **Sideways:** While extracting the review card, a scripted text replacement expected the wrong indentation. The assertion fired after the queue page had already been rewritten but before the card file was created, so the card template was then written directly and the tests confirmed nothing was lost. Known limits, left as is: deleting items in bulk through a queryset skips `Item.delete()` and leaves photo files behind (nothing in the app does that yet), and the view calls the model's private `_check_reviewer` for the blank-reason case.

## 2026-12-10 — Implemented Phase 5: approve to publish (review queue, public listing, detail page)

### Prompts
1. `/implement @prd/lost-and-found.md @plans/lost-and-found.md Implement phase 5`
2. Go ahead *(approved the three TDD behaviors: `Item.approve` rules, the approve endpoint's HTMX/plain-POST/403 responses, Pending posts never public)*
3. Pass it *(approved the `Item.approve` RED test)*
4. Move on
5. Pass it *(approved the approve-endpoint RED test)*
6. Move on
7. Pass it *(approved the public-visibility RED test, including the owner seeing their own Pending detail page)*
8. Yes, finish the rest of the phase
9. Manual verification has passed

### Summary
- **Outcome:** `Item.approve(reviewer)` turns Pending into Open and raises `TransitionNotAllowed` (a `PermissionDenied`, so views return 403) for Students, self-approval and non-Pending posts, through a shared `_check_reviewer` that Phase 6's reject can reuse. `User` gained `is_faculty_or_above` and `is_admin_role`, and `accounts/decorators.py` adds `faculty_required`. `ItemQuerySet` adds `public()` (everything but Pending), `visible_to(user)` (public plus own Pending) and `awaiting_review_by(reviewer)` (others' Pending, oldest first). The review queue at `/items/review/` shows full cards with an Approve form that posts through HTMX (the card is removed and the sidebar count updates out of band) and also works as a plain POST. The sidebar has a Faculty/Admin-only Moderation section with a pending count from a context processor. The placeholder home page became the public variant D photo-card grid, a detail page was added, and My posts titles link to it. 70 tests pass; three behaviors were built test-first, and ordinary tests cover queue access, ordering and card content, the out-of-band count, the sidebar, the card markup, the detail page and the My posts links.
- **Deviations:** None from the recommended answers. Two additions beyond the plan's wording, both flagged at their RED step and approved: the model method itself refuses Students (not only the view), and the owner can open their own Pending post's detail page while everyone else gets a 404. The listing doesn't filter Returned yet; the Active default is left to Phase 8. The project has no `django-htmx`, so HTMX requests are detected from the `HX-Request` header.
- **Sideways:** The first draft of the approve view used `request.htmx`, which only `django-htmx` provides; this was caught before running and replaced with a small `is_htmx` helper. The behavior-2 test first used a `lambda` with a lint suppression, which was replaced by a plain helper function before the test was shown. Known rough edge, left as is: if two reviewers approve the same card, the second click returns a 403 that htmx doesn't swap, so the card stays until the page is reloaded.

## 2026-12-10 — Implemented Phase 4: date and photo validation, photo cleanup

### Prompts
1. `/implement @prd/lost-and-found.md @plans/lost-and-found.md Implement phase 4`
2. Yes, go ahead with those three *(approved the three TDD behaviors: date boundaries, photo type and size limits, replacing a photo deletes the old file)*
3. Yes, make it pass *(approved the date-boundary RED test)*
4. Move on
5. Pass it *(approved the photo type/size RED tests)*
6. Move on
7. Pass it *(approved the photo-replacement RED test)*
8. manual verification passed

### Summary
- **Outcome:** Added `items/validators.py` with `validate_item_date` (no future dates, at most 365 days ago, using the server's local date) and `validate_item_photo` (JPEG, PNG, GIF or WebP by actual Pillow format, at most 5 MB, checked only on new uploads). Both are attached to the `Item` model fields (migrations `0004` and `0005`, which change no tables), so the Django admin site enforces them too. `Item.save()` deletes the old photo file when the photo is replaced or cleared, and leaves it alone when it is unchanged. The date input now carries `min`/`max` so the picker only offers allowed days. Tests use a new `media_root` fixture backed by a temporary folder, and `tests/helpers.py` gained `image_upload` and `item_post_data`, which replaced duplicated form data in `test_create.py`. 58 tests pass; three behaviors were built test-first, and guard tests cover unchanged and cleared photos, the year/month path, the error message on the create page, and the date picker bounds.
- **Deviations:** None from the recommended answers. Beyond the strict TDD cycles, the photo validator was hardened to turn a Pillow failure into a validation error when run outside a form, and the date picker `min`/`max` attributes were added for story 27. Deleting a whole item still leaves its photo file; that is planned for Phases 6 and 7.
- **Sideways:** The first draft of the photo-cleanup test imported `image_upload` from another test module, so it was moved into `tests/helpers.py`. A follow-up guard test imported a name that didn't exist and reached into `test_create.py`. It failed, was caught on the first run, and was fixed by sharing `item_post_data` from the helpers. Photo replacement was checked manually through the Django admin site, because the in-app edit form arrives in Phase 7.

## 2026-12-10 — Implemented Phase 3: create a post and see it Pending in My posts

### Prompts
1. `/implement @prd/lost-and-found.md @plans/lost-and-found.md Implement phase 3`
2. I approve *(approved the three TDD behaviors: the six initial tags exist in a fresh database, creating a post saves it Pending and owned by the poster, My posts lists only my posts with status badges)*
3. yes, make it pass *(approved the tag-seeding RED test)*
4. yes, move on to behavior 2
5. yes, make it pass *(approved the create-post RED test)*
6. yes, move on to behavior 3
7. yes, make it pass *(approved the My posts RED test)*
8. yes, finish the rest of the phase
9. 1 problem and 1 change. The problem is that when selecting whether you lost of found an item, there is a third (default) option that does nothing, please remove that. What I would change is the location option "Parking", I would change that to "Parking Lot".
10. Manual verification has passed.

### Summary
- **Outcome:** Added `items.Tag` and `items.Item` (type, title, description, fixed location choices, location details, date, optional year/month photo, status, owner, claim fields, timestamps, tags M2M) in migration `0001_initial`, and a `RunPython` data migration `0002_seed_initial_tags` for Electronics, Bags, Keys, Clothing, Wallet and Other. `ItemForm` (Lost/Found radios, date input, tag checkboxes with at least one required) backs a login-only Report an item page that saves the post as Pending with the server-set owner and redirects to a login-only My posts table with type and status badges (reusable `_type_badge.html` and `_status_badge.html`). The sidebar links to both pages, and Tag and Item are registered in the admin site. `tests/helpers.py` gained `make_item`. 40 tests pass; three were built test-first, including a test that a forged `status`/`owner` in the POST is ignored.
- **Deviations:** Items URLs are now namespaced (`items:`) as the plan specifies, so the `home` route moved to `config/urls.py`. The HTML date input from Phase 4 was added early to make the form usable; date and photo validation rules stay in Phase 4. After manual testing, the blank third Lost/Found radio option was removed and the Parking location label became "Parking Lot" (value unchanged, migration `0003_parking_lot_label`, PRD updated).
- **Sideways:** The first RED run for My posts raised a `KeyError` (no `items` in the context) rather than failing an assertion, so the stub view was given an empty list and re-run. One finishing test expected an escaped apostrophe in literal template text and was corrected. The blank radio option, Django's `---------` choice for a model field with no default, was missed until manual verification.

## 2026-12-10 — Implemented Phase 2: faculty invite codes

### Prompts
1. `/implement @prd/lost-and-found.md @plans/lost-and-found.md Implement phase 2`
2. Go ahead *(approved the three TDD behaviors: random default invite code, a valid code gives Faculty and marks the code used, an invalid or used code gives a form error and no account)*
3. Pass it *(approved the random-code RED test)*
4. Yes, go ahead *(move on to the valid-code cycle)*
5. Pass it *(approved the valid-code RED test)*
6. Yes, go ahead *(move on to the invalid/used-code cycle)*
7. Pass it *(approved the invalid/used-code RED test)*
8. Yes, go ahead *(finish the rest of the phase: InviteCode admin and the signup field)*
9. Manual verification has passed

### Summary
- **Outcome:** Added the `accounts.InviteCode` model (a random `secrets.token_urlsafe` default code, `created_by`, `created_at`, `used_by`, `used_at`) and migration `0002_invitecode`. The InviteCode admin generates a code on Save, sets `created_by` to the current admin, keeps every field read-only, and lists code, creator and who used it and when, with a used/unused filter and search. `SignupForm` gained an optional `invite_code` field. Blank gives Student, a valid unused code gives Faculty and marks the code used inside a transaction, and an invalid or already-used code gives its own field error with no account created. 20 tests pass; three were built test-first, plus an admin smoke test.
- **Deviations:** None. Recommendations were accepted as proposed.
- **Sideways:** The first RED run of the random-code test failed with an IntegrityError (two empty codes hitting the unique constraint) rather than an assertion, so the test was reordered to assert on the first code before creating the second. The unapplied `0002` migration was regenerated after the default was added. `ruff format` also touched two unrelated `items` stub files, and those changes were reverted to keep the commit focused. A known limitation was flagged: two near-simultaneous signups with the same code could both pass validation. This was not guarded against, because of SQLite and the demo scope.

## 2026-12-10 — Implemented Phase 1: project skeleton, custom User, Student auth

### Prompts
1. `/implement @prd/lost-and-found.md @plans/lost-and-found.md Implement phase 1`
2. Yes, go ahead with all three *(approved the three TDD behaviors: signup creates a Student and rejects a duplicate email, `createsuperuser` yields an Admin, `is_suspended` only when `suspended_until` is in the future)*
3. Pass it *(approved the `is_suspended` RED test)*
4. Yes, go ahead *(move on to the `createsuperuser` cycle)*
5. Pass it *(approved the `createsuperuser` RED test)*
6. Yes, go ahead *(move on to the signup cycle)*
7. Pass it *(approved the signup RED test)*
8. Yes, go ahead *(finish the rest of the phase, including a case-insensitive email check)*
9. Manual verification has passed

### Summary
- **Outcome:** Django 6.1 project (`config/`) with `accounts` and `items` apps, set up in a uv `.venv` with a pinned `requirements.txt`, pytest-django and ruff configured in `pyproject.toml`. Custom `accounts.User` (role, unique required email, `suspended_until`, `is_suspended`) and `CustomUserManager` whose `create_superuser` sets role Admin, all in the initial migration. Signup (Student, logs in on success), Django's built-in login/logout, User registered in the admin site, a variant-D dark sidebar base layout with member-only links (placeholders for now) and the HTMX CSRF header on `<body>`, a placeholder Browse page. Shared `tests/helpers.py` (`make_user`, `make_suspended_user`) and role / logged-in client fixtures in `conftest.py`. 15 tests pass; three were built test-first.
- **Deviations:** None from recommendations. I added a case-insensitive duplicate email check beyond the PRD's wording, after flagging the gap and getting approval. The question of committing to a separate phase branch went unanswered, so the work was committed on `planning`.
- **Sideways:** The initial migration was generated before the custom manager existed, so it was deleted and regenerated (nothing had been applied yet). The first smoke-test curl output was garbled by Git Bash path conversion, but the status codes were correct.

## 2026-12-10 — Broke the PRD into a 14-phase implementation plan

### Prompts
1. `/prd-to-plan @prd/lost-and-found.md`
2. All looks good *(approved the proposed 14-phase breakdown as-is)*
3. Update prompts.md

### Summary
- **Outcome:** Wrote `plans/lost-and-found.md`. Its header records the architectural decisions: the `accounts` and `items` apps, namespaced URLs with integer item pks, the models and their relationships, the custom User created before the first migration, rules kept in model methods, and the three actions suspension blocks. The plan has 14 vertical-slice phases, each with acceptance criteria: skeleton and auth, invite codes, create post, date and photo validation, approve and public listing, reject and notices, edit and delete, search and filters, sort and pagination, claiming, cancel/release/returned, reports, suspension enforcement, and the demo seed command. No code written or committed yet.
- **Deviations:** None. I asked whether the granularity was right, whether listing phases 8 and 9 should merge, and whether suspension enforcement should move earlier. The user kept the breakdown unchanged, so enforcement stays in Phase 13.
- **Sideways:** Nothing went wrong.

    ## 2026-12-09 — Grilled the project plan, built two prototypes, wrote the PRD

### Prompts
1. `/grill-me @project-idea.md`
2. A *(Q1: custom User model with `role` + suspension flag)*
3. B, suspended accounts should still be able to claim *(Q2: what suspended users can do)*
4. A *(Q3: single `status` field, rejected = deleted)*
5. A *(Q4: no CLOSED status)*
6. A *(Q5: edit only while Pending/Open; claimed/returned locked)*
7. B *(Q6: poster/Admin can release a claim back to Open)*
8. `/prototype` *(no arguments)*
9. A *(Q7: `claimed_by` / `claimed_at` fields on Item)*
10. A *(Q8: no self-approval)*
11. A, Change the Claim to I found for lost posts *(Q9: posters can't claim own post)*
12. A *(Q10: claimant can cancel own claim)*
13. A *(Q11: suspended posters can still release / mark Returned)*
14. A *(Q12: `InviteCode` model generated in /admin)*
15. B *(Q13: custom manager so `createsuperuser` sets role=ADMIN)*
16. A *(Q14: suspension leaves existing posts alone)*
17. C *(Q15: timed suspensions)*
18. A *(Q16: fixed duration menu incl. Permanent)*
19. B *(Q17: in-app "Lift suspension" button)*
20. A *(Q18: can report anyone except self and Admins)*
21. A *(Q19: one pending report per reporter/target; one decision resolves all)*
22. A *(Q20: fixed location choices + optional details)*
23. A *(Q21: no future dates, max 365 days back)*
24. A *(Q22: fixed seeded tags, at least one required)*
25. A *(Q23: photos ≤ 5 MB, image types only, old files cleaned up)*
26. A *(Q24: listing defaults to Active = Open + Claimed)*
27. `/prototype` *(asked which decision: chose "Listing page look (UI)"; asked CSS stack: chose Bootstrap 5)*
28. I like A's photocards, but I also like B's search bar and sidebar.
29. I confirm style D
30. A *(Q25: one GET form + one view + `hx-push-url`)*
31. A *(Q26: tag filter matches ANY tag, with `.distinct()`)*
32. C *(Q27: claim note + emails visible to poster and claimant only)*
33. A *(Q28: username login, unique required email)*
34. A *(Q29: rejection deletes post + `Notice` with required reason)*
35. A *(Q30: HTMX inline review queue; report queue uses same pattern)*
36. A *(Q31: pytest fixtures + `conftest.py` helpers, `seed_demo` command)*
37. A *(Q32: two apps, `accounts` and `items`)*
38. `/to-prd`
39. Update prompts.md

### Summary
- **Outcome:** Worked through 32 design questions about `project-idea.md`, one at a time. Built two throwaway prototypes: `prototypes/item-lifecycle.html` (a clickable state model for the item and claim rules, updated after each grey-area decision) and `prototypes/listing-page.html` (Bootstrap 5 listing-page variants A–C, plus combined variant D, which was chosen as the project's visual style). Wrote `prd/lost-and-found.md` with 77 user stories and all implementation decisions. No Django code yet, and nothing committed.
- **Deviations:** Overrode recommendations on Q2 (kept "read-only" suspension but allowed claiming), Q15 (chose timed suspensions instead of unsuspend via /admin), Q17 (chose an in-app Lift suspension button instead of /admin), and Q27 (chose claim note + emails instead of emails only). Q9 added a request to label the claim button "I found this" on Lost posts. On the listing page, combined A's photo cards with B's sidebar and toolbar (new variant D) instead of picking a single variant. The lifecycle prototype surfaced four rules the plan didn't cover (self-approval, self-claim, claimant cancel, suspended poster hand-off); each became its own question (Q8–Q11).
- **Sideways:** The first `/prototype` was called with no arguments. Claude picked the logic branch from context instead of asking which decision it should answer, as the skill says to; the second time it asked. After "I confirm style D," Question 25 was still unanswered and had to be asked again. Prototypes were checked only by a JavaScript syntax check and scripted logic runs, not opened in a browser by Claude, so the visual check was left to the user.

