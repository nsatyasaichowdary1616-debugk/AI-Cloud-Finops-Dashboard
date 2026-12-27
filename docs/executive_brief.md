# AI cost review | January–June 2025

**Decision requested — Approve a research caching pilot and review usage limits for four accounts.** Finance and Engineering should measure the results before changing plans or routing traffic.

Subscription revenue of $30,792.00 covered $2,995.77 in AI charges, leaving a 90.27% AI gross margin before other costs. The [Power BI report](../powerbi/START-HERE.md) tracks four Startup customers with 24 loss-making customer-months. Their combined $888 revenue fell $456.07 short of attributed charges. [SQL reconciliation](../sql/06_pricing_shortfall.sql) excludes missing owners. In March, `org_01` paid $29 and consumed $63.62 in AI services.

| Owner | Evidence | Next action |
|---|---|---|
| Product | Research cost $2,239.47 with just 11.98% input cache hits. | Reuse stable prompt prefixes and check answer quality. |
| Platform | Three spikes included $170.97 in retry charges. | Cap retries and log the reason for each repeat. |
| Finance | $267.53 lacked an owner, or 8.93% of AI spend. | Trace credentials before assigning charges to customers. |

**Pilot economics.** At fixed usage, reaching 50% research cache hits could save $745.15. Moving 100% of eligible simple tasks to a small model could save another $460.13. The workloads are separate. Projected spend falls to $1,790.49, a modeled 40.23% reduction. Exclude retry savings until traces confirm which attempts were avoidable.

**Evidence.** The [KPI snapshot](kpi_snapshot.json) uses deterministic synthetic raw usage logs aligned with FOCUS 1.5 AI billing conventions. The logs contain no private company records. Prices are illustrative and savings remain untested.

## Resume bullets

- Reconciled 60,000 synthetic AI billing lines in Python and SQLite, isolating 300 invalid rows with a $0.000000 spend difference.
- Used SQL window functions to flag 3 daily spikes and identified 4 loss-making accounts across 20 subscribers.
- Authored an editable Power BI project with 35 DAX measures, customer drill-through and scenarios estimating $1,205.28 in potential caching and routing savings.

## 60-second interview pitch

I built a Power BI case study to investigate why a 90.27% AI margin could hide customer losses. I generated six months of synthetic AI usage and priced each line using the rate in effect that day. I kept invalid charges in quarantine so I could still account for the full bill. Then I compared each customer's monthly cost with what they paid. A monthly margin matrix isolates four Startup accounts. Their combined shortfall was $456.07, even before allocating untagged spend. The clearest engineering opportunity was research. It cost $2,239.47, yet only 11.98% of its input tokens came from cache. I modeled better caching alongside a smaller model for simple tasks. Together they could save 40.23%. I would test research caching first and track answer quality alongside the bill.
