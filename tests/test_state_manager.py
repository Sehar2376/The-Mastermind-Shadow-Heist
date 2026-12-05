"""Tests for the state stack. No pygame needed."""

from core.events import Action
from core.state_manager import State, StateId, StateManager


class Dummy(State):
    """Records what happens to it."""

    state_id = StateId.HEADQUARTERS

    def __init__(self, manager: StateManager, name: str, log: list[str], overlay: bool = False) -> None:
        super().__init__(manager)
        self.name = name
        self.log = log
        self.is_overlay = overlay
        self.updates = 0

    def on_enter(self) -> None:
        self.log.append(f"enter {self.name}")

    def on_exit(self) -> None:
        self.log.append(f"exit {self.name}")

    def handle_action(self, action: Action) -> None:
        self.log.append(f"{self.name} got {action.name}")

    def update(self, dt: float) -> None:
        self.updates += 1


def test_requests_are_queued_until_applied() -> None:
    manager, log = StateManager(), []
    manager.push(Dummy(manager, "A", log))
    assert manager.depth == 0
    manager.apply_pending()
    assert manager.depth == 1 and log == ["enter A"]


def test_only_top_state_gets_actions_and_updates() -> None:
    manager, log = StateManager(), []
    a, b = Dummy(manager, "A", log), Dummy(manager, "B", log)
    manager.push(a); manager.push(b); manager.apply_pending()
    manager.handle_action(Action.CONFIRM)
    manager.update(0.1)
    assert "B got CONFIRM" in log and "A got CONFIRM" not in log
    assert (a.updates, b.updates) == (0, 1)


def test_pop_resumes_state_below() -> None:
    manager, log = StateManager(), []
    a, b = Dummy(manager, "A", log), Dummy(manager, "B", log)
    manager.push(a); manager.push(b); manager.apply_pending()
    manager.pop(); manager.apply_pending()
    assert manager.current is a and log[-1] == "exit B"


def test_switch_replaces_top() -> None:
    manager, log = StateManager(), []
    manager.push(Dummy(manager, "A", log)); manager.apply_pending()
    manager.switch(Dummy(manager, "B", log)); manager.apply_pending()
    assert manager.depth == 1 and log == ["enter A", "exit A", "enter B"]


def test_reset_clears_whole_stack_top_first() -> None:
    manager, log = StateManager(), []
    manager.push(Dummy(manager, "A", log)); manager.push(Dummy(manager, "B", log))
    manager.apply_pending()
    manager.reset(Dummy(manager, "C", log)); manager.apply_pending()
    assert manager.depth == 1 and log[-3:] == ["exit B", "exit A", "enter C"]


def test_pop_on_empty_stack_does_not_crash() -> None:
    manager = StateManager()
    manager.pop(); manager.apply_pending()
    assert manager.current is None


def test_visible_states_stop_at_first_non_overlay() -> None:
    manager, log = StateManager(), []
    base, over = Dummy(manager, "base", log), Dummy(manager, "over", log, overlay=True)
    manager.push(Dummy(manager, "bottom", log)); manager.push(base); manager.push(over)
    manager.apply_pending()
    assert manager.visible_states() == [base, over]


def test_state_can_request_changes_from_on_enter() -> None:
    manager, log = StateManager(), []

    class Chain(Dummy):
        def on_enter(self) -> None:
            super().on_enter()
            manager.push(Dummy(manager, "child", log))

    manager.push(Chain(manager, "parent", log)); manager.apply_pending()
    assert manager.depth == 2 and log == ["enter parent", "enter child"]


def test_quit_flag() -> None:
    manager = StateManager()
    assert not manager.should_quit
    manager.request_quit()
    assert manager.should_quit
