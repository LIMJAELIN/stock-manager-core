from __future__ import annotations

from services.order_state_machine import OrderStateMachine


def test_order_state_machine_tracks_transition_and_releases_active_key() -> None:
    fsm = OrderStateMachine()
    order_no, created, reason = fsm.begin_order(
        logical_key="DEMO:REQUEST",
        suggested_order_no="demo-order-1",
        meta={"symbol": "DEMO01"},
    )
    assert created is True
    assert reason == "created"
    assert order_no == "demo-order-1"

    ok, status = fsm.transition(order_no=order_no, to_state="SUBMITTED", reason="submit")
    assert ok is True
    assert status == "transitioned"
    assert fsm.get_state(order_no=order_no) == "SUBMITTED"
    assert fsm.get_active_order_no(logical_key="DEMO:REQUEST") == order_no

    ok, status = fsm.transition(order_no=order_no, to_state="FILLED", reason="filled")
    assert ok is True
    assert status == "transitioned"
    assert fsm.get_state(order_no=order_no) == "FILLED"
    assert fsm.get_active_order_no(logical_key="DEMO:REQUEST") == ""


def test_order_state_machine_reuses_active_order_on_duplicate_begin() -> None:
    fsm = OrderStateMachine()
    first, created, _reason = fsm.begin_order(
        logical_key="DEMO:REQUEST",
        suggested_order_no="demo-order-1",
    )
    assert created is True

    second, created, reason = fsm.begin_order(
        logical_key="DEMO:REQUEST",
        suggested_order_no="demo-order-2",
    )
    assert created is False
    assert reason == "duplicate_active"
    assert second == first


def test_order_state_machine_rejects_invalid_transition() -> None:
    fsm = OrderStateMachine()
    order_no, created, _ = fsm.begin_order(
        logical_key="DEMO:REQUEST",
        suggested_order_no="demo-order-1",
    )
    assert created is True
    ok, status = fsm.transition(order_no=order_no, to_state="FILLED", reason="skip_submit")
    assert ok is False
    assert status == "invalid_transition"
    assert fsm.get_state(order_no=order_no) == "NEW"
