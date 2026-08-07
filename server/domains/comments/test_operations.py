import pytest
from django.core import mail

from domains.comments import operations as comments
from domains.comments.mentions import find_mentions, handle_for
from domains.comments.models import Comment, Mention
from domains.comments.queries import comments_on
from domains.identity import operations as identity
from domains.identity.models import OrgRole
from domains.workspaces import operations as workspaces
from shared.errors import Invalid, NotAllowed

pytestmark = pytest.mark.django_db


@pytest.fixture
def grace(joiner):
    return joiner(email="grace@example.test")


class TestWriting:
    def test_a_comment_lands_on_the_task(self, owner, make_task):
        task = make_task()

        comment = comments.post(actor=owner, task=task, body="Looks about right")

        assert comment.author == owner
        assert list(comments_on(task)) == [comment]

    def test_whitespace_is_trimmed(self, owner, make_task):
        comment = comments.post(actor=owner, task=make_task(), body="  spaced  ")

        assert comment.body == "spaced"

    def test_an_empty_comment_is_refused(self, owner, make_task):
        with pytest.raises(Invalid) as caught:
            comments.post(actor=owner, task=make_task(), body="   ")

        assert caught.value.field == "body"

    def test_a_very_long_comment_is_refused(self, owner, make_task):
        with pytest.raises(Invalid, match="4000"):
            comments.post(actor=owner, task=make_task(), body="x" * 4001)

    def test_comments_come_back_oldest_first(self, owner, make_task):
        task = make_task()
        comments.post(actor=owner, task=task, body="first")
        comments.post(actor=owner, task=task, body="second")

        assert [c.body for c in comments_on(task)] == ["first", "second"]


class TestNaming:
    def test_a_handle_is_the_part_before_the_at(self, owner):
        assert handle_for(owner) == "ada"

    def test_somebody_named_is_recorded(self, on_commit, owner, grace, make_task):
        with on_commit():
            comment = comments.post(
                actor=owner, task=make_task(), body="@grace could you look?"
            )

        assert list(comment.mentions.all()) == [grace]

    def test_the_text_is_the_only_source_of_truth(self, on_commit, owner, grace, make_task):
        """No id list travels alongside, so the two cannot drift apart."""
        with on_commit():
            comment = comments.post(actor=owner, task=make_task(), body="@grace here")
            comments.edit(actor=owner, comment=comment, body="never mind")

        assert list(comment.mentions.all()) == []

    def test_editing_to_add_somebody_names_them(self, on_commit, owner, grace, make_task):
        with on_commit():
            comment = comments.post(actor=owner, task=make_task(), body="thinking")
            comments.edit(actor=owner, comment=comment, body="@grace thoughts?")

        assert list(comment.mentions.all()) == [grace]

    def test_a_name_nobody_has_is_left_as_text(self, on_commit, owner, make_task):
        with on_commit():
            comment = comments.post(actor=owner, task=make_task(), body="@nobody there")

        assert list(comment.mentions.all()) == []
        assert comment.body == "@nobody there"

    def test_trailing_punctuation_is_not_part_of_the_name(self, owner, grace, make_task):
        named = find_mentions("thanks @grace.", [owner, grace])

        assert named == [grace]

    def test_a_handle_two_people_share_names_nobody(self, owner, joiner):
        """Guessing would notify somebody about work they cannot see."""
        first = joiner(email="sam@one.test")
        second = joiner(email="sam@two.test")

        assert find_mentions("@sam look", [first, second]) == []

    def test_somebody_named_twice_is_recorded_once(self, on_commit, owner, grace, make_task):
        with on_commit():
            comment = comments.post(
                actor=owner, task=make_task(), body="@grace and again @grace"
            )

        assert Mention.objects.filter(comment=comment).count() == 1


class TestWhoGetsTold:
    def test_being_named_sends_an_email(self, on_commit, owner, grace, make_task):
        with on_commit():
            comments.post(actor=owner, task=make_task("Ship it"), body="@grace ready?")

        assert len(mail.outbox) == 1
        sent = mail.outbox[0]
        assert sent.to == ["grace@example.test"]
        assert "mentioned you" in sent.subject
        assert "ENG-1" in sent.body

    def test_the_message_carries_a_link_to_the_task(self, on_commit, owner, grace, make_task):
        with on_commit():
            comments.post(actor=owner, task=make_task(), body="@grace look")

        assert "/acme/ENG?task=ENG-1" in mail.outbox[0].body

    def test_naming_yourself_sends_nothing(self, on_commit, owner, make_task):
        with on_commit():
            comments.post(actor=owner, task=make_task(), body="note to self @ada")

        assert mail.outbox == []

    def test_an_edit_does_not_tell_the_same_person_twice(
        self, on_commit, owner, grace, make_task
    ):
        with on_commit():
            comment = comments.post(actor=owner, task=make_task(), body="@grace one")
            comments.edit(actor=owner, comment=comment, body="@grace one and two")

        assert len(mail.outbox) == 1

    def test_an_edit_that_adds_somebody_tells_only_them(
        self, on_commit, owner, joiner, make_task
    ):
        grace = joiner(email="grace@example.test")
        alan = joiner(email="alan@example.test")

        with on_commit():
            comment = comments.post(actor=owner, task=make_task(), body="@grace one")
            comments.edit(actor=owner, comment=comment, body="@grace @alan two")

        assert [m.to for m in mail.outbox] == [[grace.user.email], [alan.user.email]]


class TestChangingAndRemoving:
    def test_only_the_author_can_edit(self, owner, grace, make_task):
        comment = comments.post(actor=owner, task=make_task(), body="mine")

        with pytest.raises(NotAllowed, match="your own"):
            comments.edit(actor=grace, comment=comment, body="not yours")

    def test_editing_marks_when(self, owner, make_task):
        comment = comments.post(actor=owner, task=make_task(), body="first go")

        assert comments.edit(actor=owner, comment=comment, body="second go").is_edited

    def test_saving_the_same_text_is_not_an_edit(self, owner, make_task):
        comment = comments.post(actor=owner, task=make_task(), body="unchanged")

        assert not comments.edit(actor=owner, comment=comment, body="unchanged").is_edited

    def test_the_author_can_delete_their_own(self, owner, make_task):
        task = make_task()
        comment = comments.post(actor=owner, task=task, body="oops")

        comments.remove(actor=owner, comment=comment)

        assert list(comments_on(task)) == []
        assert Comment.objects.filter(pk=comment.pk).exists()

    def test_an_admin_can_delete_anybody_s(self, owner, joiner, make_task):
        admin = joiner(email="kate@example.test", role=OrgRole.ADMIN)
        comment = comments.post(actor=owner, task=make_task(), body="something rude")

        assert comments.remove(actor=admin, comment=comment).is_deleted

    def test_a_member_cannot_delete_somebody_else_s(self, owner, grace, make_task):
        comment = comments.post(actor=owner, task=make_task(), body="mine")

        with pytest.raises(NotAllowed):
            comments.remove(actor=grace, comment=comment)


def test_somebody_shut_out_of_the_workspace_cannot_be_named(
    on_commit, owner, joiner, workspace, make_task
):
    """Otherwise the email points them at a page that turns them away."""
    elsewhere = workspaces.create(actor=owner, name="Marketing", key="MKT")
    outsider = joiner(email="joe@example.test")
    identity.set_workspace_access(
        actor=owner, member=outsider, restricted=True, workspaces=[elsewhere]
    )

    with on_commit():
        comment = comments.post(actor=owner, task=make_task(), body="@joe thoughts?")

    assert list(comment.mentions.all()) == []
    assert mail.outbox == []


def test_somebody_granted_this_workspace_can_be_named(
    on_commit, owner, joiner, workspace, make_task
):
    contractor = joiner(email="joe@example.test")
    identity.set_workspace_access(
        actor=owner, member=contractor, restricted=True, workspaces=[workspace]
    )

    with on_commit():
        comment = comments.post(actor=owner, task=make_task(), body="@joe thoughts?")

    assert list(comment.mentions.all()) == [contractor]
    assert len(mail.outbox) == 1


def test_somebody_who_left_the_organisation_cannot_be_named(on_commit, owner, grace, make_task):
    identity.deactivate_member(actor=owner, member=grace)

    with on_commit():
        comment = comments.post(actor=owner, task=make_task(), body="@grace still there?")

    assert list(comment.mentions.all()) == []
    assert mail.outbox == []
