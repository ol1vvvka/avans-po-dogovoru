"""Чтение csv-выгрузки и проверки целостности. Без фильтра по дате."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from report.money import MoneyError, parse_amount
from report.model import (
    Contract,
    Dataset,
    Issue,
    Payment,
    PaymentStatus,
    Work,
    WorkStatus,
)

CONTRACT_COLUMNS = ("contract_id", "contractor", "amount", "signed_at")
WORK_COLUMNS = (
    "work_id",
    "contract_id",
    "title",
    "price",
    "status",
    "completed_at",
    "cancelled_at",
)
PAYMENT_COLUMNS = (
    "payment_id",
    "contract_id",
    "work_id",
    "purpose",
    "amount",
    "status",
    "created_at",
    "paid_at",
    "refunded_at",
)

FILE_COLUMNS = {
    "contracts.csv": CONTRACT_COLUMNS,
    "works.csv": WORK_COLUMNS,
    "payments.csv": PAYMENT_COLUMNS,
}


class LoadError(Exception):
    """Набор ошибок целостности: отчёт строить нельзя."""

    def __init__(self, errors: list[Issue]) -> None:
        self.errors = list(errors)
        parts = [f"{e.code}: {e.message}" for e in self.errors]
        message = "; ".join(parts) if parts else "ошибки загрузки"
        Exception.__init__(self, message)


@dataclass
class _LoadState:
    errors: list[Issue]
    warnings: list[Issue]

    def error(self, code: str, message: str, entity_id: str | None = None) -> None:
        self.errors.append(Issue(code=code, message=message, entity_id=entity_id))

    def warn(self, code: str, message: str, entity_id: str | None = None) -> None:
        self.warnings.append(Issue(code=code, message=message, entity_id=entity_id))


def load_dataset(data_dir: str | Path) -> Dataset:
    """Прочитать три csv из каталога. При ошибках целостности — LoadError."""
    root = Path(data_dir)
    state = _LoadState(errors=[], warnings=[])

    contract_rows = _read_csv(root, "contracts.csv", state)
    work_rows = _read_csv(root, "works.csv", state)
    payment_rows = _read_csv(root, "payments.csv", state)

    if state.errors:
        raise LoadError(state.errors)

    contracts = _parse_contracts(contract_rows, state)
    works = _parse_works(work_rows, state)
    payments = _parse_payments(payment_rows, state)

    if state.errors:
        raise LoadError(state.errors)

    _cross_validate(contracts, works, payments, state)

    if state.errors:
        raise LoadError(state.errors)

    return Dataset(
        contracts=tuple(contracts),
        works=tuple(works),
        payments=tuple(payments),
        warnings=tuple(state.warnings),
    )


def _read_csv(
    root: Path,
    filename: str,
    state: _LoadState,
) -> list[dict[str, str]]:
    path = root / filename
    if not path.is_file():
        state.error("MISSING_FILE", f"нет файла {filename}", entity_id=filename)
        return []

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            state.error(
                "MISSING_COLUMN",
                f"{filename}: пустой файл, нет заголовка",
                entity_id=filename,
            )
            return []

        fieldnames = [name.strip() if name else "" for name in reader.fieldnames]
        reader.fieldnames = fieldnames
        required = FILE_COLUMNS[filename]
        missing = [col for col in required if col not in fieldnames]
        for col in missing:
            state.error(
                "MISSING_COLUMN",
                f"{filename}: нет обязательной колонки {col}",
                entity_id=filename,
            )
        extra = [col for col in fieldnames if col and col not in required]
        for col in extra:
            state.warn(
                "UNKNOWN_COLUMN",
                f"{filename}: неизвестная колонка {col!r}, игнорируем",
                entity_id=filename,
            )
        if missing:
            return []

        rows: list[dict[str, str]] = []
        for raw in reader:
            row = {
                key: (value.strip() if value is not None else "")
                for key, value in raw.items()
                if key
            }
            rows.append(row)
        return rows


def _empty_to_none(value: str) -> str | None:
    text = value.strip()
    return None if text == "" else text


def _parse_date(
    value: str,
    *,
    field: str,
    entity_id: str,
    state: _LoadState,
    required: bool,
) -> date | None:
    text = value.strip()
    if text == "":
        if required:
            state.error(
                "BAD_DATE",
                f"{entity_id}: пустая дата в поле {field}",
                entity_id=entity_id,
            )
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        state.error(
            "BAD_DATE",
            f"{entity_id}: некорректная дата в поле {field}: {text!r}",
            entity_id=entity_id,
        )
        return None


def _parse_money_field(
    value: str,
    *,
    field: str,
    entity_id: str,
    state: _LoadState,
) -> Decimal | None:
    try:
        amount = parse_amount(value)
    except MoneyError as exc:
        state.error(exc.code, f"{entity_id}: поле {field}: {exc}", entity_id=entity_id)
        return None
    if amount < 0:
        state.error(
            "NEGATIVE_AMOUNT",
            f"{entity_id}: поле {field}: отрицательная сумма {amount}",
            entity_id=entity_id,
        )
        return None
    return amount


def _parse_contracts(rows: list[dict[str, str]], state: _LoadState) -> list[Contract]:
    seen: set[str] = set()
    contracts: list[Contract] = []
    for row in rows:
        contract_id = row["contract_id"].strip()
        if not contract_id:
            state.error(
                "MISSING_COLUMN",
                "contracts.csv: пустой contract_id",
                entity_id="contracts.csv",
            )
            continue
        if contract_id in seen:
            state.error(
                "DUPLICATE_ID",
                f"дублируется contract_id {contract_id}",
                entity_id=contract_id,
            )
            continue
        seen.add(contract_id)

        amount = _parse_money_field(
            row["amount"], field="amount", entity_id=contract_id, state=state
        )
        signed_at = _parse_date(
            row["signed_at"],
            field="signed_at",
            entity_id=contract_id,
            state=state,
            required=True,
        )
        if amount is None or signed_at is None:
            continue
        contracts.append(
            Contract(
                contract_id=contract_id,
                contractor=row["contractor"].strip(),
                amount=amount,
                signed_at=signed_at,
            )
        )
    return contracts


def _parse_works(rows: list[dict[str, str]], state: _LoadState) -> list[Work]:
    seen: set[str] = set()
    works: list[Work] = []
    for row in rows:
        work_id = row["work_id"].strip()
        if not work_id:
            state.error(
                "MISSING_COLUMN",
                "works.csv: пустой work_id",
                entity_id="works.csv",
            )
            continue
        if work_id in seen:
            state.error(
                "DUPLICATE_ID",
                f"дублируется work_id {work_id}",
                entity_id=work_id,
            )
            continue
        seen.add(work_id)

        status_raw = row["status"].strip()
        try:
            status = WorkStatus(status_raw)
        except ValueError:
            state.error(
                "MISSING_COLUMN",
                f"{work_id}: неизвестный status {status_raw!r}",
                entity_id=work_id,
            )
            continue

        price = _parse_money_field(
            row["price"], field="price", entity_id=work_id, state=state
        )
        completed_at = _parse_date(
            row["completed_at"],
            field="completed_at",
            entity_id=work_id,
            state=state,
            required=False,
        )
        cancelled_at = _parse_date(
            row["cancelled_at"],
            field="cancelled_at",
            entity_id=work_id,
            state=state,
            required=False,
        )
        if price is None:
            continue

        if status is WorkStatus.DONE and completed_at is None:
            state.warn(
                "DONE_WITHOUT_DATE",
                f"{work_id}: status=done, completed_at пусто",
                entity_id=work_id,
            )
        if status is WorkStatus.CANCELLED and cancelled_at is None:
            state.warn(
                "CANCELLED_WITHOUT_DATE",
                f"{work_id}: status=cancelled, cancelled_at пусто",
                entity_id=work_id,
            )
        if status is WorkStatus.PLANNED and completed_at is not None:
            state.warn(
                "STATUS_DATE_CONFLICT",
                f"{work_id}: status=planned, но completed_at={completed_at.isoformat()}",
                entity_id=work_id,
            )

        works.append(
            Work(
                work_id=work_id,
                contract_id=row["contract_id"].strip(),
                title=row["title"].strip(),
                price=price,
                status=status,
                completed_at=completed_at,
                cancelled_at=cancelled_at,
            )
        )
    return works


def _parse_payments(rows: list[dict[str, str]], state: _LoadState) -> list[Payment]:
    seen: set[str] = set()
    payments: list[Payment] = []
    for row in rows:
        payment_id = row["payment_id"].strip()
        if not payment_id:
            state.error(
                "MISSING_COLUMN",
                "payments.csv: пустой payment_id",
                entity_id="payments.csv",
            )
            continue
        if payment_id in seen:
            state.error(
                "DUPLICATE_ID",
                f"дублируется payment_id {payment_id}",
                entity_id=payment_id,
            )
            continue
        seen.add(payment_id)

        status_raw = row["status"].strip()
        try:
            status = PaymentStatus(status_raw)
        except ValueError:
            state.error(
                "MISSING_COLUMN",
                f"{payment_id}: неизвестный status {status_raw!r}",
                entity_id=payment_id,
            )
            continue

        amount = _parse_money_field(
            row["amount"], field="amount", entity_id=payment_id, state=state
        )
        created_at = _parse_date(
            row["created_at"],
            field="created_at",
            entity_id=payment_id,
            state=state,
            required=True,
        )
        paid_at = _parse_date(
            row["paid_at"],
            field="paid_at",
            entity_id=payment_id,
            state=state,
            required=False,
        )
        refunded_at = _parse_date(
            row["refunded_at"],
            field="refunded_at",
            entity_id=payment_id,
            state=state,
            required=False,
        )
        if amount is None or created_at is None:
            continue

        if status is PaymentStatus.PAID and paid_at is None:
            state.error(
                "PAID_WITHOUT_DATE",
                f"{payment_id}: status=paid, paid_at пусто",
                entity_id=payment_id,
            )
            continue
        if status is PaymentStatus.REFUNDED and refunded_at is None:
            state.error(
                "REFUND_WITHOUT_DATE",
                f"{payment_id}: status=refunded, refunded_at пусто",
                entity_id=payment_id,
            )
            continue
        if refunded_at is not None and paid_at is None:
            state.error(
                "REFUND_WITHOUT_DATE",
                f"{payment_id}: есть refunded_at, но paid_at пусто",
                entity_id=payment_id,
            )
            continue
        if refunded_at is not None and paid_at is not None and refunded_at < paid_at:
            state.error(
                "REFUND_BEFORE_PAID",
                f"{payment_id}: refunded_at {refunded_at.isoformat()} раньше "
                f"paid_at {paid_at.isoformat()}",
                entity_id=payment_id,
            )
            continue
        if paid_at is not None and created_at > paid_at:
            state.error(
                "CREATED_AFTER_PAID",
                f"{payment_id}: created_at {created_at.isoformat()} позже "
                f"paid_at {paid_at.isoformat()}",
                entity_id=payment_id,
            )
            continue

        payments.append(
            Payment(
                payment_id=payment_id,
                contract_id=row["contract_id"].strip(),
                work_id=_empty_to_none(row["work_id"]),
                purpose=row["purpose"].strip(),
                amount=amount,
                status=status,
                created_at=created_at,
                paid_at=paid_at,
                refunded_at=refunded_at,
            )
        )
    return payments


def _cross_validate(
    contracts: list[Contract],
    works: list[Work],
    payments: list[Payment],
    state: _LoadState,
) -> None:
    contracts_by_id = {c.contract_id: c for c in contracts}
    works_by_id = {w.work_id: w for w in works}

    for work in works:
        if work.contract_id not in contracts_by_id:
            state.error(
                "UNKNOWN_CONTRACT",
                f"{work.work_id}: неизвестный contract_id {work.contract_id}",
                entity_id=work.work_id,
            )

    for payment in payments:
        contract = contracts_by_id.get(payment.contract_id)
        if contract is None:
            state.error(
                "UNKNOWN_CONTRACT",
                f"{payment.payment_id}: неизвестный contract_id {payment.contract_id}",
                entity_id=payment.payment_id,
            )
            continue

        if payment.work_id is not None:
            work = works_by_id.get(payment.work_id)
            if work is None:
                state.error(
                    "UNKNOWN_WORK",
                    f"{payment.payment_id}: неизвестный work_id {payment.work_id}",
                    entity_id=payment.payment_id,
                )
            elif work.contract_id != payment.contract_id:
                state.error(
                    "WORK_CONTRACT_MISMATCH",
                    f"{payment.payment_id}: work_id {payment.work_id} принадлежит "
                    f"договору {work.contract_id}, а платёж — {payment.contract_id}",
                    entity_id=payment.payment_id,
                )

        event_date = payment.paid_at or payment.created_at
        if event_date < contract.signed_at:
            state.warn(
                "PAYMENT_BEFORE_CONTRACT",
                f"{payment.payment_id}: дата {event_date.isoformat()} раньше "
                f"подписания договора {contract.signed_at.isoformat()}",
                entity_id=payment.payment_id,
            )
