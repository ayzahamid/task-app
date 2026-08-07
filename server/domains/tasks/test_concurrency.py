import threading

import pytest
from django.db import connection, transaction

from domains.tasks import operations as tasks
from domains.tasks.models import Task
from domains.workspaces.queries import states_of

# Real connections, so the two threads genuinely contend. A test transaction
# would hide the whole thing, because there would only be one.
pytestmark = pytest.mark.django_db(transaction=True)


def close_after(work):
    """Run work on this thread and hand the connection back when it is done."""

    def go():
        try:
            work()
        finally:
            connection.close()

    return go


def test_two_people_finishing_two_siblings_leave_the_parent_correct(owner, workspace):
    """The counter has to survive the pair, not just each one on its own.

    Both transactions count what is still open before either of them commits.
    Without a lock on the parent they both see one sibling left and both write
    one, so the parent ends up permanently unable to close: the live count says
    zero, the stored count says one, and the check constraint believes the
    stored one.
    """
    state = {name: value for name, value in ((s.name, s) for s in states_of(workspace))}
    parent = tasks.create(actor=owner, workspace=workspace, title="Launch")
    first = tasks.create(actor=owner, workspace=workspace, title="One", parent=parent)
    second = tasks.create(actor=owner, workspace=workspace, title="Two", parent=parent)

    for child in (first, second):
        tasks.move_to_state(actor=owner, task=child, state=state["In progress"])

    assert Task.objects.get(pk=parent.pk).open_descendant_count == 2

    started = threading.Barrier(2)

    def finish(task_id):
        def work():
            with transaction.atomic():
                # Both threads arrive inside their transaction together, which
                # is the window the old code lost.
                started.wait(timeout=5)
                tasks.move_to_state(
                    actor=owner,
                    task=Task.objects.get(pk=task_id),
                    state=state["Done"],
                )

        return close_after(work)

    threads = [threading.Thread(target=finish(child.pk)) for child in (first, second)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=15)

    parent.refresh_from_db()
    assert parent.open_descendant_count == 0
    assert parent.total_descendant_count == 2

    # The point of the counter is that the parent can now be closed. If it
    # drifted, this raises IntegrityError from the constraint rather than
    # anything the app could turn into a sentence.
    tasks.move_to_state(actor=owner, task=parent, state=state["In progress"])
    closed = tasks.move_to_state(actor=owner, task=parent, state=state["Done"])

    assert closed.is_complete


def test_two_people_adding_work_at_once_are_both_counted(owner, workspace):
    parent = tasks.create(actor=owner, workspace=workspace, title="Launch")
    started = threading.Barrier(2)

    def add(title):
        def work():
            with transaction.atomic():
                started.wait(timeout=5)
                tasks.create(
                    actor=owner,
                    workspace=workspace,
                    title=title,
                    parent=Task.objects.get(pk=parent.pk),
                )

        return close_after(work)

    threads = [threading.Thread(target=add(title)) for title in ("One", "Two")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=15)

    parent.refresh_from_db()
    assert (parent.total_descendant_count, parent.open_descendant_count) == (2, 2)
