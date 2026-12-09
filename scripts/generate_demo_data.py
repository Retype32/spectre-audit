"""
scripts/generate_demo_data.py — Generate synthetic demo datasets for Spectre.

Creates realistic, 100% synthetic sample files (fake cashiers, customers,
regions, and transactions) so anyone evaluating Spectre can test every tab
immediately without real operational data.

Usage:
    python scripts/generate_demo_data.py [--out ./demo_data]
"""
import argparse
import datetime
import os
import random
from pathlib import Path

import openpyxl
import pandas as pd


def generate_demo_dataset(out_dir: str | os.PathLike, seed: int = 42) -> dict:
    """Generate synthetic sample workbooks and CSVs under out_dir."""
    rng = random.Random(seed)
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)

    today = datetime.date.today()
    date_dot = today.strftime("%d.%m.%Y")
    date_slash = today.strftime("%d/%m/%Y")
    year_str = str(today.year)

    # 1. Cashier Database CSV
    cashiers = [(str(10001 + i), f"Cashier{i + 1}") for i in range(8)]
    db_path = root / "Database.csv"
    pd.DataFrame(cashiers, columns=["Number", "Name"]).to_csv(db_path, index=False)

    # 2. Cash Processing Report (.xlsx) — includes intentional duplicate, suspicious & shared wallet
    cp_rows = []
    for idx in range(1, 41):
        op_id, _ = rng.choice(cashiers)
        cust_num = rng.randint(1, 12)
        n50 = rng.randint(0, 10)
        n20 = rng.randint(1, 15)
        n10 = rng.randint(0, 10)
        n5 = rng.randint(0, 6)
        total = round(n50 * 50 + n20 * 20 + n10 * 10 + n5 * 5, 2)
        disc = rng.choice([0.0, 0.0, 0.0, 0.0, -2.5, 5.0, -20.0])
        expected = round(total - disc, 2)
        cp_rows.append({
            "Processed Date": date_slash,
            "Operator Id": op_id,
            "Wallet Number": f"W-{op_id}-{idx:03d}",
            "Lodgement Slip Number": f"SLIP-{idx:05d}",
            "Customer ID": f"{20000 + cust_num}",
            "Customer Location": f"Customer{cust_num} Branch A",
            "Expected Total": expected,
            "Total Processed": total,
            "Discrepancy": disc,
            "100": 0, "50": n50, "20": n20, "10": n10, "5": n5,
            "2": 0, "1": 0, "0.5": 0, "0.2": 0,
        })

    # Inject 1 exact High-Risk duplicate pair
    cp_rows.append(dict(cp_rows[0]))
    # Inject 1 Suspicious repeated-amount pair (different slip number)
    sus = dict(cp_rows[1])
    sus["Lodgement Slip Number"] = "SLIP-99901"
    cp_rows.append(sus)
    # Inject 1 Shared Wallet across two operators
    shared = dict(cp_rows[2])
    shared["Operator Id"] = "10008" if shared["Operator Id"] != "10008" else "10007"
    shared["Lodgement Slip Number"] = "SLIP-99902"
    cp_rows.append(shared)

    cp_path = root / f"Cash_Processing_Demo_{date_dot}.xlsx"
    pd.DataFrame(cp_rows).to_excel(cp_path, index=False)

    # 3. Type 2 Processing System Report (.xlsx) — with preamble header rows
    t2_path = root / f"Type2_Processing_Demo_{date_dot}.xlsx"
    wb_t2 = openpyxl.Workbook()
    ws_t2 = wb_t2.active
    ws_t2.title = "Type2 Report"
    ws_t2.append(["Type 2 Processing System Export", "", "", "", ""])
    ws_t2.append(["Generated Date", date_slash, "", "", ""])
    ws_t2.append(["Processed Date", "User", "Seal", "Lodgement Number", "Counted", "Discrepancy"])
    for idx in range(1, 16):
        op_id, _ = rng.choice(cashiers)
        amt = float(rng.choice([150, 250, 500, 750, 1000]))
        ws_t2.append([date_slash, op_id, f"S-{idx:04d}", f"T2-{idx:05d}", amt, 0.0])
    wb_t2.save(t2_path)

    # 4. External Reports (Customer1/Region1 + Customer2)
    ext_c1_dir = root / "External Reports" / "Customer1" / "Region1" / year_str
    ext_c1_dir.mkdir(parents=True, exist_ok=True)
    ext_c1_file = ext_c1_dir / f"Region1_Report_{date_dot}.xlsx"
    wb_r1 = openpyxl.Workbook()
    ws_r1 = wb_r1.active
    ws_r1["B2"] = date_slash
    for row_i in range(7, 12):
        ws_r1[f"A{row_i}"] = 5000 + row_i
        ws_r1[f"B{row_i}"] = f"Station{row_i - 6}"
        ws_r1[f"C{row_i}"] = 200.0
        ws_r1[f"D{row_i}"] = 200.0
    ws_r1["I13"] = 200
    ws_r1["I14"] = 300
    ws_r1["I15"] = 200
    ws_r1["I16"] = 100
    ws_r1["I17"] = 50
    ws_r1["I19"] = 150
    wb_r1.save(ext_c1_file)

    ext_c2_dir = root / "External Reports" / "Customer2" / year_str
    ext_c2_dir.mkdir(parents=True, exist_ok=True)
    ext_c2_file = ext_c2_dir / f"Customer2_Report_{date_dot}.xlsx"
    wb_c2 = openpyxl.Workbook()
    ws_c2 = wb_c2.active
    for row_i in range(10, 15):
        ws_c2[f"B{row_i}"] = f"Bag-{row_i}"
    for col_l, val in zip("DEFGHIJ", [0, 0, 100, 250, 140, 60, 25]):
        ws_c2[f"{col_l}52"] = val
    ws_c2["L52"] = 12.50
    wb_c2.save(ext_c2_file)

    # 5. Automation Process 2 sample Database.xlsx + Form Template.xlsx
    auto2_dir = root / "Automation Process 2"
    auto2_dir.mkdir(parents=True, exist_ok=True)

    auto2_db = auto2_dir / "Database.xlsx"
    wb_db = openpyxl.Workbook()
    ws_db = wb_db.active
    ws_db.title = "Sheet1"
    ws_db.append(["Line", "Date", "Customer", "Ref", "Total", "Orig Bag", "Details", "New Bag"])
    ws_db.append(["L01", date_dot, "Customer1", "REF-1", 160.50, "BAG-001", "€100 in 50s, €50 in 10s, €10.50 in coins", "BAG-101"])
    ws_db.append(["L02", date_dot, "Customer2", "REF-2", 240.00, "BAG-002", "€200 in 100s, €40 in 20s", "BAG-102"])
    wb_db.save(auto2_db)

    auto2_tmpl = auto2_dir / "Form Template.xlsx"
    wb_tm = openpyxl.Workbook()
    ws_tm = wb_tm.active
    ws_tm.title = "Form"
    ws_tm["A1"] = "Automation Process 2 Form Template"
    wb_tm.save(auto2_tmpl)

    return {
        "cashier_db": db_path,
        "cash_processing_report": cp_path,
        "type2_report": t2_path,
        "external_customer1": ext_c1_file,
        "external_customer2": ext_c2_file,
        "auto2_database": auto2_db,
        "auto2_template": auto2_tmpl,
    }


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic demo datasets for Spectre.")
    parser.add_argument("--out", default="demo_data", help="Output directory (default: ./demo_data)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default: 42)")
    args = parser.parse_args()

    created = generate_demo_dataset(args.out, seed=args.seed)
    print(f"Demo dataset created in: {Path(args.out).resolve()}")
    for label, path in created.items():
        print(f"  - {label}: {path}")


if __name__ == "__main__":
    main()
