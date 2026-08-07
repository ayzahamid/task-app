import pytest

from domains.identity.models import User, pick_avatar_color


@pytest.mark.django_db
def test_email_is_normalised_and_display_name_defaults_to_the_local_part():
    user = User.objects.create_user(email="  Sam@Example.TEST ", password="correct-horse-9")

    assert user.email == "sam@example.test"
    assert user.display_name == "sam"


@pytest.mark.django_db
def test_password_is_hashed():
    user = User.objects.create_user(email="sam@example.test", password="correct-horse-9")

    assert user.password != "correct-horse-9"
    assert user.check_password("correct-horse-9")


def test_avatar_colour_is_stable_for_the_same_address():
    assert pick_avatar_color("sam@example.test") == pick_avatar_color("SAM@EXAMPLE.TEST ")


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("display_name", "expected"),
    [("Aisha Khan", "AK"), ("Marcus", "MA"), ("", "SA")],
)
def test_initials(display_name, expected):
    user = User(email="sam@example.test", display_name=display_name)

    assert user.initials == expected
