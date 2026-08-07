from datetime import timedelta

import pytest
from django.utils import timezone

from conftest import PASSWORD
from domains.identity import operations as identity
from domains.identity.models import InviteCode, Organization, OrgMember, OrgRole
from shared.errors import Conflict, Invalid, NotAllowed, NotFound

pytestmark = pytest.mark.django_db


class TestRegister:
    def test_creates_a_person_an_organisation_and_their_ownership(self, make_org):
        member = make_org(email="ada@example.test", org_name="Acme")

        assert member.role == OrgRole.OWNER
        assert member.user.email == "ada@example.test"
        assert member.org.name == "Acme"
        assert member.org.slug == "acme"

    def test_rejects_an_address_already_in_use(self, make_org):
        make_org(email="ada@example.test")

        with pytest.raises(Conflict) as caught:
            make_org(email="ADA@example.test")

        assert caught.value.field == "email"

    def test_rejects_a_weak_password(self):
        with pytest.raises(Invalid) as caught:
            identity.register(
                email="ada@example.test", password="short", display_name="", org_name="Acme"
            )

        assert caught.value.field == "password"

    def test_rejects_something_that_is_not_an_address(self):
        with pytest.raises(Invalid) as caught:
            identity.register(
                email="not-an-address", password=PASSWORD, display_name="", org_name="Acme"
            )

        assert caught.value.field == "email"

    def test_nothing_is_left_behind_when_the_organisation_name_is_blank(self):
        with pytest.raises(Invalid):
            identity.register(
                email="ada@example.test", password=PASSWORD, display_name="", org_name="  "
            )

        assert not OrgMember.objects.exists()

    def test_two_organisations_with_one_name_get_different_slugs(self, make_org):
        first = make_org(email="ada@example.test", org_name="Acme")
        second = make_org(email="grace@example.test", org_name="Acme")

        assert first.org.slug == "acme"
        assert second.org.slug == "acme-2"


class TestSignIn:
    def test_returns_the_user(self, owner):
        assert identity.sign_in(email="ADA@example.test", password=PASSWORD) == owner.user

    def test_says_the_same_thing_whichever_half_is_wrong(self, owner):
        with pytest.raises(Invalid) as wrong_password:
            identity.sign_in(email="ada@example.test", password="not-the-password")
        with pytest.raises(Invalid) as no_such_person:
            identity.sign_in(email="nobody@example.test", password=PASSWORD)

        assert wrong_password.value.message == no_such_person.value.message


class TestInvites:
    def test_code_is_prefixed_with_the_organisation(self, owner):
        invite = identity.issue_invite(actor=owner)

        assert invite.code.startswith("ACME-")

    def test_only_an_admin_can_issue_one(self, owner, joiner):
        member = joiner()

        with pytest.raises(NotAllowed):
            identity.issue_invite(actor=member)

    def test_cannot_grant_ownership(self, owner):
        with pytest.raises(Invalid) as caught:
            identity.issue_invite(actor=owner, role=OrgRole.OWNER)

        assert caught.value.field == "role"

    def test_redeeming_adds_the_person_at_the_invited_role(self, owner, make_user):
        invite = identity.issue_invite(actor=owner, role=OrgRole.ADMIN)
        member = identity.redeem_invite(user=make_user(), raw_code=invite.code.lower())

        assert member.role == OrgRole.ADMIN
        assert member.org == owner.org
        invite.refresh_from_db()
        assert invite.use_count == 1

    def test_an_expired_code_is_refused(self, owner, make_user):
        invite = identity.issue_invite(actor=owner)
        InviteCode.objects.filter(pk=invite.pk).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )

        with pytest.raises(Conflict, match="expired"):
            identity.redeem_invite(user=make_user(), raw_code=invite.code)

    def test_a_revoked_code_is_refused(self, owner, make_user):
        invite = identity.revoke_invite(actor=owner, invite=identity.issue_invite(actor=owner))

        with pytest.raises(Conflict, match="revoked"):
            identity.redeem_invite(user=make_user(), raw_code=invite.code)

    def test_a_used_up_code_is_refused(self, owner, make_user):
        invite = identity.issue_invite(actor=owner, max_uses=1)
        identity.redeem_invite(user=make_user(email="grace@example.test"), raw_code=invite.code)

        with pytest.raises(Conflict, match="used up"):
            identity.redeem_invite(
                user=make_user(email="alan@example.test"), raw_code=invite.code
            )

    def test_an_unknown_code_is_not_found(self, make_user):
        with pytest.raises(NotFound):
            identity.redeem_invite(user=make_user(), raw_code="NOPE-ZZZZZZ")

    def test_joining_twice_is_refused(self, owner, joiner):
        member = joiner()
        invite = identity.issue_invite(actor=owner)

        with pytest.raises(Conflict, match="already a member"):
            identity.redeem_invite(user=member.user, raw_code=invite.code)

    def test_somebody_removed_earlier_comes_back_to_the_same_membership(self, owner, joiner):
        member = joiner()
        identity.deactivate_member(actor=owner, member=member)
        invite = identity.issue_invite(actor=owner)

        returned = identity.redeem_invite(user=member.user, raw_code=invite.code)

        assert returned.pk == member.pk
        assert returned.is_active


class TestRoles:
    def test_an_admin_can_promote_a_member(self, owner, joiner):
        member = joiner()

        assert (
            identity.change_role(actor=owner, member=member, role=OrgRole.ADMIN).role == "admin"
        )

    def test_an_admin_cannot_appoint_an_owner(self, owner, joiner):
        admin = joiner(email="grace@example.test", role=OrgRole.ADMIN)
        member = joiner(email="alan@example.test")

        with pytest.raises(NotAllowed, match="owner"):
            identity.change_role(actor=admin, member=member, role=OrgRole.OWNER)

    def test_an_admin_cannot_change_another_admin(self, owner, joiner):
        first = joiner(email="grace@example.test", role=OrgRole.ADMIN)
        second = joiner(email="alan@example.test", role=OrgRole.ADMIN)

        with pytest.raises(NotAllowed):
            identity.change_role(actor=first, member=second, role=OrgRole.MEMBER)

    def test_the_last_owner_cannot_step_down(self, owner):
        with pytest.raises(Conflict, match="at least one owner"):
            identity.change_role(actor=owner, member=owner, role=OrgRole.ADMIN)

    def test_the_last_owner_can_step_down_once_there_is_another(self, owner, joiner):
        second = joiner()
        identity.change_role(actor=owner, member=second, role=OrgRole.OWNER)

        assert (
            identity.change_role(actor=owner, member=owner, role=OrgRole.ADMIN).role == "admin"
        )

    def test_a_member_of_another_organisation_is_not_found(self, owner, make_org):
        outsider = make_org(email="grace@example.test", org_name="Other")

        with pytest.raises(NotFound):
            identity.change_role(actor=owner, member=outsider, role=OrgRole.ADMIN)


class TestRemoval:
    def test_an_admin_can_remove_a_member(self, owner, joiner):
        member = joiner()

        assert not identity.deactivate_member(actor=owner, member=member).is_active

    def test_a_member_can_remove_themselves(self, joiner):
        member = joiner()

        assert not identity.deactivate_member(actor=member, member=member).is_active

    def test_a_member_cannot_remove_somebody_else(self, joiner):
        first = joiner(email="grace@example.test")
        second = joiner(email="alan@example.test")

        with pytest.raises(NotAllowed):
            identity.deactivate_member(actor=first, member=second)

    def test_the_last_owner_cannot_leave(self, owner):
        with pytest.raises(Conflict, match="at least one owner"):
            identity.deactivate_member(actor=owner, member=owner)

    def test_removal_keeps_the_row_so_history_still_resolves(self, owner, joiner):
        member = joiner()
        identity.deactivate_member(actor=owner, member=member)

        assert OrgMember.objects.filter(pk=member.pk).exists()
        assert not OrgMember.objects.active().filter(pk=member.pk).exists()


@pytest.mark.django_db
def test_a_person_can_hold_different_roles_in_different_organisations(make_org, joiner):
    grace = joiner(email="grace@example.test")
    their_own = identity.found_organization(owner=grace.user, name="Grace Labs")

    assert grace.role == OrgRole.MEMBER
    assert their_own.role == OrgRole.OWNER
    assert Organization.objects.count() == 2
