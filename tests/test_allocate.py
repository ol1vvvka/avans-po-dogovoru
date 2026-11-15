from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from report.allocate import allocate, natural_key
from report.asof import slice_dataset
from report.load import load_dataset
from report.model import (
    Payment,
    PaymentStatus,
    Work,
    WorkAsOf,
    WorkStatus,
)

DATA = Path(__file__).resolve().parents[1] / "data"
AS_OF = date(2026, 11, 10)


@pytest.fixture(scope="module")
def dataset():
    return load_dataset(DATA)


@pytest.fixture(scope="module")
def sliced(dataset):
    return slice_dataset(dataset, AS_OF)


def _contract_parts(sliced, contract_id: str, strategy: str):
    works = [w for w in sliced.works if w.contract_id == contract_id]
    states = {w.work_id: sliced.work_states[w.work_id] for w in works}
    paid = [
        p
        for p in sliced.payments
        if p.contract_id == contract_id
        and sliced.payment_states[p.payment_id].counted_as_paid
    ]
    return allocate(works, states, paid, strategy=strategy)


def test_natural_order_w9_before_w10() -> None:
    assert natural_key("W-9") < natural_key("W-10")
    assert sorted(["W-10", "W-9", "W-2"], key=natural_key) == ["W-2", "W-9", "W-10"]


def test_fifo_w14_no_double_count(sliced) -> None:
    result = _contract_parts(sliced, "D-1", "fifo")
    w14 = result.share("W-14")
    assert w14.paid_linked == Decimal("15000.00")
    assert w14.paid_allocated == Decimal("85000.00")
    assert w14.paid_total == Decimal("100000.00")
    assert w14.to_pay == Decimal("0.00")


def test_fifo_w15_gets_remaining_advance(sliced) -> None:
    result = _contract_parts(sliced, "D-1", "fifo")
    assert result.share("W-11").paid_allocated == Decimal("100000.00")
    assert result.share("W-12").paid_allocated == Decimal("100000.00")
    assert result.share("W-13").paid_allocated == Decimal("0.00")
    assert result.share("W-15").paid_allocated == Decimal("15000.00")
    assert result.share("W-16").paid_allocated == Decimal("0.00")
    assert result.unallocated_advance == Decimal("0.00")
    assert result.pool == Decimal("300000.00")


def test_done_only_unallocated_advances(sliced) -> None:
    d1 = _contract_parts(sliced, "D-1", "done-only")
    d2 = _contract_parts(sliced, "D-2", "done-only")

    assert d1.unallocated_advance == Decimal("15000.00")
    assert d1.share("W-15").paid_allocated == Decimal("0.00")
    assert d1.share("W-16").paid_allocated == Decimal("0.00")
    assert d1.share("W-14").paid_total == Decimal("100000.00")

    assert d2.unallocated_advance == Decimal("25000.00")
    assert d2.share("W-21").paid_allocated == Decimal("20000.00")
    assert d2.share("W-22").paid_allocated == Decimal("30000.00")
    assert d2.share("W-23").paid_allocated == Decimal("0.00")


def test_proportional_shares_sum_to_pool(sliced) -> None:
    d1 = _contract_parts(sliced, "D-1", "proportional")
    d2 = _contract_parts(sliced, "D-2", "proportional")

    assert d1.allocated_total == d1.pool == Decimal("300000.00")
    assert d1.unallocated_advance == Decimal("0.00")
    assert d1.share("W-11").paid_allocated == Decimal("61855.67")
    assert d1.share("W-12").paid_allocated == Decimal("61855.67")
    assert d1.share("W-14").paid_allocated == Decimal("52577.32")
    assert d1.share("W-14").paid_linked == Decimal("15000.00")
    assert d1.share("W-15").paid_allocated == Decimal("61855.67")
    assert d1.share("W-16").paid_allocated == Decimal("61855.67")
    assert d1.share("W-13").paid_allocated == Decimal("0.00")

    assert d2.allocated_total == d2.pool == Decimal("75000.00")
    assert d2.share("W-21").paid_allocated == Decimal("16666.67")
    assert d2.share("W-22").paid_allocated == Decimal("25000.00")
    assert d2.share("W-23").paid_allocated == Decimal("33333.33")


def test_proportional_kopeck_drift() -> None:
    """Пул 0.01 на три работы по 100.00 — ровно одна копейка, без дрейфа."""
    works = [
        Work("W-1", "D-X", "A", Decimal("100.00"), WorkStatus.PLANNED, None, None),
        Work("W-2", "D-X", "B", Decimal("100.00"), WorkStatus.PLANNED, None, None),
        Work("W-3", "D-X", "C", Decimal("100.00"), WorkStatus.PLANNED, None, None),
    ]
    states = {
        w.work_id: WorkAsOf(WorkStatus.PLANNED, True, None, ())
        for w in works
    }
    payments = [
        Payment(
            payment_id="P-X",
            contract_id="D-X",
            work_id=None,
            purpose="pool",
            amount=Decimal("0.01"),
            status=PaymentStatus.PAID,
            created_at=date(2026, 1, 1),
            paid_at=date(2026, 1, 2),
            refunded_at=None,
        )
    ]
    result = allocate(works, states, payments, strategy="proportional")
    shares = [result.share(w.work_id).paid_allocated for w in works]
    assert sum(shares, Decimal("0")) == Decimal("0.01")
    assert result.unallocated_advance == Decimal("0.00")
    assert shares.count(Decimal("0.01")) == 1
    assert shares.count(Decimal("0.00")) == 2
    # Тай-брейк по натуральному work_id: копейка у W-1.
    assert result.share("W-1").paid_allocated == Decimal("0.01")


def test_overpaid_by_linked_payments() -> None:
    work = Work(
        "W-O",
        "D-X",
        "Переплата",
        Decimal("100.00"),
        WorkStatus.DONE,
        date(2026, 10, 1),
        None,
    )
    states = {
        "W-O": WorkAsOf(WorkStatus.DONE, True, date(2026, 10, 1), ()),
    }
    payments = [
        Payment(
            payment_id="P-L",
            contract_id="D-X",
            work_id="W-O",
            purpose="linked",
            amount=Decimal("120.00"),
            status=PaymentStatus.PAID,
            created_at=date(2026, 9, 1),
            paid_at=date(2026, 9, 2),
            refunded_at=None,
        ),
        Payment(
            payment_id="P-P",
            contract_id="D-X",
            work_id=None,
            purpose="pool",
            amount=Decimal("50.00"),
            status=PaymentStatus.PAID,
            created_at=date(2026, 9, 1),
            paid_at=date(2026, 9, 2),
            refunded_at=None,
        ),
    ]
    result = allocate([work], states, payments, strategy="fifo")
    row = result.share("W-O")
    assert row.paid_linked == Decimal("120.00")
    assert row.paid_allocated == Decimal("0.00")
    assert row.need == Decimal("0.00")
    assert row.overpaid_linked == Decimal("20.00")
    assert row.to_pay == Decimal("0.00")
    assert row.overpaid == Decimal("20.00")
    assert result.unallocated_advance == Decimal("50.00")


def test_pool_exceeds_total_need() -> None:
    works = [
        Work("W-A", "D-X", "A", Decimal("30.00"), WorkStatus.DONE, date(2026, 1, 1), None),
        Work("W-B", "D-X", "B", Decimal("20.00"), WorkStatus.PLANNED, None, None),
    ]
    states = {
        "W-A": WorkAsOf(WorkStatus.DONE, True, date(2026, 1, 1), ()),
        "W-B": WorkAsOf(WorkStatus.PLANNED, True, None, ()),
    }
    payments = [
        Payment(
            payment_id="P-P",
            contract_id="D-X",
            work_id=None,
            purpose="pool",
            amount=Decimal("100.00"),
            status=PaymentStatus.PAID,
            created_at=date(2026, 1, 1),
            paid_at=date(2026, 1, 2),
            refunded_at=None,
        )
    ]

    fifo = allocate(works, states, payments, strategy="fifo")
    assert fifo.share("W-A").paid_allocated == Decimal("30.00")
    assert fifo.share("W-B").paid_allocated == Decimal("20.00")
    assert fifo.unallocated_advance == Decimal("50.00")

    prop = allocate(works, states, payments, strategy="proportional")
    assert prop.share("W-A").paid_allocated == Decimal("30.00")
    assert prop.share("W-B").paid_allocated == Decimal("20.00")
    assert prop.unallocated_advance == Decimal("50.00")
    assert prop.allocated_total == Decimal("50.00")


def test_cancelled_work_gets_nothing_from_pool(sliced) -> None:
    result = _contract_parts(sliced, "D-1", "fifo")
    w13 = result.share("W-13")
    assert w13.status is WorkStatus.CANCELLED
    assert w13.paid_allocated == Decimal("0.00")
    assert w13.need == Decimal("0.00")
    assert w13.to_pay == Decimal("0.00")


def test_fifo_d2_matches_expected(sliced) -> None:
    result = _contract_parts(sliced, "D-2", "fifo")
    assert result.share("W-21").paid_allocated == Decimal("20000.00")
    assert result.share("W-22").paid_allocated == Decimal("30000.00")
    assert result.share("W-23").paid_allocated == Decimal("25000.00")
    assert result.unallocated_advance == Decimal("0.00")
