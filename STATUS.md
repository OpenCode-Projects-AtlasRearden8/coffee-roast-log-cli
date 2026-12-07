# Status

## What was built

`coffee-roast-log` is a local-first Python CLI for home coffee roasters. It stores green-bean lots, reusable roast profiles, roast batches, and cupping scores in a single SQLite database.

Implemented commands:

- `init`
- `lot add`, `lot list`, `lot show`, `lot adjust`
- `profile add`, `profile list`
- `roast add`, `roast list`, `roast show`
- `cupping add`, `cupping list`, `cupping show`
- `suggest`
- `export --format csv|markdown`
- `summarize` with local-only output and optional `--llm`

Core behavior:

- Automatic weight-loss calculation from charge and drop weights.
- Automatic green-bean inventory deduction when a roast is logged.
- Validation for weights, dates, timings, profile references, and 0-10 cupping scores. Drop weight and charge weight must both be greater than zero.
- Transparent next-roast suggestions using best cupped baseline, 13-18% weight-loss window, 18-25% development ratio, charge temperature, confidence, and trend.
- Suggestion fallback to a linked profile's first-crack, development, and charge-temperature values when a roast is missing them.
- CSV export suitable for spreadsheets and Markdown export with inventory, profiles, roasts, cuppings, and per-lot suggestions.
- Optional OpenAI-compatible summary request, defaulting to local Ollama at `http://localhost:11434/v1/chat/completions`, with a local fallback when the endpoint is unavailable.
- No runtime third-party dependencies.

Documentation and licensing:

- `README.md` with a Usage section, copy-paste commands, example output, troubleshooting, data/backup notes, limitations, project layout, and test instructions.
- MIT `LICENSE` with the required Asdale Dynamics, LLC copyright line.
- README credit and links to Asdale Dynamics, LLC and dylanasdale.github.io.
- No secrets, API keys, personal data, or CI workflow files.

Review-pass improvements:

- Added `roast show` and `cupping show` so timings, temperatures, category scores, and notes are visible without exporting.
- Added linked-profile fallback for suggestion timings and charge temperature.
- Fixed the contradictory "Only one cupped roast" message when no roasts had been cupped.
- Corrected the Markdown inventory label from "Roasted g" to "Green used g" because the value is green coffee charged, not roasted output.
- Rejected zero drop weight to avoid meaningless 100% weight-loss records.
- Improved pluralization in CLI and summary output.
- Expanded tests for show commands, profile fallback, cross-lot summary filtering, zero drop weight, and the new labels.

## How to run

From the project folder, with no installation:

```bash
python3 -m coffeeroast --help
python3 -m coffeeroast init
python3 -m coffeeroast lot add --name "Ethiopia Guji" --origin Ethiopia --process washed --weight 1000
python3 -m coffeeroast roast add --lot 1 --charge 250 --drop 210 --first-crack 490 --total-time 660
python3 -m coffeeroast cupping add --roast 1 --aroma 8 --flavor 8 --acidity 7 --body 7 --sweetness 8 --aftertaste 7 --balance 7 --overall 8
python3 -m coffeeroast roast show 1
python3 -m coffeeroast cupping show 1
python3 -m coffeeroast suggest --lot 1
python3 -m coffeeroast export --format markdown --out roast-log.md
python3 -m coffeeroast summarize --lot 1
```

Optional editable install and console script:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
coffee-roast --help
```

Optional AI summary with local Ollama:

```bash
python3 -m coffeeroast summarize --lot 1 --llm
```

## Verification results

- `pytest`: 35 tests passed.
- `python3 -m compileall -q coffeeroast tests`: passed.
- `python3 -m coffeeroast --version`: reported `coffee-roast 0.1.0`.
- End-to-end CLI smoke test passed for `init`, `lot add`, `profile add`, `roast add`, `cupping add`, `lot list`, `roast list`, `roast show`, `cupping show`, `suggest`, `summarize`, CSV export, and Markdown export.
- Editable install was verified in a Python virtual environment with the system setuptools available; the `coffee-roast` entry point ran successfully after the review changes.
- Exports were inspected: CSV contained expected headers and values; Markdown contained inventory, profile, roast, cupping, and suggestion sections with the corrected "Green used g" label.
- Tests are offline and make no network requests. The optional LLM path was tested with a fake response and with a forced failure that fell back to the local summary.

## Known gaps

- Suggestion rules are intentionally simple, origin-agnostic heuristics; they are not a substitute for tasting and equipment-specific experience.
- There is no graphical roast curve, no Artisan import, and no live roasting integration.
- Records can be added, listed, and shown, and lot remaining weight can be corrected, but roast/profile/cupping edit and delete commands are not included.
- Schema creation uses idempotent `CREATE TABLE IF NOT EXISTS` statements; there is no versioned migration system yet.
- The optional AI summary requires a separately running OpenAI-compatible service such as Ollama.
- No web interface, multi-user support, or cloud synchronization is provided, by design.
- The project is tested here on Python 3.13 while targeting Python 3.9+; older interpreter versions were not independently exercised in this environment.
