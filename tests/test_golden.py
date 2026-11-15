"""Golden-эталоны скопированы из spec/EXPECTED.md.

Соответствие блоков:
- FIFO_2026_11_10_WORKS -> EXPECTED.md §1 (2026-11-10, fifo), таблица работ D-1/D-2
- FIFO_2026_11_10_CONTRACTS -> EXPECTED.md §1 (2026-11-10, fifo), таблица договоров + TOTAL
- FIFO_2026_11_10_ISSUES -> EXPECTED.md §1 (2026-11-10, fifo), ожидаемые предупреждения
- PROP_2026_11_10_WORKS -> EXPECTED.md §2 (2026-11-10, proportional), таблица работ
- GOLDEN[(2026-11-10, proportional)].contracts -> EXPECTED.md §2 (итоги договоров = §1)
- DONE_2026_11_10_WORKS -> EXPECTED.md §3 (2026-11-10, done-only), таблица работ
- DONE_2026_11_10_CONTRACTS -> EXPECTED.md §3 (2026-11-10, done-only), показатели D-1/D-2
- GOLDEN[(2026-11-13, fifo)] -> EXPECTED.md §4 (2026-11-13, fifo), переплата D-2
- GOLDEN[(2026-11-11, fifo)] -> EXPECTED.md §4 (2026-11-11, fifo), граница приёмки W-23
- GOLDEN[(2026-10-12, fifo)] -> EXPECTED.md §4 (2026-10-12, fifo), граница отмены W-13
- GOLDEN[(2026-10-11, fifo)] -> EXPECTED.md §4 (2026-10-11, fifo), день до отмены W-13
- GOLDEN[(2026-09-05, fifo)] -> EXPECTED.md §4 (2026-09-05, fifo), окно возврата P-2
- GOLDEN[(2026-09-05, done-only)] -> EXPECTED.md §4 (2026-09-05, done-only)
- GOLDEN[(2026-08-25, fifo)] -> EXPECTED.md §4 (2026-08-25, fifo), день подписания D-1

Не менять эти числа без изменения spec/EXPECTED.md.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from report.build import build_report
from report.load import load_dataset

DATA = Path(__file__).resolve().parents[1] / "data"

# --- Эталоны из spec/EXPECTED.md (скопированы вручную; не импортировать из report/) ---

D = Decimal


def _work(
    work_id: str,
    status: str,
    price: str,
    linked: str,
    allocated: str,
    paid: str,
    to_pay: str,
) -> dict[str, Any]:
    return {
        "work_id": work_id,
        "status": status,
        "price": D(price),
        "paid_linked": D(linked),
        "paid_allocated": D(allocated),
        "paid_total": D(paid),
        "to_pay": D(to_pay),
    }


# EXPECTED §1 — 2026-11-10 fifo
FIFO_2026_11_10_WORKS = [
    _work("W-11", "done", "100000.00", "0.00", "100000.00", "100000.00", "0.00"),
    _work("W-12", "done", "100000.00", "0.00", "100000.00", "100000.00", "0.00"),
    _work("W-13", "cancelled", "100000.00", "0.00", "0.00", "0.00", "0.00"),
    _work("W-14", "done", "100000.00", "15000.00", "85000.00", "100000.00", "0.00"),
    _work("W-15", "planned", "100000.00", "0.00", "15000.00", "15000.00", "85000.00"),
    _work("W-16", "planned", "100000.00", "0.00", "0.00", "0.00", "100000.00"),
    _work("W-21", "done", "20000.00", "0.00", "20000.00", "20000.00", "0.00"),
    _work("W-22", "done", "30000.00", "0.00", "30000.00", "30000.00", "0.00"),
    _work("W-23", "planned", "40000.00", "0.00", "25000.00", "25000.00", "15000.00"),
]

FIFO_2026_11_10_CONTRACTS = {
    "D-1": {
        "contract_amount": D("600000.00"),
        "works_price_active": D("500000.00"),
        "works_price_cancelled": D("100000.00"),
        "paid_total": D("315000.00"),
        "paid_linked": D("15000.00"),
        "paid_allocated": D("300000.00"),
        "unallocated_advance": D("0.00"),
        "to_pay_by_works": D("185000.00"),
        "to_pay_by_contract": D("285000.00"),
        "amount_gap": D("100000.00"),
        "overpaid": D("0.00"),
        "queued_amount": D("150000.00"),
    },
    "D-2": {
        "contract_amount": D("90000.00"),
        "works_price_active": D("90000.00"),
        "works_price_cancelled": D("0.00"),
        "paid_total": D("75000.00"),
        "paid_linked": D("0.00"),
        "paid_allocated": D("75000.00"),
        "unallocated_advance": D("0.00"),
        "to_pay_by_works": D("15000.00"),
        "to_pay_by_contract": D("15000.00"),
        "amount_gap": D("0.00"),
        "overpaid": D("0.00"),
        "queued_amount": D("0.00"),
    },
    "TOTAL": {
        "contract_amount": D("690000.00"),
        "works_price_active": D("590000.00"),
        "works_price_cancelled": D("100000.00"),
        "paid_total": D("390000.00"),
        "paid_linked": D("15000.00"),
        "paid_allocated": D("375000.00"),
        "unallocated_advance": D("0.00"),
        "to_pay_by_works": D("200000.00"),
        "to_pay_by_contract": D("300000.00"),
        "amount_gap": D("100000.00"),
        "overpaid": D("0.00"),
        "queued_amount": D("150000.00"),
    },
}

FIFO_2026_11_10_ISSUES = {
    ("CONTRACT_SUM_MISMATCH", "D-1"),
    ("WORK_CANCELLED", "W-13"),
    ("WORK_ACCEPTED_AFTER_DATE", "W-23"),
    ("ADVANCE_ON_PLANNED", "W-15"),
    ("ADVANCE_ON_PLANNED", "W-23"),
    ("PAYMENT_REFUNDED", "P-2"),
    ("PAYMENT_QUEUED", "P-4"),
    ("PAYMENT_AFTER_DATE", "P-8"),
}

# EXPECTED §2 — proportional works (договорные итоги как у fifo)
PROP_2026_11_10_WORKS = [
    _work("W-11", "done", "100000.00", "0.00", "61855.67", "61855.67", "38144.33"),
    _work("W-12", "done", "100000.00", "0.00", "61855.67", "61855.67", "38144.33"),
    _work("W-13", "cancelled", "100000.00", "0.00", "0.00", "0.00", "0.00"),
    _work("W-14", "done", "100000.00", "15000.00", "52577.32", "67577.32", "32422.68"),
    _work("W-15", "planned", "100000.00", "0.00", "61855.67", "61855.67", "38144.33"),
    _work("W-16", "planned", "100000.00", "0.00", "61855.67", "61855.67", "38144.33"),
    _work("W-21", "done", "20000.00", "0.00", "16666.67", "16666.67", "3333.33"),
    _work("W-22", "done", "30000.00", "0.00", "25000.00", "25000.00", "5000.00"),
    _work("W-23", "planned", "40000.00", "0.00", "33333.33", "33333.33", "6666.67"),
]

# EXPECTED §3 — done-only
DONE_2026_11_10_WORKS = [
    _work("W-11", "done", "100000.00", "0.00", "100000.00", "100000.00", "0.00"),
    _work("W-12", "done", "100000.00", "0.00", "100000.00", "100000.00", "0.00"),
    _work("W-13", "cancelled", "100000.00", "0.00", "0.00", "0.00", "0.00"),
    _work("W-14", "done", "100000.00", "15000.00", "85000.00", "100000.00", "0.00"),
    _work("W-15", "planned", "100000.00", "0.00", "0.00", "0.00", "100000.00"),
    _work("W-16", "planned", "100000.00", "0.00", "0.00", "0.00", "100000.00"),
    _work("W-21", "done", "20000.00", "0.00", "20000.00", "20000.00", "0.00"),
    _work("W-22", "done", "30000.00", "0.00", "30000.00", "30000.00", "0.00"),
    _work("W-23", "planned", "40000.00", "0.00", "0.00", "0.00", "40000.00"),
]

DONE_2026_11_10_CONTRACTS = {
    "D-1": {
        "paid_total": D("315000.00"),
        "unallocated_advance": D("15000.00"),
        "to_pay_by_works": D("200000.00"),
        "to_pay_by_contract": D("285000.00"),
    },
    "D-2": {
        "paid_total": D("75000.00"),
        "unallocated_advance": D("25000.00"),
        "to_pay_by_works": D("40000.00"),
        "to_pay_by_contract": D("15000.00"),
    },
}

# Полные эталоны: (as_of, strategy) -> payload или None (= skip)
GOLDEN: dict[tuple[date, str], dict[str, Any] | None] = {
    (date(2026, 11, 10), "fifo"): {
        "works": FIFO_2026_11_10_WORKS,
        "contracts": FIFO_2026_11_10_CONTRACTS,
        "issues": FIFO_2026_11_10_ISSUES,
        "contract_ids": {"D-1", "D-2"},
    },
    (date(2026, 11, 10), "proportional"): {
        "works": PROP_2026_11_10_WORKS,
        "contracts": {
            "D-1": {
                "paid_total": D("315000.00"),
                "to_pay_by_works": D("185000.00"),
                "to_pay_by_contract": D("285000.00"),
                "amount_gap": D("100000.00"),
                "unallocated_advance": D("0.00"),
            },
            "D-2": {
                "paid_total": D("75000.00"),
                "to_pay_by_works": D("15000.00"),
                "to_pay_by_contract": D("15000.00"),
                "amount_gap": D("0.00"),
                "unallocated_advance": D("0.00"),
            },
        },
        "contract_ids": {"D-1", "D-2"},
    },
    (date(2026, 11, 10), "done-only"): {
        "works": DONE_2026_11_10_WORKS,
        "contracts": DONE_2026_11_10_CONTRACTS,
        "contract_ids": {"D-1", "D-2"},
    },
    # EXPECTED §4 — контрольные даты, fifo
    (date(2026, 11, 13), "fifo"): {
        "works": [
            _work("W-21", "done", "20000.00", "0.00", "20000.00", "20000.00", "0.00"),
            _work("W-22", "done", "30000.00", "0.00", "30000.00", "30000.00", "0.00"),
            _work("W-23", "done", "40000.00", "0.00", "40000.00", "40000.00", "0.00"),
        ],
        "works_subset": True,  # проверяем только перечисленные работы
        "contracts": {
            "D-1": {
                "paid_total": D("315000.00"),
                "queued_amount": D("150000.00"),
            },
            "D-2": {
                "paid_total": D("95000.00"),
                "unallocated_advance": D("5000.00"),
                "overpaid": D("5000.00"),
                "to_pay_by_works": D("0.00"),
                "to_pay_by_contract": D("0.00"),
            },
        },
        "issue_codes": {("CONTRACT_OVERPAID", "D-2")},
        "contract_ids": {"D-1", "D-2"},
    },
    (date(2026, 11, 11), "fifo"): {
        "works": [
            _work("W-23", "done", "40000.00", "0.00", "25000.00", "25000.00", "15000.00"),
        ],
        "works_subset": True,
        "contracts": {
            "D-2": {
                "paid_total": D("75000.00"),
                "to_pay_by_works": D("15000.00"),
                "to_pay_by_contract": D("15000.00"),
            },
        },
        "contract_ids": {"D-1", "D-2"},
    },
    (date(2026, 10, 12), "fifo"): {
        "works": [
            _work("W-13", "cancelled", "100000.00", "0.00", "0.00", "0.00", "0.00"),
            _work("W-14", "planned", "100000.00", "0.00", "100000.00", "100000.00", "0.00"),
        ],
        "works_subset": True,
        "contracts": {
            "D-1": {
                "works_price_active": D("500000.00"),
                "amount_gap": D("100000.00"),
                "paid_total": D("300000.00"),
                "to_pay_by_works": D("200000.00"),
                "to_pay_by_contract": D("300000.00"),
            },
        },
        "contract_ids": {"D-1", "D-2"},
    },
    (date(2026, 10, 11), "fifo"): {
        "works": [
            _work("W-11", "done", "100000.00", "0.00", "100000.00", "100000.00", "0.00"),
            _work("W-12", "done", "100000.00", "0.00", "100000.00", "100000.00", "0.00"),
            _work("W-13", "planned", "100000.00", "0.00", "100000.00", "100000.00", "0.00"),
            _work("W-14", "planned", "100000.00", "0.00", "0.00", "0.00", "100000.00"),
            _work("W-15", "planned", "100000.00", "0.00", "0.00", "0.00", "100000.00"),
            _work("W-16", "planned", "100000.00", "0.00", "0.00", "0.00", "100000.00"),
        ],
        "works_subset": True,
        "contracts": {
            "D-1": {
                "works_price_active": D("600000.00"),
                "amount_gap": D("0.00"),
                "paid_total": D("300000.00"),
                "to_pay_by_works": D("300000.00"),
            },
        },
        "contract_ids": {"D-1", "D-2"},
    },
    (date(2026, 9, 5), "fifo"): {
        "works": [
            _work("W-11", "planned", "100000.00", "0.00", "100000.00", "100000.00", "0.00"),
            _work("W-12", "planned", "100000.00", "0.00", "100000.00", "100000.00", "0.00"),
            _work("W-13", "planned", "100000.00", "0.00", "100000.00", "100000.00", "0.00"),
            _work("W-14", "planned", "100000.00", "0.00", "50000.00", "50000.00", "50000.00"),
            _work("W-15", "planned", "100000.00", "0.00", "0.00", "0.00", "100000.00"),
            _work("W-16", "planned", "100000.00", "0.00", "0.00", "0.00", "100000.00"),
        ],
        "contracts": {
            "D-1": {
                "works_price_active": D("600000.00"),
                "paid_total": D("350000.00"),
                "to_pay_by_works": D("250000.00"),
                "to_pay_by_contract": D("250000.00"),
            },
        },
        "issue_codes": {("REFUND_PENDING", "P-2"), ("CONTRACT_NOT_SIGNED_YET", "D-2")},
        "contract_ids": {"D-1"},
    },
    (date(2026, 9, 5), "done-only"): {
        "contracts": {
            "D-1": {
                "paid_total": D("350000.00"),
                "unallocated_advance": D("350000.00"),
                "to_pay_by_works": D("600000.00"),
                "to_pay_by_contract": D("250000.00"),
            },
        },
        "contract_ids": {"D-1"},
    },
    (date(2026, 8, 25), "fifo"): {
        "contracts": {
            "D-1": {
                "paid_total": D("0.00"),
                "to_pay_by_works": D("600000.00"),
                "to_pay_by_contract": D("600000.00"),
            },
        },
        "all_works_status": "planned",
        "contract_ids": {"D-1"},
    },
}

# Пары, которые просим проверить в прогоне, но эталона в EXPECTED нет → skip
REQUESTED_CASES: list[tuple[date, str]] = [
    (date(2026, 11, 10), "fifo"),
    (date(2026, 11, 10), "proportional"),
    (date(2026, 11, 10), "done-only"),
    (date(2026, 11, 13), "fifo"),
    (date(2026, 11, 13), "proportional"),
    (date(2026, 11, 13), "done-only"),
    (date(2026, 11, 11), "fifo"),
    (date(2026, 11, 11), "proportional"),
    (date(2026, 11, 11), "done-only"),
    (date(2026, 10, 12), "fifo"),
    (date(2026, 10, 12), "proportional"),
    (date(2026, 10, 12), "done-only"),
    (date(2026, 10, 11), "fifo"),
    (date(2026, 10, 11), "proportional"),
    (date(2026, 10, 11), "done-only"),
    (date(2026, 9, 5), "fifo"),
    (date(2026, 9, 5), "proportional"),
    (date(2026, 9, 5), "done-only"),
    (date(2026, 8, 25), "fifo"),
    (date(2026, 8, 25), "proportional"),
    (date(2026, 8, 25), "done-only"),
]


@pytest.fixture(scope="module")
def dataset():
    return load_dataset(DATA)


def _contract_map(report):
    mapping = {c.contract_id: c for c in report.contracts}
    mapping["TOTAL"] = report.total
    return mapping


def _assert_work(row, expected: dict[str, Any]) -> None:
    assert row.status_as_of.value == expected["status"], row.work_id
    assert row.price == expected["price"], row.work_id
    assert row.paid_linked == expected["paid_linked"], row.work_id
    assert row.paid_allocated == expected["paid_allocated"], row.work_id
    assert row.paid_total == expected["paid_total"], row.work_id
    assert row.to_pay == expected["to_pay"], row.work_id


def _assert_contract(row, expected: dict[str, Any]) -> None:
    for key, value in expected.items():
        actual = getattr(row, key)
        assert actual == value, f"{row.contract_id}.{key}: {actual} != {value}"


@pytest.mark.parametrize("as_of,strategy", REQUESTED_CASES)
def test_golden_against_expected(dataset, as_of: date, strategy: str) -> None:
    expected = GOLDEN.get((as_of, strategy))
    if expected is None:
        pytest.skip(f"нет эталона в EXPECTED.md для {as_of.isoformat()} / {strategy}")

    report = build_report(dataset, as_of, strategy=strategy)
    assert report.as_of == as_of
    assert report.strategy == strategy
    assert {c.contract_id for c in report.contracts} == expected["contract_ids"]

    if "works" in expected:
        by_id = {w.work_id: w for w in report.works}
        if expected.get("works_subset"):
            for exp in expected["works"]:
                assert exp["work_id"] in by_id
                _assert_work(by_id[exp["work_id"]], exp)
        else:
            assert sorted(by_id) == sorted(e["work_id"] for e in expected["works"])
            for exp in expected["works"]:
                _assert_work(by_id[exp["work_id"]], exp)

    if expected.get("all_works_status"):
        for row in report.works:
            assert row.status_as_of.value == expected["all_works_status"], row.work_id

    if "contracts" in expected:
        cmap = _contract_map(report)
        for cid, fields in expected["contracts"].items():
            assert cid in cmap, cid
            _assert_contract(cmap[cid], fields)

    if "issues" in expected:
        actual = {(i.code, i.entity_id) for i in report.issues}
        missing = expected["issues"] - actual
        assert not missing, f"нет ожидаемых сообщений: {missing}"

    if "issue_codes" in expected:
        actual = {(i.code, i.entity_id) for i in report.issues}
        missing = expected["issue_codes"] - actual
        assert not missing, f"нет ожидаемых сообщений: {missing}"


def test_golden_list_skipped_cases() -> None:
    """Документирует пропуски: пары без эталона в EXPECTED.md."""
    skipped = [
        (as_of, strategy)
        for as_of, strategy in REQUESTED_CASES
        if (as_of, strategy) not in GOLDEN
    ]
    # Не assert'им пустоту — это справочный тест-маркер; реальные skip в parametrize.
    assert isinstance(skipped, list)
