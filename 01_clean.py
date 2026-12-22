"""Step 1: clean the raw orders with pandas (independent of the SQL work)."""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data", ROOT / "outputs"
OUT.mkdir(exist_ok=True)

CITY = {"bombay": "Mumbai", "mumbai": "Mumbai", "bangalore": "Bengaluru", "blr": "Bengaluru",
        "bengaluru": "Bengaluru", "gurgaon": "Gurugram", "gurugram": "Gurugram",
        "hyd": "Hyderabad", "hyderabad": "Hyderabad"}

raw = pd.read_csv(DATA / "orders.csv")
utc = raw["created_at"].str.endswith("Z")

df = raw.copy()
df["city"] = df["city"].str.strip().str.lower().map(CITY)
assert df["city"].notna().all(), "unknown city spelling"

# app rows are already IST; legacy_pos rows are UTC, so add 5h30m
stamp = df["created_at"].str.replace("T", " ").str.rstrip("Z")
df["created_ist"] = pd.to_datetime(stamp, format="%Y-%m-%d %H:%M:%S")
df.loc[utc, "created_ist"] += pd.Timedelta(minutes=330)

df = df.drop_duplicates(subset="order_id")

refunds = df[(df["status"] == "REFUNDED") & ~df["is_test"]].copy()
refunds["order_id"] = refunds["order_id"].str.removesuffix("-R")
refunds = (-refunds.groupby("order_id")["gmv"].sum()).rename("refund_amount")

clean = df[(df["status"] == "DELIVERED") & ~df["is_test"]].copy()
clean = clean.join(refunds, on="order_id").fillna({"refund_amount": 0})
assert clean["refund_amount"].gt(0).sum() == len(refunds), "a refund has no delivered order"

# night and since-launch come from the ORDER time, never the refund time
clean["period"] = clean["created_ist"].dt.hour.lt(4).map({True: "night", False: "day"})
clean["since_launch"] = clean["created_ist"] >= pd.Timestamp("2026-09-28")
clean["on_time"] = clean["delivered_minutes"] <= clean["promised_minutes"]

cost = json.loads((DATA / "cost_sheet.json").read_text())
rider = pd.read_csv(DATA / "cost_rider_by_hour.csv").set_index("hour")["rider_cost_per_order"]
clean["cm_before_store"] = (
    cost["gross_margin_on_goods"] * (clean["gmv"] - clean["discount"])
    + clean["delivery_fee"]
    - clean["created_ist"].dt.hour.map(rider)
    - cost["packaging_cost_per_order"]
)

clean.to_csv(OUT / "clean_orders.csv", index=False)
pd.Series({"raw_rows": len(raw), "utc_raw_rows": int(utc.sum()),
           "duplicate_rows_removed": len(raw) - len(df)}).to_json(OUT / "cleaning_log.json")
print(f"raw {len(raw):,} | duplicates {len(raw) - len(df):,} | UTC {utc.sum():,} | clean {len(clean):,}")
