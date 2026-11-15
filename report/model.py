"""Модели выгрузки: договоры, работы, платежи."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum


class WorkStatus(str, Enum):
    PLANNED = "planned"
    DONE = "done"
    CANCELLED = "cancelled"


class PaymentStatus(str, Enum):
    PAID = "paid"
    QUEUED = "queued"
    REFUNDED = "refunded"


@dataclass(frozen=True)
class Contract:
    contract_id: str
    contractor: str
    amount: Decimal
    signed_at: date


@dataclass(frozen=True)
class Work:
    work_id: str
    contract_id: str
    title: str
    price: Decimal
    status: WorkStatus
    completed_at: date | None
    cancelled_at: date | None


@dataclass(frozen=True)
class Payment:
    payment_id: str
    contract_id: str
    work_id: str | None
    purpose: str
    amount: Decimal
    status: PaymentStatus
    created_at: date
    paid_at: date | None
    refunded_at: date | None


@dataclass(frozen=True)
class Issue:
    """Ошибка, предупреждение или информационное сообщение."""

    code: str
    message: str
    entity_id: str | None = None


@dataclass(frozen=True)
class Dataset:
    contracts: tuple[Contract, ...]
    works: tuple[Work, ...]
    payments: tuple[Payment, ...]
    warnings: tuple[Issue, ...] = ()


class PaymentAsOfKind(str, Enum):
    """Учёт платежа на дату отчёта (не status из выгрузки)."""

    PAID = "paid"
    QUEUED = "queued"
    REFUNDED = "refunded"
    AFTER_DATE = "after_date"
    NOT_YET = "not_yet"


@dataclass(frozen=True)
class WorkAsOf:
    status: WorkStatus
    in_obligation: bool
    event_date: date | None
    issues: tuple[Issue, ...]


@dataclass(frozen=True)
class PaymentAsOf:
    kind: PaymentAsOfKind
    counted_as_paid: bool
    counted_as_queued: bool
    issues: tuple[Issue, ...]
