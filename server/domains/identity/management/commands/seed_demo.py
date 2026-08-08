from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from domains.identity import operations as identity
from domains.identity.models import Organization, OrgMember, OrgRole, User
from domains.tasks import operations as tasks
from domains.tasks.models import Task
from domains.workspaces import operations as workspaces
from domains.workspaces.queries import states_of

PASSWORD = "password_123"
ORG_NAME = "Acme"

# The owner first, then everybody who gets invited in behind them.
PEOPLE = [
    ("ben@acme.test", "Ben Carter", OrgRole.OWNER),
    ("kate@acme.test", "Kate Ellis", OrgRole.ADMIN),
    ("sam@acme.test", "Sam Hughes", OrgRole.MEMBER),
    ("anna@acme.test", "Anna Reid", OrgRole.MEMBER),
    ("joe@acme.test", "Joe Marsh", OrgRole.GUEST),
]

WORKSPACES = [
    ("Engineering", "ENG", "Everything we build and ship"),
    ("Marketing", "MKT", "The site, the emails and the launch"),
    ("Support", "SUP", "What comes in from customers"),
]

# (title, nesting depth, state, who has it, days until it is due, description).
# Depth is relative to the line above, so this reads the way the tree looks.
# Descriptions are markdown, and plenty of tasks have none, the way they do in
# a real board.
ENGINEERING = [
    (
        "Move billing onto the new provider",
        0,
        "In progress",
        "kate",
        21,
        """The current contract ends in December and they will not renew monthly.

**Cannot slip.** Anything unfinished by the 15th gets cut rather than rushed.

- [x] Contract signed
- [ ] Data moved
- [ ] Live keys swapped
""",
    ),
    (
        "Work out what the old provider actually stores",
        1,
        "Done",
        "sam",
        3,
        """Their export is not the same shape as their API, which we found out the
hard way.

Three things are only in the export: `trial_end`, the original coupon, and
anything to do with tax IDs.
""",
    ),
    (
        "Write the migration script",
        1,
        "In progress",
        "sam",
        10,
        """Idempotent, so a half finished run can just be run again.

Keeps a `legacy_id` on everything it writes, which is what makes it safe to
run twice and what we would reconcile against afterwards.
""",
    ),
    (
        "Handle part paid invoices",
        2,
        "Done",
        "sam",
        6,
        "Fourteen of them. Moved as two records: what was paid, and what is left.",
    ),
    (
        "Handle refunds issued before the switch",
        2,
        "In progress",
        "sam",
        8,
        """A refund on the old provider against a charge that now lives on the new
one has nothing to attach itself to.

Leaving them where they are and reconciling by hand at the end of the quarter.
There are eleven.
""",
    ),
    (
        "Decide what happens to dunning emails mid migration",
        2,
        "Backlog",
        "kate",
        9,
        "Two systems both think they should chase. Turn theirs off the night before.",
    ),
    (
        "Run it against a copy of production",
        1,
        "Backlog",
        "anna",
        14,
        "Restore last night's snapshot, run it end to end, and diff the totals.",
    ),
    (
        "Switch the live keys over",
        1,
        "Blocked",
        "kate",
        20,
        """> Blocked until the copy of production run comes back clean.

Twenty minutes of downtime, out of hours, and the old keys stay valid for a
week in case we have to go back.
""",
    ),
    (
        "Write the rollback steps down before the window",
        2,
        "Backlog",
        "kate",
        19,
        "Nobody should be working this out at two in the morning.",
    ),
    (
        "Search is slow once a workspace passes 10k tasks",
        0,
        "In progress",
        "anna",
        7,
        """Two seconds on the biggest account, and it is all in one query.

| Tasks | Time |
|---|---|
| 1k | 40ms |
| 10k | 900ms |
| 40k | 2.2s |
""",
    ),
    (
        "Add the trigram index",
        1,
        "Done",
        "anna",
        2,
        "`pg_trgm` on title and description. Took the 40k case to about 60ms.",
    ),
    (
        "Stop loading every subtask on the list view",
        1,
        "In progress",
        "anna",
        5,
        "The counts are already on the parent row. Nothing needs the children.",
    ),
    (
        "Page the task list",
        1,
        "Backlog",
        "sam",
        6,
        "By branch, so a subtask never lands on a different page from its parent.",
    ),
    (
        "Sign in fails on Safari 16",
        0,
        "Backlog",
        "sam",
        4,
        """Two reports, both on an iPad.

The session cookie is set and then not sent back on the next request. Suspect
`SameSite` and the redirect, but I have not reproduced it yet.
""",
    ),
    ("Borrow an old iPad from support", 1, "Backlog", "sam", 2, ""),
    (
        "Upgrade Django to 5.2",
        0,
        "Done",
        "kate",
        None,
        "Went cleanly. One deprecation in the workflow tests, fixed in passing.",
    ),
    (
        "Turn on the staging deploy from main",
        0,
        "In progress",
        "anna",
        6,
        "Same image as production, pointed at a scratch database.",
    ),
    (
        "Cache the workspace member list",
        0,
        "Backlog",
        "anna",
        25,
        "Read on every task row render. It changes about once a month.",
    ),
    ("Alert when the queue backs up", 0, "Backlog", "kate", 30, ""),
    (
        "Drop the old export endpoint",
        0,
        "Cancelled",
        None,
        None,
        "Two accounts still call it nightly. Leaving it until they have moved.",
    ),
    (
        "Rotate the signing key",
        0,
        "Done",
        "kate",
        None,
        "Done during the maintenance window. Old key valid for another fortnight.",
    ),
    (
        "Write up how releases work",
        0,
        "Backlog",
        "sam",
        40,
        "Currently in Kate's head, which is fine until she is on holiday.",
    ),
]

MARKETING = [
    (
        "Launch the new pricing page",
        0,
        "In progress",
        "joe",
        12,
        """Three tiers instead of five. The middle one is the one we want people on,
so it needs to be the obvious choice rather than the one in the middle.
""",
    ),
    (
        "Write the copy",
        1,
        "Done",
        "joe",
        4,
        "Second draft is in the doc. Shorter, and it stopped saying *seamless*.",
    ),
    (
        "Get the comparison table signed off",
        1,
        "Blocked",
        "kate",
        9,
        """> Waiting on legal.

Naming competitors in a feature table needs sign off, and everything we claim
about them has to be true on the day we publish it.
""",
    ),
    (
        "Build it",
        1,
        "Backlog",
        "anna",
        11,
        "Static page. The only moving part is the monthly and yearly toggle.",
    ),
    ("Redirect the old pricing URLs", 2, "Backlog", "anna", 11, ""),
    (
        "Take new screenshots",
        1,
        "In progress",
        "joe",
        8,
        "The current ones still show the old sidebar.",
    ),
    (
        "Quarterly newsletter",
        0,
        "Backlog",
        "joe",
        30,
        "Billing migration, faster search, and the pricing change if it has landed.",
    ),
    ("Pull the numbers for last quarter", 1, "Backlog", "joe", 26, ""),
    (
        "Rewrite the onboarding emails",
        0,
        "In progress",
        "joe",
        18,
        """Five emails over two weeks, currently all sent on day one.

1. What to do first
2. Invite the team
3. The bit people miss
4. A real example
5. Anything we can help with
""",
    ),
    ("Draft the five subjects", 1, "Done", "joe", 6, ""),
    (
        "Set the sending schedule up",
        1,
        "Backlog",
        "anna",
        16,
        "Two weeks, skipping weekends, and it stops the moment somebody replies.",
    ),
    (
        "Refresh the case study with Northbrook",
        0,
        "Backlog",
        "joe",
        45,
        "They have doubled their team since we wrote it. Ask before republishing.",
    ),
    (
        "Sort out the broken links in the docs",
        0,
        "Done",
        "anna",
        None,
        "Eleven of them, all pointing at pages we renamed in the spring.",
    ),
    (
        "Book the conference stand",
        0,
        "Cancelled",
        None,
        None,
        "Nine thousand for two days. Not this year.",
    ),
]

SUPPORT = [
    (
        "Invoices are being sent twice to a few accounts",
        0,
        "In progress",
        "sam",
        3,
        """Six accounts so far, all on annual billing.

Confirmed it is the retry, not the customers. Nobody has been charged twice,
but two people have already asked whether they have.
""",
    ),
    (
        "Reply to everybody who reported it",
        1,
        "Done",
        "kate",
        1,
        "Same message to all six, saying what happened and that no money moved.",
    ),
    ("Stop the retry sending a second copy", 1, "In progress", "sam", 3, ""),
    (
        "Check whether anybody was actually charged twice",
        1,
        "Done",
        "sam",
        2,
        "Nobody was. The charge is idempotent, only the email was not.",
    ),
    (
        "Export is timing out for Northbrook",
        0,
        "Blocked",
        "anna",
        5,
        "> Waiting on them to confirm how far back they need it to go.",
    ),
    (
        "Write the refund policy down somewhere",
        0,
        "Backlog",
        "kate",
        20,
        "Answered three different ways this month, all of them reasonable.",
    ),
    (
        "Customer wants their data deleted",
        0,
        "In progress",
        "kate",
        4,
        "Thirty days by law. Confirm in writing once it is done.",
    ),
    (
        "Work out what deletion actually means for shared tasks",
        1,
        "Backlog",
        "sam",
        4,
        "Their comments sit on work their team still owns. Anonymise, not remove.",
    ),
    (
        "Two people cannot find the invite email",
        0,
        "In progress",
        "joe",
        None,
        "Both in spam. Worth checking our sending record.",
    ),
    ("Set up SPF and DKIM properly", 1, "Backlog", "anna", 15, ""),
    (
        "Weekly summary of what came in",
        0,
        "Backlog",
        "joe",
        7,
        "Ten minutes on a Friday. Mostly to spot the same thing appearing twice.",
    ),
    (
        "Someone asked for a dark theme",
        0,
        "Backlog",
        None,
        None,
        "Fourth request this quarter. Logging it rather than promising it.",
    ),
    (
        "Answer the security questionnaire from Halden",
        0,
        "In progress",
        "kate",
        6,
        "Forty questions. Most of it is the same as the last one.",
    ),
    (
        "Tidy up the saved replies",
        0,
        "Cancelled",
        None,
        None,
        "Half of them are out of date. Starting again is less work than editing.",
    ),
]


class Command(BaseCommand):
    help = "Load a demo organisation with people and workspaces."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete the demo organisation and its people first.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["reset"]:
            self.wipe()

        owner_email, owner_name, _ = PEOPLE[0]
        if User.objects.filter(email=owner_email).exists():
            self.stdout.write("Demo data is already loaded. Pass --reset to rebuild it.")
            return

        owner = identity.register(
            email=owner_email, password=PASSWORD, display_name=owner_name, org_name=ORG_NAME
        )

        for email, name, role in PEOPLE[1:]:
            user = User.objects.create_user(email=email, password=PASSWORD, display_name=name)
            # Going in through a real invite rather than creating the row keeps
            # the seed honest about how somebody actually joins.
            invite = identity.issue_invite(actor=owner, role=OrgRole.MEMBER, email=email)
            member = identity.redeem_invite(user=user, raw_code=invite.code)
            if role != OrgRole.MEMBER:
                identity.change_role(actor=owner, member=member, role=role)

        people = {
            member.user.email.split("@")[0]: member
            for member in OrgMember.objects.filter(org=owner.org).select_related("user")
        }

        built = {}
        for name, key, description in WORKSPACES:
            built[key] = workspaces.create(
                actor=owner, name=name, key=key, description=description
            )

        self.load_tasks(owner, built["ENG"], ENGINEERING, people)
        self.load_tasks(owner, built["MKT"], MARKETING, people)
        self.load_tasks(owner, built["SUP"], SUPPORT, people)

        self.report(owner.org)

    def load_tasks(self, owner, workspace, rows, people) -> None:
        """Build one tree, top down.

        Children are created before their parent is moved anywhere, because a
        parent cannot be finished while anything inside it is still open. The
        seed has to obey that like everything else does.
        """
        states = {state.name: state for state in states_of(workspace)}
        today = timezone.localdate()
        # The most recent task at each depth, so the next deeper row knows where
        # it belongs.
        latest = {}
        pending = []

        for title, depth, state_name, who, due_in, description in rows:
            task = tasks.create(
                actor=owner,
                workspace=workspace,
                title=title,
                description=description.strip(),
                parent=latest.get(depth - 1) if depth else None,
                assignee=people.get(who),
                # Fixtures, not news. Nobody wants nineteen emails from a reset.
                notify=False,
                priority=2 if depth else 1,
                due_date=today + timedelta(days=due_in) if due_in else None,
            )
            latest[depth] = task
            pending.append((task, state_name))

        # Deepest first, so a parent is only asked to close once its children
        # already have.
        for task, state_name in sorted(pending, key=lambda row: -row[0].depth):
            if state_name == "Backlog":
                continue
            task.refresh_from_db()
            if state_name != "In progress":
                task = tasks.move_to_state(actor=owner, task=task, state=states["In progress"])
            tasks.move_to_state(actor=owner, task=task, state=states[state_name])

    def wipe(self) -> None:
        """Remove every trace of a previous run.

        All of them, not the first one found. Two organisations can share a
        name, and a half cleared seed is worse than no seed.
        """
        # Unwound in dependency order, because several of these foreign keys are
        # PROTECT on purpose: a task holds its state open, a state holds its
        # workspace, and an organisation holds the person who founded it.
        orgs = list(Organization.objects.filter(name=ORG_NAME))
        if orgs:
            here = Task.objects.filter(workspace__org__in=orgs)
            # Cutting the parent links first means the tree can go in one
            # statement instead of level by level from the leaves up.
            here.update(parent=None)
            here.delete()

            for org in orgs:
                org.delete()

        User.objects.filter(email__in=[email for email, _, _ in PEOPLE]).delete()

    def report(self, org: Organization) -> None:
        self.stdout.write(self.style.SUCCESS(f"Loaded {org.name} at /{org.slug}"))
        self.stdout.write("")
        for member in OrgMember.objects.filter(org=org).select_related("user"):
            self.stdout.write(f"  {member.user.email:<32} {member.role}")
        self.stdout.write("")
        self.stdout.write(f"  Every one of them signs in with {PASSWORD}")
        self.stdout.write("")
        for workspace in org.workspaces.all():
            count = workspace.tasks.filter(deleted_at__isnull=True).count()
            self.stdout.write(f"  {workspace.key:<6} {workspace.name:<14} {count} tasks")
