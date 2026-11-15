"""Разнесение непривязанных платежей по работам (fifo / proportional / done-only)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal
from typing import Iterable, Mapping, Sequence

from report.money import TWOPLACES, quantize_money
from report.model import Payment, Work, WorkAsOf, WorkStatus

STRATEGIES = ("fifo", "proportional", "done-only")


def natural_key(value: str) -> tuple:
    """Натуральный порядок: W-9 раньше W-10."""
    parts = re.split(r"(\d+)", value)
    key: list[object] = []
    for part in parts:
        if part == "":
            continue
        if part.isdigit():
            key.append(int(part))
        else:
            key.append(part)
    return tuple(key)


@dataclass(frozen=True)
class WorkAllocation:
    work_id: str
    price: Decimal
    status: WorkStatus
    paid_linked: Decimal
    paid_allocated: Decimal
    need: Decimal
    overpaid_linked: Decimal

    @property
    def paid_total(self) -> Decimal:
        return self.paid_linked + self.paid_allocated

    @property
    def to_pay(self) -> Decimal:
        if self.status is WorkStatus.CANCELLED:
            return Decimal("0.00")
        remaining = self.price - self.paid_total
        return quantize_money(remaining) if remaining > 0 else Decimal("0.00")

    @property
    def overpaid(self) -> Decimal:
        extra = self.paid_total - self.price
        if extra > 0:
            return quantize_money(extra)
        return Decimal("0.00")


@dataclass(frozen=True)
class AllocationResult:
    strategy: str
    pool: Decimal
    linked_total: Decimal
    allocated_total: Decimal
    unallocated_advance: Decimal
    works: tuple[WorkAllocation, ...]

    def share(self, work_id: str) -> WorkAllocation:
        for item in self.works:
            if item.work_id == work_id:
                return item
        raise KeyError(work_id)


def split_pool_and_linked(
    payments: Iterable[Payment],
) -> tuple[Decimal, dict[str, Decimal]]:
    """Пул (пустой work_id) и суммы привязанных выплат по work_id."""
    pool = Decimal("0.00")
    linked: dict[str, Decimal] = {}
    for payment in payments:
        if payment.work_id is None:
            pool += payment.amount
        else:
            linked[payment.work_id] = linked.get(payment.work_id, Decimal("0")) + payment.amount
    return quantize_money(pool), {
        work_id: quantize_money(amount) for work_id, amount in linked.items()
    }


def allocate(
    works: Sequence[Work],
    work_states: Mapping[str, WorkAsOf],
    paid_payments: Sequence[Payment],
    strategy: str = "fifo",
) -> AllocationResult:
    """Разнести пул договора по работам выбранной стратегией."""
    if strategy not in STRATEGIES:
        raise ValueError(f"неизвестная стратегия разнесения: {strategy!r}")

    pool, linked_map = split_pool_and_linked(paid_payments)
    linked_total = quantize_money(sum(linked_map.values(), Decimal("0")))

    prepared: list[tuple[Work, WorkAsOf, Decimal, Decimal, Decimal]] = []
    # (work, state, linked, need, overpaid_linked)
    for work in works:
        state = work_states[work.work_id]
        linked = linked_map.get(work.work_id, Decimal("0.00"))
        if not state.in_obligation:
            prepared.append((work, state, linked, Decimal("0.00"), Decimal("0.00")))
            continue
        if linked > work.price:
            overpaid_linked = quantize_money(linked - work.price)
            need = Decimal("0.00")
        else:
            overpaid_linked = Decimal("0.00")
            need = quantize_money(work.price - linked)
        prepared.append((work, state, linked, need, overpaid_linked))

    if strategy == "proportional":
        allocated_map, unallocated = _allocate_proportional(prepared, pool)
    elif strategy == "done-only":
        allocated_map, unallocated = _allocate_fifo(prepared, pool, done_only=True)
    else:
        allocated_map, unallocated = _allocate_fifo(prepared, pool, done_only=False)

    rows: list[WorkAllocation] = []
    for work, state, linked, need, overpaid_linked in prepared:
        rows.append(
            WorkAllocation(
                work_id=work.work_id,
                price=work.price,
                status=state.status,
                paid_linked=linked,
                paid_allocated=allocated_map.get(work.work_id, Decimal("0.00")),
                need=need,
                overpaid_linked=overpaid_linked,
            )
        )

    rows.sort(key=lambda row: natural_key(row.work_id))

    allocated_total = quantize_money(
        sum((row.paid_allocated for row in rows), Decimal("0"))
    )
    return AllocationResult(
        strategy=strategy,
        pool=pool,
        linked_total=linked_total,
        allocated_total=allocated_total,
        unallocated_advance=quantize_money(unallocated),
        works=tuple(rows),
    )


def _fifo_order(
    prepared: Sequence[tuple[Work, WorkAsOf, Decimal, Decimal, Decimal]],
    *,
    done_only: bool,
) -> list[tuple[Work, WorkAsOf, Decimal, Decimal, Decimal]]:
    dated_done: list[tuple[Work, WorkAsOf, Decimal, Decimal, Decimal]] = []
    undated_done: list[tuple[Work, WorkAsOf, Decimal, Decimal, Decimal]] = []
    planned: list[tuple[Work, WorkAsOf, Decimal, Decimal, Decimal]] = []

    for item in prepared:
        work, state, _linked, need, _over = item
        if not state.in_obligation or need <= 0:
            continue
        if state.status is WorkStatus.DONE:
            if work.completed_at is None:
                undated_done.append(item)
            else:
                dated_done.append(item)
        elif state.status is WorkStatus.PLANNED and not done_only:
            planned.append(item)

    dated_done.sort(key=lambda item: (item[0].completed_at, natural_key(item[0].work_id)))
    undated_done.sort(key=lambda item: natural_key(item[0].work_id))
    planned.sort(key=lambda item: natural_key(item[0].work_id))
    return dated_done + undated_done + planned


def _allocate_fifo(
    prepared: Sequence[tuple[Work, WorkAsOf, Decimal, Decimal, Decimal]],
    pool: Decimal,
    *,
    done_only: bool,
) -> tuple[dict[str, Decimal], Decimal]:
    remaining = pool
    allocated: dict[str, Decimal] = {}
    for work, _state, _linked, need, _over in _fifo_order(prepared, done_only=done_only):
        if remaining <= 0:
            break
        take = min(need, remaining)
        if take > 0:
            allocated[work.work_id] = quantize_money(take)
            remaining -= take
    return allocated, quantize_money(remaining)


def _allocate_proportional(
    prepared: Sequence[tuple[Work, WorkAsOf, Decimal, Decimal, Decimal]],
    pool: Decimal,
) -> tuple[dict[str, Decimal], Decimal]:
    eligible = [
        item
        for item in prepared
        if item[1].in_obligation and item[3] > 0
    ]
    if not eligible or pool == 0:
        return {}, quantize_money(pool)

    total_need = sum((item[3] for item in eligible), Decimal("0"))
    if pool >= total_need:
        allocated = {
            work.work_id: quantize_money(need) for work, _s, _l, need, _o in eligible
        }
        return allocated, quantize_money(pool - total_need)

    raw_parts: list[tuple[str, Decimal, Decimal, Decimal]] = []
    # work_id, need, raw, base
    for work, _state, _linked, need, _over in eligible:
        raw = pool * need / total_need
        base = raw.quantize(TWOPLACES, rounding=ROUND_DOWN)
        raw_parts.append((work.work_id, need, raw, base))

    base_sum = sum((base for _w, _n, _r, base in raw_parts), Decimal("0"))
    leftover = quantize_money(pool - base_sum)
    shares = {work_id: base for work_id, _n, _r, base in raw_parts}

    # Раздача копеек: по убыванию (raw - base), тай-брейк — натуральный work_id.
    order = sorted(
        raw_parts,
        key=lambda item: (-(item[2] - item[3]), natural_key(item[0])),
    )
    penny = TWOPLACES
    left = leftover
    idx = 0
    while left > 0 and order:
        work_id = order[idx % len(order)][0]
        shares[work_id] = quantize_money(shares[work_id] + penny)
        left = quantize_money(left - penny)
        idx += 1

    return shares, Decimal("0.00")
