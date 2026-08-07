import json

import pytest

from domains.tasks import operations as tasks
from domains.workspaces import operations as workspaces

pytestmark = pytest.mark.django_db

BASE = "/api/orgs/acme/workspaces/ENG/tasks"


def send(client, method, path, payload=None):
    kwargs = {"content_type": "application/json"}
    if payload is not None:
        kwargs["data"] = json.dumps(payload)
    return getattr(client, method)(path, **kwargs)


class TestCreatingAndListing:
    def test_a_task_comes_back_with_its_key_and_starting_state(self, sign_in, owner, workspace):
        response = send(sign_in(owner), "post", BASE, {"title": "Rebuild the importer"})

        assert response.status_code == 201
        body = response.json()
        assert body["key"] == "ENG-1"
        assert body["state"]["name"] == "Backlog"
        assert body["is_complete"] is False

    def test_the_list_comes_back_in_tree_order(self, sign_in, owner, workspace, make_task):
        parent = make_task("Parent")
        make_task("Child", parent=parent)
        make_task("Sibling")

        listed = sign_in(owner).get(BASE).json()

        assert [task["title"] for task in listed] == ["Parent", "Child", "Sibling"]
        assert [task["depth"] for task in listed] == [0, 1, 0]

    def test_a_child_is_created_by_naming_its_parent_key(self, sign_in, owner, make_task):
        parent = make_task("Parent")

        response = send(
            sign_in(owner), "post", BASE, {"title": "Child", "parent_key": parent.key}
        )

        assert response.status_code == 201
        assert response.json()["depth"] == 1
        assert response.json()["parent_id"] == str(parent.id)

    def test_a_parent_key_that_does_not_exist_is_not_found(self, sign_in, owner, workspace):
        response = send(
            sign_in(owner), "post", BASE, {"title": "Child", "parent_key": "ENG-99"}
        )

        assert response.status_code == 404

    def test_a_blank_title_is_rejected(self, sign_in, owner, workspace):
        response = send(sign_in(owner), "post", BASE, {"title": "  "})

        assert response.status_code == 422
        assert response.json()["field"] == "title"


class TestTheInvariantOverHttp:
    def test_finishing_a_parent_with_open_children_is_a_conflict(
        self, sign_in, owner, make_task, move, states
    ):
        parent = make_task("Parent")
        make_task("Child", parent=parent)
        move(parent, "In progress")

        response = send(
            sign_in(owner),
            "post",
            f"{BASE}/{parent.key}/state",
            {"state_id": str(states["Done"].id)},
        )

        assert response.status_code == 409
        assert "1 unfinished subtask" in response.json()["message"]

    def test_a_move_the_workflow_forbids_is_a_conflict(self, sign_in, owner, make_task, states):
        task = make_task()

        response = send(
            sign_in(owner),
            "post",
            f"{BASE}/{task.key}/state",
            {"state_id": str(states["Done"].id)},
        )

        assert response.status_code == 409
        assert "does not allow" in response.json()["message"]

    def test_a_finished_task_reads_back_with_its_completion_time(
        self, sign_in, owner, make_task, move
    ):
        task = move(make_task(), "Done")

        body = sign_in(owner).get(f"{BASE}/{task.key}").json()

        assert body["is_complete"] is True
        assert body["completed_at"] is not None
        assert body["state"]["kind"] == "done"

    def test_the_list_reads_back_with_finished_tasks(self, sign_in, owner, make_task, move):
        move(make_task("Done one"), "Done")
        make_task("Open one")

        response = sign_in(owner).get(BASE)

        assert response.status_code == 200
        assert [t["is_complete"] for t in response.json()] == [True, False]

    def test_the_rollup_shows_on_the_parent(self, sign_in, owner, make_task, move):
        parent = make_task("Parent")
        child = make_task("Child", parent=parent)
        make_task("Other", parent=parent)
        move(child, "Done")

        body = sign_in(owner).get(f"{BASE}/{parent.key}").json()

        assert body["total_descendant_count"] == 2
        assert body["open_descendant_count"] == 1


class TestEditingAndAssigning:
    def test_renaming_bumps_the_version(self, sign_in, owner, make_task):
        task = make_task()

        response = send(sign_in(owner), "patch", f"{BASE}/{task.key}", {"title": "Renamed"})

        assert response.json()["title"] == "Renamed"
        assert response.json()["version"] == task.version + 1

    def test_a_teammate_can_be_given_it_and_taken_off_again(
        self, sign_in, owner, joiner, make_task
    ):
        member = joiner()
        task = make_task()
        client = sign_in(owner)

        given = send(
            client, "post", f"{BASE}/{task.key}/assignee", {"assignee_id": str(member.id)}
        )
        assert given.json()["assignee"]["user"]["email"] == "grace@example.test"

        removed = send(client, "post", f"{BASE}/{task.key}/assignee", {"assignee_id": None})
        assert removed.json()["assignee"] is None

    def test_somebody_outside_the_organisation_is_rejected(
        self, sign_in, owner, make_org, make_task
    ):
        outsider = make_org(email="grace@example.test", org_name="Other")
        task = make_task()

        response = send(
            sign_in(owner),
            "post",
            f"{BASE}/{task.key}/assignee",
            {"assignee_id": str(outsider.id)},
        )

        assert response.status_code == 422


class TestMovingAndDeleting:
    def test_a_task_is_moved_by_naming_its_new_parent(self, sign_in, owner, make_task):
        first = make_task("First")
        second = make_task("Second")

        response = send(
            sign_in(owner), "post", f"{BASE}/{second.key}/parent", {"parent_key": first.key}
        )

        assert response.status_code == 200
        assert response.json()["depth"] == 1

    def test_a_task_is_lifted_out_by_sending_no_parent(self, sign_in, owner, make_task):
        parent = make_task("Parent")
        child = make_task("Child", parent=parent)

        response = send(
            sign_in(owner), "post", f"{BASE}/{child.key}/parent", {"parent_key": None}
        )

        assert response.json()["depth"] == 0

    def test_deleting_a_branch_reports_how_much_went(self, sign_in, owner, make_task):
        parent = make_task("Parent")
        make_task("Child", parent=parent)

        response = sign_in(owner).delete(f"{BASE}/{parent.key}")

        assert response.status_code == 200
        assert response.json() == {"removed": 2}

    def test_children_can_be_kept_instead(self, sign_in, owner, make_task):
        parent = make_task("Parent")
        child = make_task("Child", parent=parent)
        client = sign_in(owner)

        response = client.delete(f"{BASE}/{parent.key}?promote_children=true")

        assert response.json() == {"removed": 1}
        assert [t["key"] for t in client.get(BASE).json()] == [child.key]


class TestScoping:
    def test_a_task_from_another_workspace_is_not_found(self, sign_in, owner, make_task):
        make_task()
        other = workspaces.create(actor=owner, name="Marketing", key="MKT")
        theirs = tasks.create(actor=owner, workspace=other, title="Theirs")

        response = sign_in(owner).get(f"{BASE}/{theirs.key}")

        assert response.status_code == 404

    def test_an_outsider_cannot_see_the_list(self, sign_in, make_org, workspace):
        outsider = make_org(email="grace@example.test", org_name="Other")

        assert sign_in(outsider).get(BASE).status_code == 404

    @pytest.mark.parametrize("method", ["get", "post"])
    def test_every_task_route_needs_a_session(self, client, workspace, method):
        assert getattr(client, method)(BASE).status_code == 401


class TestAGuestOverHttp:
    """The same rule, seen from outside, because that is where it is reached."""

    @pytest.fixture
    def guest(self, joiner):
        return joiner(email="joe@example.test", role="guest")

    def test_a_guest_can_read_the_list(self, sign_in, guest, workspace, make_task):
        make_task()

        assert sign_in(guest).get(BASE).status_code == 200

    def test_a_guest_cannot_create(self, sign_in, guest, workspace):
        response = sign_in(guest).post(
            BASE, data={"title": "Mine now"}, content_type="application/json"
        )

        assert response.status_code == 403

    def test_a_guest_cannot_move_a_task(self, sign_in, guest, make_task, states):
        task = make_task()

        response = sign_in(guest).post(
            f"{BASE}/{task.key}/state",
            data={"state_id": str(states["In progress"].pk)},
            content_type="application/json",
        )

        assert response.status_code == 403

    def test_a_guest_cannot_edit(self, sign_in, guest, make_task):
        task = make_task()

        response = sign_in(guest).patch(
            f"{BASE}/{task.key}", data={"title": "Renamed"}, content_type="application/json"
        )

        assert response.status_code == 403

    def test_a_guest_cannot_assign(self, sign_in, guest, make_task, owner):
        task = make_task()

        response = sign_in(guest).post(
            f"{BASE}/{task.key}/assignee",
            data={"assignee_id": str(owner.pk)},
            content_type="application/json",
        )

        assert response.status_code == 403

    def test_a_guest_cannot_delete(self, sign_in, guest, make_task):
        task = make_task()

        assert sign_in(guest).delete(f"{BASE}/{task.key}").status_code == 403

    def test_a_guest_can_still_comment(self, sign_in, guest, make_task):
        """Reading and talking is the whole point of the role."""
        task = make_task()

        response = sign_in(guest).post(
            f"{BASE}/{task.key}/comments",
            data={"body": "Any update on this?"},
            content_type="application/json",
        )

        assert response.status_code == 201
