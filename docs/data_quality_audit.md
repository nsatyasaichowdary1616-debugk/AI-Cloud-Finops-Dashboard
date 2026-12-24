# Data quality audit

Raw usage logs are deterministic synthetic data aligned with FOCUS 1.5 AI billing
conventions. They contain no private company records. Rates are illustrative.
Check live provider pricing pages before citing vendor prices.

## Reconciliation

| Stage | Billing lines | USD |
| --- | ---: | ---: |
| Raw | 60,000 | 3,009.450010 |
| Published | 59,700 | 2,995.773459 |
| Quarantined | 300 | 13.676551 |

Raw less published and quarantined charges equals $0.000000.
The tolerance is one cent. Reconciliation uses original six-decimal line charges.

## Injected defects and handling

The generator corrupts separate rows after pricing. The loader keeps the first
event ID occurrence and isolates repeats, negative token counts, unknown models,
missing dates and invalid cache actions. Each rejected line retains its charge
and first failure reason in [bad_rows.csv](../data/quarantine/bad_rows.csv).

| Failure reason | Lines |
| --- | ---: |
| `duplicate_event_id` | 60 |
| `invalid_token_cache_action` | 60 |
| `missing_usage_date` | 60 |
| `negative_tokens` | 60 |
| `unknown_model_id` | 60 |

Of 5,366 raw lines without owners, 5,348 passed
validation and account for $267.53. Credential aliases help investigate
this spend. Customer margins exclude it while company margin includes it.

## Reporting checks and assumptions

- Each clean event has one effective price. Input reads, writes and uncached
  tokens are mutually exclusive. The hit rate divides reads by all input tokens.
- Every subscriber pays once per calendar month. AI gross margin excludes other costs.
- A spike exceeds twice the previous seven complete days' average. All synthetic
  retry charges count as excess. Retry removal is excluded from modeled savings.
- The scenario moves uncached research input to reads proportionally across dates
  to reach 50% hits. It preserves writes and routes
  100% of simple frontier and mid usage to date-matched small
  pricing. Research is complex. Volume stays fixed and quality needs validation.
- The five CSVs contain 4,744,856 bytes. Export checks cover unique keys,
  dimension matches, row counts and charges against SQLite.
