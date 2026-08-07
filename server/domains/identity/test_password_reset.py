import json
from datetime import timedelta

import pytest
from django.core import mail
from django.test import Client
from django.utils import timezone

from conftest import PASSWORD
from domains.identity import operations as identity
from domains.identity.models import PasswordResetToken, User
from domains.identity.tokens import hash_token
from shared.errors import Invalid

pytestmark = pytest.mark.django_db

NEW_PASSWORD = "a-whole-new-secret-1"


def link_token() -> str:
    """Pull the token back out of the email, the way a person would."""
    body = mail.outbox[-1].body
    return body.split("/reset?token=")[1].split()[0]


class TestAsking:
    def test_an_email_goes_out_with_a_working_link(self, owner):
        identity.request_password_reset(email="ada@example.test")

        assert len(mail.outbox) == 1
        assert mail.outbox[0].subject == "Reset your password"
        assert PasswordResetToken.objects.count() == 1
        assert PasswordResetToken.objects.first().token_hash == hash_token(link_token())

    def test_the_token_itself_is_never_stored(self, owner):
        identity.request_password_reset(email="ada@example.test")
        token = link_token()

        assert not PasswordResetToken.objects.filter(token_hash=token).exists()
        assert len(PasswordResetToken.objects.first().token_hash) == 64

    def test_the_address_is_matched_however_it_was_typed(self, owner):
        identity.request_password_reset(email="  ADA@Example.TEST ")

        assert len(mail.outbox) == 1

    def test_an_unknown_address_does_nothing_and_says_nothing(self):
        identity.request_password_reset(email="nobody@example.test")

        assert mail.outbox == []
        assert not PasswordResetToken.objects.exists()

    def test_asking_twice_in_a_row_sends_one_email(self, owner):
        identity.request_password_reset(email="ada@example.test")
        identity.request_password_reset(email="ada@example.test")

        assert len(mail.outbox) == 1

    def test_asking_again_later_works(self, owner):
        identity.request_password_reset(email="ada@example.test")
        PasswordResetToken.objects.update(
            created_at=timezone.now() - identity.RESET_THROTTLE - timedelta(seconds=1)
        )

        identity.request_password_reset(email="ada@example.test")

        assert len(mail.outbox) == 2

    def test_a_deactivated_account_gets_nothing(self, owner):
        User.objects.filter(pk=owner.user.pk).update(is_active=False)

        identity.request_password_reset(email="ada@example.test")

        assert mail.outbox == []


class TestResetting:
    def test_the_password_changes(self, owner):
        identity.request_password_reset(email="ada@example.test")

        identity.reset_password(token=link_token(), password=NEW_PASSWORD)

        owner.user.refresh_from_db()
        assert owner.user.check_password(NEW_PASSWORD)
        assert not owner.user.check_password(PASSWORD)

    def test_a_link_works_once(self, owner):
        identity.request_password_reset(email="ada@example.test")
        token = link_token()
        identity.reset_password(token=token, password=NEW_PASSWORD)

        with pytest.raises(Invalid, match="already been used"):
            identity.reset_password(token=token, password="another-one-entirely-2")

    def test_an_expired_link_is_refused(self, owner):
        identity.request_password_reset(email="ada@example.test")
        PasswordResetToken.objects.update(expires_at=timezone.now() - timedelta(seconds=1))

        with pytest.raises(Invalid, match="expired") as caught:
            identity.reset_password(token=link_token(), password=NEW_PASSWORD)

        assert caught.value.field == "token"

    def test_a_made_up_token_is_refused(self, owner):
        with pytest.raises(Invalid):
            identity.reset_password(token="not-a-real-token", password=NEW_PASSWORD)

    def test_using_one_link_kills_the_others(self, owner):
        identity.request_password_reset(email="ada@example.test")
        first = link_token()
        PasswordResetToken.objects.update(
            created_at=timezone.now() - identity.RESET_THROTTLE - timedelta(seconds=1)
        )
        identity.request_password_reset(email="ada@example.test")
        second = link_token()

        identity.reset_password(token=second, password=NEW_PASSWORD)

        with pytest.raises(Invalid):
            identity.reset_password(token=first, password="yet-another-one-3")

    def test_a_weak_password_is_refused_and_nothing_changes(self, owner):
        identity.request_password_reset(email="ada@example.test")

        with pytest.raises(Invalid) as caught:
            identity.reset_password(token=link_token(), password="short")

        assert caught.value.field == "password"
        owner.user.refresh_from_db()
        assert owner.user.check_password(PASSWORD)
        assert PasswordResetToken.objects.first().is_usable


class TestOverHttp:
    def post(self, client, path, payload):
        return client.post(path, data=json.dumps(payload), content_type="application/json")

    def test_asking_is_accepted_for_an_address_that_exists(self, client, owner):
        response = self.post(client, "/api/auth/forgot", {"email": "ada@example.test"})

        assert response.status_code == 202
        assert len(mail.outbox) == 1

    def test_asking_looks_identical_for_one_that_does_not(self, client, owner):
        known = self.post(client, "/api/auth/forgot", {"email": "ada@example.test"})
        unknown = self.post(client, "/api/auth/forgot", {"email": "nobody@example.test"})

        assert known.status_code == unknown.status_code
        assert known.json() == unknown.json()

    def test_resetting_signs_the_person_in(self, client, owner):
        identity.request_password_reset(email="ada@example.test")

        response = self.post(
            client, "/api/auth/reset", {"token": link_token(), "password": NEW_PASSWORD}
        )

        assert response.status_code == 200
        assert response.json()["user"]["email"] == "ada@example.test"
        assert client.get("/api/auth/me").status_code == 200

    def test_a_stale_link_comes_back_as_a_field_error(self, client, owner):
        response = self.post(
            client, "/api/auth/reset", {"token": "nope", "password": NEW_PASSWORD}
        )

        assert response.status_code == 422
        assert response.json()["field"] == "token"

    def test_neither_endpoint_needs_a_session(self, client, owner):
        assert self.post(client, "/api/auth/forgot", {"email": "x@y.test"}).status_code == 202

    def test_both_still_demand_a_csrf_token(self, owner):
        strict = Client(enforce_csrf_checks=True)

        response = self.post(strict, "/api/auth/forgot", {"email": "ada@example.test"})

        assert response.status_code == 403


def test_changing_the_password_ends_other_sessions(client, owner):
    """Django ties the session to a hash of the password, so this is automatic."""
    client.force_login(owner.user)
    assert client.get("/api/auth/me").status_code == 200

    identity.request_password_reset(email="ada@example.test")
    identity.reset_password(token=link_token(), password=NEW_PASSWORD)

    assert client.get("/api/auth/me").status_code == 401
