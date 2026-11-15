"""Вывод отчёта: console / csv / md."""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from report.build import INFO_CODES, WARNING_CODES, ContractRow, Report, WorkRow
from report.money import format_console, format_csv

WORK_CSV_COLUMNS = (
    "contract_id",
    "contractor",
    "work_id",
    "title",
    "status_as_of",
    "event_date",
    "price",
    "paid_linked",
    "paid_allocated",
    "paid_total",
    "to_pay",
    "overpaid",
    "flags",
)

CONTRACT_CSV_COLUMNS = (
    "contract_id",
    "contractor",
    "signed_at",
    "contract_amount",
    "works_price_active",
    "works_price_cancelled",
    "paid_total",
    "paid_linked",
    "paid_allocated",
    "unallocated_advance",
    "to_pay_by_works",
    "to_pay_by_contract",
    "amount_gap",
    "overpaid",
    "queued_amount",
    "warnings",
)

EXCLUDED_PAYMENT_CODES = {
    "PAYMENT_AFTER_DATE",
    "PAYMENT_REFUNDED",
    "PAYMENT_QUEUED",
}


def display_width(text: str) -> int:
    """Ширина в моноширинной консоли: один символ кириллицы = 1 колонка."""
    return len(text)


def _pad(text: str, width: int, *, align: str = "left") -> str:
    gap = max(0, width - display_width(text))
    if align == "right":
        return (" " * gap) + text
    return text + (" " * gap)


def _money(value: Decimal) -> str:
    return format_console(value)


def _date_str(value: date | None) -> str:
    return value.isoformat() if value is not None else ""


def _flags(flags: tuple[str, ...]) -> str:
    return "|".join(flags)


def render_console(report: Report) -> str:
    """Читаемая таблица работ по договорам + очередь + предупреждения."""
    lines: list[str] = []
    lines.append(
        f"Отчёт на {report.as_of.isoformat()}  |  стратегия: {report.strategy}"
    )
    lines.append("")

    headers = [
        "work_id",
        "title",
        "status",
        "event",
        "price",
        "linked",
        "pool",
        "paid",
        "to_pay",
        "over",
        "flags",
    ]

    by_contract: dict[str, list[WorkRow]] = defaultdict(list)
    for row in report.works:
        by_contract[row.contract_id].append(row)

    contract_map = {c.contract_id: c for c in report.contracts}

    for contract_id in sorted(by_contract):
        contract = contract_map[contract_id]
        lines.append(
            f"Договор {contract.contract_id} — {contract.contractor}  "
            f"(сумма {_money(contract.contract_amount)}, "
            f"подписан {_date_str(contract.signed_at)})"
        )

        rows_text: list[list[str]] = []
        for work in by_contract[contract_id]:
            rows_text.append(
                [
                    work.work_id,
                    work.title,
                    work.status_as_of.value,
                    _date_str(work.event_date),
                    _money(work.price),
                    _money(work.paid_linked),
                    _money(work.paid_allocated),
                    _money(work.paid_total),
                    _money(work.to_pay),
                    _money(work.overpaid),
                    _flags(work.flags),
                ]
            )

        widths = [display_width(h) for h in headers]
        for row in rows_text:
            for i, cell in enumerate(row):
                widths[i] = max(widths[i], display_width(cell))

        money_cols = {4, 5, 6, 7, 8, 9}
        header_line = "  ".join(
            _pad(headers[i], widths[i], align="right" if i in money_cols else "left")
            for i in range(len(headers))
        )
        lines.append(header_line)
        lines.append("  ".join("-" * w for w in widths))
        for row in rows_text:
            lines.append(
                "  ".join(
                    _pad(row[i], widths[i], align="right" if i in money_cols else "left")
                    for i in range(len(headers))
                )
            )

        lines.append(
            f"  Итого по договору: выплачено {_money(contract.paid_total)}  "
            f"(привязано {_money(contract.paid_linked)} + из пула {_money(contract.paid_allocated)}"
            f" + нераспр. {_money(contract.unallocated_advance)}); "
            f"осталось по работам {_money(contract.to_pay_by_works)}, "
            f"по договору {_money(contract.to_pay_by_contract)}; "
            f"расхождение {_money(contract.amount_gap)}; "
            f"очередь {_money(contract.queued_amount)}"
        )
        lines.append("")

    total = report.total
    lines.append(
        f"TOTAL: выплачено {_money(total.paid_total)}; "
        f"осталось по работам {_money(total.to_pay_by_works)}; "
        f"по договорам {_money(total.to_pay_by_contract)}; "
        f"расхождение {_money(total.amount_gap)}; "
        f"очередь {_money(total.queued_amount)}"
    )
    lines.append("")

    lines.append("В очереди на оплату")
    if not report.queued_payments:
        lines.append("  (нет)")
    else:
        for payment, amount in report.queued_payments:
            lines.append(
                f"  {payment.payment_id}  {payment.contract_id}  "
                f"{_money(amount)}  {payment.purpose}"
            )
    lines.append("")

    lines.append("Предупреждения и допущения")
    if not report.issues:
        lines.append("  (нет)")
    else:
        warnings = [i for i in report.issues if i.code in WARNING_CODES]
        infos = [i for i in report.issues if i.code in INFO_CODES]
        other = [
            i
            for i in report.issues
            if i.code not in WARNING_CODES and i.code not in INFO_CODES
        ]
        for issue in warnings + infos + other:
            entity = f" [{issue.entity_id}]" if issue.entity_id else ""
            lines.append(f"  {issue.code}{entity}: {issue.message}")

    lines.append("")
    return "\n".join(lines)


def write_works_csv(report: Report, path: Path, delimiter: str = ";") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=delimiter, lineterminator="\n")
        writer.writerow(WORK_CSV_COLUMNS)
        for row in report.works:
            writer.writerow(
                [
                    row.contract_id,
                    row.contractor,
                    row.work_id,
                    row.title,
                    row.status_as_of.value,
                    _date_str(row.event_date),
                    format_csv(row.price),
                    format_csv(row.paid_linked),
                    format_csv(row.paid_allocated),
                    format_csv(row.paid_total),
                    format_csv(row.to_pay),
                    format_csv(row.overpaid),
                    _flags(row.flags),
                ]
            )


def write_contracts_csv(report: Report, path: Path, delimiter: str = ";") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=delimiter, lineterminator="\n")
        writer.writerow(CONTRACT_CSV_COLUMNS)
        for row in list(report.contracts) + [report.total]:
            writer.writerow(_contract_csv_row(row))


def _contract_csv_row(row: ContractRow) -> list[str]:
    return [
        row.contract_id,
        row.contractor,
        _date_str(row.signed_at),
        format_csv(row.contract_amount),
        format_csv(row.works_price_active),
        format_csv(row.works_price_cancelled),
        format_csv(row.paid_total),
        format_csv(row.paid_linked),
        format_csv(row.paid_allocated),
        format_csv(row.unallocated_advance),
        format_csv(row.to_pay_by_works),
        format_csv(row.to_pay_by_contract),
        format_csv(row.amount_gap),
        format_csv(row.overpaid),
        format_csv(row.queued_amount),
        _flags(row.warnings),
    ]


def render_markdown(report: Report) -> str:
    """Markdown-версия отчёта для письма бухгалтеру."""
    lines: list[str] = []
    lines.append(f"# Отчёт на {report.as_of.isoformat()}")
    lines.append("")
    lines.append(f"Стратегия разнесения аванса: `{report.strategy}`.")
    lines.append("")

    lines.append("## Работы")
    lines.append("")
    lines.append(
        "| contract_id | work_id | title | status | event | price | linked | pool | paid | to_pay | overpaid | flags |"
    )
    lines.append("|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---|")
    for row in report.works:
        lines.append(
            "| "
            + " | ".join(
                [
                    row.contract_id,
                    row.work_id,
                    row.title.replace("|", "/"),
                    row.status_as_of.value,
                    _date_str(row.event_date),
                    format_csv(row.price),
                    format_csv(row.paid_linked),
                    format_csv(row.paid_allocated),
                    format_csv(row.paid_total),
                    format_csv(row.to_pay),
                    format_csv(row.overpaid),
                    _flags(row.flags),
                ]
            )
            + " |"
        )
    lines.append("")

    lines.append("## Договоры")
    lines.append("")
    lines.append(
        "| contract_id | contractor | amount | active | cancelled | paid | unallocated | to_pay_works | to_pay_contract | gap | overpaid | queued |"
    )
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for row in list(report.contracts) + [report.total]:
        lines.append(
            "| "
            + " | ".join(
                [
                    row.contract_id,
                    row.contractor.replace("|", "/"),
                    format_csv(row.contract_amount),
                    format_csv(row.works_price_active),
                    format_csv(row.works_price_cancelled),
                    format_csv(row.paid_total),
                    format_csv(row.unallocated_advance),
                    format_csv(row.to_pay_by_works),
                    format_csv(row.to_pay_by_contract),
                    format_csv(row.amount_gap),
                    format_csv(row.overpaid),
                    format_csv(row.queued_amount),
                ]
            )
            + " |"
        )
    lines.append("")

    lines.append("## В очереди на оплату")
    lines.append("")
    if not report.queued_payments:
        lines.append("_нет_")
    else:
        lines.append("| payment_id | contract_id | amount | purpose |")
        lines.append("|---|---|---:|---|")
        for payment, amount in report.queued_payments:
            lines.append(
                f"| {payment.payment_id} | {payment.contract_id} | "
                f"{format_csv(amount)} | {payment.purpose.replace('|', '/')} |"
            )
    lines.append("")

    lines.append("## Предупреждения и допущения")
    lines.append("")
    if not report.issues:
        lines.append("_нет_")
    else:
        for issue in report.issues:
            entity = f" (`{issue.entity_id}`)" if issue.entity_id else ""
            lines.append(f"- **{issue.code}**{entity}: {issue.message}")
    lines.append("")

    excluded = [i for i in report.issues if i.code in EXCLUDED_PAYMENT_CODES]
    lines.append("## Исключённые / отдельно учтённые платежи")
    lines.append("")
    if not excluded:
        lines.append("_нет_")
    else:
        for issue in excluded:
            entity = issue.entity_id or "?"
            lines.append(f"- `{entity}` — {issue.code}: {issue.message}")
    lines.append("")
    return "\n".join(lines)


def write_markdown(report: Report, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(render_markdown(report))


def write_report_files(
    report: Report,
    out_dir: str | Path,
    formats: set[str],
    delimiter: str = ";",
) -> dict[str, Path]:
    """Записать выбранные файловые форматы. Возвращает пути созданных файлов."""
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    date_tag = report.as_of.isoformat()
    created: dict[str, Path] = {}

    if "csv" in formats:
        works_path = root / f"works_{date_tag}.csv"
        contracts_path = root / f"contracts_{date_tag}.csv"
        write_works_csv(report, works_path, delimiter=delimiter)
        write_contracts_csv(report, contracts_path, delimiter=delimiter)
        created["works_csv"] = works_path
        created["contracts_csv"] = contracts_path

    if "md" in formats:
        md_path = root / f"report_{date_tag}.md"
        write_markdown(report, md_path)
        created["md"] = md_path

    return created
