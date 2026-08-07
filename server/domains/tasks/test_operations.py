from datetime import date, timedelta

import pytest
from django.core import mail
from django.db import IntegrityError, transaction

from domains.tasks import operations as tasks
from domains.tasks.models import MAX_DEPTH, Task
from domains.tasks.queries import children_of, subtree_of
from domains.workspaces import operations as workspaces
from domains.workspaces.queries import initial_state, states_of
from shared.errors import Conflict, Invalid, NotAllowed

pytestmark = pytest.mark.django_db


def reload(task: Task) -> Task:
    return Task.objects.get(pk=task.pk)


class TestCreating:
    def test_a_task_takes_the_next_key_and_starts_where_the_workflow_says(
        self, make_task, states
    ):
        task = make_task("Rebuild the importer")

        assert task.key == "ENG-1"
        assert task.state == states["Backlog"]
        assert task.state_kind == "backlog"
        assert task.completed_at is None

    def test_keys_run_on(self, make_task):
        assert [make_task().key for _ in range(3)] == ["ENG-1", "ENG-2", "ENG-3"]

    def test_a_root_task_sits_at_the_top(self, make_task):
        task = make_task()

        assert (task.depth, task.path, task.parent) == (0, "000001", None)

    def test_a_child_hangs_off_its_parents_path(self, make_task):
        parent = make_task("Launch")
        child = make_task("Design", parent=parent)

        assert child.depth == 1
        assert child.path == f"{parent.path}.000002"

    def test_a_blank_title_is_refused(self, make_task):
        with pytest.raises(Invalid) as caught:
            make_task("   ")

        assert caught.value.field == "title"

    def test_a_made_up_priority_is_refused(self, make_task):
        with pytest.raises(Invalid) as caught:
            make_task(priority=9)

        assert caught.value.field == "priority"

    def test_nesting_stops_at_five_levels(self, make_task):
        task = make_task("Level 0")
        for level in range(MAX_DEPTH):
            task = make_task(f"Level {level + 1}", parent=task)

        assert task.depth == MAX_DEPTH
        with pytest.raises(Conflict, match="as far as"):
            make_task("Too deep", parent=task)

    def test_work_cannot_be_put_inside_something_finished(self, make_task, move):
        parent = move(make_task("Launch"), "Done")

        with pytest.raises(Conflict, match="Reopen it"):
            make_task("Late idea", parent=parent)

    def test_a_parent_from_another_workspace_is_refused(self, owner, make_task):
        other = workspaces.create(actor=owner, name="Marketing", key="MKT")
        outsider = tasks.create(actor=owner, workspace=other, title="Theirs")

        with pytest.raises(Invalid) as caught:
            make_task("Ours", parent=outsider)

        assert caught.value.field == "parent_id"


class TestRollups:
    def test_a_parent_counts_what_is_inside_it(self, make_task):
        parent = make_task("Launch")
        make_task("One", parent=parent)
        make_task("Two", parent=parent)

        assert reload(parent).total_descendant_count == 2
        assert reload(parent).open_descendant_count == 2

    def test_finishing_a_child_moves_the_count(self, make_task, move):
        parent = make_task("Launch")
        child = make_task("One", parent=parent)
        make_task("Two", parent=parent)

        move(child, "Done")

        assert reload(parent).open_descendant_count == 1
        assert reload(parent).done_descendant_count == 1

    def test_the_count_reaches_every_level_above(self, make_task, move):
        top = make_task("Top")
        middle = make_task("Middle", parent=top)
        bottom = make_task("Bottom", parent=middle)

        assert reload(top).total_descendant_count == 2

        move(bottom, "Done")

        assert reload(top).open_descendant_count == 1
        assert reload(middle).open_descendant_count == 0

    def test_reopening_puts_the_count_back(self, owner, make_task, move, states):
        parent = make_task("Launch")
        child = move(make_task("One", parent=parent), "Done")

        tasks.move_to_state(actor=owner, task=child, state=states["In progress"])

        assert reload(parent).open_descendant_count == 1

    def test_a_leaf_counts_nothing(self, make_task):
        assert make_task().total_descendant_count == 0


class TestTheInvariant:
    """A parent cannot be finished while anything inside it is still open."""

    def test_the_ops_layer_refuses_and_says_how_many(self, owner, make_task, move, states):
        parent = make_task("Launch")
        make_task("One", parent=parent)
        make_task("Two", parent=parent)
        parent = tasks.move_to_state(actor=owner, task=parent, state=states["In progress"])

        with pytest.raises(Conflict, match="2 unfinished subtasks") as caught:
            tasks.move_to_state(actor=owner, task=parent, state=states["Done"])

        assert caught.value.field == "state_id"

    def test_it_counts_grandchildren_too(self, owner, make_task, move, states):
        top = make_task("Top")
        middle = make_task("Middle", parent=top)
        make_task("Bottom", parent=middle)
        move(middle, "In progress")
        top = tasks.move_to_state(actor=owner, task=top, state=states["In progress"])

        with pytest.raises(Conflict, match="2 unfinished"):
            tasks.move_to_state(actor=owner, task=top, state=states["Done"])

    def test_a_parent_closes_once_everything_inside_is_closed(self, make_task, move):
        parent = make_task("Launch")
        first = make_task("One", parent=parent)
        second = make_task("Two", parent=parent)

        move(first, "Done")
        move(second, "Cancelled")
        parent = move(parent, "Done")

        assert parent.state_kind == "done"
        assert parent.completed_at is not None

    def test_the_database_refuses_it_even_when_the_ops_layer_is_bypassed(
        self, make_task, states
    ):
        parent = make_task("Launch")
        make_task("One", parent=parent)

        with pytest.raises(IntegrityError), transaction.atomic():
            Task.objects.filter(pk=parent.pk).update(
                state=states["Done"], state_kind="done", completed_at="2026-01-01T00:00:00Z"
            )

    def test_cancelling_a_parent_is_allowed_with_work_still_inside(self, make_task, move):
        parent = make_task("Launch")
        make_task("One", parent=parent)

        parent = move(parent, "Cancelled")

        assert parent.state_kind == "cancelled"
        assert reload(parent).open_descendant_count == 1


class TestReopening:
    def test_work_inside_something_finished_cannot_be_reopened_on_its_own(
        self, owner, make_task, move, states
    ):
        parent = make_task("Launch")
        child = make_task("One", parent=parent)
        move(child, "Done")
        move(parent, "Done")

        with pytest.raises(Conflict, match="Reopen that before") as caught:
            tasks.move_to_state(actor=owner, task=reload(child), state=states["In progress"])

        assert caught.value.field == "state_id"

    def test_reopening_the_parent_first_works(self, owner, make_task, move, states):
        parent = make_task("Launch")
        child = move(make_task("One", parent=parent), "Done")
        parent = move(parent, "Done")

        tasks.move_to_state(actor=owner, task=reload(parent), state=states["In progress"])
        reopened = tasks.move_to_state(
            actor=owner, task=reload(child), state=states["In progress"]
        )

        assert reopened.completed_at is None


class TestWorkflowRulesApply:
    def test_a_move_the_workflow_forbids_is_refused(self, owner, make_task, states):
        task = make_task()

        with pytest.raises(Conflict, match="does not allow"):
            tasks.move_to_state(actor=owner, task=task, state=states["Done"])

    def test_completion_time_is_set_and_cleared(self, owner, make_task, move, states):
        task = move(make_task(), "Done")
        assert task.completed_at is not None

        reopened = tasks.move_to_state(actor=owner, task=task, state=states["In progress"])
        assert reopened.completed_at is None

    def test_a_state_from_another_workspace_is_refused(self, owner, make_task):
        other = workspaces.create(actor=owner, name="Marketing", key="MKT")
        from domains.workspaces.queries import initial_state

        with pytest.raises(Invalid) as caught:
            tasks.move_to_state(actor=owner, task=make_task(), state=initial_state(other))

        assert caught.value.field == "state_id"


class TestMovingAroundTheTree:
    def test_a_task_and_everything_under_it_move_together(self, owner, make_task):
        first = make_task("First")
        second = make_task("Second")
        child = make_task("Child", parent=first)
        grandchild = make_task("Grandchild", parent=child)

        tasks.reparent(actor=owner, task=child, parent=second)

        assert reload(child).path.startswith(f"{second.path}.")
        assert reload(grandchild).path.startswith(f"{reload(child).path}.")
        assert reload(grandchild).depth == 2

    def test_both_ends_of_the_move_are_recounted(self, owner, make_task):
        first = make_task("First")
        second = make_task("Second")
        child = make_task("Child", parent=first)

        tasks.reparent(actor=owner, task=child, parent=second)

        assert reload(first).total_descendant_count == 0
        assert reload(second).total_descendant_count == 1

    def test_a_task_can_be_lifted_to_the_top(self, owner, make_task):
        parent = make_task("Parent")
        child = make_task("Child", parent=parent)

        tasks.reparent(actor=owner, task=child, parent=None)

        assert reload(child).depth == 0
        assert reload(child).parent is None
        assert reload(parent).total_descendant_count == 0

    def test_a_task_cannot_be_put_inside_itself(self, owner, make_task):
        task = make_task()

        with pytest.raises(Invalid):
            tasks.reparent(actor=owner, task=task, parent=task)

    def test_a_task_cannot_be_put_inside_its_own_child(self, owner, make_task):
        parent = make_task("Parent")
        child = make_task("Child", parent=parent)

        with pytest.raises(Conflict, match="already inside"):
            tasks.reparent(actor=owner, task=parent, parent=child)

    def test_a_move_that_would_nest_too_deep_is_refused(self, owner, make_task):
        deep = make_task("Level 0")
        for level in range(MAX_DEPTH):
            deep = make_task(f"Level {level + 1}", parent=deep)

        tall = make_task("Tall")
        make_task("Under tall", parent=tall)

        with pytest.raises(Conflict, match="more than"):
            tasks.reparent(actor=owner, task=tall, parent=deep)

    def test_open_work_cannot_be_moved_into_something_finished(self, owner, make_task, move):
        finished = move(make_task("Finished"), "Done")
        loose = make_task("Loose")
        make_task("Open child", parent=loose)

        with pytest.raises(Conflict, match="unfinished work"):
            tasks.reparent(actor=owner, task=loose, parent=finished)


class TestDeleting:
    def test_deleting_a_branch_takes_everything_in_it(self, owner, make_task):
        parent = make_task("Parent")
        child = make_task("Child", parent=parent)
        make_task("Grandchild", parent=child)

        removed = tasks.delete(actor=owner, task=parent)

        assert removed == 3
        assert not Task.objects.alive().exists()

    def test_children_can_be_kept_and_moved_up_instead(self, owner, make_task):
        top = make_task("Top")
        middle = make_task("Middle", parent=top)
        leaf = make_task("Leaf", parent=middle)

        removed = tasks.delete(actor=owner, task=middle, promote_children=True)

        assert removed == 1
        assert reload(leaf).parent_id == top.pk
        assert reload(leaf).depth == 1
        assert reload(top).total_descendant_count == 1

    def test_a_deleted_task_is_kept_so_history_still_resolves(self, owner, make_task):
        task = make_task()

        tasks.delete(actor=owner, task=task)

        assert Task.objects.filter(pk=task.pk).exists()
        assert not Task.objects.alive().filter(pk=task.pk).exists()

    def test_the_parent_stops_counting_what_was_removed(self, owner, make_task):
        parent = make_task("Parent")
        child = make_task("Child", parent=parent)

        tasks.delete(actor=owner, task=child)

        assert reload(parent).total_descendant_count == 0


class TestAssigning:
    def test_a_teammate_can_be_given_the_task(self, owner, make_task, joiner):
        member = joiner()

        assert tasks.assign(actor=owner, task=make_task(), assignee=member).assignee == member

    def test_it_can_be_taken_back_off_them(self, owner, make_task, joiner):
        task = tasks.assign(actor=owner, task=make_task(), assignee=joiner())

        assert tasks.assign(actor=owner, task=task, assignee=None).assignee is None

    def test_somebody_outside_the_organisation_is_refused(self, owner, make_task, make_org):
        outsider = make_org(email="grace@example.test", org_name="Other")

        with pytest.raises(Invalid) as caught:
            tasks.assign(actor=owner, task=make_task(), assignee=outsider)

        assert caught.value.field == "assignee_id"

    def test_somebody_who_left_is_refused(self, make_task, owner, joiner):
        from domains.identity import operations as identity

        member = joiner()
        identity.deactivate_member(actor=owner, member=member)

        with pytest.raises(Invalid):
            tasks.assign(actor=owner, task=make_task(), assignee=member)

    def test_somebody_who_cannot_open_the_workspace_is_refused(
        self, make_task, owner, joiner, workspace
    ):
        """They would be handed work that answers them with a 404."""
        from domains.identity import operations as identity

        elsewhere = workspaces.create(actor=owner, name="Marketing", key="MKT")
        contractor = joiner()
        identity.set_workspace_access(
            actor=owner, member=contractor, restricted=True, workspaces=[elsewhere]
        )

        with pytest.raises(Invalid, match="cannot see this workspace"):
            tasks.assign(actor=owner, task=make_task(), assignee=contractor)


class TestTellingTheAssignee:
    def test_they_are_emailed(self, on_commit, make_task, owner, joiner):
        member = joiner()

        with on_commit():
            tasks.assign(actor=owner, task=make_task("Ship it"), assignee=member)

        assert len(mail.outbox) == 1
        sent = mail.outbox[0]
        assert sent.to == [member.user.email]
        assert "ENG-1" in sent.subject
        assert "Ship it" in sent.body

    def test_the_message_links_to_the_task(self, on_commit, make_task, joiner, owner):
        with on_commit():
            tasks.assign(actor=owner, task=make_task(), assignee=joiner())

        assert "/acme/ENG?task=ENG-1" in mail.outbox[0].body

    def test_giving_it_to_yourself_sends_nothing(self, on_commit, make_task, owner):
        with on_commit():
            tasks.assign(actor=owner, task=make_task(), assignee=owner)

        assert mail.outbox == []

    def test_assigning_the_same_person_again_sends_nothing(
        self, on_commit, make_task, owner, joiner
    ):
        member = joiner()
        task = tasks.assign(actor=owner, task=make_task(), assignee=member, notify=False)

        with on_commit():
            tasks.assign(actor=owner, task=task, assignee=member)

        assert mail.outbox == []

    def test_taking_it_off_them_sends_nothing(self, on_commit, make_task, owner, joiner):
        task = tasks.assign(actor=owner, task=make_task(), assignee=joiner(), notify=False)

        with on_commit():
            tasks.assign(actor=owner, task=task, assignee=None)

        assert mail.outbox == []

    def test_creating_a_task_already_assigned_tells_them(
        self, on_commit, make_task, owner, joiner
    ):
        member = joiner()

        with on_commit():
            make_task(assignee=member)

        assert [m.to for m in mail.outbox] == [[member.user.email]]

    def test_a_rolled_back_assignment_tells_nobody(self, on_commit, make_task, owner, joiner):
        """The email is queued on commit, so a failure later cannot leak one."""
        member = joiner()
        task = make_task()

        with on_commit(), pytest.raises(RuntimeError):
            with transaction.atomic():
                tasks.assign(actor=owner, task=task, assignee=member)
                raise RuntimeError("something else went wrong")

        assert mail.outbox == []


class TestWhoMayChangeWork:
    """A guest sees the workspace and can talk about it. It cannot move it."""

    @pytest.fixture
    def guest(self, joiner):
        return joiner(email="joe@example.test", role="guest")

    def test_a_guest_cannot_create(self, guest, workspace):
        with pytest.raises(NotAllowed, match="guest cannot"):
            tasks.create(actor=guest, workspace=workspace, title="Mine now")

    def test_a_guest_cannot_edit(self, guest, make_task):
        with pytest.raises(NotAllowed):
            tasks.update(actor=guest, task=make_task(), title="Renamed")

    def test_a_guest_cannot_move_a_task_to_another_state(self, guest, make_task, states):
        with pytest.raises(NotAllowed):
            tasks.move_to_state(actor=guest, task=make_task(), state=states["In progress"])

    def test_a_guest_cannot_reparent(self, guest, make_task):
        parent = make_task("Parent")

        with pytest.raises(NotAllowed):
            tasks.reparent(actor=guest, task=make_task("Child"), parent=parent)

    def test_a_guest_cannot_assign(self, guest, make_task, owner):
        with pytest.raises(NotAllowed):
            tasks.assign(actor=guest, task=make_task(), assignee=owner)

    def test_a_guest_cannot_delete(self, guest, make_task):
        with pytest.raises(NotAllowed):
            tasks.delete(actor=guest, task=make_task())

    def test_a_member_can(self, joiner, workspace):
        member = joiner(email="sam@example.test")

        assert tasks.create(actor=member, workspace=workspace, title="Fine").key == "ENG-1"


class TestDates:
    def test_a_due_date_before_the_start_is_refused(self, make_task):
        with pytest.raises(Invalid) as caught:
            make_task(start_date=date(2026, 3, 10), due_date=date(2026, 3, 1))

        assert caught.value.field == "due_date"

    def test_a_subtask_cannot_outlast_its_parent(self, make_task):
        parent = make_task("Launch", due_date=date(2026, 3, 1))

        with pytest.raises(Invalid, match="due on") as caught:
            make_task("Late", parent=parent, due_date=date(2026, 3, 8))

        assert caught.value.field == "due_date"

    def test_a_subtask_due_on_the_same_day_is_fine(self, make_task):
        parent = make_task("Launch", due_date=date(2026, 3, 1))

        assert make_task("Same day", parent=parent, due_date=date(2026, 3, 1)).due_date

    def test_editing_a_due_date_is_checked_the_same_way(self, owner, make_task):
        parent = make_task("Launch", due_date=date(2026, 3, 1))
        child = make_task("Child", parent=parent)

        with pytest.raises(Invalid):
            tasks.update(actor=owner, task=child, due_date=date(2026, 3, 2))

    def test_the_database_refuses_a_backwards_range(self, make_task):
        task = make_task()

        with pytest.raises(IntegrityError), transaction.atomic():
            Task.objects.filter(pk=task.pk).update(
                start_date=date(2026, 3, 10), due_date=date(2026, 3, 1)
            )


class TestEditing:
    def test_title_description_and_priority(self, owner, make_task):
        task = tasks.update(
            actor=owner,
            task=make_task(),
            title="Renamed",
            description="Now with detail",
            priority=0,
        )

        assert (task.title, task.description, task.priority) == (
            "Renamed",
            "Now with detail",
            0,
        )

    def test_every_write_bumps_the_version(self, owner, make_task):
        task = make_task()
        before = task.version

        assert tasks.update(actor=owner, task=task, title="Renamed").version == before + 1

    def test_an_edit_that_changes_nothing_leaves_the_version_alone(self, owner, make_task):
        task = make_task()

        assert tasks.update(actor=owner, task=task).version == task.version

    def test_dates_can_be_cleared(self, owner, make_task):
        task = make_task(due_date=date.today() + timedelta(days=7))

        cleared = tasks.update(actor=owner, task=task, clear_dates=True)

        assert cleared.due_date is None and cleared.start_date is None


def test_a_state_holding_tasks_cannot_be_deleted(owner, make_task, move, states):
    """Backlog would trip the starting state guard first, so use another one."""
    move(make_task(), "In progress")

    with pytest.raises(Conflict, match="1 task is in In progress"):
        workspaces.remove_state(actor=owner, state=states["In progress"])


def test_an_empty_state_can_still_be_deleted(owner, make_task, states):
    make_task()

    workspaces.remove_state(actor=owner, state=states["Blocked"])

    assert not states_of(states["Blocked"].workspace).filter(name="Blocked").exists()


def test_a_list_does_not_ask_again_for_every_restricted_assignee(
    owner, workspace, joiner, make_task, django_assert_num_queries
):
    """MemberOut asks each assignee what they can see, which is a query per row."""
    from domains.identity import operations as identity
    from domains.tasks.queries import tasks_in

    for name in ("joe", "kim", "raj"):
        person = joiner(email=f"{name}@example.test")
        identity.set_workspace_access(
            actor=owner, member=person, restricted=True, workspaces=[workspace]
        )
        make_task(f"Work for {name}", assignee=person)

    with django_assert_num_queries(3):
        for task in tasks_in(workspace):
            assert [grant.workspace.key for grant in task.assignee.workspace_grants.all()]


def test_subtree_reads_in_one_prefix_query(make_task, django_assert_num_queries):
    parent = make_task("Parent")
    child = make_task("Child", parent=parent)
    make_task("Grandchild", parent=child)

    with django_assert_num_queries(1):
        assert len(list(subtree_of(parent))) == 2


def test_children_are_only_one_level_down(make_task):
    parent = make_task("Parent")
    child = make_task("Child", parent=parent)
    make_task("Grandchild", parent=child)

    assert [task.title for task in children_of(parent)] == ["Child"]


class TestCreatingInAParticularState:
    """Creation places a task. It is not a move, so transitions do not apply."""

    def test_a_task_can_start_anywhere_the_workflow_has_a_state(self, make_task, states):
        task = make_task("Already finished", state=states["Done"])

        assert task.state == states["Done"]
        assert task.is_complete
        assert task.completed_at is not None

    def test_it_sidesteps_a_move_the_workflow_would_refuse(self, owner, make_task, states):
        """Backlog to Done is forbidden as a move, but a task may begin at Done."""
        with pytest.raises(Conflict, match="does not allow"):
            tasks.move_to_state(actor=owner, task=make_task("Ordinary"), state=states["Done"])

        assert make_task("Straight to done", state=states["Done"]).is_complete

    def test_no_state_still_means_the_starting_one(self, make_task, states):
        assert make_task().state == states["Backlog"]

    def test_a_state_from_another_workspace_is_refused(self, owner, make_task):
        other = workspaces.create(actor=owner, name="Marketing", key="MKT")

        with pytest.raises(Invalid) as caught:
            make_task("Wrong workspace", state=initial_state(other))

        assert caught.value.field == "state_id"

    def test_the_parent_still_counts_it_correctly(self, make_task, states):
        parent = make_task("Parent")
        make_task("Born finished", parent=parent, state=states["Done"])
        make_task("Born open", parent=parent)

        assert reload(parent).total_descendant_count == 2
        assert reload(parent).open_descendant_count == 1
