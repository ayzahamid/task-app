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

        listed = sign_in(owner).get(BASE).json()["items"]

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
        assert [t["is_complete"] for t in response.json()["items"]] == [True, False]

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
        assert [t["key"] for t in client.get(BASE).json()["items"]] == [child.key]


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


class TestPaging:
    """A page of a tree has to be a set of whole branches, or it lies."""

    def keys(self, response) -> list[str]:
        return [task["key"] for task in response.json()["items"]]

    def test_a_page_carries_whole_branches(self, sign_in, owner, make_task, workspace):
        for n in range(3):
            parent = make_task(f"Root {n}")
            make_task(f"Child of {n}", parent=parent)

        first = sign_in(owner).get(f"{BASE}?limit=2")

        # Two roots asked for. Two roots came back, each still holding its
        # child, and the third branch was left for the next page.
        assert self.keys(first) == ["ENG-1", "ENG-2", "ENG-3", "ENG-4"]
        assert first.json()["page"]["limit"] == 2

    def test_the_count_is_of_top_level_tasks(self, sign_in, owner, make_task, workspace):
        for n in range(3):
            parent = make_task(f"Root {n}")
            make_task(f"Child of {n}", parent=parent)

        page = sign_in(owner).get(f"{BASE}?limit=2").json()["page"]

        assert page["total"] == 3
        assert page["has_more"] is True

    def test_the_second_page_carries_the_rest(self, sign_in, owner, make_task, workspace):
        for n in range(3):
            make_task(f"Root {n}")

        second = sign_in(owner).get(f"{BASE}?limit=2&offset=2")

        assert self.keys(second) == ["ENG-3"]
        assert second.json()["page"]["has_more"] is False

    def test_no_child_is_ever_orphaned_across_a_page(
        self, sign_in, owner, make_task, workspace
    ):
        for n in range(4):
            parent = make_task(f"Root {n}")
            make_task(f"Child of {n}", parent=parent)

        seen = []
        for offset in (0, 2):
            body = sign_in(owner).get(f"{BASE}?limit=2&offset={offset}").json()
            page_keys = {task["key"] for task in body["items"]}
            for task in body["items"]:
                if task["parent_id"]:
                    parents = [t for t in body["items"] if t["id"] == task["parent_id"]]
                    assert parents, f"{task['key']} arrived without its parent"
            seen.extend(page_keys)

        assert len(seen) == 8

    def test_asking_for_everything_is_refused_politely(self, sign_in, owner, workspace):
        page = sign_in(owner).get(f"{BASE}?limit=10000").json()["page"]

        assert page["limit"] == 200

    def test_a_nonsense_window_falls_back_to_something_sane(self, sign_in, owner, workspace):
        page = sign_in(owner).get(f"{BASE}?limit=0&offset=-5").json()["page"]

        assert (page["limit"], page["offset"]) == (50, 0)


class TestSearchingOnTheServer:
    """The browser only holds one page, so it cannot be the thing that filters."""

    def keys(self, response) -> list[str]:
        return [task["key"] for task in response.json()["items"]]

    def test_search_reaches_past_the_first_page(self, sign_in, owner, make_task, workspace):
        for n in range(60):
            make_task(f"Filler {n}")
        needle = make_task("The one worth finding")

        found = sign_in(owner).get(f"{BASE}?q=worth finding")

        assert self.keys(found) == [needle.key]

    def test_search_looks_in_the_description_too(self, sign_in, owner, make_task, workspace):
        make_task("Nothing special")
        wanted = make_task("Ordinary title", description="mentions barnacles")

        assert self.keys(sign_in(owner).get(f"{BASE}?q=barnacle")) == [wanted.key]

    def test_filtering_by_assignee(self, sign_in, owner, make_task, joiner, workspace):
        member = joiner()
        make_task("Not theirs")
        theirs = make_task("Theirs", assignee=member)

        assert self.keys(sign_in(owner).get(f"{BASE}?assignee_id={member.pk}")) == [theirs.key]

    def test_filtering_by_state(self, sign_in, owner, make_task, states, move, workspace):
        make_task("Still waiting")
        moved = move(make_task("Underway"), "In progress")

        found = sign_in(owner).get(f"{BASE}?state_id={states['In progress'].pk}")

        assert self.keys(found) == [moved.key]

    def test_hiding_finished_work(self, sign_in, owner, make_task, move, workspace):
        move(make_task("Finished"), "Done")
        open_one = make_task("Still going")

        assert self.keys(sign_in(owner).get(f"{BASE}?open_only=true")) == [open_one.key]

    def test_a_filtered_page_is_flat_rather_than_pretending_to_be_a_tree(
        self, sign_in, owner, make_task, workspace
    ):
        """A match deep in a branch has nothing to sit under, so it comes alone."""
        parent = make_task("Parent nobody searched for")
        child = make_task("Findable child", parent=parent)

        assert self.keys(sign_in(owner).get(f"{BASE}?q=Findable")) == [child.key]


class TestChildrenComeFromTheServer:
    def test_a_task_reports_what_is_inside_it(self, sign_in, owner, make_task, workspace):
        parent = make_task("Parent")
        first = make_task("One", parent=parent)
        second = make_task("Two", parent=parent)
        make_task("Somewhere else")

        response = sign_in(owner).get(f"{BASE}/{parent.key}/children")

        assert [t["key"] for t in response.json()] == [first.key, second.key]

    def test_only_the_level_directly_inside(self, sign_in, owner, make_task, workspace):
        parent = make_task("Parent")
        child = make_task("Child", parent=parent)
        make_task("Grandchild", parent=child)

        response = sign_in(owner).get(f"{BASE}/{parent.key}/children")

        assert [t["key"] for t in response.json()] == [child.key]

    def test_a_leaf_has_none(self, sign_in, owner, make_task, workspace):
        task = make_task("On its own")

        assert sign_in(owner).get(f"{BASE}/{task.key}/children").json() == []
