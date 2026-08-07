import pytest
from django.db import IntegrityError, transaction

from domains.identity import operations as identity_ops
from domains.workspaces import operations as workspaces
from domains.workspaces.models import StateKind, WorkflowState, WorkflowTransition, Workspace
from domains.workspaces.queries import can_move, initial_state, states_of
from shared.errors import Conflict, Invalid, NotAllowed

pytestmark = pytest.mark.django_db


@pytest.fixture
def workspace(owner):
    return workspaces.create(actor=owner, name="Engineering")


class TestCreating:
    def test_a_new_workspace_can_hold_a_task_straight_away(self, workspace):
        assert states_of(workspace).count() == 5
        assert initial_state(workspace).name == "Backlog"
        assert WorkflowTransition.objects.filter(workspace=workspace).count() == 10

    def test_the_key_is_taken_from_the_name_when_none_is_given(self, owner):
        assert workspaces.create(actor=owner, name="Engineering").key == "ENG"
        assert workspaces.create(actor=owner, name="Brand and Content").key == "BAC"

    def test_a_key_can_be_chosen(self, owner):
        assert workspaces.create(actor=owner, name="Engineering", key="eng").key == "ENG"

    @pytest.mark.parametrize("bad", ["E", "TOOLONG", "1ST", "e-g"])
    def test_a_bad_key_is_refused(self, owner, bad):
        with pytest.raises(Invalid) as caught:
            workspaces.create(actor=owner, name="Engineering", key=bad)

        assert caught.value.field == "key"

    def test_two_workspaces_cannot_share_a_key(self, owner):
        workspaces.create(actor=owner, name="Engineering", key="ENG")

        with pytest.raises(Conflict) as caught:
            workspaces.create(actor=owner, name="Enterprise", key="ENG")

        assert caught.value.field == "key"

    def test_the_same_key_is_free_in_another_organisation(self, owner, make_org):
        workspaces.create(actor=owner, name="Engineering", key="ENG")
        other = make_org(email="grace@example.test", org_name="Other")

        assert workspaces.create(actor=other, name="Engineering", key="ENG").key == "ENG"

    def test_a_member_cannot_create_one(self, joiner):
        with pytest.raises(NotAllowed):
            workspaces.create(actor=joiner(), name="Engineering")

    def test_a_blank_name_is_refused(self, owner):
        with pytest.raises(Invalid) as caught:
            workspaces.create(actor=owner, name="   ")

        assert caught.value.field == "name"

    def test_the_database_refuses_a_lowercase_key_whatever_the_code_does(self, owner):
        with pytest.raises(IntegrityError), transaction.atomic():
            Workspace.objects.create(org=owner.org, name="Sneaky", key="eng")


class TestTaskKeys:
    def test_numbers_run_in_order(self, workspace):
        numbers = [workspaces.next_task_number(workspace) for _ in range(3)]

        assert numbers == [1, 2, 3]
        assert workspaces.task_key(workspace, numbers[0]) == "ENG-1"

    def test_each_workspace_counts_on_its_own(self, owner):
        first = workspaces.create(actor=owner, name="Engineering", key="ENG")
        second = workspaces.create(actor=owner, name="Content", key="CON")

        assert workspaces.next_task_number(first) == 1
        assert workspaces.next_task_number(second) == 1
        assert workspaces.next_task_number(first) == 2

    def test_the_counter_is_read_from_the_database_not_the_instance(self, workspace):
        stale = Workspace.objects.get(pk=workspace.pk)
        workspaces.next_task_number(workspace)

        # `stale` still says 0, but the next number has to follow the row.
        assert workspaces.next_task_number(stale) == 2


class TestLegalMoves:
    def test_the_seeded_workflow_allows_starting_work(self, workspace):
        states = {state.name: state for state in states_of(workspace)}

        assert can_move(states["Backlog"], states["In progress"])
        assert can_move(states["In progress"], states["Done"])
        assert can_move(states["Done"], states["In progress"])

    def test_nothing_is_finished_without_being_started(self, workspace):
        states = {state.name: state for state in states_of(workspace)}

        assert not can_move(states["Backlog"], states["Done"])

    def test_staying_put_needs_no_transition(self, workspace):
        backlog = initial_state(workspace)

        assert can_move(backlog, backlog)

    def test_an_illegal_move_is_a_conflict_naming_both_states(self, workspace):
        states = {state.name: state for state in states_of(workspace)}

        with pytest.raises(Conflict) as caught:
            workspaces.check_move(states["Backlog"], states["Done"])

        assert "Backlog" in caught.value.message
        assert "Done" in caught.value.message
        assert caught.value.field == "state"

    def test_a_move_can_be_allowed_and_taken_away_again(self, owner, workspace):
        states = {state.name: state for state in states_of(workspace)}
        pair = {"from_state": states["Backlog"], "to_state": states["Done"]}

        workspaces.allow_move(actor=owner, **pair)
        assert can_move(**pair)

        workspaces.forbid_move(actor=owner, **pair)
        assert not can_move(**pair)

    def test_allowing_the_same_move_twice_is_harmless(self, owner, workspace):
        states = {state.name: state for state in states_of(workspace)}
        pair = {"from_state": states["Backlog"], "to_state": states["Done"]}

        first = workspaces.allow_move(actor=owner, **pair)
        second = workspaces.allow_move(actor=owner, **pair)

        assert first.pk == second.pk

    def test_a_move_cannot_point_at_itself(self, owner, workspace):
        backlog = initial_state(workspace)

        with pytest.raises(Invalid):
            workspaces.allow_move(actor=owner, from_state=backlog, to_state=backlog)

    def test_a_move_cannot_cross_workspaces(self, owner):
        first = workspaces.create(actor=owner, name="Engineering", key="ENG")
        second = workspaces.create(actor=owner, name="Content", key="CON")

        with pytest.raises(Invalid):
            workspaces.allow_move(
                actor=owner, from_state=initial_state(first), to_state=initial_state(second)
            )

    def test_a_member_cannot_change_the_workflow(self, joiner, workspace):
        states = {state.name: state for state in states_of(workspace)}

        with pytest.raises(NotAllowed):
            workspaces.allow_move(
                actor=joiner(), from_state=states["Backlog"], to_state=states["Done"]
            )


class TestStates:
    def test_a_state_can_be_added_at_the_end(self, owner, workspace):
        state = workspaces.add_state(
            actor=owner, workspace=workspace, name="In review", kind=StateKind.ACTIVE
        )

        assert state.position > max(s.position for s in states_of(workspace) if s != state)
        assert states_of(workspace).count() == 6

    def test_names_are_unique_within_a_workspace_whatever_the_casing(self, owner, workspace):
        with pytest.raises(Conflict) as caught:
            workspaces.add_state(
                actor=owner, workspace=workspace, name="backlog", kind="backlog"
            )

        assert caught.value.field == "name"

    def test_a_made_up_kind_is_refused(self, owner, workspace):
        with pytest.raises(Invalid) as caught:
            workspaces.add_state(actor=owner, workspace=workspace, name="Later", kind="someday")

        assert caught.value.field == "kind"

    def test_the_state_new_tasks_start_in_cannot_be_deleted(self, owner, workspace):
        with pytest.raises(Conflict, match="new tasks start in"):
            workspaces.remove_state(actor=owner, state=initial_state(workspace))

    def test_a_workflow_cannot_be_whittled_below_two_states(self, owner, workspace):
        removable = [s for s in states_of(workspace) if not s.is_initial]
        for state in removable[:-1]:
            workspaces.remove_state(actor=owner, state=state)

        with pytest.raises(Conflict, match="at least two"):
            workspaces.remove_state(actor=owner, state=removable[-1])

    def test_only_one_state_can_be_where_tasks_start(self, workspace):
        with pytest.raises(IntegrityError), transaction.atomic():
            WorkflowState.objects.create(
                workspace=workspace, name="Second start", kind="backlog", is_initial=True
            )


class TestArchiving:
    def test_an_archived_workspace_drops_out_of_the_list(self, owner, workspace):
        workspaces.archive(actor=owner, workspace=workspace)

        assert not Workspace.objects.live().filter(pk=workspace.pk).exists()
        assert Workspace.objects.filter(pk=workspace.pk).exists()

    def test_a_member_cannot_archive(self, joiner, workspace):
        with pytest.raises(NotAllowed):
            workspaces.archive(actor=joiner(), workspace=workspace)


def test_workspaces_are_scoped_to_their_organisation(owner, make_org):
    workspaces.create(actor=owner, name="Engineering", key="ENG")
    other = make_org(email="grace@example.test", org_name="Other")
    identity_ops.issue_invite(actor=other)

    assert Workspace.objects.live().filter(org=other.org).count() == 0


class TestDerivedKeysGetOutOfEachOthersWay:
    def test_two_workspaces_with_the_same_name_both_get_created(self, owner):
        first = workspaces.create(actor=owner, name="Engineering")
        second = workspaces.create(actor=owner, name="Engineering")

        assert first.key == "ENG"
        assert second.key == "ENG2"

    def test_a_derived_key_steps_around_one_somebody_already_took(self, owner):
        workspaces.create(actor=owner, name="Something else", key="ENG")

        assert workspaces.create(actor=owner, name="Engineering").key == "ENG2"

    def test_a_key_somebody_typed_still_conflicts_rather_than_shifting(self, owner):
        workspaces.create(actor=owner, name="Engineering", key="ENG")

        with pytest.raises(Conflict) as caught:
            workspaces.create(actor=owner, name="Enterprise", key="ENG")

        assert caught.value.field == "key"


class TestEditingStates:
    def test_renaming_and_recolouring(self, owner, workspace):
        state = initial_state(workspace)

        updated = workspaces.update_state(
            actor=owner, state=state, name="Inbox", color="#2f6df5", kind=StateKind.BACKLOG
        )

        assert (updated.name, updated.color) == ("Inbox", "#2f6df5")

    def test_a_rename_cannot_collide_with_another_state(self, owner, workspace):
        state = initial_state(workspace)

        with pytest.raises(Conflict) as caught:
            workspaces.update_state(actor=owner, state=state, name="done")

        assert caught.value.field == "name"

    def test_a_state_can_keep_its_own_name(self, owner, workspace):
        state = initial_state(workspace)

        assert (
            workspaces.update_state(actor=owner, state=state, name="Backlog").name == "Backlog"
        )

    def test_a_member_cannot_edit_one(self, joiner, workspace):
        with pytest.raises(NotAllowed):
            workspaces.update_state(
                actor=joiner(), state=initial_state(workspace), name="Inbox"
            )


class TestReordering:
    def test_the_given_order_is_the_new_order(self, owner, workspace):
        reversed_ids = [state.id for state in reversed(list(states_of(workspace)))]

        workspaces.reorder_states(actor=owner, workspace=workspace, ordered_ids=reversed_ids)

        assert [state.id for state in states_of(workspace)] == reversed_ids

    def test_a_list_missing_a_state_is_refused(self, owner, workspace):
        ids = [state.id for state in states_of(workspace)][:-1]

        with pytest.raises(Invalid, match="exactly once"):
            workspaces.reorder_states(actor=owner, workspace=workspace, ordered_ids=ids)

    def test_a_list_naming_one_twice_is_refused(self, owner, workspace):
        ids = [state.id for state in states_of(workspace)]

        with pytest.raises(Invalid, match="exactly once"):
            workspaces.reorder_states(
                actor=owner, workspace=workspace, ordered_ids=[ids[0], *ids]
            )

    def test_a_state_from_another_workspace_is_refused(self, owner, workspace):
        other = workspaces.create(actor=owner, name="Content", key="CON")
        ids = [state.id for state in states_of(workspace)][:-1]

        with pytest.raises(Invalid):
            workspaces.reorder_states(
                actor=owner, workspace=workspace, ordered_ids=[*ids, initial_state(other).id]
            )


class TestRestoring:
    def test_an_archived_workspace_comes_back(self, owner, workspace):
        workspaces.archive(actor=owner, workspace=workspace)

        workspaces.restore(actor=owner, workspace=workspace)

        assert Workspace.objects.live().filter(pk=workspace.pk).exists()

    def test_an_archived_workspace_keeps_its_key(self, owner, workspace):
        """ENG-142 has to keep meaning one task, so ENG is never handed on."""
        workspaces.archive(actor=owner, workspace=workspace)

        with pytest.raises(Conflict, match="archived workspace"):
            workspaces.create(actor=owner, name="Enterprise", key=workspace.key)

        assert workspaces.restore(actor=owner, workspace=workspace).archived_at is None

    def test_a_member_cannot_restore(self, owner, joiner, workspace):
        workspaces.archive(actor=owner, workspace=workspace)

        with pytest.raises(NotAllowed):
            workspaces.restore(actor=joiner(), workspace=workspace)
