import pytest

from domains.comments import operations as comments

pytestmark = pytest.mark.django_db

BASE = "/api/orgs/acme/workspaces/ENG/tasks"


@pytest.fixture
def task(make_task):
    return make_task("Something to talk about")


@pytest.fixture
def thread(owner, task):
    def build(count: int):
        return [
            comments.post(actor=owner, task=task, body=f"Comment {n}") for n in range(count)
        ]

    return build


class TestReadingAThread:
    def bodies(self, response) -> list[str]:
        return [comment["body"] for comment in response.json()["items"]]

    def test_a_short_thread_comes_back_whole_and_in_order(self, sign_in, owner, task, thread):
        thread(3)

        response = sign_in(owner).get(f"{BASE}/{task.key}/comments")

        assert self.bodies(response) == ["Comment 0", "Comment 1", "Comment 2"]
        assert response.json()["page"]["has_more"] is False

    def test_a_long_thread_gives_the_newest_first_page(self, sign_in, owner, task, thread):
        """A conversation is read from the bottom, so that is where a page starts."""
        thread(10)

        response = sign_in(owner).get(f"{BASE}/{task.key}/comments?limit=3")

        assert self.bodies(response) == ["Comment 7", "Comment 8", "Comment 9"]

    def test_it_still_reads_downwards(self, sign_in, owner, task, thread):
        thread(10)

        bodies = self.bodies(sign_in(owner).get(f"{BASE}/{task.key}/comments?limit=3"))

        assert bodies == sorted(bodies, key=lambda body: int(body.split()[1]))

    def test_offset_walks_back_through_the_older_ones(self, sign_in, owner, task, thread):
        thread(10)

        response = sign_in(owner).get(f"{BASE}/{task.key}/comments?limit=3&offset=3")

        assert self.bodies(response) == ["Comment 4", "Comment 5", "Comment 6"]

    def test_the_count_is_the_whole_thread(self, sign_in, owner, task, thread):
        thread(10)

        page = sign_in(owner).get(f"{BASE}/{task.key}/comments?limit=3").json()["page"]

        assert page["total"] == 10
        assert page["has_more"] is True

    def test_the_last_page_says_so(self, sign_in, owner, task, thread):
        thread(5)

        page = sign_in(owner).get(f"{BASE}/{task.key}/comments?limit=3&offset=3").json()["page"]

        assert page["has_more"] is False

    def test_a_deleted_comment_is_not_counted(self, sign_in, owner, task, thread):
        posted = thread(4)
        comments.remove(actor=owner, comment=posted[0])

        page = sign_in(owner).get(f"{BASE}/{task.key}/comments").json()

        assert page["page"]["total"] == 3
        assert "Comment 0" not in [comment["body"] for comment in page["items"]]

    def test_a_task_nobody_has_spoken_about(self, sign_in, owner, task):
        response = sign_in(owner).get(f"{BASE}/{task.key}/comments")

        assert response.json()["items"] == []
        assert response.json()["page"]["total"] == 0
