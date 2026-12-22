"""Step 3: is the habit real, and does free delivery pay? Saves tables and two charts."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data", ROOT / "outputs"

o = pd.read_csv(OUT / "clean_orders.csv", parse_dates=["created_ist"])
exp = pd.read_csv(DATA / "experiment_assignment.csv").set_index("customer_id")
o["group"] = o["customer_id"].map(exp["experiment_group"])
o["cm_after_refund"] = o["cm_before_store"] - o["refund_amount"]
size = exp["experiment_group"].value_counts()

def per_user(frame, col=None):
    """Value per assigned user in each group (zeros included), plus difference and 95% range."""
    g = frame.groupby("customer_id")
    x = (g.size() if col is None else g[col].sum()).reindex(exp.index, fill_value=0)
    s = x.groupby(exp["experiment_group"]).agg(["mean", "var", "size"])
    f, c = s.loc["free_delivery"], s.loc["control"]
    diff = f["mean"] - c["mean"]
    se = np.sqrt(f["var"] / f["size"] + c["var"] / c["size"])
    return {"control": c["mean"], "free_delivery": f["mean"], "difference": diff,
            "low_95": diff - 1.96 * se, "high_95": diff + 1.96 * se}

pre, post = o[~o["since_launch"]], o[o["since_launch"]]
night, day = post[post["period"] == "night"], post[post["period"] == "day"]

result = pd.DataFrame({
    "orders_before_launch (balance check)": per_user(pre),
    "night_orders": per_user(night),
    "day_orders": per_user(day),
    "all_orders": per_user(post),
    "contribution_inr_before_store_cost": per_user(post, "cm_before_store"),
    "contribution_inr_after_refunds": per_user(post, "cm_after_refund"),
}).T
result.round(4).to_csv(OUT / "experiment_results.csv")
print(result.round(3).to_string())

# Weekly night orders per assigned user
week = (night["created_ist"] - pd.Timestamp("2026-09-28")).dt.days // 7 + 1
weekly = night.groupby([week.rename("week"), "group"]).size().unstack() / size
weekly.round(4).to_csv(OUT / "weekly_night_orders.csv")
ax = weekly.plot(marker="o", figsize=(8, 4), ylim=0)
ax.set(title="Night orders per assigned user, by week since launch", xlabel="Week", ylabel="Orders")
plt.tight_layout(); plt.savefig(OUT / "weekly_night_orders.png", dpi=140); plt.close()

# Night unit economics
ans = pd.read_csv(OUT / "answers_python.csv").set_index("metric")["value"]
cities = ans[ans.index.str.startswith("night_cm_")].rename(lambda s: s[9:]).sort_values()
ax = cities.plot.barh(figsize=(8, 4))
ax.axvline(0, color="black", linewidth=0.8)
ax.set(title="Contribution margin per night order (INR)", ylabel="")
plt.tight_layout(); plt.savefig(OUT / "night_cm_by_city.png", dpi=140); plt.close()

# Extra facts for the report
stats = night.groupby("group").agg(orders=("order_id", "size"), aov=("gmv", "mean"),
                                   fee=("delivery_fee", "mean"), cm_before_store=("cm_before_store", "mean"))
print("\nNight orders by group\n", stats.round(2).to_string())
n_nights = 56
store_nights = 16 * n_nights
orders_per_store_night = len(night) / store_nights
breakeven = 2300 / night["cm_before_store"].mean()
print(f"\nOrders per store-night: {orders_per_store_night:.1f} | break-even: {breakeven:.1f}")
print("Night CM if refunds are deducted:",
      round((night["cm_after_refund"].sum() - store_nights * 2300) / len(night), 2))
