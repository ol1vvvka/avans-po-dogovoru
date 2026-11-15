from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from report.build import (
    build_report,
    check_report_invariants,
    contract_row,
    issues_with_code,
    work_row,
)
from report.load import load_dataset
from report.model import WorkStatus

DATA = Path(__file__).resolve().parents[1] / "data"
STRATEGIES = ("fifo", "proportional", "done-only")
INVARIANT_DATES = (
    date(2026, 8, 25),
    date(2026, 9, 5),
    date(2026, 10, 11),
    date(2026, 10, 12),
    date(2026, 11, 11),
    date(2026, 11, 10),
    date(2026, 11, 13),
)


@pytest.fixture(scope="module")
def dataset():
    return load_dataset(DATA)


def test_d1_amount_gap_and_warning_on_2026_11_10(dataset) -> None:
    report = build_report(dataset, date(2026, 11, 10), strategy="fifo")
    d1 = contract_row(report, "D-1")
    assert d1.works_price_active == Decimal("500000.00")
    assert d1.works_price_cancelled == Decimal("100000.00")
    assert d1.amount_gap == Decimal("100000.00")
    assert d1.to_pay_by_works == Decimal("185000.00")
    assert d1.to_pay_by_contract == Decimal("285000.00")
    assert d1.paid_total == Decimal("315000.00")
    assert d1.queued_amount == Decimal("150000.00")

    mismatches = issues_with_code(report, "CONTRACT_SUM_MISMATCH")
    assert len(mismatches) == 1
    assert mismatches[0].entity_id == "D-1"
    assert "600 000.00" in mismatches[0].message
    assert "500 000.00" in mismatches[0].message
    assert "100 000.00" in mismatches[0].message
    assert "W-13" in mismatches[0].message


def test_d2_overpaid_on_2026_11_13(dataset) -> None:
    report = build_report(dataset, date(2026, 11, 13), strategy="fifo")
    d2 = contract_row(report, "D-2")
    assert d2.paid_total == Decimal("95000.00")
    assert d2.unallocated_advance == Decimal("5000.00")
    assert d2.overpaid == Decimal("5000.00")
    assert d2.to_pay_by_works == Decimal("0.00")
    assert d2.to_pay_by_contract == Decimal("0.00")

    over = issues_with_code(report, "CONTRACT_OVERPAID")
    assert any(i.entity_id == "D-2" for i in over)
    assert "5 000.00" in over[0].message

    for work_id in ("W-21", "W-22", "W-23"):
        row = work_row(report, work_id)
        assert row.to_pay == Decimal("0.00")
        assert row.status_as_of is WorkStatus.DONE


def test_cancelled_work_no_to_pay(dataset) -> None:
    report = build_report(dataset, date(2026, 11, 10), strategy="fifo")
    w13 = work_row(report, "W-13")
    assert w13.status_as_of is WorkStatus.CANCELLED
    assert w13.price == Decimal("100000.00")
    assert w13.paid_total == Decimal("0.00")
    assert w13.to_pay == Decimal("0.00")
    assert w13.paid_allocated == Decimal("0.00")


def test_total_row_on_2026_11_10(dataset) -> None:
    report = build_report(dataset, date(2026, 11, 10), strategy="fifo")
    assert report.total.contract_id == "TOTAL"
    assert report.total.paid_total == Decimal("390000.00")
    assert report.total.to_pay_by_works == Decimal("200000.00")
    assert report.total.to_pay_by_contract == Decimal("300000.00")
    assert report.total.amount_gap == Decimal("100000.00")
    assert report.total.queued_amount == Decimal("150000.00")


def test_advance_on_planned_info(dataset) -> None:
    report = build_report(dataset, date(2026, 11, 10), strategy="fifo")
    planned = issues_with_code(report, "ADVANCE_ON_PLANNED")
    entities = {i.entity_id for i in planned}
    assert "W-15" in entities
    assert "W-23" in entities


@pytest.mark.parametrize("strategy", STRATEGIES)
@pytest.mark.parametrize("as_of", INVARIANT_DATES)
def test_invariants_all_strategies_and_dates(dataset, strategy: str, as_of: date) -> None:
    report = build_report(dataset, as_of, strategy=strategy, check=True)
    check_report_invariants(report, dataset)

    # Инвариант 2 явно: net «осталось» одинаков для стратегий без переплат.
    for row in report.contracts:
        if row.overpaid > 0:
            continue
        net = row.to_pay_by_works - row.unallocated_advance
        expected = row.works_price_active - row.paid_total
        assert net == expected


def test_invariant2_independent_of_strategy_on_2026_11_10(dataset) -> None:
    nets = {}
    for strategy in STRATEGIES:
        report = build_report(dataset, date(2026, 11, 10), strategy=strategy)
        for row in report.contracts:
            nets.setdefault(row.contract_id, set()).add(
                row.to_pay_by_works - row.unallocated_advance
            )
    assert nets["D-1"] == {Decimal("185000.00")}
    assert nets["D-2"] == {Decimal("15000.00")}


@pytest.mark.parametrize(
    "strategy, advance_ids, d1_to_pay_works, d1_unalloc, d2_unalloc",
    [
        # FIFO: хвост пула на W-15 (D-1) и W-23 (D-2) — см. EXPECTED §1 / SPEC ADVANCE_ON_PLANNED.
        # (не только {"W-15"}: W-23 тоже planned и получает 25000 из пула.)
        ("fifo", {"W-15", "W-23"}, Decimal("185000.00"), Decimal("0.00"), Decimal("0.00")),
        (
            "proportional",
            {"W-15", "W-16", "W-23"},
            Decimal("185000.00"),
            Decimal("0.00"),
            Decimal("0.00"),
        ),
        ("done-only", set(), Decimal("200000.00"), Decimal("15000.00"), Decimal("25000.00")),
    ],
)
def test_strategy_divergence_on_2026_11_10(
    dataset,
    strategy: str,
    advance_ids: set[str],
    d1_to_pay_works: Decimal,
    d1_unalloc: Decimal,
    d2_unalloc: Decimal,
) -> None:
    report = build_report(dataset, date(2026, 11, 10), strategy=strategy)
    d1 = contract_row(report, "D-1")
    d2 = contract_row(report, "D-2")

    assert d1.paid_total == Decimal("315000.00")
    assert d2.paid_total == Decimal("75000.00")
    assert d1.to_pay_by_works == d1_to_pay_works
    assert d1.unallocated_advance == d1_unalloc
    assert d2.unallocated_advance == d2_unalloc

    planned_ids = {i.entity_id for i in issues_with_code(report, "ADVANCE_ON_PLANNED")}
    assert planned_ids == advance_ids

    if strategy == "done-only":
        unalloc = {
            i.entity_id: i
            for i in issues_with_code(report, "ADVANCE_UNALLOCATED")
        }
        assert set(unalloc) == {"D-1", "D-2"}
        assert "15 000.00" in unalloc["D-1"].message
        assert "25 000.00" in unalloc["D-2"].message
    else:
        assert issues_with_code(report, "ADVANCE_UNALLOCATED") == []


def test_payments_after_date_do_not_affect_2026_11_10(dataset) -> None:
    report = build_report(dataset, date(2026, 11, 10), strategy="fifo")
    assert contract_row(report, "D-2").paid_total == Decimal("75000.00")
    after = issues_with_code(report, "PAYMENT_AFTER_DATE")
    assert any(i.entity_id == "P-8" for i in after)


def test_work_flags_include_warnings(dataset) -> None:
    # Синтетика через дату, где W-23 ещё planned с авансом — flags на работах
    # из WARNING_CODES; WORK_ACCEPTED_AFTER_DATE — info, не в flags.
    report = build_report(dataset, date(2026, 11, 10), strategy="fifo")
    w23 = work_row(report, "W-23")
    assert w23.status_as_of is WorkStatus.PLANNED
    assert "WORK_ACCEPTED_AFTER_DATE" not in w23.flags
