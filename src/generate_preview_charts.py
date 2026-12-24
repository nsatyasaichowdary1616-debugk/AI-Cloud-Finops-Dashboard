"""Render the three recruiter previews from the published Phase 3 data."""

import json
import os

from .config import DATA, ROOT

os.environ["MPLCONFIGDIR"] = str(ROOT / "__pycache__" / "matplotlib")
os.environ.setdefault("XDG_CACHE_HOME", str(ROOT / "__pycache__"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as dates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import StrMethodFormatter

INK, MUTED, BLUE, RUST, TEAL = "#142D48", "#486076", "#1766AC", "#B44010", "#00796B"
ASSETS = ROOT / "docs/assets"
EXPORT = DATA / "powerbi"


def canvas(number, topic, headline, subtitle, footnote):
    fig, ax = plt.subplots(figsize=(12, 6), dpi=180, facecolor="white")
    fig.subplots_adjust(left=.10, right=.95, top=.75, bottom=.17)
    fig.text(.045, .925, f"FINOPS    /    {number}    +    {topic}", color=TEAL, weight="bold")
    fig.text(.045, .835, headline, fontsize=21, weight="bold", color=INK)
    fig.text(.045, .78, subtitle, fontsize=11, color=MUTED)
    fig.text(.045, .045, footnote, color=MUTED, fontsize=10)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=9, colors=MUTED, labelsize=11)
    ax.set_axisbelow(True)
    return fig, ax


def save(fig, name):
    path = ASSETS / name
    fig.savefig(path, dpi=180, transparent=False)
    plt.close(fig)
    print(f"{name}  {path.stat().st_size:,} bytes")


def margins(fact, k):
    customers = pd.read_csv(EXPORT / "dim_customer.csv").set_index("principal_id")
    revenue = customers.monthly_subscription_usd * k["months"]
    cost = fact.groupby("principal_id").billed_cost.sum().reindex(revenue.index, fill_value=0)
    margin = 100 * (1 - cost / revenue)
    worst = margin.nsmallest(8).sort_values(ascending=False)
    fig, ax = canvas("01", "CUSTOMER ECONOMICS",
                     f"{(margin < 0).sum()} accounts spent more on AI than they paid",
                     "Lowest AI gross margins, Jan–Jun 2025  •  Negative values indicate a loss",
                     "Synthetic subscriptions  /  Revenue less attributed AI charges, divided by revenue. Unowned spend excluded.")
    fig.subplots_adjust(left=.14, right=.96)
    ax.set_xlim(min(-20, worst.min() - 22), 122)
    ax.grid(axis="x", color="#E1E9F0")
    ax.axvline(0, color=INK, linewidth=1)
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:.0f}%"))
    bars = ax.barh(worst.index, worst, height=.62, color=[RUST if v < 0 else BLUE for v in worst])
    ax.bar_label(bars, fmt="%.1f%%", padding=6, weight="bold", color=INK, fontsize=11)
    save(fig, "01_customer_margin_whales.png")


def spikes(fact, k):
    daily = fact.groupby(pd.to_datetime(fact.usage_date)).billed_cost.sum().asfreq("D", fill_value=0)
    baseline = daily.shift().rolling(7).mean()
    storms = daily[daily > 2 * baseline]
    if storms.index.strftime("%Y-%m-%d").tolist() != [s["usage_date"] for s in k["spikes"]]:
        raise ValueError("Refresh the SQL snapshot before rendering")
    fig, ax = canvas("02", "SPEND MONITORING",
                     f"{len(storms)} retry storms pushed spend above twice its baseline",
                     "Daily AI charges in USD  •  Baseline uses the previous seven complete days",
                     "Synthetic usage  /  Labels show total charges on flagged days, including successful calls and retries.")
    ax.grid(axis="y", color="#E1E9F0")
    ax.plot(daily, color=BLUE, lw=1.55, label="Daily spend")
    ax.plot(baseline, color=TEAL, lw=2.3, ls="--", label="Prior 7-day average")
    ax.scatter(storms.index, storms, color=RUST, s=50, zorder=4)
    for day, value in storms.items():
        ax.annotate(f"{day:%b %d}   ${value:.2f}", (day, value), xytext=(0, 10),
                    textcoords="offset points", ha="center", color=RUST, weight="bold", fontsize=11)
    ax.legend(loc="upper center", bbox_to_anchor=(.53, 1.04), ncol=2, frameon=False, labelcolor=INK)
    ax.set_ylim(0, daily.max() * 1.36)
    ax.set_xlim(daily.index.min(), daily.index.max())
    ax.xaxis.set_major_locator(dates.MonthLocator())
    ax.xaxis.set_major_formatter(dates.DateFormatter("%b %Y"))
    ax.yaxis.set_major_formatter(StrMethodFormatter("${x:.0f}"))
    save(fig, "02_daily_spend_spikes.png")


def waterfall(k):
    s = k["scenario"]
    start, end = s["current_usd"], s["projected_usd"]
    cache, route = s["cache_savings_usd"], s["routing_savings_usd"]
    fig, ax = canvas("03", "SAVINGS SCENARIO",
                     f"Cache and routing changes could cut spend by {k['modeled_savings_pct']:.2f}%",
                     f"Jan–Jun 2025 savings of ${s['total_savings_usd']:,.2f}  •  {s['target_hit_pct']:g}% research cache hits and "
                     f"{s['routed_pct']:g}% of eligible simple tasks routed to small models",
                     "Synthetic usage  /  Fixed token volume and illustrative rates. Validate response quality before switching models.")
    ax.grid(axis="y", color="#E1E9F0")
    ax.yaxis.set_major_formatter(StrMethodFormatter("${x:,.0f}"))
    ax.set_ylim(0, start * 1.18)
    ax.set_xticks(range(4), ["Current spend", "Cache savings", "Routing savings", "Projected spend"])
    for i, level in enumerate([start, start - cache, end]):
        ax.plot([i + .30, i + .70], [level, level], color=MUTED, ls="--", lw=1)
    bars = ax.bar(range(4), [start, cache, route, end], bottom=[0, start - cache, end, 0],
                  width=.60, color=[INK, TEAL, TEAL, BLUE])
    labels = [f"${start:,.2f}", f"−${cache:,.2f}", f"−${route:,.2f}", f"${end:,.2f}"]
    ax.bar_label(bars, labels, padding=7, fontsize=13, weight="bold", color=INK)
    save(fig, "03_savings_waterfall.png")


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    k = json.loads((ROOT / "docs/kpi_snapshot.json").read_text())
    fact = pd.read_csv(EXPORT / "fact_ai_usage.csv")
    if round(fact.billed_cost.sum(), 6) != k["audit"]["clean_usd"]:
        raise ValueError("Export and snapshot spend differ")
    margins(fact, k)
    spikes(fact, k)
    waterfall(k)


if __name__ == "__main__":
    main()
