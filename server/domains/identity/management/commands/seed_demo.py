from django.core.management.base import BaseCommand
from django.db import transaction

from domains.identity import operations as identity
from domains.identity.models import Organization, OrgMember, OrgRole, User
from domains.workspaces import operations as workspaces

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

        for name, key, description in WORKSPACES:
            workspaces.create(actor=owner, name=name, key=key, description=description)

        self.report(owner.org)

    def wipe(self) -> None:
        org = Organization.objects.filter(name=ORG_NAME).first()
        if org is None:
            return

        User.objects.filter(email__in=[email for email, _, _ in PEOPLE]).delete()
        org.delete()

    def report(self, org: Organization) -> None:
        self.stdout.write(self.style.SUCCESS(f"Loaded {org.name} at /{org.slug}"))
        self.stdout.write("")
        for member in OrgMember.objects.filter(org=org).select_related("user"):
            self.stdout.write(f"  {member.user.email:<32} {member.role}")
        self.stdout.write("")
        self.stdout.write(f"  Every one of them signs in with {PASSWORD}")
