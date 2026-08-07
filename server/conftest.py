import pytest

from domains.identity.models import User


@pytest.fixture
def make_user(db):
    def build(email: str = "sam@example.test", password: str = "correct-horse-9") -> User:
        return User.objects.create_user(email=email, password=password)

    return build
