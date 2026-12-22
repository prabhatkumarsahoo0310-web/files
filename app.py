from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl | Business Dashboard",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).parent
DATA_ZIP = BASE_DIR / "data" / "zippto_night_owl_v1.1.zip"
LAUNCH_DATE = pd.Timestamp("2026-09-28", tz="Asia/Kolkata")


@st.cache_data(show_spinner="Loading and cleaning the Zippto dataset...")
def load_and_clean_data(zip_path: str):
    """Load source files from the supplied ZIP and apply the case definitions."""
    with zipfile.ZipFile(zip_path) as archive:
        orders = pd.read_csv(archive.open("orders.csv"), dtype={"order_id": str, "created_at": str})
        stores = pd.read_csv(archive.open("stores.csv"))
        experiment = pd.read_csv(archive.open("experiment_assignment.csv"))
        rider_costs = pd.read_csv(archive.open("cost_rider_by_hour.csv"))
        cost_sheet = json.loads(archive.read("cost_sheet.json").decode("utf-8"))

    # Keep the original row count and count UTC-stamped timestamps before cleaning.
    raw_rows = len(orders)
    utc_mask = orders["created_at"].astype(str).str.endswith("Z", na=False)
    utc_rows = int(utc_mask.sum())
    duplicate_rows = int(orders["order_id"].duplicated().sum())

    # Legacy POS timestamps are UTC (Z suffix); app timestamps without Z are IST.
    timestamp_ist = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns, Asia/Kolkata]")
    timestamp_ist.loc[utc_mask] = (
        pd.to_datetime(orders.loc[utc_mask, "created_at"], utc=True)
        .dt.tz_convert("Asia/Kolkata")
    )
    timestamp_ist.loc[~utc_mask] = (
        pd.to_datetime(orders.loc[~utc_mask, "created_at"], errors="coerce")
        .dt.tz_localize("Asia/Kolkata")
    )
    orders["created_at_ist"] = timestamp_ist

    # For repeated order IDs, retain the app record where available.
    orders["_source_priority"] = orders["source_system"].map({"app": 0, "legacy_pos": 1}).fillna(2)
    orders = (
        orders.sort_values(["_source_priority"], kind="stable")
        .drop_duplicates(subset="order_id", keep="first")
        .drop(columns="_source_priority")
        .copy()
    )

    # Refunds are separate negative rows with IDs ending in -R.
    refund_rows = orders[
        (orders["status"].eq("REFUNDED")) & (~orders["is_test"].astype(bool))
    ].copy()
    refund_rows["parent_order_id"] = refund_rows["order_id"].str.replace(r"-R$", "", regex=True)
    refunds_by_order = refund_rows.groupby("parent_order_id")["gmv"].sum()

    # Delivered, non-test orders only. Store master is the canonical city source.
    delivered = orders[
        (orders["status"].eq("DELIVERED")) & (~orders["is_test"].astype(bool))
    ].copy()
    delivered = delivered.merge(
        stores[["store_id", "city", "night_enabled"]],
        on="store_id",
        how="left",
        suffixes=("_raw", ""),
    )
    delivered["refund_gmv"] = delivered["order_id"].map(refunds_by_order).fillna(0.0)
    delivered["hour_ist"] = delivered["created_at_ist"].dt.hour
    delivered["is_night"] = delivered["hour_ist"].between(0, 3)
    delivered["period"] = delivered["is_night"].map({True: "Night", False: "Day"})
    delivered["order_date_ist"] = delivered["created_at_ist"].dt.date

    # Apply the launch cut-off to delivered parent orders.
    since_launch = delivered[delivered["created_at_ist"] >= LAUNCH_DATE].copy()

    # Attach rider cost by the order's IST hour.
    since_launch = since_launch.merge(rider_costs, left_on="hour_ist", right_on="hour", how="left")
    gross_margin = float(cost_sheet["gross_margin_on_goods"])
    packaging_cost = float(cost_sheet["packaging_cost_per_order"])
    store_cost_per_night = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    # Refund GMV is negative and reduces goods revenue. Refund rows have no delivery fee.
    since_launch["net_revenue"] = (
        gross_margin * (since_launch["gmv"] - since_launch["discount"] + since_launch["refund_gmv"])
        + since_launch["delivery_fee"]
    )
    since_launch["cm_before_store_cost"] = (
        since_launch["net_revenue"]
        - since_launch["rider_cost_per_order"]
        - packaging_cost
    )

    # Include every calendar night from launch through the last raw source date,
    # including night-enabled store-nights that had zero orders.
    max_raw_date = orders["created_at_ist"].max().normalize()
    number_of_nights = len(pd.date_range(LAUNCH_DATE.normalize(), max_raw_date, freq="D"))
    enabled_stores_by_city = (
        stores[stores["night_enabled"].astype(bool)]
        .groupby("city")["store_id"].nunique()
    )
    store_cost_by_city = enabled_stores_by_city * number_of_nights * store_cost_per_night

    night_orders = since_launch[since_launch["is_night"]].copy()
    day_orders = since_launch[~since_launch["is_night"]].copy()

    # Allocate all night-enabled store-night costs to each city's night orders.
    night_city_variable_cm = night_orders.groupby("city")["cm_before_store_cost"].sum()
    night_city_order_count = night_orders.groupby("city").size()
    city_costs_aligned = store_cost_by_city.reindex(night_city_variable_cm.index).fillna(0.0)
    city_night_cm = (
        (night_city_variable_cm - city_costs_aligned) / night_city_order_count
    ).sort_values()

    # Experiment: count all delivered night orders for assigned users; denominator is all assigned users.
    night_orders_per_customer = night_orders.groupby("customer_id").size().rename("night_orders")
    experiment_counts = experiment.merge(
        night_orders_per_customer,
        left_on="customer_id",
        right_index=True,
        how="left",
    )
    experiment_counts["night_orders"] = experiment_counts["night_orders"].fillna(0).astype(int)
    experiment_summary = experiment_counts.groupby("experiment_group").agg(
        assigned_users=("customer_id", "nunique"),
        night_orders=("night_orders", "sum"),
    )
    experiment_summary["orders_per_assigned_user"] = (
        experiment_summary["night_orders"] / experiment_summary["assigned_users"]
    )

    # Customer repeat definition.
    customer_night_counts = night_orders.groupby("customer_id").size()
    repeat_customers = int((customer_night_counts >= 2).sum())
    customers_with_night_order = int(customer_night_counts.size)

    return {
        "raw_rows": raw_rows,
        "utc_rows": utc_rows,
        "duplicate_rows": duplicate_rows,
        "delivered": delivered,
        "since_launch": since_launch,
        "night_orders": night_orders,
        "day_orders": day_orders,
        "refund_rows": refund_rows,
        "store_cost_by_city": store_cost_by_city,
        "number_of_nights": number_of_nights,
        "city_night_cm": city_night_cm,
        "experiment_summary": experiment_summary,
        "repeat_customers": repeat_customers,
        "customers_with_night_order": customers_with_night_order,
        "cost_sheet": cost_sheet,
        "max_raw_date": max_raw_date,
        "stores": stores,
    }


if not DATA_ZIP.exists():
    st.error("Dataset ZIP not found. Make sure data/zippto_night_owl_v1.1.zip is included in the repository.")
    st.stop()

try:
    data = load_and_clean_data(str(DATA_ZIP))
except Exception as exc:
    st.error("The dataset could not be loaded. Check that the ZIP contains the original nine source files.")
    st.exception(exc)
    st.stop()

all_delivered = data["delivered"]
period_data = data["since_launch"]
night = data["night_orders"]
day = data["day_orders"]
city_cm = data["city_night_cm"]

# Overall metrics
net_gmv = float((period_data["gmv"] + period_data["refund_gmv"]).sum())
night_share = (len(night) / len(period_data) * 100) if len(period_data) else 0
night_aov = float(night["gmv"].mean()) if len(night) else 0
day_aov = float(day["gmv"].mean()) if len(day) else 0
night_on_time = float((night["delivered_minutes"] <= night["promised_minutes"]).mean() * 100) if len(night) else 0
day_on_time = float((day["delivered_minutes"] <= day["promised_minutes"]).mean() * 100) if len(day) else 0
night_cm = (
    (night["cm_before_store_cost"].sum() - data["store_cost_by_city"].sum()) / len(night)
    if len(night) else 0
)
day_cm = float(day["cm_before_store_cost"].mean()) if len(day) else 0
night_refund_rate = (
    -night["refund_gmv"].sum() / night["gmv"].sum() * 100 if night["gmv"].sum() else 0
)
day_refund_rate = (
    -day["refund_gmv"].sum() / day["gmv"].sum() * 100 if day["gmv"].sum() else 0
)
repeat_rate = (
    data["repeat_customers"] / data["customers_with_night_order"] * 100
    if data["customers_with_night_order"] else 0
)

exp_summary = data["experiment_summary"]
free_rate = float(exp_summary.loc["free_delivery", "orders_per_assigned_user"])
control_rate = float(exp_summary.loc["control", "orders_per_assigned_user"])
lift = (free_rate / control_rate - 1) * 100 if control_rate else 0

# Sidebar controls
st.sidebar.title("🦉 Zippto Night Owl")
st.sidebar.caption("Midnight delivery: profitability, customer habit and experiment")
city_options = ["All cities"] + sorted(period_data["city"].dropna().unique().tolist())
selected_city = st.sidebar.selectbox("Explore city", city_options)
st.sidebar.markdown("---")
st.sidebar.caption("Case definitions")
st.sidebar.write("**Night:** 00:00–03:59 IST")
st.sidebar.write("**Since launch:** 28 Sep 2026 onward")
st.sidebar.write(f"**Data through:** {data['max_raw_date'].strftime('%d %b %Y')}")
st.sidebar.markdown("---")
st.sidebar.caption("Data source: supplied Zippto Night Owl v1.1 dataset")

# Header
st.title("🦉 Zippto Night Owl")
st.subheader("Is midnight grocery delivery building a habit — or burning cash?")
st.markdown(
    "An evidence-led view of night delivery economics, service quality, customer repeat behaviour and the free-delivery experiment."
)
st.caption("All business metrics use cleaned delivered orders. Currency: INR. Times converted to IST.")

# KPI cards
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Delivered orders · all weeks", f"{len(all_delivered):,}")
k2.metric("Orders since launch", f"{len(period_data):,}")
k3.metric("Night order share", f"{night_share:.2f}%")
k4.metric("Net GMV since launch", f"₹{net_gmv/1_000_000:.2f}M")
k5.metric("Night contribution / order", f"₹{night_cm:,.2f}", delta=f"vs day ₹{day_cm:,.2f}", delta_color="inverse")

st.markdown("---")
tab_overview, tab_economics, tab_customers, tab_operations, tab_quality = st.tabs([
    "Executive overview", "City & unit economics", "Customers & experiment", "Delivery operations", "Data quality & method"
])

with tab_overview:
    st.subheader("The business verdict")
    a, b, c = st.columns(3)
    a.metric("Night contribution margin / order", f"₹{night_cm:,.2f}", help="After discounts, refunds, rider cost, packaging and all night-enabled store-night costs.")
    b.metric("Day contribution margin / order", f"₹{day_cm:,.2f}")
    c.metric("Free-delivery experiment lift", f"{lift:+.2f}%", help="Night orders per assigned user: free-delivery group versus control.")

    left, right = st.columns(2)
    with left:
        st.markdown("**Night vs day order volume**")
        volume = pd.DataFrame({"Period": ["Night", "Day"], "Orders": [len(night), len(day)]})
        fig = px.bar(volume, x="Period", y="Orders", color="Period", text_auto=",.0f", title="Delivered orders since launch")
        fig.update_layout(showlegend=False, yaxis_title="Orders", xaxis_title="")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        st.markdown("**Contribution margin comparison**")
        cm_df = pd.DataFrame({"Period": ["Night", "Day"], "Contribution margin / order (₹)": [night_cm, day_cm]})
        fig = px.bar(cm_df, x="Period", y="Contribution margin / order (₹)", color="Period", text_auto=".2f", title="Average contribution margin per order")
        fig.add_hline(y=0, line_dash="dash", line_color="gray")
        fig.update_layout(showlegend=False, xaxis_title="")
        st.plotly_chart(fig, use_container_width=True)

    st.info(
        f"Night delivery currently has a contribution margin of ₹{night_cm:,.2f} per order, versus ₹{day_cm:,.2f} during the day. "
        f"The free-delivery group placed {lift:.2f}% more night orders per assigned user than control. "
        "Treat the experiment result as an order-volume signal; it does not by itself prove that the promotion is profitable."
    )

with tab_economics:
    st.subheader("City performance and unit economics")
    city_gmv = period_data.assign(net_gmv=period_data["gmv"] + period_data["refund_gmv"]).groupby("city", as_index=False)["net_gmv"].sum()
    city_gmv = city_gmv.sort_values("net_gmv", ascending=False)
    city_gmv["Rank"] = range(1, len(city_gmv) + 1)
    city_orders = night.groupby("city").size().rename("Night orders")
    city_cm_df = city_cm.rename("Night CM / order (₹)").reset_index()
    city_summary = city_gmv.merge(city_cm_df, on="city", how="left").merge(city_orders.reset_index(), on="city", how="left")
    if selected_city != "All cities":
        city_summary = city_summary[city_summary["city"] == selected_city]
    l, r = st.columns(2)
    with l:
        st.markdown("**Net GMV by city (ranked)**")
        fig = px.bar(city_summary.sort_values("net_gmv", ascending=True), x="net_gmv", y="city", orientation="h", text_auto=".3s", title="Net GMV since launch")
        fig.update_layout(xaxis_title="Net GMV (₹)", yaxis_title="")
        st.plotly_chart(fig, use_container_width=True)
    with r:
        st.markdown("**Night contribution margin by city**")
        fig = px.bar(city_summary.sort_values("Night CM / order (₹)"), x="Night CM / order (₹)", y="city", orientation="h", text_auto=".2f", title="Night CM per order")
        fig.add_vline(x=0, line_dash="dash", line_color="gray")
        fig.update_layout(xaxis_title="Contribution margin / night order (₹)", yaxis_title="")
        st.plotly_chart(fig, use_container_width=True)
    st.dataframe(
        city_summary.rename(columns={"city": "City", "net_gmv": "Net GMV (₹)"}).style.format({"Net GMV (₹)": "₹{:,.2f}", "Night CM / order (₹)": "₹{:,.2f}"}),
        use_container_width=True,
        hide_index=True,
    )
    st.caption(
        f"Night store costs include {data['number_of_nights']} calendar nights × all night-enabled stores, "
        "including store-nights with zero orders. Costs are allocated across that city's night orders."
    )

with tab_customers:
    st.subheader("Customer habit and free-delivery experiment")
    x, y, z = st.columns(3)
    x.metric("Night repeat rate", f"{repeat_rate:.2f}%", help="Customers with 2+ night orders divided by customers with at least 1 night order.")
    y.metric("Free-delivery orders / assigned user", f"{free_rate:.4f}")
    z.metric("Control orders / assigned user", f"{control_rate:.4f}")

    exp_plot = exp_summary.reset_index().rename(columns={"experiment_group": "Group", "orders_per_assigned_user": "Night orders per assigned user"})
    exp_plot["Group"] = exp_plot["Group"].replace({"free_delivery": "Free delivery", "control": "Control"})
    fig = px.bar(exp_plot, x="Group", y="Night orders per assigned user", color="Group", text_auto=".4f", title=f"Experiment: {lift:+.2f}% lift for free delivery")
    fig.update_layout(showlegend=False, xaxis_title="", yaxis_title="Night orders / assigned user")
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(
        exp_summary.rename_axis("Experiment group").reset_index().style.format({"orders_per_assigned_user": "{:.4f}"}),
        use_container_width=True,
        hide_index=True,
    )
    st.caption("Denominator includes every user assigned to each experiment group, including users with zero night orders.")

with tab_operations:
    st.subheader("Delivery, basket value and refunds")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Night on-time", f"{night_on_time:.2f}%")
    c2.metric("Day on-time", f"{day_on_time:.2f}%")
    c3.metric("Night AOV", f"₹{night_aov:,.2f}")
    c4.metric("Day AOV", f"₹{day_aov:,.2f}")

    refund_df = pd.DataFrame({"Period": ["Night", "Day"], "Refund rate (%)": [night_refund_rate, day_refund_rate]})
    fig = px.bar(refund_df, x="Period", y="Refund rate (%)", color="Period", text_auto=".2f", title="Refunded GMV as a share of GMV")
    fig.update_layout(showlegend=False, xaxis_title="")
    st.plotly_chart(fig, use_container_width=True)

    hourly = period_data.groupby("hour_ist").size().reindex(range(24), fill_value=0).rename("Delivered orders").reset_index()
    fig = px.bar(hourly, x="hour_ist", y="Delivered orders", title="Delivered orders by hour (IST)")
    fig.add_vrect(x0=-0.5, x1=3.5, fillcolor="orange", opacity=0.12, line_width=0, annotation_text="Night window")
    fig.update_layout(xaxis_title="Hour of day (IST)", yaxis_title="Delivered orders", xaxis=dict(dtick=1))
    st.plotly_chart(fig, use_container_width=True)

with tab_quality:
    st.subheader("Data quality checks")
    q1, q2, q3, q4 = st.columns(4)
    q1.metric("Raw order rows", f"{data['raw_rows']:,}")
    q2.metric("Duplicate rows removed", f"{data['duplicate_rows']:,}")
    q3.metric("UTC-stamped raw rows", f"{data['utc_rows']:,}")
    q4.metric("Delivered orders retained", f"{len(all_delivered):,}")

    st.markdown("**Cleaning and calculation rules**")
    rules = [
        "Timestamps ending in Z are parsed as UTC and converted to Asia/Kolkata; timestamps without Z are treated as IST.",
        "Duplicate order IDs are reduced to one row; the app record is preferred when both app and legacy POS rows exist.",
        "City names are standardized from stores.csv using store_id, rather than trusting inconsistent city text in orders.csv.",
        "Only DELIVERED, non-test parent orders are included in order KPIs. Refund rows are linked to parent orders using the -R suffix.",
        "Night means 00:00 through 03:59 IST. Since launch means 28 September 2026 onward.",
        "AOV uses original GMV. Refund rate is absolute refunded GMV divided by parent-order GMV.",
        "Net GMV = delivered-order GMV plus linked negative refund GMV.",
        "Contribution margin = 22% × (GMV − discount + linked refund GMV) + delivery fee − rider cost by hour − packaging cost. Night additionally subtracts all night-enabled store costs for every calendar night in the analysis window, including zero-order store-nights.",
        "Experiment rate = delivered night orders by assigned group divided by all users assigned to that group; lift = free-delivery rate / control rate − 1.",
    ]
    for rule in rules:
        st.markdown(f"- {rule}")

    st.warning(
        "The dashboard calculates its metrics from the supplied raw source files when it starts. "
        "The contribution-margin result depends on the documented allocation of all night-enabled store-night costs across city night orders."
    )

st.markdown("---")
st.caption("Zippto Night Owl · Business analytics case study · Built with Streamlit, pandas and Plotly")
