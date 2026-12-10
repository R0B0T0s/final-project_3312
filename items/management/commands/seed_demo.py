"""Fill the site with realistic demo users, posts, claims, reports and notices.

Usage: python manage.py seed_demo

Every status is reached through the real model methods (approve, claim, mark_returned,
reject, suspend, ...), so the notices and report outcomes look exactly like real use.
"""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import AccountReport, InviteCode, SuspensionDuration, User
from items.models import Item
from tests.helpers import image_upload, make_item, make_user

DEMO_PASSWORD = "demo-pass-123!"

S, F, A = User.Role.STUDENT, User.Role.FACULTY, User.Role.ADMIN
L, Fd = Item.Type.LOST, Item.Type.FOUND
Loc = Item.Location
St = Item.Status

# username, role, first name, last name
USERS = [
    ("demo_admin", A, "Dana", "Admin"),
    ("prof_rivera", F, "Elena", "Rivera"),
    ("prof_chen", F, "Marcus", "Chen"),
    ("jordan", S, "Jordan", "Lee"),
    ("maya", S, "Maya", "Patel"),
    ("sam", S, "Sam", "Okafor"),
    ("priya", S, "Priya", "Shah"),
    ("casey", S, "Casey", "Morgan"),  # gets reported and suspended
]

# owner, type, title, description, location, details, days ago, tags, status,
# claimant (for Claimed/Returned), photo colour (or None)
# fmt: off
ITEMS = [
    ("jordan", Fd, "Black Dell laptop", "Dell Latitude in a grey sleeve, sticker of a mountain "
     "on the lid. Left on a study carrel.", Loc.LIBRARY, "2nd floor quiet study", 1,
     ["Electronics", "Bags"], St.OPEN, None, "#2b2d42"),
    ("maya", L, "Brown leather wallet", "Bifold wallet with my student ID and a bus pass. "
     "Probably fell out of my jacket.", Loc.CAFETERIA, "Near the salad bar", 2,
     ["Wallet"], St.OPEN, None, "#8d5524"),
    ("sam", Fd, "Car keys with red lanyard", "Toyota key fob plus two silver keys on a red "
     "college lanyard.", Loc.PARKING, "Lot C, row 4", 3, ["Keys"], St.CLAIMED, "priya",
     "#c1121f"),
    ("priya", L, "Navy North Face jacket", "Women's medium, navy blue, gloves in the left "
     "pocket.", Loc.GYM, "Locker room benches", 5, ["Clothing"], St.OPEN, None, "#1d3557"),
    ("prof_rivera", Fd, "AirPods Pro case", "White AirPods Pro charging case, no earbuds "
     "inside. Found after the 10am lecture.", Loc.CLASSROOM_BUILDING, "Room 214", 2,
     ["Electronics"], St.OPEN, None, "#adb5bd"),
    ("jordan", L, "Green Hydro Flask", "32 oz forest green bottle with a dent near the base "
     "and a national parks sticker.", Loc.STUDENT_CENTER, "Lounge by the TVs", 6,
     ["Other"], St.RETURNED, "maya", "#2d6a4f"),
    ("maya", Fd, "Gray Jansport backpack", "Contains a calculus textbook and a pencil case. "
     "Turned in at the front desk.", Loc.LIBRARY, "Front desk", 4, ["Bags"], St.CLAIMED,
     "sam", "#6c757d"),
    ("sam", L, "Dorm key on blue ring", "Single brass key with a blue plastic ring tag "
     "marked 'B-112'.", Loc.DORMS, "Between Hall B and the mailroom", 1, ["Keys"],
     St.OPEN, None, None),
    ("prof_chen", L, "TI-84 graphing calculator", "Black TI-84 Plus CE, initials M.C. "
     "engraved on the back.", Loc.CLASSROOM_BUILDING, "Lecture hall 101", 8,
     ["Electronics"], St.OPEN, None, "#212529"),
    ("priya", Fd, "Red umbrella", "Compact red umbrella with a wooden handle.",
     Loc.STUDENT_CENTER, "Main entrance stand", 10, ["Other"], St.RETURNED, "jordan",
     "#e63946"),
    ("jordan", Fd, "Student ID card", "ID card for a student named 'A. Nguyen'. Found on "
     "the floor by the registers.", Loc.CAFETERIA, "", 3, ["Wallet", "Other"], St.OPEN,
     None, None),
    ("casey", Fd, "Wireless mouse", "Logitech wireless mouse, black, no USB receiver.",
     Loc.LIBRARY, "Computer lab", 7, ["Electronics"], St.OPEN, None, None),
    ("maya", L, "Silver hoop earrings", "Small pair in a clear plastic bag.", Loc.GYM,
     "Yoga studio", 12, ["Other"], St.OPEN, None, None),
    ("sam", Fd, "Black hoodie", "Plain black hoodie, size L, college logo on the chest.",
     Loc.CLASSROOM_BUILDING, "Room 108", 4, ["Clothing"], St.OPEN, None, "#000000"),
    ("prof_rivera", L, "Reading glasses", "Tortoiseshell frames in a blue hard case.",
     Loc.LIBRARY, "Faculty reading room", 9, ["Other"], St.CLAIMED, "jordan", "#457b9d"),
    ("priya", Fd, "Phone charger", "USB-C charger brick and white cable.", Loc.CAFETERIA,
     "Outlet by the windows", 2, ["Electronics"], St.OPEN, None, None),
    ("jordan", L, "Blue Nike gym bag", "Duffel with running shoes and a towel inside.",
     Loc.GYM, "Basketball court", 20, ["Bags", "Clothing"], St.RETURNED, "sam", "#0077b6"),
    ("maya", Fd, "Keychain with 3 keys", "Silver ring with three keys and a tiny rubber "
     "duck.", Loc.PARKING, "Lot A pay station", 0, ["Keys"], St.PENDING, None, "#ffb703"),
    ("sam", L, "Samsung Galaxy phone", "Galaxy S23 in a clear case with a photo of a dog "
     "behind it.", Loc.DORMS, "Hall A laundry room", 0, ["Electronics"], St.PENDING, None,
     None),
    ("prof_chen", Fd, "Grey scarf", "Knitted grey wool scarf left on a chair.",
     Loc.STUDENT_CENTER, "Meeting room 3", 1, ["Clothing"], St.PENDING, None, None),
    ("casey", L, "Laptop charger", "65W Lenovo charger with a frayed cable.", Loc.OTHER,
     "Bus stop by the stadium", 2, ["Electronics"], St.PENDING, None, None),
]
# fmt: on

CLAIM_NOTES = {
    "priya": "It's my Toyota key, the lanyard is from orientation week. I can describe the "
    "other two keys.",
    "sam": "That's my backpack: there's a blue pencil case and my name is inside the cover "
    "of the calculus book.",
    "jordan": "I'm pretty sure this is it, I can describe it in detail when we meet.",
    "maya": "Mine has a Yosemite sticker under the dent. Happy to show a photo of it.",
}


class Command(BaseCommand):
    help = "Fill the database with demo users, posts, claims, reports and notices."

    def handle(self, *args, **options):
        if User.objects.filter(username=USERS[0][0]).exists():
            self.stdout.write("Demo data already exists, nothing to do.")
            return
        with transaction.atomic():
            users = self._create_users()
            self._create_items(users)
            self._create_rejected_post(users)
            self._create_reports_and_suspension(users)
            self._create_invite_codes(users)

        self.stdout.write(self.style.SUCCESS("Demo data created."))
        self.stdout.write(f"Log in as any of these users with the password {DEMO_PASSWORD!r}:")
        for username, role, *_ in USERS:
            note = " (suspended)" if username == "casey" else ""
            self.stdout.write(f"  {username:<12} {role.label}{note}")

    def _create_users(self):
        users = {}
        for username, role, first, last in USERS:
            users[username] = make_user(
                role,
                username=username,
                email=f"{username}@example.edu",
                password=DEMO_PASSWORD,
                first_name=first,
                last_name=last,
            )
        return users

    def _reviewer_for(self, owner, users):
        """Someone other than the owner who may approve their post."""
        return users["prof_chen"] if owner.username == "prof_rivera" else users["prof_rivera"]

    def _create_items(self, users):
        today = timezone.localdate()
        for (owner_name, type_, title, description, location, details, days_ago, tags,
             status, claimant_name, color) in ITEMS:  # fmt: skip
            owner = users[owner_name]
            photo = None
            if color:
                photo = image_upload(
                    "JPEG",
                    name=f"{title.lower().replace(' ', '-')}.jpg",
                    color=color,
                    dimensions=(480, 360),
                    label=title,
                )
            item = make_item(
                owner,
                status=St.PENDING,
                tags=tags,
                type=type_,
                title=title,
                description=description,
                location=location,
                location_details=details,
                date=today - timedelta(days=days_ago),
                **({"photo": photo} if photo else {}),
            )
            if status == St.PENDING:
                continue
            item.approve(self._reviewer_for(owner, users))
            if status in (St.CLAIMED, St.RETURNED):
                item.claim(users[claimant_name], CLAIM_NOTES[claimant_name])
            if status == St.RETURNED:
                item.mark_returned(owner)

    def _create_rejected_post(self, users):
        item = make_item(
            users["casey"],
            type=Fd,
            title="FREE iPhones!!! click here",
            description="Visit my site for free phones.",
            location=Loc.OTHER,
        )
        item.reject(users["prof_rivera"], "This is spam, not a lost or found item.")

    def _create_reports_and_suspension(self, users):
        AccountReport.file(users["jordan"], users["casey"], "Posted spam links to a fake site.")
        AccountReport.file(users["maya"], users["casey"], "Sent me rude messages about a claim.")
        users["casey"].suspend(users["demo_admin"], SuspensionDuration.SEVEN_DAYS)
        # A report still waiting in the admin's queue.
        AccountReport.file(
            users["priya"], users["sam"], "Claimed my item but never showed up to pick it up."
        )

    def _create_invite_codes(self, users):
        admin = users["demo_admin"]
        for faculty_name in ("prof_rivera", "prof_chen"):
            InviteCode.objects.create(
                created_by=admin, used_by=users[faculty_name], used_at=timezone.now()
            )
        InviteCode.objects.create(created_by=admin)
