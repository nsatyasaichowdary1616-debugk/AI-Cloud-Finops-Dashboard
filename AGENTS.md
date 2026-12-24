# Commands

Run from the repository root with Python 3.11 or newer.
Use the project virtual environment when available.

- Create an environment with `python -m venv .venv`.
- Activate on Linux with `source .venv/bin/activate`.
- Install missing requirements with `python -m pip install -r requirements.txt`.
- Generate the synthetic source files with `python -m src.generate_data`.
- Run available tests with `python -m pytest -q`.

## Scope

- Work only on the requested phase.
- Keep scripts easy to explain in a short interview.
- Use pandas, NumPy, matplotlib, pytest and the standard library.
- Keep SQL readable in SQLite and PostgreSQL.
- Use numbered SQL files for business questions.
- Export a compact star schema for native Power BI import.
- Keep the total Power BI CSV size below 15 MB.

## Billing

- Use deterministic synthetic logs aligned with FOCUS 1.5 AI conventions.
- Keep the default seed at 42 and default line count at 60,000.
- Use vectorized transforms and NumPy default_rng.
- Keep principal IDs stable across credential rotations.
- Treat missing owners as valid shadow spend.
- Count each input token in exactly one cache category.
- Count separately billed reasoning as output.
- Divide input read tokens by all input tokens for cache hit rate.
- Join pricing by model and inclusive effective dates.
- Label rates illustrative and check live provider pages before citing prices.
- Round each billed line to six decimals and reports to cents.

## Checks

- Preserve source charges when injecting faults.
- Give every quarantined row an explicit reason.
- Reconcile raw spend to clean plus quarantined spend within one cent.
- Check repeat runs for duplicate loads and changed totals.
- Use verified snapshot figures for public findings.
- Explain synthetic data and its limitations in public documentation.
- Use lowercase Mermaid fences and theme-neutral diagrams.

## Forbidden actions

- Never run remote GitHub commands, push or open pull requests.
- Never change Git identity or global configuration.
- Only commit locally with an existing author identity, once per phase.
- Never commit raw logs, databases, environments or secrets.
- Never write outside the repository.
- Never add frameworks or extra project dependencies.
- Never loop over billing rows or use row-wise apply.
- Never hardcode pricing in scripts, SQL or DAX.
