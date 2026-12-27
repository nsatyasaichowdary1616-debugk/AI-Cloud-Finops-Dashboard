# FinOps | Power BI Desktop

**Quick start** — [Download the Power BI dashboard (.pbix)](https://raw.githubusercontent.com/nsatyasaichowdary1616-debugk/AI-Cloud-Finops-Dashboard/main/powerbi/AI-Cloud-FinOps-Dashboard.pbix) and open it in Power BI Desktop. Use the project instructions below if you prefer to work with the source files.

This package includes an editable Power BI project (PBIP). It uses synthetic billing for January through June 2025 and illustrative USD model rates. The source includes 59,700 clean billing lines and four dimensions. No online account, API token, database or local CSV path is required to read the embedded snapshot.

## The pricing decision

Start on Overview with the full period. Compare the 90.27% portfolio margin with the $456.07 shortfall. Choose Startup, then Growth. The summary follows the current selection. Return to all plans before investigating the February spike.

On Customer margins, the top table ranks deficits. The matrix shows whether they recur. The shortfall measure nets each account across selected months, then sums deficits for known owners. A blank customer represents unassigned costs. Those charges enter portfolio spend and stay out of the pricing gap.

## First open on Windows

1. **Extract All** to a short local folder such as `C:\FinOps`. Keep the project file and both sibling folders together.
2. Use a recent standard Microsoft Power BI Desktop release. If required by your version, enable Power BI Project (.pbip) and enhanced report format (PBIR) in **File → Options and settings → Options → Preview features**, then restart Desktop.
3. Open **FinOps/FinOps.pbip** beside the report and semantic model folders. In the full repository this is under `powerbi/`. If Windows has no PBIP association, use Desktop's **File → Open → Browse**, or open **FinOps/FinOps.Report/definition.pbir**.
4. Select **Home → Refresh**. Allow the import to finish. PBIP contains source definitions and the CSV snapshots inside Power Query. The in-memory data cache is created on refresh.
5. For an independent check, open **DAX query view**, create a query, paste the contents of **Check-results.dax**, and select **Run**. Expect 15 PASS rows. If a row says CHECK, review refresh messages, query types and model relationships before sharing.
6. Use **File → Save As** and choose **Power BI file (.pbix)** to create a single-file report for sharing. Reopen the saved copy and check the controls.

## Review the report

| Page | Action | Check |
| --- | --- | --- |
| Overview | Clear both slicers and hover over a day | $2,995.77 in costs and 90.27% gross margin |
| Customer margins | Right-click org_01 and choose Drill through → Account detail | March revenue of $29 versus $63.62 of attributed spend |
| Spend alerts | Inspect February 12 | $79.64 in spend against a $16.25 prior-week baseline |
| Savings lab | Select 0 in both percentage dropdowns, then 50 for cache and 100 for routing | Projected cost changes from $2,995.77 to $1,790.49 |
| Data quality | Sort credentials by untagged spend | 5,348 missing-owner lines totaling $267.53 |

Use **View → Bookmarks** for the five page shortcuts. They preserve filter selections. Page slicers are independent. Clears on the two scenario controls use the default DAX values. The monthly comparison estimates each month independently, so the sum of the bars can differ from applying one cache target to all six months.

For individual records, use **Table view → fact_ai_usage**. In **Model view**, check the four single-direction dimension relationships. Hit Target and Route Share deliberately have no relationships. The five CSVs included alongside the project are for inspection. Editing them does not change the embedded snapshot.

## Verification boundary

The Linux build checked file schemas, references, non-overlapping geometry, the original CSV bytes and the SQLite results. The project owner reported a successful Windows refresh and supplied the PBIX. The archive passed structural checks. Navigation and the 15 DAX checks still need independent confirmation in Desktop. No native visual screenshot or Desktop test result is claimed. The walkthrough video demonstrates the independent HTML version.

Developers can rebuild from the full repository using `python -m src.build_powerbi`. Work on a copy before regenerating because the generator writes the model and report definitions. The manual build guide is an alternative for recreating three core pages from scratch.
