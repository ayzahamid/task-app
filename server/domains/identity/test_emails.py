import json

import pytest
from django.core import mail
from django.db import transaction
from django.test import override_settings

from domains.identity import operations as identity
from domains.identity.models import InviteCode
from shared.errors import Conflict, Invalid, NotAllowed

pytestmark = pytest.mark.django_db


class TestEmailedInvite:
    def test_the_message_carries_the_code_that_was_created(self, on_commit, owner):
        with on_commit():
            invite = identity.issue_invite(actor=owner, email="grace@example.test")

        assert len(mail.outbox) == 1
        sent = mail.outbox[0]
        assert sent.to == ["grace@example.test"]
        assert invite.code in sent.body
        assert sent.subject == "Ada Lovelace invited you to Acme"

    def test_the_link_prefills_the_code(self, on_commit, owner):
        with on_commit():
            invite = identity.issue_invite(actor=owner, email="grace@example.test")

        assert f"/join?code={invite.code}" in mail.outbox[0].body

    def test_an_html_part_goes_out_alongside_the_text(self, on_commit, owner):
        with on_commit():
            identity.issue_invite(actor=owner, email="grace@example.test")

        assert [kind for _, kind in mail.outbox[0].alternatives] == ["text/html"]

    def test_an_addressed_invite_is_for_one_person_only(self, on_commit, owner):
        with on_commit():
            invite = identity.issue_invite(actor=owner, email="grace@example.test", max_uses=25)

        assert invite.max_uses == 1
        assert invite.email == "grace@example.test"

    def test_the_address_is_normalised(self, on_commit, owner):
        with on_commit():
            invite = identity.issue_invite(actor=owner, email="  GRACE@Example.TEST ")

        assert invite.email == "grace@example.test"
        assert mail.outbox[0].to == ["grace@example.test"]

    def test_the_emailed_code_still_works_like_any_other(self, on_commit, owner, make_user):
        with on_commit():
            invite = identity.issue_invite(actor=owner, email="grace@example.test")

        grace = make_user(email="grace@example.test")
        member = identity.redeem_invite(user=grace, raw_code=invite.code)

        assert member.org == owner.org


class TestNothingIsSent:
    def test_when_the_invite_is_shareable_rather_than_addressed(self, on_commit, owner):
        with on_commit():
            invite = identity.issue_invite(actor=owner)

        assert mail.outbox == []
        assert invite.email == ""
        assert invite.max_uses == 25

    def test_when_the_address_is_not_an_address(self, on_commit, owner):
        with on_commit(), pytest.raises(Invalid) as caught:
            identity.issue_invite(actor=owner, email="not-an-address")

        assert caught.value.field == "email"
        assert not InviteCode.objects.exists()
        assert mail.outbox == []

    def test_when_that_person_is_already_in_the_organisation(self, on_commit, owner, joiner):
        joiner(email="grace@example.test")

        with on_commit(), pytest.raises(Conflict) as caught:
            identity.issue_invite(actor=owner, email="grace@example.test")

        assert caught.value.field == "email"
        assert mail.outbox == []

    def test_when_the_sender_is_only_a_member(self, on_commit, owner, joiner):
        member = joiner()

        with on_commit(), pytest.raises(NotAllowed):
            identity.issue_invite(actor=member, email="alan@example.test")

        assert mail.outbox == []

    def test_when_the_surrounding_transaction_rolls_back(self, on_commit, owner):
        """The send is queued on commit, so a rollback has to take it along."""
        with on_commit():
            with pytest.raises(RuntimeError), transaction.atomic():
                identity.issue_invite(actor=owner, email="grace@example.test")
                raise RuntimeError("something later in the request failed")

        assert mail.outbox == []
        assert not InviteCode.objects.filter(email="grace@example.test").exists()


def test_somebody_who_left_can_be_invited_back(on_commit, owner, joiner):
    member = joiner(email="grace@example.test")
    identity.deactivate_member(actor=owner, member=member)

    with on_commit():
        invite = identity.issue_invite(actor=owner, email="grace@example.test")

    assert invite.email == "grace@example.test"
    assert len(mail.outbox) == 1


@override_settings(APP_BASE_URL="https://tasks.example.com")
def test_the_link_uses_the_configured_base_url(on_commit, owner):
    with on_commit():
        invite = identity.issue_invite(actor=owner, email="grace@example.test")

    assert f"https://tasks.example.com/join?code={invite.code}" in mail.outbox[0].body


def test_the_api_reports_the_address_and_the_single_use_back(sign_in, owner):
    response = sign_in(owner).post(
        "/api/orgs/acme/invites",
        data=json.dumps({"role": "member", "email": "grace@example.test"}),
        content_type="application/json",
    )

    assert response.status_code == 201
    assert response.json()["email"] == "grace@example.test"
    assert response.json()["max_uses"] == 1


class TestAnAddressedInviteBelongsToThatPerson:
    def test_somebody_else_cannot_redeem_it(self, on_commit, owner, make_user):
        with on_commit():
            invite = identity.issue_invite(actor=owner, email="grace@example.test")

        mallory = make_user(email="mallory@example.test")

        with pytest.raises(Conflict, match="different email address"):
            identity.redeem_invite(user=mallory, raw_code=invite.code)

    def test_the_person_it_was_sent_to_can(self, on_commit, owner, make_user):
        with on_commit():
            invite = identity.issue_invite(actor=owner, email="grace@example.test")

        member = identity.redeem_invite(
            user=make_user(email="grace@example.test"), raw_code=invite.code
        )

        assert member.org == owner.org

    def test_a_shareable_code_stays_open_to_anybody(self, owner, make_user):
        invite = identity.issue_invite(actor=owner)

        member = identity.redeem_invite(
            user=make_user(email="anyone@example.test"), raw_code=invite.code
        )

        assert member.org == owner.org

    def test_a_failed_attempt_does_not_burn_a_use(self, on_commit, owner, make_user):
        with on_commit():
            invite = identity.issue_invite(actor=owner, email="grace@example.test")

        mallory = make_user(email="mallory@example.test")

        with pytest.raises(Conflict):
            identity.redeem_invite(user=mallory, raw_code=invite.code)

        invite.refresh_from_db()
        assert invite.use_count == 0
