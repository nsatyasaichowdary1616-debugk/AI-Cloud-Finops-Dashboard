# Power BI case study | AI costs and subscription pricing

**A 90.27% AI gross margin hid a $456.07 shortfall across four Startup accounts.** Over six months those accounts generated $888 in revenue and incurred $1,344.07 in attributed AI costs. Each lost money in every month.

**[Download the Power BI dashboard (.pbix)](https://raw.githubusercontent.com/nsatyasaichowdary1616-debugk/AI-Cloud-Finops-Dashboard/main/powerbi/AI-Cloud-FinOps-Dashboard.pbix)** · [Setup guide](powerbi/START-HERE.md) · [Report project](powerbi/FinOps/) · [DAX measures](powerbi/measures.dax) · [SQL evidence](sql/06_pricing_shortfall.sql) · [Executive brief](docs/executive_brief.md)

## Decision for Finance and Engineering

Review the usage included in the Startup plan and pilot prompt caching on Research. Track margin by account alongside answer quality and latency. The $456.07 gap covers attributed AI charges only. Other operating costs and $267.53 of unassigned AI spend are outside that calculation.

This is a synthetic B2B SaaS case covering January–June 2025 with illustrative USD rates. The Power BI project includes 59,700 clean billing lines, four dimension tables, 35 DAX measures and two disconnected scenario controls.

## Explore the Power BI report

Open the downloaded PBIX in **Power BI Desktop for Windows**. Start on Overview with Month and Plan set to All. The saved file includes the model, so you can skip CSV import.

For the editable source project, download the full repository, extract it and open **`powerbi/FinOps/FinOps.pbip`** in Power BI Desktop on Windows. Keep both sibling folders with it. Select **Home → Refresh** to load the embedded snapshots.

| Report page | Try this | Decision |
| --- | --- | --- |
| Overview | Switch Plan from Startup to Growth. Watch the pricing shortfall and summary change. | Determine which segment needs review. |
| Customer margins | Inspect the monthly matrix. Drill through on `org_01` and select March. | Explain how $29 of revenue left a $34.62 gap. |
| Spend alerts | Hover over February 12 and compare the $79.64 bill to the $16.25 baseline. | Investigate $62.63 of retry charges. |
| Savings lab | Compare zero intervention with 50% research cache hits and 100% eligible routing. | Estimate the upside before committing to a rollout. |
| Data quality | Rank credentials by unassigned cost. | Resolve ownership before charging customers. |

**How to read the shortfall.** Calculate each subscriber’s revenue less attributed AI costs across the selected months. Add only the deficits. Profitable accounts cannot cancel them. Monthly shortfalls can sum to a different number if an account recovers later.

**Verification.** Local checks cover source data, file structure and visual bindings. Run the [15-result DAX query](powerbi/Check-results.dax) in Desktop to check the model. The exported PBIX passed archive integrity checks and contains seven pages, 69 visual definitions and an embedded data model. The Desktop DAX checks remain unconfirmed.

## Key Business Findings

| Question | Six-month result | Decision |
|---|---|---|
| [Which accounts lost money?](sql/01_customer_margin.sql) | `org_01` through `org_04` had 24 loss-making customer-months | Review included usage and overage pricing. |
| [Who owns the spend?](sql/02_untagged_spend.sql) | 5,348 lines lacked an owner, totaling $267.53 (8.93%) | Trace credential aliases and require an owner at issue time. |
| [When did spend spike?](sql/03_daily_spike_detection.sql) | 3 spikes. February 12 peaked at $79.64 against a $16.25 baseline. | Alert above twice the prior seven full days' average. |
| [What drove waste?](sql/04_cache_and_retry_waste.sql) | Retries cost $170.97. Research cost $2,239.47 with an 11.98% cache hit rate. | Cap retries and test reuse of stable prompt prefixes. |
| [What could change?](sql/05_model_routing_opportunity.sql) | $745.15 from caching plus $460.13 from routing | Pilot both changes and measure output quality. |

**Scenario estimate** — At fixed volume, raising research cache hits to 50% and routing 100% of eligible simple tasks from frontier and mid models to a small model lowers projected spend from **$2,995.77 to $1,790.49**. That saves **$1,205.28 (40.23%)** in the model. Research is complex, so the changes affect separate workloads. The estimate excludes retry removal.

## Supporting analysis · Python charts

### Review the lowest-margin accounts
![Ranked AI gross margins with four loss-making accounts](docs/assets/01_customer_margin_whales.png)

### Investigate retry storms
![Daily spend and prior seven-day average with February, April and June spikes](docs/assets/02_daily_spend_spikes.png)

### Compare modeled savings
![Waterfall from current spend through cache and routing savings to projected spend](docs/assets/03_savings_waterfall.png)

These figures come from the Python pipeline. The editable report is in [powerbi/FinOps](powerbi/FinOps/).

## System architecture

```mermaid
flowchart LR
    A["Synthetic usage and subscriptions"] --> C["Python and pandas"]
    B["Effective-dated rates"] --> C
    C --> D["SQLite"]
    D --> E["SQL reports"]
    E --> F["KPI snapshot"]
    D --> G["Star schema CSVs"]
    G --> H["Power Query snapshots"]
    H --> K["Power BI semantic model and DAX"]
    K --> L["Power BI report and drill-through"]
    G --> J["Offline HTML dashboard"]
    F --> I["Preview charts"]
    G --> I
```

## End-to-end workflow with quarantine audit gate

```mermaid
flowchart TD
    A["Generate priced lines"] --> B{"Valid event and price?"}
    B -->|Yes| C["Stage clean records"]
    B -->|No| D["Record reason and original charge"]
    C --> E{"Do counts match and charges reconcile within one cent?"}
    D --> E
    E -->|No| F["Stop and retain previous load"]
    E -->|Yes| G["Publish SQLite and quarantine CSV"]
    G --> H["Run SQL and check exports"]
    H --> I["Refresh charts and verify"]
```

## Star schema

Each fact row represents one billing line. A task can have separate input and output charges. The pricing key identifies the rate version for that date. A missing owner leaves the customer key blank.

```mermaid
erDiagram
    dim_customer ||--o{ fact_ai_usage : owns
    dim_feature ||--o{ fact_ai_usage : groups
    dim_date ||--o{ fact_ai_usage : dates
    dim_model_pricing ||--o{ fact_ai_usage : prices
    dim_customer {
        string principal_id PK
        decimal monthly_subscription_usd
    }
    dim_feature {
        string feature_id PK
        string complexity_tier
    }
    dim_date {
        date usage_date PK
    }
    dim_model_pricing {
        int pricing_id PK
        string model_id
        date effective_start_date
        date effective_end_date
    }
    fact_ai_usage {
        int event_id PK
        int task_id
        string principal_id FK
        string feature_id FK
        date usage_date FK
        int pricing_id FK
        decimal billed_cost
    }
```

## Data and pricing note

Raw usage logs are deterministic synthetic data aligned with a subset of FOCUS 1.5 AI billing conventions. They contain no private company records. The [effective-dated rates](data/dim_model_pricing.csv) are illustrative placeholders. Check live provider pricing pages before citing vendor prices.

- Of 60,000 raw lines, 59,700 passed and 300 went to [quarantine](data/quarantine/bad_rows.csv). The original charges reconcile with a $0.000000 difference.
- Read, write and uncached input tokens are mutually exclusive. Cache hit rate divides input read tokens by all input tokens. Output stays separate.
- AI gross margin deducts AI charges from subscription revenue and divides by revenue. Company totals include unowned charges. Individual account margins exclude them.

## Rebuild the project

Use a working copy. Regeneration replaces the generated report and model files, including any manual edits.

From the repository root, use Python 3.11+ in an active virtual environment and a shell supporting `&&` such as Bash or PowerShell 7. Run each line in order.

```bash
python -m pip install -r requirements.txt
python -m src.generate_data && python -m src.load_and_clean
python -m src.run_sql_and_export && python -m src.build_powerbi && python -m src.build_dashboard && python -m src.generate_preview_charts && python -m src.verify_all
```

For a manual rebuild in Power BI Desktop, import the [five CSVs](data/powerbi/) directly, then follow the [relationship and slicer setup](powerbi/BUILD_GUIDE.md) and add the [DAX measures](powerbi/measures.dax).

## Known Limitations & What I'd Scale Next

- Flat monthly subscriptions omit plan changes. Join actual invoices and credit notes before repricing.
- The spike rule treats every synthetic retry as avoidable. Add request traces to distinguish recovery from repeated failure.
- Savings assume unchanged token volume. Compare latency, quality and actual charges in a controlled rollout.

## Optional browser demo

The [45-second video](FinOps-Walkthrough.mp4) shows the HTML version. Download [index.html](index.html) using **Download raw file** and open it in a modern browser. The file contains the interface and aggregate data for this synthetic case. It works without a database connection, account, API key or paid software.

![Interactive AI cost dashboard with daily spend spikes, customer margins and modeled savings](docs/assets/04_interactive.png)

| Explore | Try this |
| --- | --- |
| Overview | Switch between daily and monthly spend. Select a bar to open that month or a legend row to inspect a feature or model family. |
| Customer margins | Filter by plan and open `org_01` to inspect its March loss. Untagged spend only enters the portfolio margin. |
| Spend alerts | Open February 12 to see how much of the spike came from retries. The seven-day baseline uses history before your filter. |
| Savings lab | Move both sliders to zero, then restore the defaults. The calculation caps additional reads at available uncached inputs and preserves writes. |
| Data quality | Rank credentials with missing owners. The quarantine audit covers the full import even when one month is selected. |

**Export CSV** downloads monthly totals on Overview, filtered accounts on Customer margins, daily costs on Spend alerts, the current scenario in Savings lab or the credential breakdown on Data quality.

To refresh after exporting the star schema, run `python -m src.build_dashboard` from the repository root. The [builder](src/build_dashboard.py) reads the five CSVs into in-memory SQLite, runs the daily anomaly SQL and aggregates the cost pools. It checks counts and spend against the KPI snapshot before embedding the data with the [dashboard source](dashboard/).
