"""Step 2: answer the 12 questions and save outputs/answers_python.csv."""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data", ROOT / "outputs"

o = pd.read_csv(OUT / "clean_orders.csv", parse_dates=["created_ist"])
log = json.loads((OUT / "cleaning_log.json").read_text())
cost = json.loads((DATA / "cost_sheet.json").read_text())
stores = pd.read_csv(DATA / "stores.csv")
exp = pd.read_csv(DATA / "experiment_assignment.csv")

post = o[o["since_launch"]]
night = post[post["period"] == "night"]
by_period = post.groupby("period")
rows = []
add = lambda q, metric, value: rows.append((q, metric, round(float(value), 4)))

add(1, "delivered_orders", len(o))

for city, v in (post["gmv"] - post["refund_amount"]).groupby(post["city"]).sum().items():
    add(2, f"net_gmv_{city}", v)

add(3, "night_share_pct", 100 * len(night) / len(post))

for p, g in by_period:
    add(4, f"aov_{p}", g["gmv"].mean())
    add(5, f"on_time_pct_{p}", 100 * g["on_time"].mean())
    add(9, f"refund_rate_pct_{p}", 100 * g["refund_amount"].sum() / g["gmv"].sum())

# Night store cost covers every night since launch, including empty store-nights
n_nights = (o["created_ist"].max().normalize() - pd.Timestamp("2026-09-28")).days + 1
night_stores = stores[stores["night_enabled"]].groupby("city").size()
city_store_cost = night_stores * n_nights * cost["night_store_cost_per_store_per_night_inr"]

add(6, "cm_per_order_day", post.loc[post["period"] == "day", "cm_before_store"].mean())
add(6, "cm_per_order_night", (night["cm_before_store"].sum() - city_store_cost.sum()) / len(night))

city_night = night.groupby("city")["cm_before_store"].agg(["sum", "size"])
for city, v in ((city_night["sum"] - city_store_cost) / city_night["size"]).items():
    add(7, f"night_cm_{city}", v)

add(8, "night_repeat_rate_pct", 100 * night.groupby("customer_id").size().ge(2).mean())
add(10, "duplicate_rows_removed", log["duplicate_rows_removed"])
add(11, "utc_raw_rows", log["utc_raw_rows"])

# Per ASSIGNED user: people with zero night orders stay in the denominator
assigned = exp.groupby("experiment_group").size()
placed = night.merge(exp, on="customer_id").groupby("experiment_group").size()
rate = placed / assigned
for g, v in rate.items():
    add(12, f"night_orders_per_user_{g}", v)
add(12, "lift_pct", 100 * (rate["free_delivery"] / rate["control"] - 1))

ans = pd.DataFrame(rows, columns=["q", "metric", "value"]).sort_values(["q", "metric"])
ans.to_csv(OUT / "answers_python.csv", index=False)
print(ans.to_string(index=False))
