import json

import pytest
from django.conf import settings
from django.test import Client

from conftest import PASSWORD
from domains.identity import operations as identity

pytestmark = pytest.mark.django_db


def post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


class TestRegister:
    def test_returns_the_new_session(self, client):
        response = post(
            client,
            "/api/auth/register",
            {"email": "ada@example.test", "password": PASSWORD, "org_name": "Acme"},
        )

        assert response.status_code == 201
        body = response.json()
        assert body["user"]["email"] == "ada@example.test"
        assert [m["org"]["slug"] for m in body["memberships"]] == ["acme"]
        assert [m["role"] for m in body["memberships"]] == ["owner"]

    def test_signs_the_person_in(self, client):
        post(
            client,
            "/api/auth/register",
            {"email": "ada@example.test", "password": PASSWORD, "org_name": "Acme"},
        )

        assert settings.SESSION_COOKIE_NAME in client.cookies
        assert client.get("/api/auth/me").status_code == 200

    def test_a_taken_address_comes_back_as_a_conflict(self, client, owner):
        response = post(
            client,
            "/api/auth/register",
            {"email": "ada@example.test", "password": PASSWORD, "org_name": "Other"},
        )

        assert response.status_code == 409
        assert response.json() == {
            "code": "conflict",
            "message": "That email address is already registered.",
            "field": "email",
        }


class TestSession:
    def test_login_then_logout(self, client, owner):
        assert (
            post(
                client, "/api/auth/login", {"email": "ada@example.test", "password": PASSWORD}
            ).status_code
            == 200
        )
        assert client.get("/api/auth/me").status_code == 200

        assert client.post("/api/auth/logout").status_code == 204
        assert client.get("/api/auth/me").status_code == 401

    def test_a_bad_password_does_not_say_which_half_was_wrong(self, client, owner):
        response = post(
            client, "/api/auth/login", {"email": "ada@example.test", "password": "wrong-one-99"}
        )

        assert response.status_code == 422
        assert "do not match" in response.json()["message"]

    def test_me_needs_a_session(self, client):
        assert client.get("/api/auth/me").status_code == 401


class TestCsrf:
    def test_a_write_without_a_token_is_refused(self, owner):
        strict = Client(enforce_csrf_checks=True)

        response = post(
            strict, "/api/auth/login", {"email": "ada@example.test", "password": PASSWORD}
        )

        assert response.status_code == 403

    def test_a_write_with_the_token_from_the_csrf_endpoint_goes_through(self, owner):
        strict = Client(enforce_csrf_checks=True)
        token = strict.get("/api/auth/csrf").json()["token"]

        response = strict.post(
            "/api/auth/login",
            data=json.dumps({"email": "ada@example.test", "password": PASSWORD}),
            content_type="application/json",
            headers={"x-csrftoken": token},
        )

        assert response.status_code == 200


class TestJoin:
    def test_a_code_puts_somebody_in_the_organisation(self, client, owner, make_user):
        invite = identity.issue_invite(actor=owner)
        client.force_login(make_user(email="grace@example.test"))

        response = post(client, "/api/auth/join", {"code": invite.code.lower()})

        assert response.status_code == 201
        assert [m["org"]["slug"] for m in response.json()["memberships"]] == ["acme"]

    def test_an_unknown_code_is_not_found(self, client, make_user):
        client.force_login(make_user())

        assert post(client, "/api/auth/join", {"code": "NOPE-ZZZZZZ"}).status_code == 404

    def test_joining_needs_an_account(self, client):
        assert post(client, "/api/auth/join", {"code": "NOPE-ZZZZZZ"}).status_code == 401
