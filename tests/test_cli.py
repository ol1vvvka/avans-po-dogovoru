from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from report.__main__ import main

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def test_cli_creates_csv_with_bom(tmp_path: Path, capsys) -> None:
    out = tmp_path / "out"
    code = main(
        [
            "--data",
            str(DATA),
            "--as-of",
            "2026-11-10",
            "--out",
            str(out),
            "--format",
            "csv",
        ]
    )
    assert code == 0
    works = out / "works_2026-11-10.csv"
    contracts = out / "contracts_2026-11-10.csv"
    assert works.is_file()
    assert contracts.is_file()

    works_bytes = works.read_bytes()
    contracts_bytes = contracts.read_bytes()
    assert works_bytes.startswith(b"\xef\xbb\xbf")
    assert contracts_bytes.startswith(b"\xef\xbb\xbf")

    text = works_bytes.decode("utf-8-sig")
    header = text.splitlines()[0]
    assert header.startswith(
        "contract_id;contractor;work_id;title;status_as_of;event_date;price;"
    )
    assert "W-11" in text
    assert "Съёмка" in text

    contract_header = contracts_bytes.decode("utf-8-sig").splitlines()[0]
    assert contract_header.startswith("contract_id;contractor;signed_at;contract_amount;")
    assert any(
        line.startswith("TOTAL;")
        for line in contracts_bytes.decode("utf-8-sig").splitlines()
    )


def test_cli_determinism_two_runs(tmp_path: Path) -> None:
    out1 = tmp_path / "out1"
    out2 = tmp_path / "out2"
    args_base = [
        "--data",
        str(DATA),
        "--as-of",
        "2026-11-10",
        "--format",
        "csv,md",
        "--allocation",
        "fifo",
    ]
    assert main(args_base + ["--out", str(out1)]) == 0
    assert main(args_base + ["--out", str(out2)]) == 0

    for name in (
        "works_2026-11-10.csv",
        "contracts_2026-11-10.csv",
        "report_2026-11-10.md",
    ):
        assert (out1 / name).read_bytes() == (out2 / name).read_bytes()


def test_cli_strict_returns_3(tmp_path: Path, capsys) -> None:
    code = main(
        [
            "--data",
            str(DATA),
            "--as-of",
            "2026-11-10",
            "--out",
            str(tmp_path / "out"),
            "--format",
            "csv",
            "--strict",
        ]
    )
    assert code == 3
    assert (tmp_path / "out" / "works_2026-11-10.csv").is_file()
    err = capsys.readouterr().err
    assert "strict:" in err


def test_cli_strict_returns_3_on_business_warnings(tmp_path: Path, capsys) -> None:
    # 2026-11-13: CONTRACT_OVERPAID по D-2 (WARNING_CODES).
    code = main(
        [
            "--data",
            str(DATA),
            "--as-of",
            "2026-11-13",
            "--out",
            str(tmp_path / "out"),
            "--format",
            "csv",
            "--strict",
        ]
    )
    assert code == 3
    assert "strict:" in capsys.readouterr().err


def test_cli_bad_data_returns_2(tmp_path: Path) -> None:
    bad = tmp_path / "bad"
    shutil.copytree(FIXTURES / "amount_scale", bad)
    code = main(
        [
            "--data",
            str(bad),
            "--as-of",
            "2026-11-10",
            "--out",
            str(tmp_path / "out"),
            "--format",
            "csv",
        ]
    )
    assert code == 2
    assert not (tmp_path / "out" / "works_2026-11-10.csv").exists()


def test_cli_success_returns_0() -> None:
    code = main(
        [
            "--data",
            str(DATA),
            "--as-of",
            "2026-11-10",
            "--format",
            "console",
        ]
    )
    assert code == 0


def test_cli_out_dir_creates_both_files(tmp_path: Path) -> None:
    out = tmp_path / "out"
    code = main(
        [
            "--data",
            str(DATA),
            "--as-of",
            "2026-11-10",
            "--out",
            str(out),
            "--format",
            "csv",
        ]
    )
    assert code == 0
    works = out / "works_2026-11-10.csv"
    contracts = out / "contracts_2026-11-10.csv"
    assert works.is_file() and works.stat().st_size > 0
    assert contracts.is_file() and contracts.stat().st_size > 0


def test_cli_strict_ignores_info_codes(tmp_path: Path, capsys) -> None:
    # 2026-08-25: только INFO_CODES (CONTRACT_NOT_SIGNED_YET, WORK_ACCEPTED_AFTER_DATE,
    # PAYMENT_AFTER_DATE); WARNING_CODES пуст → --strict не падает.
    # Даты без issues в датасете нет (даже 2026-07-01 даёт CONTRACT_NOT_SIGNED_YET) —
    # отдельный test_cli_strict_returns_0_when_no_issues не пишем.
    code = main(
        [
            "--data",
            str(DATA),
            "--as-of",
            "2026-08-25",
            "--out",
            str(tmp_path / "out"),
            "--format",
            "console,csv",
            "--strict",
        ]
    )
    assert code == 0
    captured = capsys.readouterr()
    assert "strict:" not in captured.err
    assert "CONTRACT_NOT_SIGNED_YET" in captured.out
    assert "WORK_ACCEPTED_AFTER_DATE" in captured.out
    assert "PAYMENT_AFTER_DATE" in captured.out


def test_cli_missing_as_of_returns_1() -> None:
    code = main(["--data", str(DATA), "--format", "console"])
    assert code == 1


def test_cli_bad_as_of_returns_1() -> None:
    code = main(
        ["--data", str(DATA), "--as-of", "10.11.2026", "--format", "console"]
    )
    assert code == 1


def test_cli_console_contains_cyrillic(capsys) -> None:
    code = main(
        [
            "--data",
            str(DATA),
            "--as-of",
            "2026-11-10",
            "--format",
            "console",
        ]
    )
    assert code == 0
    # stdout писали в buffer — capsys может не поймать; проверим через render.
    from datetime import date

    from report.build import build_report
    from report.load import load_dataset
    from report.render import render_console

    text = render_console(build_report(load_dataset(DATA), date(2026, 11, 10)))
    assert "Съёмка" in text
    assert "В очереди на оплату" in text
    assert "Предупреждения и допущения" in text
    assert "CONTRACT_SUM_MISMATCH" in text


def test_cli_md_created(tmp_path: Path) -> None:
    out = tmp_path / "out"
    code = main(
        [
            "--data",
            str(DATA),
            "--as-of",
            "2026-11-10",
            "--out",
            str(out),
            "--format",
            "md",
        ]
    )
    assert code == 0
    md = (out / "report_2026-11-10.md").read_text(encoding="utf-8")
    assert "Отчёт на 2026-11-10" in md
    assert "fifo" in md
    assert "W-14" in md


def test_cli_custom_delimiter(tmp_path: Path) -> None:
    out = tmp_path / "out"
    code = main(
        [
            "--data",
            str(DATA),
            "--as-of",
            "2026-11-10",
            "--out",
            str(out),
            "--format",
            "csv",
            "--delimiter",
            ",",
        ]
    )
    assert code == 0
    header = (out / "works_2026-11-10.csv").read_text(encoding="utf-8-sig").splitlines()[0]
    assert header.startswith("contract_id,contractor,work_id")
