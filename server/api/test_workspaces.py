import json

import pytest

from domains.workspaces import operations as workspaces
from domains.workspaces.queries import initial_state, states_of

pytestmark = pytest.mark.django_db


def send(client, method, path, payload=None):
    kwargs = {"content_type": "application/json"}
    if payload is not None:
        kwargs["data"] = json.dumps(payload)
    return getattr(client, method)(path, **kwargs)


@pytest.fixture
def workspace(owner):
    return workspaces.create(actor=owner, name="Engineering", key="ENG")


class TestWorkspaces:
    def test_an_admin_creates_one_and_it_appears_in_the_list(self, sign_in, owner):
        client = sign_in(owner)

        created = send(client, "post", "/api/orgs/acme/workspaces", {"name": "Engineering"})
        assert created.status_code == 201
        assert created.json()["key"] == "ENG"

        listed = client.get("/api/orgs/acme/workspaces")
        assert [w["key"] for w in listed.json()] == ["ENG"]

    def test_a_member_cannot_create_one(self, sign_in, joiner):
        response = send(
            sign_in(joiner()), "post", "/api/orgs/acme/workspaces", {"name": "Engineering"}
        )

        assert response.status_code == 403

    def test_a_member_can_still_see_them(self, sign_in, joiner, workspace):
        assert sign_in(joiner()).get("/api/orgs/acme/workspaces").status_code == 200

    def test_a_duplicate_key_is_a_conflict(self, sign_in, owner, workspace):
        response = send(
            sign_in(owner), "post", "/api/orgs/acme/workspaces", {"name": "Other", "key": "ENG"}
        )

        assert response.status_code == 409
        assert response.json()["field"] == "key"

    def test_it_is_addressed_by_key_in_any_casing(self, sign_in, owner, workspace):
        assert sign_in(owner).get("/api/orgs/acme/workspaces/eng").status_code == 200

    def test_another_organisations_workspace_is_not_found(self, sign_in, make_org, workspace):
        outsider = make_org(email="grace@example.test", org_name="Other")

        assert sign_in(outsider).get("/api/orgs/acme/workspaces/ENG").status_code == 404

    def test_renaming(self, sign_in, owner, workspace):
        response = send(
            sign_in(owner), "patch", "/api/orgs/acme/workspaces/ENG", {"name": "Platform"}
        )

        assert response.status_code == 200
        assert response.json()["name"] == "Platform"
        assert response.json()["key"] == "ENG"

    def test_archiving_takes_it_off_the_list(self, sign_in, owner, workspace):
        client = sign_in(owner)

        assert client.delete("/api/orgs/acme/workspaces/ENG").status_code == 204
        assert client.get("/api/orgs/acme/workspaces").json() == []
        assert client.get("/api/orgs/acme/workspaces/ENG").status_code == 404


class TestWorkflow:
    def test_it_returns_the_states_and_the_moves_together(self, sign_in, owner, workspace):
        response = sign_in(owner).get("/api/orgs/acme/workspaces/ENG/workflow")

        assert response.status_code == 200
        body = response.json()
        assert [s["name"] for s in body["states"]] == [
            "Backlog",
            "In progress",
            "Blocked",
            "Done",
            "Cancelled",
        ]
        assert len(body["transitions"]) == 10

    def test_the_moves_reference_states_in_the_same_response(self, sign_in, owner, workspace):
        body = sign_in(owner).get("/api/orgs/acme/workspaces/ENG/workflow").json()
        ids = {state["id"] for state in body["states"]}

        for move in body["transitions"]:
            assert move["from_state_id"] in ids
            assert move["to_state_id"] in ids

    def test_adding_a_state(self, sign_in, owner, workspace):
        response = send(
            sign_in(owner),
            "post",
            "/api/orgs/acme/workspaces/ENG/states",
            {"name": "In review", "kind": "active", "color": "#2f6df5"},
        )

        assert response.status_code == 201
        assert response.json()["is_initial"] is False

    def test_a_member_cannot_add_a_state(self, sign_in, joiner, workspace):
        response = send(
            sign_in(joiner()),
            "post",
            "/api/orgs/acme/workspaces/ENG/states",
            {"name": "In review", "kind": "active"},
        )

        assert response.status_code == 403

    def test_the_starting_state_cannot_be_deleted(self, sign_in, owner, workspace):
        start = initial_state(workspace)

        response = sign_in(owner).delete(f"/api/orgs/acme/workspaces/ENG/states/{start.id}")

        assert response.status_code == 409

    def test_a_state_from_another_workspace_is_not_found(self, sign_in, owner, workspace):
        other = workspaces.create(actor=owner, name="Content", key="CON")
        theirs = initial_state(other)

        response = sign_in(owner).delete(f"/api/orgs/acme/workspaces/ENG/states/{theirs.id}")

        assert response.status_code == 404

    def test_allowing_then_forbidding_a_move(self, sign_in, owner, workspace):
        client = sign_in(owner)
        states = {state.name: str(state.id) for state in states_of(workspace)}

        created = send(
            client,
            "post",
            "/api/orgs/acme/workspaces/ENG/transitions",
            {"from_state_id": states["Backlog"], "to_state_id": states["Done"]},
        )
        assert created.status_code == 201

        gone = client.delete(
            f"/api/orgs/acme/workspaces/ENG/transitions/{created.json()['id']}"
        )
        assert gone.status_code == 204

        remaining = client.get("/api/orgs/acme/workspaces/ENG/workflow").json()
        assert len(remaining["transitions"]) == 10


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/orgs/acme/workspaces"),
        ("post", "/api/orgs/acme/workspaces"),
        ("get", "/api/orgs/acme/workspaces/ENG/workflow"),
    ],
)
def test_every_workspace_route_needs_a_session(client, owner, method, path):
    assert getattr(client, method)(path).status_code == 401
