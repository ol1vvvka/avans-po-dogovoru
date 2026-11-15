"""Срез состояния договоров, работ и платежей на дату отчёта."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from report.model import (
    Contract,
    Dataset,
    Issue,
    Payment,
    PaymentAsOf,
    PaymentAsOfKind,
    PaymentStatus,
    Work,
    WorkAsOf,
    WorkStatus,
)


def work_state(work: Work, as_of: date) -> WorkAsOf:
    """Состояние работы на дату: по событиям, не по status выгрузки."""
    issues: list[Issue] = []

    if work.cancelled_at is not None and work.cancelled_at <= as_of:
        issues.append(
            Issue(
                code="WORK_CANCELLED",
                message=(
                    f"{work.work_id}: отменена {work.cancelled_at.isoformat()}, "
                    f"на {as_of.isoformat()} не в обязательствах"
                ),
                entity_id=work.work_id,
            )
        )
        return WorkAsOf(
            status=WorkStatus.CANCELLED,
            in_obligation=False,
            event_date=work.cancelled_at,
            issues=tuple(issues),
        )

    if work.completed_at is not None and work.completed_at <= as_of:
        if work.status is WorkStatus.PLANNED:
            issues.append(
                Issue(
                    code="STATUS_DATE_CONFLICT",
                    message=(
                        f"{work.work_id}: в выгрузке status=planned, но "
                        f"completed_at={work.completed_at.isoformat()} <= "
                        f"{as_of.isoformat()} — верим дате"
                    ),
                    entity_id=work.work_id,
                )
            )
        return WorkAsOf(
            status=WorkStatus.DONE,
            in_obligation=True,
            event_date=work.completed_at,
            issues=tuple(issues),
        )

    if work.status is WorkStatus.CANCELLED and work.cancelled_at is None:
        issues.append(
            Issue(
                code="CANCELLED_WITHOUT_DATE",
                message=(
                    f"{work.work_id}: status=cancelled без cancelled_at — "
                    f"считаем отменённой на {as_of.isoformat()}"
                ),
                entity_id=work.work_id,
            )
        )
        return WorkAsOf(
            status=WorkStatus.CANCELLED,
            in_obligation=False,
            event_date=None,
            issues=tuple(issues),
        )

    if work.status is WorkStatus.DONE and work.completed_at is None:
        issues.append(
            Issue(
                code="DONE_WITHOUT_DATE",
                message=(
                    f"{work.work_id}: status=done без completed_at — "
                    f"считаем принятой с неизвестной датой"
                ),
                entity_id=work.work_id,
            )
        )
        return WorkAsOf(
            status=WorkStatus.DONE,
            in_obligation=True,
            event_date=None,
            issues=tuple(issues),
        )

    if (
        work.status is WorkStatus.DONE
        and work.completed_at is not None
        and work.completed_at > as_of
    ):
        issues.append(
            Issue(
                code="WORK_ACCEPTED_AFTER_DATE",
                message=(
                    f"{work.work_id}: в выгрузке done, приёмка "
                    f"{work.completed_at.isoformat()} позже {as_of.isoformat()}"
                ),
                entity_id=work.work_id,
            )
        )

    return WorkAsOf(
        status=WorkStatus.PLANNED,
        in_obligation=True,
        event_date=None,
        issues=tuple(issues),
    )


def payment_state(payment: Payment, as_of: date) -> PaymentAsOf:
    """Учёт платежа на дату: выплачено / очередь / исключён."""
    if payment.paid_at is not None and payment.paid_at <= as_of:
        if payment.refunded_at is not None and payment.refunded_at <= as_of:
            return PaymentAsOf(
                kind=PaymentAsOfKind.REFUNDED,
                counted_as_paid=False,
                counted_as_queued=False,
                issues=(
                    Issue(
                        code="PAYMENT_REFUNDED",
                        message=(
                            f"{payment.payment_id}: ушёл {payment.paid_at.isoformat()}, "
                            f"возвращён {payment.refunded_at.isoformat()} — "
                            f"на {as_of.isoformat()} денег у подрядчика нет"
                        ),
                        entity_id=payment.payment_id,
                    ),
                ),
            )

        issues: list[Issue] = []
        if payment.refunded_at is not None and payment.refunded_at > as_of:
            issues.append(
                Issue(
                    code="REFUND_PENDING",
                    message=(
                        f"{payment.payment_id}: на {as_of.isoformat()} деньги у "
                        f"подрядчика, возврат {payment.refunded_at.isoformat()} позже"
                    ),
                    entity_id=payment.payment_id,
                )
            )
        return PaymentAsOf(
            kind=PaymentAsOfKind.PAID,
            counted_as_paid=True,
            counted_as_queued=False,
            issues=tuple(issues),
        )

    # paid_at пусто или paid_at > as_of.
    # Очередь — только если платёж уже заведён на дату (created_at <= D).
    if (
        payment.status is PaymentStatus.QUEUED
        and payment.created_at <= as_of
        and (payment.paid_at is None or payment.paid_at > as_of)
    ):
        return PaymentAsOf(
            kind=PaymentAsOfKind.QUEUED,
            counted_as_paid=False,
            counted_as_queued=True,
            issues=(
                Issue(
                    code="PAYMENT_QUEUED",
                    message=(
                        f"{payment.payment_id}: в очереди на оплату "
                        f"(created_at={payment.created_at.isoformat()}), "
                        f"в «выплачено» на {as_of.isoformat()} не входит"
                    ),
                    entity_id=payment.payment_id,
                ),
            ),
        )

    if payment.paid_at is not None and payment.paid_at > as_of:
        # В т.ч. когда created_at тоже > D (P-8 на 10.11): эталон ждёт PAYMENT_AFTER_DATE.
        return PaymentAsOf(
            kind=PaymentAsOfKind.AFTER_DATE,
            counted_as_paid=False,
            counted_as_queued=False,
            issues=(
                Issue(
                    code="PAYMENT_AFTER_DATE",
                    message=(
                        f"{payment.payment_id}: оплата {payment.paid_at.isoformat()} "
                        f"позже даты отчёта {as_of.isoformat()}"
                    ),
                    entity_id=payment.payment_id,
                ),
            ),
        )

    if payment.created_at > as_of:
        return PaymentAsOf(
            kind=PaymentAsOfKind.NOT_YET,
            counted_as_paid=False,
            counted_as_queued=False,
            issues=(),
        )

    return PaymentAsOf(
        kind=PaymentAsOfKind.NOT_YET,
        counted_as_paid=False,
        counted_as_queued=False,
        issues=(),
    )


def contract_is_signed(contract: Contract, as_of: date) -> bool:
    """Договор попадает в отчёт, если подписан в день as_of или раньше."""
    return contract.signed_at <= as_of


def contract_not_signed_issue(contract: Contract, as_of: date) -> Issue:
    return Issue(
        code="CONTRACT_NOT_SIGNED_YET",
        message=(
            f"{contract.contract_id}: подписан {contract.signed_at.isoformat()}, "
            f"на {as_of.isoformat()} ещё не действует"
        ),
        entity_id=contract.contract_id,
    )


@dataclass(frozen=True)
class AsOfSlice:
    """Договоры/работы/платежи, видимые на дату, и сообщения среза."""

    as_of: date
    contracts: tuple[Contract, ...]
    works: tuple[Work, ...]
    payments: tuple[Payment, ...]
    work_states: dict[str, WorkAsOf]
    payment_states: dict[str, PaymentAsOf]
    issues: tuple[Issue, ...]


def slice_dataset(dataset: Dataset, as_of: date) -> AsOfSlice:
    """Отфильтровать сущности на дату и посчитать состояния."""
    issues: list[Issue] = []
    signed: list[Contract] = []
    signed_ids: set[str] = set()

    for contract in dataset.contracts:
        if contract_is_signed(contract, as_of):
            signed.append(contract)
            signed_ids.add(contract.contract_id)
        else:
            issues.append(contract_not_signed_issue(contract, as_of))

    works: list[Work] = []
    work_states: dict[str, WorkAsOf] = {}
    for work in dataset.works:
        if work.contract_id not in signed_ids:
            continue
        state = work_state(work, as_of)
        works.append(work)
        work_states[work.work_id] = state
        issues.extend(state.issues)

    payments: list[Payment] = []
    payment_states: dict[str, PaymentAsOf] = {}
    for payment in dataset.payments:
        if payment.contract_id not in signed_ids:
            continue
        state = payment_state(payment, as_of)
        payment_states[payment.payment_id] = state
        issues.extend(state.issues)
        if state.kind is PaymentAsOfKind.NOT_YET:
            continue
        payments.append(payment)

    return AsOfSlice(
        as_of=as_of,
        contracts=tuple(signed),
        works=tuple(works),
        payments=tuple(payments),
        work_states=work_states,
        payment_states=payment_states,
        issues=tuple(issues),
    )
