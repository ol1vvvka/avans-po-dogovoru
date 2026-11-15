from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from report.load import LoadError, load_dataset
from report.model import PaymentStatus, WorkStatus

FIXTURES = Path(__file__).resolve().parent / "fixtures"
REAL_DATA = Path(__file__).resolve().parents[1] / "data"


def _codes(exc: LoadError) -> set[str]:
    return {issue.code for issue in exc.errors}


def _entity_ids(exc: LoadError, code: str) -> set[str | None]:
    return {issue.entity_id for issue in exc.errors if issue.code == code}


def test_load_ok_fixture() -> None:
    dataset = load_dataset(FIXTURES / "ok")
    assert len(dataset.contracts) == 2
    assert len(dataset.works) == 2
    assert len(dataset.payments) == 2
    assert dataset.contracts[0].amount == Decimal("100000.00")
    assert dataset.contracts[1].contractor == "Иван, дизайнер"
    assert dataset.works[0].status is WorkStatus.DONE
    assert dataset.works[0].completed_at == date(2026, 9, 20)
    assert dataset.works[0].cancelled_at is None
    assert dataset.payments[0].work_id is None
    assert dataset.payments[1].work_id == "W-11"
    assert all(isinstance(c.amount, Decimal) for c in dataset.contracts)
    assert all(isinstance(w.price, Decimal) for w in dataset.works)
    assert all(isinstance(p.amount, Decimal) for p in dataset.payments)


def test_load_bom_and_crlf() -> None:
    dataset = load_dataset(FIXTURES / "bom_crlf")
    assert len(dataset.contracts) == 2
    assert dataset.contracts[1].contractor == "Ivan, designer"
    assert dataset.payments[0].status is PaymentStatus.PAID
    assert dataset.payments[0].paid_at == date(2026, 9, 1)


def test_load_real_data_no_date_filter() -> None:
    dataset = load_dataset(REAL_DATA)
    assert {c.contract_id for c in dataset.contracts} == {"D-1", "D-2"}
    assert len(dataset.works) == 9
    assert len(dataset.payments) == 8
    assert any(p.payment_id == "P-8" for p in dataset.payments)
    w23 = next(w for w in dataset.works if w.work_id == "W-23")
    assert w23.status is WorkStatus.DONE
    assert w23.completed_at == date(2026, 11, 11)


def test_duplicate_id() -> None:
    with pytest.raises(LoadError) as exc:
        load_dataset(FIXTURES / "duplicate_id")
    assert "DUPLICATE_ID" in _codes(exc.value)
    assert "W-11" in _entity_ids(exc.value, "DUPLICATE_ID")


def test_work_contract_mismatch() -> None:
    with pytest.raises(LoadError) as exc:
        load_dataset(FIXTURES / "work_wrong_contract")
    assert "WORK_CONTRACT_MISMATCH" in _codes(exc.value)
    assert "P-1" in _entity_ids(exc.value, "WORK_CONTRACT_MISMATCH")


def test_paid_without_paid_at() -> None:
    with pytest.raises(LoadError) as exc:
        load_dataset(FIXTURES / "paid_without_paid_at")
    assert "PAID_WITHOUT_DATE" in _codes(exc.value)
    assert "P-1" in _entity_ids(exc.value, "PAID_WITHOUT_DATE")


def test_amount_scale() -> None:
    with pytest.raises(LoadError) as exc:
        load_dataset(FIXTURES / "amount_scale")
    assert "BAD_AMOUNT_SCALE" in _codes(exc.value)
    assert "D-1" in _entity_ids(exc.value, "BAD_AMOUNT_SCALE")


def test_bad_date() -> None:
    with pytest.raises(LoadError) as exc:
        load_dataset(FIXTURES / "bad_date")
    assert "BAD_DATE" in _codes(exc.value)
    assert "D-1" in _entity_ids(exc.value, "BAD_DATE")


def test_unknown_contract() -> None:
    with pytest.raises(LoadError) as exc:
        load_dataset(FIXTURES / "unknown_contract")
    assert "UNKNOWN_CONTRACT" in _codes(exc.value)
    assert "W-99" in _entity_ids(exc.value, "UNKNOWN_CONTRACT")


def test_empty_optional_fields_become_none() -> None:
    dataset = load_dataset(FIXTURES / "ok")
    planned = next(w for w in dataset.works if w.work_id == "W-21")
    assert planned.completed_at is None
    assert planned.cancelled_at is None
    advance = next(p for p in dataset.payments if p.payment_id == "P-1")
    assert advance.work_id is None
    assert advance.refunded_at is None


def test_missing_file() -> None:
    with pytest.raises(LoadError) as exc:
        load_dataset(FIXTURES / "missing_dir_that_does_not_exist")
    assert "MISSING_FILE" in _codes(exc.value)
