"""주문 상태 전이와 중복 주문 방지용 상태기계."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


ACTIVE_STATES = {"NEW", "SUBMITTED", "PARTIAL"}
TERMINAL_STATES = {"FILLED", "CANCELLED", "REJECTED", "EXPIRED"}

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "NEW": {"SUBMITTED", "REJECTED", "EXPIRED"},
    "SUBMITTED": {"PARTIAL", "FILLED", "CANCELLED", "REJECTED", "EXPIRED"},
    "PARTIAL": {"PARTIAL", "FILLED", "CANCELLED", "REJECTED", "EXPIRED"},
    "FILLED": set(),
    "CANCELLED": set(),
    "REJECTED": set(),
    "EXPIRED": set(),
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _normalize_state(state: str) -> str:
    raw = str(state or "").upper().strip()
    if raw in ALLOWED_TRANSITIONS:
        return raw
    return ""


def _normalize_key(value: str) -> str:
    return str(value or "").upper().strip()


@dataclass
class OrderStateRecord:
    order_no: str
    logical_key: str
    state: str
    created_at: str
    updated_at: str
    meta: dict[str, Any] = field(default_factory=dict)
    history: list[dict[str, Any]] = field(default_factory=list)


class OrderStateMachine:
    """런타임 주문 상태를 추적한다."""

    def __init__(self) -> None:
        self._records: dict[str, OrderStateRecord] = {}
        self._active_order_no_by_key: dict[str, str] = {}

    def begin_order(
        self,
        *,
        logical_key: str,
        suggested_order_no: str,
        meta: dict[str, Any] | None = None,
    ) -> tuple[str, bool, str]:
        key = _normalize_key(logical_key)
        order_no = str(suggested_order_no or "").strip()
        if not key or not order_no:
            return "", False, "invalid_input"

        active_order_no = str(self._active_order_no_by_key.get(key) or "").strip()
        if active_order_no:
            active = self._records.get(active_order_no)
            if isinstance(active, OrderStateRecord) and str(active.state) in ACTIVE_STATES:
                if isinstance(meta, dict) and meta:
                    active.meta.update(dict(meta))
                    active.updated_at = _now_iso()
                return active_order_no, False, "duplicate_active"
            self._active_order_no_by_key.pop(key, None)

        if order_no in self._records:
            rec = self._records[order_no]
            if rec.state in ACTIVE_STATES:
                self._active_order_no_by_key[key] = order_no
                return order_no, False, "duplicate_order_no_active"
            order_no = f"{order_no}-{int(time.time() * 1000)}"

        now_iso = _now_iso()
        record = OrderStateRecord(
            order_no=order_no,
            logical_key=key,
            state="NEW",
            created_at=now_iso,
            updated_at=now_iso,
            meta=dict(meta or {}),
            history=[
                {
                    "at": now_iso,
                    "from": "",
                    "to": "NEW",
                    "reason": "begin",
                }
            ],
        )
        self._records[order_no] = record
        self._active_order_no_by_key[key] = order_no
        return order_no, True, "created"

    def transition(
        self,
        *,
        order_no: str,
        to_state: str,
        meta: dict[str, Any] | None = None,
        reason: str = "",
    ) -> tuple[bool, str]:
        key = str(order_no or "").strip()
        next_state = _normalize_state(to_state)
        if not key or not next_state:
            return False, "invalid_input"
        record = self._records.get(key)
        if not isinstance(record, OrderStateRecord):
            return False, "not_found"

        prev_state = str(record.state or "")
        if prev_state == next_state:
            if isinstance(meta, dict) and meta:
                record.meta.update(dict(meta))
            record.updated_at = _now_iso()
            return True, "idempotent"

        allowed = ALLOWED_TRANSITIONS.get(prev_state, set())
        if next_state not in allowed:
            return False, "invalid_transition"

        now_iso = _now_iso()
        record.state = next_state
        record.updated_at = now_iso
        if isinstance(meta, dict) and meta:
            record.meta.update(dict(meta))
        record.history.append(
            {
                "at": now_iso,
                "from": prev_state,
                "to": next_state,
                "reason": str(reason or "").strip(),
            }
        )

        if next_state in TERMINAL_STATES:
            if self._active_order_no_by_key.get(record.logical_key) == key:
                self._active_order_no_by_key.pop(record.logical_key, None)
        else:
            self._active_order_no_by_key[record.logical_key] = key
        return True, "transitioned"

    def get_state(self, *, order_no: str) -> str:
        record = self._records.get(str(order_no or "").strip())
        if isinstance(record, OrderStateRecord):
            return str(record.state or "")
        return ""

    def get_active_order_no(self, *, logical_key: str) -> str:
        key = _normalize_key(logical_key)
        if not key:
            return ""
        active_order_no = str(self._active_order_no_by_key.get(key) or "").strip()
        if not active_order_no:
            return ""
        record = self._records.get(active_order_no)
        if not isinstance(record, OrderStateRecord):
            return ""
        if str(record.state or "") not in ACTIVE_STATES:
            self._active_order_no_by_key.pop(key, None)
            return ""
        return active_order_no

    def iter_active_records(self, *, market: str = "") -> list[OrderStateRecord]:
        market_key = _normalize_key(market)
        rows: list[OrderStateRecord] = []
        for logical_key, order_no in list(self._active_order_no_by_key.items()):
            record = self._records.get(str(order_no or "").strip())
            if not isinstance(record, OrderStateRecord):
                continue
            if str(record.state or "") not in ACTIVE_STATES:
                continue
            if market_key and not logical_key.startswith(f"{market_key}:"):
                continue
            rows.append(record)
        return rows
