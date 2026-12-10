# Lost and Found Application – Final Project

## 1. Objective

Build a campus Lost and Found web application that helps students and faculty recover misplaced items (laptops, wallets, keys, umbrellas, etc.). Users can report lost or found items, attach photos and category tags, search and browse listings, and claim items. Faculty moderate new posts; administrators handle account reports and role management. The system prioritizes simple, reliable coordination of “what, when, and where” items are lost or found while enforcing approval workflows and basic safety controls.

## 2. Technology Requirements

1. Python + Django - Use the stack taught in class this semester 
2. SQLite - Default Django database for development 
3. Django Templates + HTMX - Search, filter, and sort without full page refreshes 
4. pytest + Django test tools - Follow TDD; automated checks that blocked accounts cannot post 
5. Django’s built-in auth system - Login required before any create/edit/delete action 
6. Django `ImageField`/media handling - Users attach photos of lost/found items 
7. Github - Record meaningful commits; keep `PROMPTS.md` updated 

**Key technical constraints**
- Three role tiers: Student, Faculty, Admin (implemented with Django groups or custom user flags).
- Posts require faculty approval before becoming publicly visible.
- Editing an already-approved post returns it to the pending-review state.
- Invalid dates (e.g., 13/32/2195) are rejected by form validation.
- Blocked / suspended accounts are prevented from creating posts (enforced by automated tests).

## 3. Business Requirements

### 3.1 User Roles & Permissions


1. **Student** - Create Lost / Found posts, edit/delete own posts, upload photos, apply category tags, report other accounts, claim items, mark own items as Returned 
2. **Faculty** - Everything a Student can do **plus** approve or reject pending posts 
3. **Admin** - Everything Faculty can do **plus** review reported accounts and approve/reject suspensions; create Faculty accounts via invite code; Admin account is seeded via management command / terminal 

- Anyone may register for a Student account.
- Faculty accounts require a one-time invitation code.
- Admin account is created through the Django shell / management command.
- The public site may be browsed without logging in; posting, claiming, editing, and reporting require authentication. Anonymous posting is not allowed.

### 3.2 Core Data Model

- **User** – linked to role (Student / Faculty / Admin). A user may create many Item posts (one-to-many).
- **Item** – represents a Lost or Found listing. Fields include:
  - Type (Lost / Found)
  - Title / short description
  - Detailed description
  - Location (where lost or found)
  - Date (validated)
  - Photo (optional image upload)
  - Status (see workflow below)
  - Owner (ForeignKey to User)
  - Approval state (Pending / Approved / Rejected)
- **Tag** – many-to-many relationship with Item.  
  Example tags: Electronics, Bags, Keys, Clothing, Wallet, Other.  
  Multiple items may share the same tag; an item may have multiple tags.
- **AccountReport** – reason text + reported user + reporter; reviewed by Admin.
- **Claim** (optional supporting model) – records who claimed an item and when.

### 3.3 Item Lifecycle & Claim Workflow

Recommended status values for an Item:

| Status | Meaning | Who can transition |
|--------|---------|--------------------|
| **Open** | Publicly visible and available | Default after Faculty approval |
| **Claimed** | Someone has asserted ownership / arranged pickup | Claimant or original poster |
| **Returned** | Item has been successfully returned to owner | Original poster (or Admin) |
| **Closed** | No longer active (optional final state) | Original poster or Admin |

**Transition rules (prototype these carefully):**
1. New post → **Pending** (Faculty must approve).
2. Faculty approves → status becomes **Open** and the post is publicly visible.
3. Faculty rejects → post is deleted (or moved to a rejected archive; current decision is delete).
4. Any authenticated user may initiate a **Claim** on an Open item.  
   - The claim moves the item to **Claimed**.  
   - The original poster is notified (simple in-app flag or status change is sufficient; full messaging is out of scope).
5. Original poster (or Admin) may mark a Claimed item as **Returned**.
6. Editing an already-approved post returns it to **Pending** for re-approval.
7. Only the original poster or an Admin may delete a post.

### 3.4 Search, Filter, Sort & Pagination

On the main listing page users must be able to:
- **Search** by free-text (title, description, location).
- **Filter** by:
  - Item type (Lost / Found)
  - Category tags (Electronics, Keys, etc.)
  - Location (Library, Cafeteria, Dorm, etc.)
  - Status (Open, Claimed, Returned)
- **Sort** by newest / oldest (and optionally by title or location).
- **Paginate** results so the page remains usable with many listings.

All of the above should work with HTMX (or equivalent) so the page does not fully reload.

### 3.5 Moderation & Safety

- Faculty review queue for pending posts.
- Students may report other accounts (reason required).
- Admin sees a list of reported accounts similar to the pending-post list and can approve or reject suspension.
- Suspended / blocked accounts cannot create new posts (enforced in code and covered by automated tests).

### 3.6 Out of Scope (explicitly deferred)

- Real-time messaging / notifications between users
- AI-based image similarity search
- GPS / live location tracking
- Complex multi-step dispute resolution beyond the Claim → Returned flow

---

## 4. Open Questions Resolved (from proposal feedback)

| Question | Decision |
|----------|----------|
| Where do rejected posts go? | Deleted |
| How is an item declared “found” / returned? | Original poster uses a “Mark as Returned” action after a claim |
| How do users get roles? | Public signup → Student; invite code → Faculty; terminal / management command → Admin |
| What happens after an account is reported? | Admin reviews a pending-report list and can suspend or dismiss |

---

## 5. Success Criteria (Minimum Viable Product)

- [ ] Users can register, log in, and assume correct roles
- [ ] Students can create Lost / Found posts with photo + multiple tags
- [ ] Faculty can approve / reject posts
- [ ] Public listing supports search + filter + sort + pagination
- [ ] Claim workflow moves items Open → Claimed → Returned
- [ ] Account reporting and Admin suspension work
- [ ] Blocked accounts cannot post (automated test)
- [ ] TDD practiced; meaningful git history and updated `PROMPTS.md`