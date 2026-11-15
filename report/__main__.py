"""Точка входа: python -m report ..."""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

from report.allocate import STRATEGIES
from report.build import WARNING_CODES, build_report
from report.load import LoadError, load_dataset
from report.render import render_console, write_report_files


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m report",
        description="Отчёт «аванс по договору» на дату",
    )
    parser.add_argument(
        "--data",
        default="data",
        help="папка с contracts.csv, works.csv, payments.csv (по умолчанию: data)",
    )
    parser.add_argument(
        "--as-of",
        default=None,
        metavar="YYYY-MM-DD",
        help="дата отчёта, включительно (обязательный параметр)",
    )
    parser.add_argument(
        "--out",
        default="out",
        help="каталог для csv/md (по умолчанию: out)",
    )
    parser.add_argument(
        "--allocation",
        default="fifo",
        choices=list(STRATEGIES),
        help="стратегия разнесения пула: fifo | proportional | done-only",
    )
    parser.add_argument(
        "--format",
        default="console,csv",
        dest="formats",
        help="список форматов через запятую: console,csv,md",
    )
    parser.add_argument(
        "--delimiter",
        default=";",
        help="разделитель CSV (по умолчанию ;)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help=(
            "возвращать 3 при бизнес-аномалиях (WARNING_CODES); "
            "срезовые INFO_CODES не считаются"
        ),
    )
    return parser.parse_args(argv)


def _parse_as_of(raw: str) -> date:
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(
            f"некорректная дата --as-of {raw!r}, ожидается YYYY-MM-DD"
        ) from exc


def _parse_formats(raw: str) -> set[str]:
    allowed = {"console", "csv", "md"}
    parts = [p.strip().lower() for p in raw.split(",") if p.strip()]
    if not parts:
        raise ValueError("укажите хотя бы один формат в --format")
    unknown = [p for p in parts if p not in allowed]
    if unknown:
        raise ValueError(
            f"неизвестные форматы: {', '.join(unknown)}; "
            f"допустимо: console, csv, md"
        )
    return set(parts)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if args.as_of is None:
        print(
            "ошибка: укажите дату отчёта --as-of YYYY-MM-DD "
            "(значение по умолчанию намеренно отсутствует)",
            file=sys.stderr,
        )
        return 1

    try:
        as_of = _parse_as_of(args.as_of)
        formats = _parse_formats(args.formats)
    except ValueError as exc:
        print(f"ошибка: {exc}", file=sys.stderr)
        return 1

    data_dir = Path(args.data)
    if not data_dir.exists():
        print(f"ошибка: каталог данных не найден: {data_dir}", file=sys.stderr)
        return 1

    try:
        dataset = load_dataset(data_dir)
    except LoadError as exc:
        print("ошибка целостности данных:", file=sys.stderr)
        for issue in exc.errors:
            entity = f" [{issue.entity_id}]" if issue.entity_id else ""
            print(f"  {issue.code}{entity}: {issue.message}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"ошибка чтения данных: {exc}", file=sys.stderr)
        return 1

    try:
        report = build_report(dataset, as_of, strategy=args.allocation)
    except Exception as exc:  # noqa: BLE001 — прочие сбои сборки → код 1
        print(f"ошибка построения отчёта: {exc}", file=sys.stderr)
        return 1

    if "console" in formats:
        text = render_console(report)
        try:
            sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except (AttributeError, OSError):
            pass
        print(text, end="" if text.endswith("\n") else "\n")

    file_formats = formats & {"csv", "md"}
    if file_formats:
        write_report_files(
            report,
            args.out,
            file_formats,
            delimiter=args.delimiter,
        )

    # strict = только WARNING_CODES (бизнес-аномалии); INFO_CODES — срез по дате, не ошибка
    has_warnings = any(issue.code in WARNING_CODES for issue in report.issues)
    if args.strict and has_warnings:
        print(
            "strict: в отчёте есть предупреждения, код возврата 3",
            file=sys.stderr,
        )
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
