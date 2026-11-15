from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from report.asof import (
    contract_is_signed,
    payment_state,
    slice_dataset,
    work_state,
)
from report.load import load_dataset
from report.model import PaymentAsOfKind, Work, WorkStatus

DATA = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(scope="module")
def dataset():
    return load_dataset(DATA)


def _work(dataset, work_id: str):
    return next(w for w in dataset.works if w.work_id == work_id)


def _payment(dataset, payment_id: str):
    return next(p for p in dataset.payments if p.payment_id == payment_id)


def _contract(dataset, contract_id: str):
    return next(c for c in dataset.contracts if c.contract_id == contract_id)


def _codes(issues) -> set[str]:
    return {i.code for i in issues}


def test_w23_acceptance_boundary(dataset) -> None:
    w23 = _work(dataset, "W-23")
    before = work_state(w23, date(2026, 11, 10))
    on_day = work_state(w23, date(2026, 11, 11))

    assert before.status is WorkStatus.PLANNED
    assert before.in_obligation is True
    assert before.event_date is None
    assert "WORK_ACCEPTED_AFTER_DATE" in _codes(before.issues)

    assert on_day.status is WorkStatus.DONE
    assert on_day.in_obligation is True
    assert on_day.event_date == date(2026, 11, 11)
    assert "WORK_ACCEPTED_AFTER_DATE" not in _codes(on_day.issues)


def test_w13_cancellation_boundary(dataset) -> None:
    w13 = _work(dataset, "W-13")
    day_before = work_state(w13, date(2026, 10, 11))
    on_day = work_state(w13, date(2026, 10, 12))

    assert day_before.status is WorkStatus.PLANNED
    assert day_before.in_obligation is True
    assert "WORK_CANCELLED" not in _codes(day_before.issues)

    assert on_day.status is WorkStatus.CANCELLED
    assert on_day.in_obligation is False
    assert on_day.event_date == date(2026, 10, 12)
    assert "WORK_CANCELLED" in _codes(on_day.issues)


def test_p2_refund_is_interval(dataset) -> None:
    p2 = _payment(dataset, "P-2")
    inside = payment_state(p2, date(2026, 9, 5))
    after = payment_state(p2, date(2026, 11, 10))

    assert inside.kind is PaymentAsOfKind.PAID
    assert inside.counted_as_paid is True
    assert "REFUND_PENDING" in _codes(inside.issues)

    assert after.kind is PaymentAsOfKind.REFUNDED
    assert after.counted_as_paid is False
    assert "PAYMENT_REFUNDED" in _codes(after.issues)


def test_p2_refund_window_d1_paid_350000_on_2026_09_05(dataset) -> None:
    """Возврат P-2 — интервал: на 05.09 деньги у подрядчика, с 10.09 — нет.

    На 05.09 в «выплачено» D-1: P-1 300000 + P-2 50000 = 350000.
    На 10.09 refunded_at <= D → P-2 исключён; остаётся только P-1 = 300000
    (не 250000: P-1 в данных именно 300000.00).
    """
    from report.build import build_report, contract_row

    report_inside = build_report(dataset, date(2026, 9, 5), strategy="fifo")
    assert contract_row(report_inside, "D-1").paid_total == Decimal("350000.00")

    p2 = _payment(dataset, "P-2")
    assert payment_state(p2, date(2026, 9, 5)).counted_as_paid is True
    assert payment_state(p2, date(2026, 9, 10)).counted_as_paid is False
    assert payment_state(p2, date(2026, 9, 11)).counted_as_paid is False

    report_after = build_report(dataset, date(2026, 9, 11), strategy="fifo")
    assert contract_row(report_after, "D-1").paid_total == Decimal("300000.00")


def test_p8_after_date_boundary(dataset) -> None:
    p8 = _payment(dataset, "P-8")
    on_10 = payment_state(p8, date(2026, 11, 10))
    on_13 = payment_state(p8, date(2026, 11, 13))

    assert on_10.counted_as_paid is False
    assert on_10.kind is PaymentAsOfKind.AFTER_DATE
    assert "PAYMENT_AFTER_DATE" in _codes(on_10.issues)

    assert on_13.counted_as_paid is True
    assert on_13.kind is PaymentAsOfKind.PAID
    assert "PAYMENT_AFTER_DATE" not in _codes(on_13.issues)


def test_p4_always_queued_while_unpaid(dataset) -> None:
    p4 = _payment(dataset, "P-4")
    for day in (date(2026, 11, 1), date(2026, 11, 10), date(2026, 11, 13)):
        state = payment_state(p4, day)
        assert state.kind is PaymentAsOfKind.QUEUED
        assert state.counted_as_paid is False
        assert state.counted_as_queued is True
        assert "PAYMENT_QUEUED" in _codes(state.issues)


def test_d2_excluded_before_signing(dataset) -> None:
    d2 = _contract(dataset, "D-2")
    assert contract_is_signed(d2, date(2026, 9, 5)) is False
    assert contract_is_signed(d2, date(2026, 9, 20)) is True

    sliced = slice_dataset(dataset, date(2026, 9, 5))
    assert {c.contract_id for c in sliced.contracts} == {"D-1"}
    assert all(w.contract_id == "D-1" for w in sliced.works)
    assert all(p.contract_id == "D-1" for p in sliced.payments)
    assert "CONTRACT_NOT_SIGNED_YET" in _codes(sliced.issues)
    assert any(i.entity_id == "D-2" for i in sliced.issues)


def test_inclusive_boundaries_on_signed_and_paid(dataset) -> None:
    d1 = _contract(dataset, "D-1")
    assert contract_is_signed(d1, date(2026, 8, 25)) is True
    assert contract_is_signed(d1, date(2026, 8, 24)) is False

    p1 = _payment(dataset, "P-1")
    assert payment_state(p1, date(2026, 9, 1)).counted_as_paid is True
    assert payment_state(p1, date(2026, 8, 31)).counted_as_paid is False


def test_dump_status_not_trusted_for_works(dataset) -> None:
    assert _work(dataset, "W-23").status is WorkStatus.DONE
    assert work_state(_work(dataset, "W-23"), date(2026, 11, 10)).status is WorkStatus.PLANNED

    assert _work(dataset, "W-13").status is WorkStatus.CANCELLED
    assert work_state(_work(dataset, "W-13"), date(2026, 10, 11)).status is WorkStatus.PLANNED


def test_cancellation_priority_over_completion() -> None:
    work = Work(
        work_id="W-X",
        contract_id="D-1",
        title="оба события",
        price=Decimal("1.00"),
        status=WorkStatus.DONE,
        completed_at=date(2026, 10, 1),
        cancelled_at=date(2026, 10, 5),
    )
    state = work_state(work, date(2026, 10, 10))
    assert state.status is WorkStatus.CANCELLED
    assert state.in_obligation is False


def test_done_without_date_treated_as_done() -> None:
    work = Work(
        work_id="W-Y",
        contract_id="D-1",
        title="без даты",
        price=Decimal("1.00"),
        status=WorkStatus.DONE,
        completed_at=None,
        cancelled_at=None,
    )
    state = work_state(work, date(2026, 11, 10))
    assert state.status is WorkStatus.DONE
    assert state.in_obligation is True
    assert "DONE_WITHOUT_DATE" in _codes(state.issues)


def test_cancelled_without_date_treated_as_cancelled() -> None:
    work = Work(
        work_id="W-Z",
        contract_id="D-1",
        title="отмена без даты",
        price=Decimal("1.00"),
        status=WorkStatus.CANCELLED,
        completed_at=None,
        cancelled_at=None,
    )
    state = work_state(work, date(2026, 11, 10))
    assert state.status is WorkStatus.CANCELLED
    assert state.in_obligation is False
    assert "CANCELLED_WITHOUT_DATE" in _codes(state.issues)


def test_status_date_conflict_trusts_completed_at() -> None:
    work = Work(
        work_id="W-P",
        contract_id="D-1",
        title="planned но принята",
        price=Decimal("1.00"),
        status=WorkStatus.PLANNED,
        completed_at=date(2026, 10, 1),
        cancelled_at=None,
    )
    state = work_state(work, date(2026, 11, 10))
    assert state.status is WorkStatus.DONE
    assert "STATUS_DATE_CONFLICT" in _codes(state.issues)
