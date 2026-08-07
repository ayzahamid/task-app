import json

import pytest

from domains.identity import operations as identity
from domains.identity.models import OrgRole

pytestmark = pytest.mark.django_db


def send(client, method, path, payload=None):
    kwargs = {"content_type": "application/json"}
    if payload is not None:
        kwargs["data"] = json.dumps(payload)
    return getattr(client, method)(path, **kwargs)


class TestMembers:
    def test_lists_everybody_in_the_organisation(self, sign_in, owner, joiner):
        joiner(email="grace@example.test")

        response = sign_in(owner).get("/api/orgs/acme/members")

        assert response.status_code == 200
        assert sorted(m["user"]["email"] for m in response.json()) == [
            "ada@example.test",
            "grace@example.test",
        ]

    def test_somebody_removed_is_left_out(self, sign_in, owner, joiner):
        member = joiner(email="grace@example.test")
        identity.deactivate_member(actor=owner, member=member)

        response = sign_in(owner).get("/api/orgs/acme/members")

        assert [m["user"]["email"] for m in response.json()] == ["ada@example.test"]

    def test_an_outsider_gets_not_found_rather_than_forbidden(self, sign_in, owner, make_org):
        outsider = make_org(email="grace@example.test", org_name="Other")

        response = sign_in(outsider).get("/api/orgs/acme/members")

        # 404 on purpose. 403 would confirm that acme exists.
        assert response.status_code == 404

    def test_an_organisation_nobody_has_is_also_not_found(self, sign_in, owner):
        assert sign_in(owner).get("/api/orgs/nowhere/members").status_code == 404


class TestInvites:
    def test_an_admin_can_create_and_list(self, sign_in, owner):
        client = sign_in(owner)

        created = send(client, "post", "/api/orgs/acme/invites", {"role": "member"})
        assert created.status_code == 201
        assert created.json()["code"].startswith("ACME-")
        assert created.json()["is_usable"] is True

        listed = client.get("/api/orgs/acme/invites")
        assert [i["code"] for i in listed.json()] == [created.json()["code"]]

    def test_a_member_cannot_create_one(self, sign_in, joiner):
        response = send(sign_in(joiner()), "post", "/api/orgs/acme/invites", {"role": "member"})

        assert response.status_code == 403

    def test_a_member_cannot_even_see_the_list(self, sign_in, joiner):
        assert sign_in(joiner()).get("/api/orgs/acme/invites").status_code == 403

    def test_an_invite_cannot_grant_ownership(self, sign_in, owner):
        response = send(sign_in(owner), "post", "/api/orgs/acme/invites", {"role": "owner"})

        assert response.status_code == 422
        assert response.json()["field"] == "role"

    def test_revoking_makes_it_unusable(self, sign_in, owner):
        client = sign_in(owner)
        invite = send(client, "post", "/api/orgs/acme/invites", {"role": "member"}).json()

        response = client.post(f"/api/orgs/acme/invites/{invite['id']}/revoke")

        assert response.status_code == 200
        assert response.json()["is_usable"] is False

    def test_an_invite_from_another_organisation_is_not_found(self, sign_in, owner, make_org):
        other = make_org(email="grace@example.test", org_name="Other")
        theirs = identity.issue_invite(actor=other)

        response = sign_in(owner).post(f"/api/orgs/acme/invites/{theirs.id}/revoke")

        assert response.status_code == 404


class TestRoles:
    def test_an_owner_can_promote(self, sign_in, owner, joiner):
        member = joiner(email="grace@example.test")

        response = send(
            sign_in(owner), "patch", f"/api/orgs/acme/members/{member.id}", {"role": "admin"}
        )

        assert response.status_code == 200
        assert response.json()["role"] == "admin"

    def test_the_last_owner_cannot_step_down(self, sign_in, owner):
        response = send(
            sign_in(owner), "patch", f"/api/orgs/acme/members/{owner.id}", {"role": "admin"}
        )

        assert response.status_code == 409

    def test_removing_a_member(self, sign_in, owner, joiner):
        member = joiner(email="grace@example.test")

        response = sign_in(owner).delete(f"/api/orgs/acme/members/{member.id}")

        assert response.status_code == 204
        member.refresh_from_db()
        assert not member.is_active

    def test_a_member_can_remove_themselves(self, sign_in, joiner):
        member = joiner(email="grace@example.test")

        assert sign_in(member).delete(f"/api/orgs/acme/members/{member.id}").status_code == 204

    def test_a_member_cannot_remove_a_peer(self, sign_in, joiner):
        first = joiner(email="grace@example.test")
        second = joiner(email="alan@example.test")

        assert sign_in(first).delete(f"/api/orgs/acme/members/{second.id}").status_code == 403


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/orgs/acme/members"),
        ("get", "/api/orgs/acme/invites"),
        ("post", "/api/orgs/acme/invites"),
    ],
)
def test_every_org_route_needs_a_session(client, owner, method, path):
    assert getattr(client, method)(path).status_code == 401


@pytest.mark.django_db
def test_a_guest_is_below_a_member(owner, joiner):
    guest = joiner(email="grace@example.test", role=OrgRole.GUEST)

    assert not guest.at_least(OrgRole.MEMBER)
    assert guest.at_least(OrgRole.GUEST)


class TestOrganisationSettings:
    def test_an_admin_can_rename_it(self, sign_in, owner):
        response = send(sign_in(owner), "patch", "/api/orgs/acme", {"name": "Acme Group"})

        assert response.status_code == 200
        assert response.json()["name"] == "Acme Group"

    def test_the_slug_does_not_move_with_the_name(self, sign_in, owner):
        """URLs and every workspace under them are built on the slug."""
        client = sign_in(owner)

        renamed = send(client, "patch", "/api/orgs/acme", {"name": "Something Else"})

        assert renamed.json()["slug"] == "acme"
        assert client.get("/api/orgs/acme/members").status_code == 200

    def test_a_member_cannot_rename_it(self, sign_in, joiner):
        response = send(sign_in(joiner()), "patch", "/api/orgs/acme", {"name": "Mine Now"})

        assert response.status_code == 403

    def test_a_blank_name_is_refused(self, sign_in, owner):
        response = send(sign_in(owner), "patch", "/api/orgs/acme", {"name": "   "})

        assert response.status_code == 422
        assert response.json()["field"] == "name"

    def test_an_outsider_cannot_even_read_it(self, sign_in, owner, make_org):
        outsider = make_org(email="grace@example.test", org_name="Other")

        assert sign_in(outsider).get("/api/orgs/acme").status_code == 404
