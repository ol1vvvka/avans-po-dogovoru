"""Сборка отчёта: итоги, инварианты, предупреждения."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from report.allocate import AllocationResult, allocate, natural_key
from report.asof import slice_dataset
from report.money import format_console, quantize_money
from report.model import (
    Contract,
    Dataset,
    Issue,
    Payment,
    WorkStatus,
)

ZERO = Decimal("0.00")

WARNING_CODES = {
    "CONTRACT_SUM_MISMATCH",
    "CONTRACT_OVERPAID",
    "WORK_OVERPAID",
    "CANCELLED_WORK_HAS_PAYMENTS",
    "DONE_WITHOUT_DATE",
    "CANCELLED_WITHOUT_DATE",
    "STATUS_DATE_CONFLICT",
    "PAYMENT_BEFORE_CONTRACT",
}

INFO_CODES = {
    "WORK_CANCELLED",
    "WORK_ACCEPTED_AFTER_DATE",
    "PAYMENT_AFTER_DATE",
    "PAYMENT_REFUNDED",
    "REFUND_PENDING",
    "PAYMENT_QUEUED",
    "ADVANCE_UNALLOCATED",
    "ADVANCE_ON_PLANNED",
    "CONTRACT_NOT_SIGNED_YET",
}


@dataclass(frozen=True)
class WorkRow:
    contract_id: str
    contractor: str
    work_id: str
    title: str
    status_as_of: WorkStatus
    event_date: date | None
    price: Decimal
    paid_linked: Decimal
    paid_allocated: Decimal
    paid_total: Decimal
    to_pay: Decimal
    overpaid: Decimal
    flags: tuple[str, ...]


@dataclass(frozen=True)
class ContractRow:
    contract_id: str
    contractor: str
    signed_at: date | None
    contract_amount: Decimal
    works_price_active: Decimal
    works_price_cancelled: Decimal
    paid_total: Decimal
    paid_linked: Decimal
    paid_allocated: Decimal
    unallocated_advance: Decimal
    to_pay_by_works: Decimal
    to_pay_by_contract: Decimal
    amount_gap: Decimal
    overpaid: Decimal
    queued_amount: Decimal
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class Report:
    as_of: date
    strategy: str
    works: tuple[WorkRow, ...]
    contracts: tuple[ContractRow, ...]
    total: ContractRow
    issues: tuple[Issue, ...]
    queued_payments: tuple[tuple[Payment, Decimal], ...] = ()


@dataclass
class _ContractBuild:
    contract: Contract
    allocation: AllocationResult
    work_rows: list[WorkRow]
    issues: list[Issue] = field(default_factory=list)
    queued_amount: Decimal = ZERO
    paid_total: Decimal = ZERO


def build_report(
    dataset: Dataset,
    as_of: date,
    strategy: str = "fifo",
    *,
    check: bool = True,
) -> Report:
    """Собрать отчёт на дату: работы, договоры, TOTAL, сообщения."""
    sliced = slice_dataset(dataset, as_of)
    visible_ids = {c.contract_id for c in sliced.contracts}
    work_ids = {w.work_id for w in sliced.works}
    payment_ids = {p.payment_id for p in sliced.payments}
    issues: list[Issue] = list(sliced.issues)
    for warning in dataset.warnings:
        entity = warning.entity_id
        if entity is None or entity in visible_ids or entity in work_ids or entity in payment_ids:
            issues.append(warning)

    builds: list[_ContractBuild] = []
    all_work_rows: list[WorkRow] = []
    queued_payments: list[tuple[Payment, Decimal]] = []

    for contract in sorted(sliced.contracts, key=lambda c: c.contract_id):
        build = _build_contract(contract, sliced, strategy)
        if check:
            assert_contract_invariants(build)
        builds.append(build)
        all_work_rows.extend(build.work_rows)
        issues.extend(build.issues)

        for payment in sliced.payments:
            if payment.contract_id != contract.contract_id:
                continue
            state = sliced.payment_states[payment.payment_id]
            if state.counted_as_queued:
                queued_payments.append((payment, payment.amount))

    all_work_rows.sort(key=lambda row: (row.contract_id, natural_key(row.work_id)))
    contract_rows = tuple(_to_contract_row(b) for b in builds)
    total = _total_row(contract_rows)
    issues = _dedupe_issues(issues)

    return Report(
        as_of=as_of,
        strategy=strategy,
        works=tuple(all_work_rows),
        contracts=contract_rows,
        total=total,
        issues=tuple(issues),
        queued_payments=tuple(queued_payments),
    )


def _build_contract(contract: Contract, sliced, strategy: str) -> _ContractBuild:
    works = [w for w in sliced.works if w.contract_id == contract.contract_id]
    works.sort(key=lambda w: natural_key(w.work_id))
    states = {w.work_id: sliced.work_states[w.work_id] for w in works}

    paid_payments = [
        p
        for p in sliced.payments
        if p.contract_id == contract.contract_id
        and sliced.payment_states[p.payment_id].counted_as_paid
    ]
    allocation = allocate(works, states, paid_payments, strategy=strategy)

    paid_total = quantize_money(
        sum((p.amount for p in paid_payments), ZERO)
    )
    queued_amount = quantize_money(
        sum(
            (
                p.amount
                for p in sliced.payments
                if p.contract_id == contract.contract_id
                and sliced.payment_states[p.payment_id].counted_as_queued
            ),
            ZERO,
        )
    )

    issues: list[Issue] = []
    work_rows: list[WorkRow] = []
    works_by_id = {w.work_id: w for w in works}
    share_by_id = {s.work_id: s for s in allocation.works}

    active_price = ZERO
    cancelled_price = ZERO
    cancelled_ids: list[str] = []

    for work in works:
        state = states[work.work_id]
        share = share_by_id[work.work_id]
        flags: list[str] = []

        for issue in state.issues:
            if issue.code in WARNING_CODES:
                flags.append(issue.code)

        if share.overpaid > 0:
            flags.append("WORK_OVERPAID")
            issues.append(
                Issue(
                    code="WORK_OVERPAID",
                    message=(
                        f"{work.work_id}: выплачено {format_console(share.paid_total)} "
                        f"при цене {format_console(work.price)}, "
                        f"переплата {format_console(share.overpaid)}"
                    ),
                    entity_id=work.work_id,
                )
            )

        if (
            state.status is WorkStatus.CANCELLED
            and share.paid_linked > 0
        ):
            flags.append("CANCELLED_WORK_HAS_PAYMENTS")
            issues.append(
                Issue(
                    code="CANCELLED_WORK_HAS_PAYMENTS",
                    message=(
                        f"{work.work_id}: отменена, но привязано "
                        f"{format_console(share.paid_linked)} невозвращённых выплат"
                    ),
                    entity_id=work.work_id,
                )
            )

        if state.status is WorkStatus.PLANNED and share.paid_allocated > 0:
            issues.append(
                Issue(
                    code="ADVANCE_ON_PLANNED",
                    message=(
                        f"{work.work_id}: на непринятую работу отнесено "
                        f"{format_console(share.paid_allocated)} из пула аванса"
                    ),
                    entity_id=work.work_id,
                )
            )

        if state.in_obligation:
            active_price += work.price
        else:
            cancelled_price += work.price
            cancelled_ids.append(work.work_id)

        work_rows.append(
            WorkRow(
                contract_id=contract.contract_id,
                contractor=contract.contractor,
                work_id=work.work_id,
                title=work.title,
                status_as_of=state.status,
                event_date=state.event_date,
                price=work.price,
                paid_linked=share.paid_linked,
                paid_allocated=share.paid_allocated,
                paid_total=quantize_money(share.paid_total),
                to_pay=share.to_pay,
                overpaid=share.overpaid,
                flags=tuple(dict.fromkeys(flags)),
            )
        )

    active_price = quantize_money(active_price)
    cancelled_price = quantize_money(cancelled_price)
    amount_gap = quantize_money(contract.amount - active_price)

    if amount_gap != 0:
        if cancelled_ids and amount_gap == cancelled_price:
            detail = (
                f"разница {format_console(amount_gap)} совпадает с отменённой "
                f"{', '.join(cancelled_ids)}"
            )
        elif cancelled_ids:
            detail = (
                f"отменённые работы {', '.join(cancelled_ids)} на "
                f"{format_console(cancelled_price)}"
            )
        else:
            detail = "отменённых работ нет — нужна расшифровка остатка"
        issues.append(
            Issue(
                code="CONTRACT_SUM_MISMATCH",
                message=(
                    f"{contract.contract_id}: сумма договора {format_console(contract.amount)}, "
                    f"действующих работ {format_console(active_price)}, "
                    f"{detail}; нужно допсоглашение или расшифровка остатка"
                ),
                entity_id=contract.contract_id,
            )
        )

    contract_overpaid = ZERO
    if paid_total > contract.amount:
        contract_overpaid = quantize_money(paid_total - contract.amount)
        issues.append(
            Issue(
                code="CONTRACT_OVERPAID",
                message=(
                    f"{contract.contract_id}: выплачено {format_console(paid_total)} "
                    f"при сумме договора {format_console(contract.amount)}, "
                    f"переплата {format_console(contract_overpaid)}"
                ),
                entity_id=contract.contract_id,
            )
        )

    if allocation.unallocated_advance > 0:
        issues.append(
            Issue(
                code="ADVANCE_UNALLOCATED",
                message=(
                    f"{contract.contract_id}: нераспределённый аванс "
                    f"{format_console(allocation.unallocated_advance)}"
                ),
                entity_id=contract.contract_id,
            )
        )

    return _ContractBuild(
        contract=contract,
        allocation=allocation,
        work_rows=work_rows,
        issues=issues,
        queued_amount=queued_amount,
        paid_total=paid_total,
    )


def _to_contract_row(build: _ContractBuild) -> ContractRow:
    contract = build.contract
    allocation = build.allocation
    to_pay_by_works = quantize_money(
        sum((row.to_pay for row in build.work_rows), ZERO)
    )
    work_overpaid = quantize_money(
        sum((row.overpaid for row in build.work_rows), ZERO)
    )
    contract_overpaid = (
        quantize_money(build.paid_total - contract.amount)
        if build.paid_total > contract.amount
        else ZERO
    )
    overpaid = max(work_overpaid, contract_overpaid)

    active = quantize_money(
        sum(
            (row.price for row in build.work_rows if row.status_as_of is not WorkStatus.CANCELLED),
            ZERO,
        )
    )
    cancelled = quantize_money(
        sum(
            (row.price for row in build.work_rows if row.status_as_of is WorkStatus.CANCELLED),
            ZERO,
        )
    )
    warning_codes = tuple(
        sorted({issue.code for issue in build.issues if issue.code in WARNING_CODES})
    )

    to_pay_by_contract = (
        quantize_money(contract.amount - build.paid_total)
        if contract.amount > build.paid_total
        else ZERO
    )

    return ContractRow(
        contract_id=contract.contract_id,
        contractor=contract.contractor,
        signed_at=contract.signed_at,
        contract_amount=contract.amount,
        works_price_active=active,
        works_price_cancelled=cancelled,
        paid_total=build.paid_total,
        paid_linked=allocation.linked_total,
        paid_allocated=allocation.allocated_total,
        unallocated_advance=allocation.unallocated_advance,
        to_pay_by_works=to_pay_by_works,
        to_pay_by_contract=to_pay_by_contract,
        amount_gap=quantize_money(contract.amount - active),
        overpaid=overpaid,
        queued_amount=build.queued_amount,
        warnings=warning_codes,
    )


def _total_row(rows: tuple[ContractRow, ...]) -> ContractRow:
    def summ(attr: str) -> Decimal:
        return quantize_money(sum((getattr(r, attr) for r in rows), ZERO))

    return ContractRow(
        contract_id="TOTAL",
        contractor="",
        signed_at=None,
        contract_amount=summ("contract_amount"),
        works_price_active=summ("works_price_active"),
        works_price_cancelled=summ("works_price_cancelled"),
        paid_total=summ("paid_total"),
        paid_linked=summ("paid_linked"),
        paid_allocated=summ("paid_allocated"),
        unallocated_advance=summ("unallocated_advance"),
        to_pay_by_works=summ("to_pay_by_works"),
        to_pay_by_contract=summ("to_pay_by_contract"),
        amount_gap=summ("amount_gap"),
        overpaid=summ("overpaid"),
        queued_amount=summ("queued_amount"),
        warnings=(),
    )


def assert_contract_invariants(build: _ContractBuild) -> None:
    """Инварианты §7 для одного договора. Падают AssertionError при нарушении."""
    allocation = build.allocation
    rows = build.work_rows

    sum_paid_works = quantize_money(sum((r.paid_total for r in rows), ZERO))
    inv1_left = quantize_money(sum_paid_works + allocation.unallocated_advance)
    assert inv1_left == build.paid_total, (
        f"{build.contract.contract_id}: инвариант 1 нарушен: "
        f"{inv1_left} != {build.paid_total}"
    )

    has_overpay = any(r.overpaid > 0 for r in rows) or (
        build.paid_total > build.contract.amount
    )
    if not has_overpay:
        sum_to_pay = quantize_money(sum((r.to_pay for r in rows), ZERO))
        active = quantize_money(
            sum(
                (
                    r.price
                    for r in rows
                    if r.status_as_of is not WorkStatus.CANCELLED
                ),
                ZERO,
            )
        )
        inv2_left = quantize_money(sum_to_pay - allocation.unallocated_advance)
        inv2_right = quantize_money(active - build.paid_total)
        assert inv2_left == inv2_right, (
            f"{build.contract.contract_id}: инвариант 2 нарушен: "
            f"{inv2_left} != {inv2_right}"
        )

    # Потребности, участвующие в разнесении: для done-only — только принятые.
    if allocation.strategy == "done-only":
        needs = quantize_money(
            sum(
                (
                    share.need
                    for share in allocation.works
                    if share.status is WorkStatus.DONE and share.need > 0
                ),
                ZERO,
            )
        )
    else:
        needs = quantize_money(
            sum(
                (
                    share.need
                    for share in allocation.works
                    if share.status is not WorkStatus.CANCELLED and share.need > 0
                ),
                ZERO,
            )
        )
    expected_alloc = min(allocation.pool, needs)
    assert allocation.allocated_total == expected_alloc, (
        f"{build.contract.contract_id}: инвариант 3 нарушен: "
        f"доли {allocation.allocated_total} != min(пул, потребности) {expected_alloc}"
    )


def check_report_invariants(report: Report, dataset: Dataset) -> None:
    """Проверить инварианты по уже собранному отчёту (для тестов)."""
    sliced = slice_dataset(dataset, report.as_of)
    for contract in sliced.contracts:
        works = [w for w in sliced.works if w.contract_id == contract.contract_id]
        states = {w.work_id: sliced.work_states[w.work_id] for w in works}
        paid = [
            p
            for p in sliced.payments
            if p.contract_id == contract.contract_id
            and sliced.payment_states[p.payment_id].counted_as_paid
        ]
        allocation = allocate(works, states, paid, strategy=report.strategy)
        work_rows = [r for r in report.works if r.contract_id == contract.contract_id]
        paid_total = next(
            c.paid_total for c in report.contracts if c.contract_id == contract.contract_id
        )
        build = _ContractBuild(
            contract=contract,
            allocation=allocation,
            work_rows=list(work_rows),
            paid_total=paid_total,
        )
        assert_contract_invariants(build)


def _dedupe_issues(issues: list[Issue]) -> list[Issue]:
    seen: set[tuple[str, str | None, str]] = set()
    result: list[Issue] = []
    for issue in issues:
        key = (issue.code, issue.entity_id, issue.message)
        if key in seen:
            continue
        seen.add(key)
        result.append(issue)
    return result


def issues_with_code(report: Report, code: str) -> list[Issue]:
    return [i for i in report.issues if i.code == code]


def contract_row(report: Report, contract_id: str) -> ContractRow:
    for row in report.contracts:
        if row.contract_id == contract_id:
            return row
    raise KeyError(contract_id)


def work_row(report: Report, work_id: str) -> WorkRow:
    for row in report.works:
        if row.work_id == work_id:
            return row
    raise KeyError(work_id)
