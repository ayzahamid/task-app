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

PASSWORD = "acme-demo-2026"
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
]

# (title, nesting depth, state, who has it, days until it is due). Depth is
# relative to the line above, so this reads the way the tree looks.
ENGINEERING = [
    ("Move billing onto the new provider", 0, "In progress", "kate", 21),
    ("Work out what the old provider actually stores", 1, "Done", "sam", 3),
    ("Write the migration script", 1, "In progress", "sam", 10),
    ("Handle part paid invoices", 2, "Done", "sam", 6),
    ("Handle refunds issued before the switch", 2, "In progress", "sam", 8),
    ("Run it against a copy of production", 1, "Backlog", "anna", 14),
    ("Switch the live keys over", 1, "Blocked", "kate", 20),
    ("Search is slow once a workspace passes 10k tasks", 0, "In progress", "anna", 7),
    ("Add the trigram index", 1, "Done", "anna", 2),
    ("Stop loading every subtask on the list view", 1, "In progress", "anna", 5),
    ("Sign in fails on Safari 16", 0, "Backlog", "sam", 4),
    ("Upgrade Django to 5.2", 0, "Done", "kate", None),
    ("Drop the old export endpoint", 0, "Cancelled", None, None),
]

MARKETING = [
    ("Launch the new pricing page", 0, "In progress", "joe", 12),
    ("Write the copy", 1, "Done", "joe", 4),
    ("Get the comparison table signed off", 1, "Blocked", "kate", 9),
    ("Build it", 1, "Backlog", "anna", 11),
    ("Quarterly newsletter", 0, "Backlog", "joe", 30),
    ("Rewrite the onboarding emails", 0, "In progress", "joe", 18),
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

        for title, depth, state_name, who, due_in in rows:
            task = tasks.create(
                actor=owner,
                workspace=workspace,
                title=title,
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
