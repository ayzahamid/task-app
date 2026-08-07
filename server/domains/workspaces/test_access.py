import pytest

from domains.identity import operations as identity
from domains.identity.models import OrgRole
from domains.workspaces import operations as workspaces
from domains.workspaces.models import WorkspaceAccess
from domains.workspaces.queries import visible_workspace, workspaces_for
from shared.errors import Invalid, NotAllowed

pytestmark = pytest.mark.django_db


@pytest.fixture
def two_workspaces(owner):
    return (
        workspaces.create(actor=owner, name="Engineering", key="ENG"),
        workspaces.create(actor=owner, name="Marketing", key="MKT"),
    )


def join_restricted(owner, make_user, to, email="grace@example.test"):
    invite = identity.issue_invite(actor=owner, restricted=True, workspaces=list(to))
    return identity.redeem_invite(user=make_user(email=email), raw_code=invite.code)


class TestTheDefault:
    def test_an_ordinary_member_sees_every_workspace(self, owner, joiner, two_workspaces):
        assert workspaces_for(joiner()).count() == 2

    def test_an_owner_sees_every_workspace(self, owner, two_workspaces):
        assert workspaces_for(owner).count() == 2

    def test_nobody_is_restricted_unless_somebody_says_so(self, joiner):
        assert joiner().sees_every_workspace


class TestInvitingIntoOneWorkspace:
    def test_they_see_only_what_they_were_given(self, owner, make_user, two_workspaces):
        engineering, _ = two_workspaces

        member = join_restricted(owner, make_user, [engineering])

        assert [w.key for w in workspaces_for(member)] == ["ENG"]

    def test_the_rest_are_not_found_not_forbidden(self, owner, make_user, two_workspaces):
        engineering = two_workspaces[0]

        member = join_restricted(owner, make_user, [engineering])

        assert visible_workspace(member, "ENG") == engineering
        assert visible_workspace(member, "MKT") is None

    def test_they_can_be_given_several(self, owner, make_user, two_workspaces):
        member = join_restricted(owner, make_user, list(two_workspaces))

        assert workspaces_for(member).count() == 2
        assert not member.sees_every_workspace

    def test_a_restricted_invite_has_to_name_a_workspace(self, owner):
        with pytest.raises(Invalid) as caught:
            identity.issue_invite(actor=owner, restricted=True, workspaces=[])

        assert caught.value.field == "workspaces"

    def test_an_admin_cannot_be_restricted(self, owner, two_workspaces):
        with pytest.raises(Invalid, match="runs the organisation") as caught:
            identity.issue_invite(
                actor=owner,
                role=OrgRole.ADMIN,
                restricted=True,
                workspaces=[two_workspaces[0]],
            )

        assert caught.value.field == "restricted"

    def test_a_workspace_from_another_organisation_is_refused(self, owner, make_org):
        other = make_org(email="zoe@example.test", org_name="Other")
        theirs = workspaces.create(actor=other, name="Theirs", key="THR")

        with pytest.raises(Invalid) as caught:
            identity.issue_invite(actor=owner, restricted=True, workspaces=[theirs])

        assert caught.value.field == "workspaces"


class TestChangingItLater:
    def test_an_open_member_can_be_narrowed(self, owner, joiner, two_workspaces):
        engineering, _ = two_workspaces
        member = joiner()

        identity.set_workspace_access(
            actor=owner, member=member, restricted=True, workspaces=[engineering]
        )

        assert [w.key for w in workspaces_for(member)] == ["ENG"]

    def test_a_restricted_member_can_be_opened_up_again(self, owner, make_user, two_workspaces):
        member = join_restricted(owner, make_user, [two_workspaces[0]])

        identity.set_workspace_access(
            actor=owner, member=member, restricted=False, workspaces=[]
        )

        assert workspaces_for(member).count() == 2
        assert not WorkspaceAccess.objects.filter(member=member).exists()

    def test_swapping_which_workspaces_leaves_nothing_behind(
        self, owner, make_user, two_workspaces
    ):
        engineering, marketing = two_workspaces
        member = join_restricted(owner, make_user, [engineering])

        identity.set_workspace_access(
            actor=owner, member=member, restricted=True, workspaces=[marketing]
        )

        assert [w.key for w in workspaces_for(member)] == ["MKT"]
        assert WorkspaceAccess.objects.filter(member=member).count() == 1

    def test_a_member_cannot_change_it(self, owner, joiner, two_workspaces):
        first = joiner(email="grace@example.test")
        second = joiner(email="alan@example.test")

        with pytest.raises(NotAllowed):
            identity.set_workspace_access(
                actor=first, member=second, restricted=True, workspaces=[two_workspaces[0]]
            )

    def test_promoting_a_restricted_member_to_admin_opens_everything(
        self, owner, make_user, two_workspaces
    ):
        """An admin runs the place, so the flag stops applying rather than lingering."""
        member = join_restricted(owner, make_user, [two_workspaces[0]])

        identity.change_role(actor=owner, member=member, role=OrgRole.ADMIN)
        member.refresh_from_db()

        assert member.sees_every_workspace
        assert workspaces_for(member).count() == 2


class TestOverHttp:
    def test_the_list_only_shows_what_they_see(self, sign_in, owner, make_user, two_workspaces):
        member = join_restricted(owner, make_user, [two_workspaces[0]])

        response = sign_in(member).get("/api/orgs/acme/workspaces")

        assert [w["key"] for w in response.json()] == ["ENG"]

    def test_opening_a_workspace_they_lack_is_not_found(
        self, sign_in, owner, make_user, two_workspaces
    ):
        member = join_restricted(owner, make_user, [two_workspaces[0]])

        assert sign_in(member).get("/api/orgs/acme/workspaces/MKT").status_code == 404

    def test_its_tasks_are_not_found_either(self, sign_in, owner, make_user, two_workspaces):
        member = join_restricted(owner, make_user, [two_workspaces[0]])

        response = sign_in(member).get("/api/orgs/acme/workspaces/MKT/tasks")

        assert response.status_code == 404

    def test_nor_is_its_workflow(self, sign_in, owner, make_user, two_workspaces):
        member = join_restricted(owner, make_user, [two_workspaces[0]])

        response = sign_in(member).get("/api/orgs/acme/workspaces/MKT/workflow")

        assert response.status_code == 404

    def test_the_one_they_were_given_works_normally(
        self, sign_in, owner, make_user, two_workspaces
    ):
        member = join_restricted(owner, make_user, [two_workspaces[0]])
        client = sign_in(member)

        assert client.get("/api/orgs/acme/workspaces/ENG").status_code == 200
        assert client.get("/api/orgs/acme/workspaces/ENG/tasks").status_code == 200
