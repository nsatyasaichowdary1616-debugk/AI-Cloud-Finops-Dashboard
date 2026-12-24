# Build the AI & Cloud FinOps Cost Observatory

Use Power BI Desktop on Windows. The five [CSV files](../data/powerbi/) contain synthetic usage from January through June 2025 and illustrative USD prices. The [PNG previews](../docs/assets/) were made in Python.

## 1. Import the star schema

1. Open a blank report. Choose **File → Options and settings → Options → Current File → Data Load**. Clear **Auto date/time** and **Autodetect new relationships after data is loaded**. Click **OK**.
2. Choose **Home → Get data → Text/CSV**. Select each CSV separately, choose comma as delimiter and **Transform Data**. Use **New Source → Text/CSV** for the remaining files. Keep each filename stem as its query name.
3. In Power Query, remove any automatic **Changed Type** step before assigning types. Use **Transform → Data Type → Using Locale → English (United States)** for decimal numbers if your locale uses decimal commas.
4. Set both `usage_date` fields and both effective dates to **Date**. Set `event_id`, `task_id`, both `pricing_id` fields, `is_retry` and `consumed_tokens` to **Whole Number**. Set `billed_cost`, `monthly_subscription_usd` and all four rates to **Decimal Number**. Fixed decimal would discard precision on six-decimal charges. Keep all remaining fields, including `month`, as **Text**. Preserve null owners.
5. Choose **Home → Close & Apply**. In **Model view → Manage relationships**, remove any inferred links that differ from the table below. Click **New** for each missing link. Choose **One to many (1:*)**, **Single** from dimension to fact and **Make this relationship active**. Click **OK**.

| One side | Many side |
|---|---|
| dim_date[usage_date] | fact_ai_usage[usage_date] |
| dim_customer[principal_id] | fact_ai_usage[principal_id] |
| dim_feature[feature_id] | fact_ai_usage[feature_id] |
| dim_model_pricing[pricing_id] | fact_ai_usage[pricing_id] |

6. Select **dim_date → Table tools → Mark as date table**. Select **usage_date** and save. Use the date field itself on axes. The pricing key identifies the version in force on each billing date. A model can have several versions.

## 2. Create the simulator and measures

1. In Report view click **+** twice. Double-click the tabs to name them **Margins**, **Spend alerts** and **Savings**. On each page choose **Format page → Canvas settings → 16:9**.
2. On **Savings**, choose **Modeling → New parameter → Numeric range** twice. Use **Whole number**, minimum **0**, maximum **100**, increment **1** and **Add slicer to this page**. Create the parameters below. Leave both disconnected.

| Parameter name | Default | Slicer title |
|---|---:|---|
| Route Share | 100 | % Simple Tasks Routed to Small Model |
| Hit Target | 50 | Target Input Cache Hit Rate % |

3. Select each slicer. Under **Format visual → Slicer settings → Options** choose **Single value** and enable the slider. Under **General → Title** enter its title above. Set each value to its default. Keep the generated parameter columns as whole numbers.
4. Right-click **fact_ai_usage → New measure**. Replace the formula bar contents with one definition from [measures.dax](measures.dax), including its name. Press **Enter** and repeat in file order. The folder comments separate groups.
5. In **Model view**, Ctrl-select measures in each group and enter its folder name under **Properties → Display folder**. Under **Measure tools → Format**, use percentage with two decimals for names ending in %, whole numbers for tokens, decimal with two places for the ratio and USD with two places for the rest. Set card display units to **None**.

## 3. Assemble three pages

Click a blank part of the canvas, select the visual type and drag fields into the wells below. Use **Format visual → General → Title** for titles. Use dimension fields for slicers, leave them unsynced and start with all values selected. Use a white background, blue for spend, dark teal for baselines and burnt orange for losses or alerts.

### Margins — Which accounts need a pricing review?

- **Top row** — Add dropdown slicers for dim_date[month] and dim_customer[segment]. Add cards for Subscription Revenue, Total AI Cost, AI Gross Margin % and Cost per Task.
- **Lower left, 55% width** — Add a clustered bar chart titled **Review the lowest-margin accounts**. Put dim_customer[principal_id] on Y and AI Gross Margin % on X. Filter out blank IDs on this visual only. Sort ascending by margin and enable data labels. Under **Bars → Colors → fx** use rules based on margin, orange below zero and blue otherwise.
- **Lower right, 45%** — Add a matrix titled **Find recurring losses**. Put principal_id from dim_customer on rows, month on columns and AI Gross Margin % in values. Exclude blank owners on this visual. Use **Cell elements → Background color → fx** to highlight negative values.

Revenue counts each subscriber once per selected month. Company cost includes unowned charges. Account rows include attributed charges only. Each distinct task ID counts once even when it has two billing lines.

### Spend alerts — Which days and credentials need investigation?

- **Top row** — Add month and dim_model_pricing[model_family] slicers. Add cards for Total AI Cost, Untagged Spend %, Retry Waste $ and MoM Spend Delta %. Select one month to see the change from the previous month. January has no comparison.
- **Middle, full width** — Add a line chart titled **Investigate days above twice the baseline**. Use dim_date[usage_date] on X and Total AI Cost, 7-Day Rolling Spend and Spike Spend on Y. Enable orange markers for Spike Spend. Add Retry Waste $ to tooltips. The baseline averages the prior seven complete days and is blank during warm-up.
- **Bottom left** — Add a table titled **Assign owners to untagged charges** with month, fact_ai_usage[credential_id] and Untagged Spend. Filter the measure above zero and sort descending.
- **Bottom right** — Add a bar chart titled **Trace extra attempts to features**. Use dim_feature[feature_id] on Y and Retry Waste $ on X. All flagged synthetic retries count as excess.

### Savings — Which changes should we pilot?

- **Top row** — Place the two parameter sliders beside a month slicer. Add cards for Cache Savings, Routing Savings, Modeled Savings and Projected AI Cost.
- **Middle left** — Add a stacked bar chart titled **Find uncached input volume** with dim_feature[feature_id] on Y and Read Tokens, Write Tokens and Uncached Tokens on X. Add Input Cache Hit Rate % and Input:Output Token Ratio to tooltips. Search has no output, so its ratio is blank.
- **Middle right** — Add a clustered column chart titled **Compare current and projected spend** with month on X and Total AI Cost and Projected AI Cost on Y. Each month calculates its own cache target. The overall card applies the target once across the selected period.
- **Bottom** — Add a text box explaining that cache savings convert only uncached research inputs, capped at available tokens. Routing applies a proportional share of eligible simple frontier and mid usage at the small model's effective rates. Research is complex, so savings do not overlap. Volume stays fixed and model quality needs a pilot.

## 4. Check against SQLite

Clear page filters and visual selections. Restore route share to 100 and hit target to 50. Compare cards against the [verified snapshot](../docs/kpi_snapshot.json).

| Measure | Expected | SQLite basis |
|---|---:|---|
| Total AI Cost | $2,995.77 | Sum of clean billed charges |
| Subscription Revenue | $30,792.00 | SQL 01 customer-month revenue |
| Untagged Spend % | 8.93% | Null-owner cost divided by total cost |
| Input Cache Hit Rate % | 23.83% | SQL 04 total reads divided by total inputs |
| Projected AI Cost | $1,790.49 | SQL 05 after both changes |

Move both sliders to zero. Projected cost should equal current cost. Restore defaults and save the report. If totals differ, check decimal precision, active relationships and filters before changing formulas.
