"""Одноразовый генератор фикстур."""

from __future__ import annotations

from pathlib import Path

BASE = Path(__file__).resolve().parent


def write(path: Path, text: str, *, bom: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = text.replace("\n", "\r\n").encode("utf-8")
    if not body.endswith(b"\r\n"):
        body += b"\r\n"
    path.write_bytes((b"\xef\xbb\xbf" if bom else b"") + body)


def copy_ok(name: str, dest: Path) -> None:
    write(dest / name, (BASE / "ok" / name).read_text(encoding="utf-8"))


def main() -> None:
    write(
        BASE / "ok" / "contracts.csv",
        "contract_id,contractor,amount,signed_at\n"
        "D-1,Студия,100000.00,2026-08-25\n"
        'D-2,"Иван, дизайнер",90000.00,2026-09-20\n',
    )
    write(
        BASE / "ok" / "works.csv",
        "work_id,contract_id,title,price,status,completed_at,cancelled_at\n"
        "W-11,D-1,Съёмка,50000.00,done,2026-09-20,\n"
        "W-21,D-2,Логотип,20000.00,planned,,\n",
    )
    write(
        BASE / "ok" / "payments.csv",
        "payment_id,contract_id,work_id,purpose,amount,status,created_at,paid_at,refunded_at\n"
        "P-1,D-1,,Аванс,30000.00,paid,2026-08-30,2026-09-01,\n"
        "P-2,D-1,W-11,Материалы,5000.00,paid,2026-09-02,2026-09-03,\n",
    )

    for name in ("contracts.csv", "payments.csv"):
        copy_ok(name, BASE / "duplicate_id")
    write(
        BASE / "duplicate_id" / "works.csv",
        "work_id,contract_id,title,price,status,completed_at,cancelled_at\n"
        "W-11,D-1,Съёмка,50000.00,done,2026-09-20,\n"
        "W-11,D-1,Дубль,10000.00,planned,,\n"
        "W-21,D-2,Логотип,20000.00,planned,,\n",
    )

    for name in ("contracts.csv", "works.csv"):
        copy_ok(name, BASE / "work_wrong_contract")
    write(
        BASE / "work_wrong_contract" / "payments.csv",
        "payment_id,contract_id,work_id,purpose,amount,status,created_at,paid_at,refunded_at\n"
        "P-1,D-2,W-11,Чужой,1000.00,paid,2026-09-21,2026-09-22,\n",
    )

    for name in ("contracts.csv", "works.csv"):
        copy_ok(name, BASE / "paid_without_paid_at")
    write(
        BASE / "paid_without_paid_at" / "payments.csv",
        "payment_id,contract_id,work_id,purpose,amount,status,created_at,paid_at,refunded_at\n"
        "P-1,D-1,,Аванс,30000.00,paid,2026-08-30,,\n",
    )

    for name in ("works.csv", "payments.csv"):
        copy_ok(name, BASE / "amount_scale")
    write(
        BASE / "amount_scale" / "contracts.csv",
        "contract_id,contractor,amount,signed_at\n"
        "D-1,Студия,100000.001,2026-08-25\n"
        "D-2,Дизайнер,90000.00,2026-09-20\n",
    )

    for name in ("works.csv", "payments.csv"):
        copy_ok(name, BASE / "bad_date")
    write(
        BASE / "bad_date" / "contracts.csv",
        "contract_id,contractor,amount,signed_at\n"
        "D-1,Студия,100000.00,2026-13-40\n"
        "D-2,Дизайнер,90000.00,2026-09-20\n",
    )

    copy_ok("contracts.csv", BASE / "unknown_contract")
    write(
        BASE / "unknown_contract" / "works.csv",
        "work_id,contract_id,title,price,status,completed_at,cancelled_at\n"
        "W-99,D-999,Призрак,1000.00,planned,,\n"
        "W-21,D-2,Логотип,20000.00,planned,,\n",
    )
    write(
        BASE / "unknown_contract" / "payments.csv",
        "payment_id,contract_id,work_id,purpose,amount,status,created_at,paid_at,refunded_at\n"
        "P-1,D-1,,Аванс,30000.00,paid,2026-08-30,2026-09-01,\n",
    )

    write(
        BASE / "bom_crlf" / "contracts.csv",
        "contract_id,contractor,amount,signed_at\n"
        "D-1,Studio,100000.00,2026-08-25\n"
        'D-2,"Ivan, designer",90000.00,2026-09-20\n',
        bom=True,
    )
    write(
        BASE / "bom_crlf" / "works.csv",
        "work_id,contract_id,title,price,status,completed_at,cancelled_at\n"
        "W-11,D-1,Shot,50000.00,done,2026-09-20,\n"
        "W-21,D-2,Logo,20000.00,planned,,\n",
        bom=True,
    )
    write(
        BASE / "bom_crlf" / "payments.csv",
        "payment_id,contract_id,work_id,purpose,amount,status,created_at,paid_at,refunded_at\n"
        "P-1,D-1,,Advance,30000.00,paid,2026-08-30,2026-09-01,\n",
        bom=True,
    )
    print("fixtures written")


if __name__ == "__main__":
    main()
