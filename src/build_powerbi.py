"""Build a portable, editable PBIP using only the Python standard library."""
import base64
import csv
import json
import re
import textwrap
import uuid
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "powerbi" / "FinOps"
REPORT = OUT / "FinOps.Report"
MODEL = OUT / "FinOps.SemanticModel"
DEF = REPORT / "definition"
BASE = "https://developer.microsoft.com/json-schemas/fabric/"
FACT = "fact_ai_usage"
DATE = "dim_date.usage_date"
MONTH = "dim_date.month"
ORG = "dim_customer.principal_id"
PLAN = "dim_customer.segment"
FEATURE = "dim_feature.feature_id"
FAMILY = "dim_model_pricing.model_family"
COST = "Total AI Cost"
MARGIN = "AI Gross Margin %"
RETRY = "Retry Waste $"
REVENUE = "Subscription Revenue"
CREDENTIAL = FACT + ".credential_id"
CACHE = "Input Cache Hit Rate %"
NAVY, BLUE, TEAL, WHITE = "#132640", "#315FEA", "#008474", "#FFFFFF"


def uid(key):
    return uuid.uuid5(uuid.NAMESPACE_URL, "finops/" + key).hex[:20]


def save(path, value, schema=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if schema:
        value = {"$schema": BASE + schema + "/schema.json", **value}
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def report_file(name, kind, data, version="1.0.0"):
    save(DEF / name, data, f"item/report/definition/{kind}/{version}")


def measures():
    text = (ROOT / "powerbi/measures.dax").read_text(encoding="utf-8")
    for folder in text.split("// Folder ")[1:]:
        title, content = folder.split("\n", 1)
        content = re.sub(r"^//.*$", "", content, flags=re.M)
        for block in content.strip().split("\n\n"):
            name, expression = block.strip().split(" =\n", 1)
            fmt = "$#,0.00;($#,0.00);$0.00"
            if name.endswith("%"):
                fmt = "0.00%;-0.00%;0.00%"
            elif name.endswith(("Tokens", "Lines", "Accounts", "Spikes", "Tasks")):
                fmt = "#,0"
            elif name.endswith("Ratio"):
                fmt = "0.00"
            measure = dict(name=name, expression=expression.splitlines(), displayFolder=title)
            if name != "Pricing Review":
                measure["formatString"] = fmt
            yield measure


def source_table(path):
    # Portable import. Split the encoded snapshot to keep M literals short.
    payload = base64.b64encode(zlib.compress(path.read_bytes(), 9)[2:-4]).decode()
    chunks = ['    "' + x + '"' for x in textwrap.wrap(payload, 16000)]
    with path.open(encoding="utf-8") as file:
        fields = next(csv.reader(file))
    columns, casts = [], []
    for field in fields:
        if field in ("task_id", "pricing_id", "event_id", "is_retry", "consumed_tokens"):
            dtype, cast = "int64", "Int64.Type"
        elif field.endswith("_date"):
            dtype, cast = "dateTime", "type date"
        elif "usd" in field or field == "billed_cost":
            dtype, cast = "double", "type number"
        else:
            dtype, cast = "string", "type text"
        column = dict(name=field, dataType=dtype, sourceColumn=field, summarizeBy="none")
        if dtype == "dateTime":
            column["formatString"] = "yyyy-MM-dd"
        if dtype == "double":
            column["formatString"] = "$#,0.000000"
        if path.stem == "dim_date" and field == "usage_date":
            column["isKey"] = True
        columns.append(column)
        casts.append('{"' + field + '", ' + cast + '}')
    m = ["let", "  Encoded = Text.Combine({", ",\n".join(chunks), "  }),",
         "  Bytes = Binary.Decompress(Binary.FromText(Encoded, BinaryEncoding.Base64), Compression.Deflate),",
         '  Raw = Csv.Document(Bytes, [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
         "  Headers = Table.PromoteHeaders(Raw, [PromoteAllScalars=true]),"]
    if path.stem == FACT:
        m.append('  Owned = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, {"principal_id"}),')
    m += ["  Typed = Table.TransformColumnTypes(" + ("Owned" if path.stem == FACT else "Headers") +
          ", {" + ", ".join(casts) + '}, "en-US")', "in", "  Typed"]
    table = dict(name=path.stem, columns=columns, partitions=[dict(
        name=path.stem, mode="import", source=dict(type="m", expression=m))])
    if path.stem == FACT:
        table["measures"] = list(measures())
    if path.stem == "dim_date":
        table["dataCategory"] = "Time"
    return table


def model():
    tables = [source_table(p) for p in sorted((ROOT / "data/powerbi").glob("*.csv"))]
    for name in ("Hit Target", "Route Share"):
        column = dict(name=name, type="calculatedTableColumn", dataType="int64",
                      sourceColumn="[Value]", summarizeBy="none", formatString="0",
                      extendedProperties=[dict(type="json", name="ParameterMetadata", value={"version": 0})])
        tables.append(dict(name=name, columns=[column], partitions=[dict(
            name=name, mode="import", source=dict(type="calculated", expression="GENERATESERIES(0, 100, 1)"))]))
    relations = [dict(name=uid(key), fromTable=FACT, fromColumn=key, toTable=table,
                      toColumn=key, fromCardinality="many", toCardinality="one",
                      crossFilteringBehavior="oneDirection") for table, key in
                 [("dim_customer", "principal_id"), ("dim_date", "usage_date"),
                  ("dim_feature", "feature_id"), ("dim_model_pricing", "pricing_id")]]
    save(MODEL / "model.bim", dict(name="FinOps", compatibilityLevel=1600,
         model=dict(culture="en-US", defaultPowerBIDataSourceVersion="powerBI_V3",
                    sourceQueryCulture="en-US", tables=tables, relationships=relations,
                    annotations=[dict(name="__PBI_TimeIntelligenceEnabled", value="0")])))


def lit(value):
    if isinstance(value, bool):
        v = str(value).lower()
    elif isinstance(value, int):
        v = str(value) + "D"
    else:
        v = "'" + value.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": v}}}


def color(value):
    return {"solid": {"color": lit(value)}}


def obj(**kwargs):
    return [{"properties": kwargs}]


def field(ref):
    kind = "Column" if "." in ref else "Measure"
    table, col = ref.split(".", 1) if kind == "Column" else (FACT, ref)
    return {kind: {"Expression": {"SourceRef": {"Entity": table}}, "Property": col}}


def projection(ref):
    return dict(field=field(ref), queryRef=ref if "." in ref else FACT+"."+ref,
                nativeQueryRef=ref.split(".")[-1])


class Page:
    def __init__(self, label, title, subtitle, special=None):
        self.name = uid(label)
        self.path = Path("pages") / self.name
        self.index = 0
        tip = special == "Tooltip"
        width, height = (400, 260) if tip else (1440, 850)
        page = dict(name=self.name, displayName=label, displayOption="FitToPage",
                    width=width, height=height,
                    objects=dict(background=obj(color=color("#F1F5FA"), transparency=lit(0))))
        if special:
            binding = dict(name=uid(label+"bind"), type=special)
            if not tip:
                key = uid(label+"filter")
                page["filterConfig"] = dict(filters=[dict(name=key, field=field(ORG),
                                                        type="Categorical", howCreated="Drillthrough")])
                binding["parameters"] = [dict(name=uid(label+"parameter"), boundFilter=key,
                                              fieldExpr=field(ORG))]
            page.update(type=special, visibility="HiddenInViewMode", pageBinding=binding)
        report_file(self.path/"page.json", "page", page, "2.0.0")
        if not tip:
            self.text((22, 16, 844, 84), title, subtitle)

    def add(self, pos, kind, title="", roles=None, objects=None, tip=False, sort=None, bg=WHITE):
        self.index += 1
        name = uid(f"{self.name}/{self.index}")
        x, y, width, height = pos
        props = dict(background=obj(show=lit(True), color=color(bg), transparency=lit(0)),
                     border=obj(show=lit(True), color=color("#DCE4F0"), radius=lit(11)))
        if title:
            props["title"] = obj(show=lit(True), text=lit(title), fontColor=color(NAVY),
                                 fontSize=lit(12), bold=lit(True), alignment=lit("left"))
        if tip:
            props["visualTooltip"] = obj(show=lit(True), type=lit("ReportPage"),
                                         section=lit(uid("Day detail")))
        visual = dict(visualType=kind, visualContainerObjects=props)
        if roles:
            visual["query"] = dict(queryState={role: dict(projections=[projection(r) for r in refs])
                                                for role, refs in roles.items()})
            if sort:
                visual["query"]["sortDefinition"] = dict(sort=[dict(field=field(sort[0]), direction=sort[1])])
        if objects:
            visual["objects"] = objects
        report_file(self.path/"visuals"/name/"visual.json", "visualContainer", dict(
            name=name, position=dict(x=x, y=y, width=width, height=height, z=self.index*1000,
                                     tabOrder=self.index*1000), visual=visual), "2.1.0")

    def text(self, pos, title, subtitle):
        paragraphs = [dict(textRuns=[dict(value=value, textStyle=dict(
            fontFamily="Segoe UI", fontSize=size, color=tone, fontWeight=weight))])
            for value, size, tone, weight in [(title, "19pt", WHITE, "bold"),
                                               (subtitle, "11pt", "#A4E4DD", "normal")]]
        self.add(pos, "textbox", objects=dict(general=obj(paragraphs=paragraphs)), bg=NAVY)

    def slicers(self, *pairs):
        for i, (title, col) in enumerate(pairs):
            settings = dict(data=obj(mode=lit("Dropdown")), header=obj(show=lit(False)))
            if col.startswith(("Hit Target.", "Route Share.")):
                settings["selection"] = obj(singleSelect=lit(True), selectAllCheckboxEnabled=lit(False))
            self.add((882+276*i, 16, 260, 84), "slicer", title, dict(Values=[col]), settings)

    def cards(self, *refs):
        for i, ref in enumerate(refs):
            self.add((22+353*i, 116, 337, 112), "card", ref, dict(Values=[ref]),
                     dict(labels=obj(color=color([BLUE, NAVY, TEAL, "#683FC3"][i]),
                                     labelDisplayUnits=lit(0), fontSize=lit(26)),
                          categoryLabels=obj(show=lit(False))))

    def chart(self, pos, kind, title, category, metrics, tips=(), sort=None, tip=False):
        roles = dict(Category=[category], Y=metrics)
        if tips:
            roles["Tooltips"] = tips
        self.add(pos, kind, title, roles, sort=sort, tip=tip)

    def table(self, pos, title, fields, sort):
        self.add(pos, "tableEx", title, dict(Values=fields), sort=sort)


def report():
    pages = []

    def page(*args):
        item = Page(*args)
        pages.append(item.name)
        return item

    left, right = (22, 244, 860, 310), (898, 244, 520, 310)
    low, side = (22, 570, 860, 260), (898, 570, 520, 260)
    p = page("Overview", "01    Does subscription revenue cover AI costs?", "FINOPS     /     Synthetic billing    •    Jan – Jun 2025    •    USD")
    p.slicers(("Month", MONTH), ("Plan", PLAN))
    p.cards(REVENUE, COST, MARGIN, "Pricing Shortfall")
    p.chart(left, "lineChart", "Daily spend and prior week average", DATE,
            [COST, "7-Day Rolling Spend"], tip=True, sort=(DATE, "Ascending"))
    p.chart(right, "clusteredBarChart", "Spend by feature", FEATURE, [COST], [CACHE, RETRY],
            sort=(COST, "Descending"))
    p.table((22, 570, 860, 176), "Monthly economics", [MONTH, "Tasks", COST, "MoM Spend Delta %", MARGIN, CACHE],
            (MONTH, "Ascending"))
    p.add((22, 762, 1396, 68), "card", roles=dict(Values=["Pricing Review"]),
          objects=dict(labels=obj(color=color(NAVY), fontSize=lit(16)),
                       categoryLabels=obj(show=lit(False))), bg="#E0F3EF")
    p.chart((898, 570, 520, 176), "clusteredColumnChart", "Spend by model family", FAMILY,
            [COST], [RETRY, "Cost per Task"])

    p = page("Customer margins", "02    Customer profitability",
             "Right-click a customer ID and choose Drill through → Account detail.")
    p.slicers(("Month", MONTH), ("Plan", PLAN))
    p.cards(REVENUE, COST, "Loss Accounts", "Pricing Shortfall")
    p.chart((22, 244, 590, 586), "clusteredBarChart", "Margin by account", ORG,
            [MARGIN], [COST, REVENUE], sort=(MARGIN, "Ascending"))
    p.table((628, 244, 790, 276), "Where is the pricing gap largest?",
            [ORG, PLAN, REVENUE, COST, "Pricing Shortfall", MARGIN], ("Pricing Shortfall", "Descending"))
    p.add((628, 536, 790, 294), "pivotTable", "Is the loss recurring?  /  AI margin by month",
          dict(Rows=[ORG], Columns=[MONTH], Values=[MARGIN]))

    p = page("Spend alerts", "03    Spend alerts",
             "A spike exceeds twice the prior seven complete days’ average. Hover for daily detail.")
    p.slicers(("Month", MONTH), ("Model family", FAMILY))
    p.cards(COST, "Daily Spikes", RETRY, "Untagged Spend %")
    p.chart((22, 244, 1396, 310), "lineChart", "Daily spend · baseline · flagged spend", DATE,
            [COST, "7-Day Rolling Spend", "Spike Spend"], [RETRY], (DATE, "Ascending"), True)
    p.table(low, "Highest cost days", [DATE, COST, "7-Day Rolling Spend", RETRY, "Spike Spend"],
            (COST, "Descending"))
    p.chart(side, "clusteredBarChart", "Retry charges by feature", FEATURE, [RETRY])

    p = page("Savings lab", "04    Savings lab",
             "Choose 0–100% in each control. Defaults are 50% and 100%. Modeled at fixed volume.")
    p.slicers(("Research hit target (%)", "Hit Target.Hit Target"),
              ("Simple tasks routed (%)", "Route Share.Route Share"))
    p.cards(COST, "Modeled Savings", "Projected AI Cost", "Modeled Reduction %")
    p.chart(left, "clusteredColumnChart", "Monthly spend · each month modeled independently",
            MONTH, [COST, "Projected AI Cost"], sort=(MONTH, "Ascending"))
    p.chart(right, "clusteredBarChart", "Savings by workload", FEATURE, ["Cache Savings", "Routing Savings"])
    p.table(low, "Target versus attainable reads  /  writes stay fixed",
            ["Research Read Rate %", "Cache Target %", "Effective Cache Rate %", "Routed Share %"], None)
    p.table(side, "Scenario impact", ["Cache Savings", "Routing Savings", "Projected Margin %"], None)

    p = page("Data quality", "05    Cost allocation",
             "Missing owners remain billable. Investigate credential aliases before assigning cost.")
    p.slicers(("Month", MONTH), ("Feature", FEATURE))
    p.cards("Billing Lines", "Untagged Lines", "Untagged Spend", "Untagged Spend %")
    p.chart(left, "clusteredColumnChart", "Unassigned spend by month", MONTH,
            ["Untagged Spend"], sort=(MONTH, "Ascending"))
    p.chart(right, "clusteredBarChart", "Unassigned spend by model family", FAMILY, ["Untagged Spend"])
    p.table(low, "Trace credentials", [CREDENTIAL, "Untagged Lines", "Untagged Spend"],
            ("Untagged Spend", "Descending"))
    p.table(side, "Ownership gaps", [FEATURE, "Untagged Spend", "Untagged Spend %"],
            ("Untagged Spend", "Descending"))

    p = page("Account detail", "Account detail", "Use the report page tabs to return to Customer margins.", "Drillthrough")
    p.slicers(("Account", ORG), ("Month", MONTH))
    p.cards(REVENUE, COST, "AI Gross Profit", MARGIN)
    p.chart(left, "clusteredColumnChart", "Revenue and cost by month", MONTH, [REVENUE, COST],
            sort=(MONTH, "Ascending"))
    p.chart(right, "clusteredBarChart", "Feature cost", FEATURE, [COST])
    p.table(low, "Account history", [ORG, MONTH, REVENUE, COST, "AI Gross Profit", MARGIN],
            (MONTH, "Ascending"))
    p.table(side, "Cost drivers", [FAMILY, "Tasks", COST, RETRY], (COST, "Descending"))

    p = page("Day detail", "", "", "Tooltip")
    for i, measure in enumerate([COST, "7-Day Rolling Spend", RETRY, "Tasks"]):
        p.add((8+196*(i % 2), 8+126*(i//2), 188, 118), "card", measure, dict(Values=[measure]),
              dict(categoryLabels=obj(show=lit(False)), labels=obj(fontSize=lit(20), labelDisplayUnits=lit(0))))

    report_file("pages/pages.json", "pagesMetadata", dict(pageOrder=pages, activePageName=pages[0]))
    items = []
    for label, target in zip(("Executive overview", "Pricing review", "Investigate spikes",
                              "Model a change", "Assign owners"), pages):
        name = uid("bookmark"+label)
        items.append(dict(name=name))
        report_file(f"bookmarks/{name}.bookmark.json", "bookmark",
                    dict(name=name, displayName=label, options=dict(suppressData=True, suppressDisplay=True),
                         explorationState=dict(version="1.3", activeSection=target,
                                               sections={target: dict(visualContainers={})})))
    report_file("bookmarks/bookmarks.json", "bookmarksMetadata", dict(items=items))


def build():
    save(OUT / "FinOps.pbip", dict(version="1.0", artifacts=[dict(report=dict(path=REPORT.name))],
                                  settings=dict(enableAutoRecovery=True)), "pbip/pbipProperties/1.0.0")
    save(REPORT / "definition.pbir", dict(version="4.0", datasetReference=dict(
        byPath=dict(path="../"+MODEL.name))), "item/report/definitionProperties/2.0.0")
    save(MODEL / "definition.pbism", dict(version="1.0", settings=dict(qnaEnabled=False)),
         "item/semanticModel/definitionProperties/1.0.0")
    model()
    report_file("version.json", "versionMetadata", dict(version="2.0.0"))
    theme = "FinOps.json"
    save(REPORT / "StaticResources/RegisteredResources" / theme, dict(
        name="FinOps", dataColors=[BLUE, TEAL, "#EB6B32", "#8355CF", "#53ADCA"],
        foreground=NAVY, background=WHITE, tableAccent=BLUE, good=TEAL, bad="#BC412D", neutral="#EAA33A"))
    resources = dict(name="RegisteredResources", type="RegisteredResources",
                     items=[dict(name=theme, path=theme, type="CustomTheme")])
    report_file("report.json", "report", dict(themeCollection=dict(customTheme=dict(
        name=theme, reportVersionAtImport="5.55", type="RegisteredResources")),
        resourcePackages=[resources]), "2.0.0")
    report()


if __name__ == "__main__":
    build()
