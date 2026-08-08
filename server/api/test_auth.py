import json
from ipaddress import ip_network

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


class TestJoiningSaysWhereYouLanded:
    def test_the_response_names_the_organisation_joined(self, client, owner, make_user):
        from domains.identity import operations as identity

        invite = identity.issue_invite(actor=owner, role="member")
        client.force_login(make_user(email="grace@example.test"))

        response = client.post(
            "/api/auth/join",
            data={"code": invite.code},
            content_type="application/json",
        )

        assert response.status_code == 201
        assert response.json()["joined_slug"] == owner.org.slug

    def test_it_names_the_new_one_even_when_they_already_belonged_somewhere(
        self, sign_in, owner, make_org
    ):
        """Otherwise they land in whichever membership came back first."""
        from domains.identity import operations as identity

        elsewhere = make_org(email="grace@example.test", org_name="Zzz Other")
        invite = identity.issue_invite(actor=owner, role="member")

        response = sign_in(elsewhere).post(
            "/api/auth/join",
            data={"code": invite.code},
            content_type="application/json",
        )

        assert response.json()["joined_slug"] == owner.org.slug


class TestSigningInIsRateLimited:
    """Unlimited guessing is the difference between a password and a delay."""

    @pytest.fixture(autouse=True)
    def empty_cache(self):
        from django.core.cache import cache

        cache.clear()
        yield
        cache.clear()

    def wrong(self, client, email="ada@example.test"):
        return client.post(
            "/api/auth/login",
            data={"email": email, "password": "not-the-password"},
            content_type="application/json",
        )

    def test_it_gives_up_on_an_address_after_ten_wrong_guesses(self, client, owner):
        for _ in range(10):
            assert self.wrong(client).status_code == 422

        refused = self.wrong(client)

        assert refused.status_code == 429
        assert refused.json()["code"] == "too_many_attempts"

    def test_the_right_password_is_refused_too_once_it_is_locked(self, client, owner):
        """Otherwise the limit is only an inconvenience to somebody guessing."""
        for _ in range(11):
            self.wrong(client)

        response = client.post(
            "/api/auth/login",
            data={"email": "ada@example.test", "password": PASSWORD},
            content_type="application/json",
        )

        assert response.status_code == 429

    def test_signing_in_clears_the_count_for_that_address(self, client, owner):
        for _ in range(5):
            self.wrong(client)

        assert (
            client.post(
                "/api/auth/login",
                data={"email": "ada@example.test", "password": PASSWORD},
                content_type="application/json",
            ).status_code
            == 200
        )

        # Back to a full allowance, so an earlier fumble does not lock somebody
        # out much later.
        for _ in range(10):
            assert self.wrong(client).status_code == 422

    def test_one_address_being_locked_does_not_lock_another(self, client, owner, joiner):
        joiner(email="grace@example.test")

        for _ in range(11):
            self.wrong(client)

        assert self.wrong(client, "grace@example.test").status_code == 422

    def test_signing_in_never_counts_against_the_caller(self, client, owner, settings):
        """Everybody arrives through the same proxy, so a success that spent
        budget would let ordinary use lock the whole deployment out."""
        settings.TRUSTED_PROXIES = []

        for _ in range(40):
            assert (
                client.post(
                    "/api/auth/login",
                    data={"email": "ada@example.test", "password": PASSWORD},
                    content_type="application/json",
                ).status_code
                == 200
            )


class TestWhoTheCallerIs:
    """The per caller limit is only worth having if callers are distinguishable."""

    @pytest.fixture(autouse=True)
    def empty_cache(self):
        from django.core.cache import cache

        cache.clear()
        yield
        cache.clear()

    def attempt(self, client, forwarded, attempt_number=0):
        # A different address each time, so only the caller bucket fills up and
        # the per address limit stays out of the way.
        return client.post(
            "/api/auth/login",
            data={"email": f"nobody{attempt_number}@example.test", "password": "wrong"},
            content_type="application/json",
            HTTP_X_FORWARDED_FOR=forwarded,
        )

    def test_a_forwarded_address_is_believed_from_a_proxy_we_put_there(
        self, client, settings, db
    ):
        settings.TRUSTED_PROXIES = [ip_network("127.0.0.0/8")]

        for n in range(30):
            assert self.attempt(client, "203.0.113.7", n).status_code == 422

        # That one is spent. Somebody else behind the same proxy is not.
        assert self.attempt(client, "203.0.113.7", 30).status_code == 429
        assert self.attempt(client, "198.51.100.4", 31).status_code == 422

    def test_a_forwarded_address_is_ignored_from_anywhere_else(self, client, settings, db):
        """Otherwise the limit is opt out: pick a new address, get a new bucket."""
        settings.TRUSTED_PROXIES = []

        for n in range(30):
            assert self.attempt(client, "203.0.113.7", n).status_code == 422

        assert self.attempt(client, "198.51.100.4", 30).status_code == 429
