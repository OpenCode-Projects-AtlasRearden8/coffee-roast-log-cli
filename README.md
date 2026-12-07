# Coffee Roast Log

A local-first Python CLI for home coffee roasters. Track green-bean lots, roast profiles, batch weight loss, and cupping scores in one SQLite file. Get plain-English suggestions for the next roast, export CSV or Markdown logs, and optionally ask a local Ollama model to summarize tasting notes and trends.

Built by [Asdale Dynamics, LLC](https://dylanasdale.github.io) for practical, beginner-friendly, local-first tools.

## Why this exists

A home roaster finishes a 250 g batch at 210 g, notes first crack at 8:10, cups it at 7.5/10, and writes "maybe extend development?" in a notebook. Two weeks later, comparing that batch to the next one means scrolling through photos, spreadsheets, and half-remembered cupping notes.

This tool keeps the whole loop in one place:

- What green coffee do I have left?
- What did I change last time?
- How much weight did the batch lose?
- How did it score when I cupped it?
- What is the most sensible adjustment for the next batch?

Everything is stored locally. No account, no cloud service, and no API key required.

## Features

- Green-bean inventory with origin, process, varietal, harvest year, purchase date, and remaining grams.
- Reusable roast profiles with charge temperature, drying end, first crack, development time, and drop temperature.
- Roast batches with charge weight, drop weight, automatic weight-loss percentage, temperatures, timings, level, and notes.
- Automatic green inventory deduction when a roast is logged.
- Cupping scores for aroma, flavor, acidity, body, sweetness, aftertaste, balance, and overall, with an automatic /80 total.
- Next-roast suggestions based on prior batches: best cupped baseline, weight-loss window, development ratio, charge temperature, and inventory coverage.
- Suggestions fall back to a linked profile's saved timings and charge temperature when a roast is missing those fields.
- CSV export for spreadsheets and Markdown export for human-readable logs and reports.
- Optional OpenAI-compatible summary endpoint. Defaults to local Ollama at `http://localhost:11434/v1/chat/completions`.
- Graceful local fallback if the optional LLM endpoint is unavailable.
- Standard-library Python only at runtime, with an offline pytest suite.
- SQLite storage, so the whole log is one portable file.

## Requirements

- Python 3.9 or newer.
- No runtime Python packages.
- `pytest` only for running the test suite.
- Optional: Ollama or another OpenAI-compatible API for AI summaries.

## Installation

You can run it directly from this folder with no installation:

```bash
python3 -m coffeeroast --help
```

This is the simplest option and needs no network access.

Or install the `coffee-roast` command into a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
coffee-roast --help
```

On Windows, activate the virtual environment with `.venv\Scripts\activate` instead.

If the environment cannot reach a package index, skip the install and use `python3 -m coffeeroast`. If setuptools is already available and you only want to avoid build isolation, use `python -m pip install --no-build-isolation -e .`.

The rest of the examples use `python3 -m coffeeroast` so they work without installing the console script. If you installed the console script, you can replace `python3 -m coffeeroast` with `coffee-roast`.

## Usage

All commands below are copy-paste ready from the project folder. They create and use `roastlog.db` in the current directory.

### 1. Create the local database

```bash
python3 -m coffeeroast init
```

The database is created automatically on first use, so this step is optional. It is a good way to confirm the path.

### 2. Add a green-bean lot

```bash
python3 -m coffeeroast lot add \
  --name "Ethiopia Guji" \
  --origin "Ethiopia" \
  --process washed \
  --varietal "Heirloom" \
  --harvest-year 2025 \
  --purchase-date 2026-01-15 \
  --weight 1000 \
  --notes "Floral, tea-like, purchased as a 1 kg sample"
```

`--weight` is the initial green weight in grams. The remaining weight starts at the same value.

### 3. Add a reusable roast profile

```bash
python3 -m coffeeroast profile add \
  --name "City Medium" \
  --charge-temp 200 \
  --drying-end 240 \
  --first-crack 480 \
  --development 90 \
  --drop-temp 212 \
  --notes "Baseline profile for washed African coffees"
```

Times are in seconds. These fields are optional; they exist so you can describe a repeatable profile. A roast can reference this profile with `--profile 1`.

### 4. Log a roast batch

```bash
python3 -m coffeeroast roast add \
  --lot 1 \
  --charge 250 \
  --drop 210 \
  --date 2026-02-01 \
  --profile 1 \
  --charge-temp 200 \
  --drop-temp 212 \
  --first-crack 490 \
  --total-time 660 \
  --level "City" \
  --notes "Berry sweetness, 8:10 first crack"
```

The tool calculates weight loss as `(charge - drop) / charge * 100` and deducts the charge weight from the lot's remaining green inventory. In this example the loss is 16.0% and the lot drops from 1000 g to 750 g.

Both weights must be greater than zero, and drop weight must be less than charge weight. If the lot does not have enough green coffee left, the command refuses the batch instead of driving inventory negative.

### 5. Log cupping scores

Scores are 0-10 for each category. The total is shown out of 80.

```bash
python3 -m coffeeroast cupping add \
  --roast 1 \
  --aroma 8 \
  --flavor 8 \
  --acidity 7 \
  --body 7 \
  --sweetness 8 \
  --aftertaste 7 \
  --balance 7 \
  --overall 8 \
  --cupped-on 2026-02-03 \
  --notes "Jasmine, lemon, honey finish"
```

### 6. Review lots, roasts, and cuppings

```bash
python3 -m coffeeroast lot list
python3 -m coffeeroast lot show 1
python3 -m coffeeroast profile list
python3 -m coffeeroast roast list
python3 -m coffeeroast roast list --lot 1
python3 -m coffeeroast roast show 1
python3 -m coffeeroast cupping list
python3 -m coffeeroast cupping list --roast 1
python3 -m coffeeroast cupping show 1
```

`roast show` includes temperatures, timings, notes, and linked cuppings. `cupping show` prints each category score and the total.

### 7. Get next-roast suggestions

```bash
python3 -m coffeeroast suggest --lot 1
```

Omit `--lot` to analyze every logged roast. Suggestions are transparent rules, not a black box. See [How suggestions work](#how-suggestions-work) and [Example output](#example-output).

### 8. Export a CSV or Markdown log

```bash
python3 -m coffeeroast export --format csv --out roast-log.csv
python3 -m coffeeroast export --format markdown --out roast-log.md
```

To print to the terminal instead of writing a file:

```bash
python3 -m coffeeroast export --format markdown
```

The Markdown report includes inventory, profiles, roast history, cupping scores, and next-roast suggestions for each lot that has roast history.

The CSV has one row per roast with these columns:

`roast_id`, `roast_date`, `lot`, `origin`, `process`, `profile`, `charge_weight_g`, `drop_weight_g`, `weight_loss_pct`, `charge_temp_c`, `drop_temp_c`, `first_crack_sec`, `total_time_sec`, `roast_level`, `avg_cup_total`, `cupping_count`, `notes`.

### 9. Summarize tasting notes and trends locally

```bash
python3 -m coffeeroast summarize --lot 1
```

This works fully offline and uses only your logged data. It reports counts, average weight loss, average cupping score, best cupped roast, trend, tasting notes, and the current suggestions.

### 10. Optional AI-assisted summary with Ollama

Start Ollama and make sure a model is available, then run:

```bash
python3 -m coffeeroast summarize --lot 1 --llm
```

The default endpoint is `http://localhost:11434/v1/chat/completions` and the default model is `llama3.2`. Override them with flags or environment variables:

```bash
python3 -m coffeeroast summarize --lot 1 --llm \
  --endpoint http://localhost:11434/v1/chat/completions \
  --model llama3.2
```

```bash
COFFEE_ROAST_LLM_ENDPOINT=http://localhost:11434/v1/chat/completions \
COFFEE_ROAST_LLM_MODEL=llama3.2 \
python3 -m coffeeroast summarize --lot 1 --llm
```

If your endpoint requires a bearer token, set `COFFEE_ROAST_API_KEY` in your shell environment and run the same command. Keep the value out of files.

No key is needed for the default local Ollama setup. If the endpoint is unreachable or returns an unexpected response, the CLI prints a warning and falls back to the local summary. It never sends data anywhere unless you pass `--llm`.

## Example output

A small log with three roasts and two cuppings might produce:

```text
$ python3 -m coffeeroast suggest --lot 1
Next-roast suggestions for Ethiopia Guji (#1) (3 roasts, 2 cupped)
Average weight loss: 15.9% (range 15.2-16.8%)
Average cupping: 62.5/80
Confidence: medium
- Repeat the best cupped baseline: roast #2 on 2026-02-08 using Ethiopia Guji at 15.2% weight loss; it scored 66.0/80. Change only one variable next time.
- Keep weight loss near 15.2%; it sits inside the 13-18% heuristic window for this baseline.
- Development time is in a reasonable range at 21% of total roast.
- Start the next batch at 200 C charge temperature, matching the baseline roast or its linked profile.
- Green inventory remaining: 750 g, about 3 more 250 g batches.
```

A local summary includes the same numbers in prose, followed by tasting notes and suggestions:

```text
$ python3 -m coffeeroast summarize --lot 1
Roast summary for Ethiopia Guji (#1)
3 roasts logged; 2 cupped.
Average weight loss: 15.9% (range 15.2-16.8%).
Average cupping score: 62.5/80.
Best cupped roast: #2 on 2026-02-08, 66.0/80 at 15.2% weight loss.
Trend: not enough cupped roasts to establish a trend.
Tasting notes:
- Roast #1 (2026-02-01): berry sweetness
- Cupping for roast #1 (2026-02-03): jasmine, lemon, honey finish
Next-roast suggestions:
- Repeat the best cupped baseline: roast #2 on 2026-02-08 using Ethiopia Guji at 15.2% weight loss; it scored 66.0/80. Change only one variable next time.
- Keep weight loss near 15.2%; it sits inside the 13-18% heuristic window for this baseline.
- Development time is in a reasonable range at 21% of total roast.
- Start the next batch at 200 C charge temperature, matching the baseline roast or its linked profile.
- Green inventory remaining: 750 g, about 3 more 250 g batches.
```

These are illustrative values; the tool uses your own log.

## Command overview

| Command | Purpose |
| --- | --- |
| `init` | Create the SQLite database. |
| `lot add` | Add a green-bean lot with initial weight. |
| `lot list` | List lots, remaining grams, and roast counts. |
| `lot show ID` | Show one lot and its roast count. |
| `lot adjust ID --remaining G` | Correct the remaining green weight after a manual recount. |
| `profile add` | Save a reusable roast profile. |
| `profile list` | List saved profiles. |
| `roast add` | Log a roast and deduct green inventory. |
| `roast list [--lot ID]` | List roasts and cupping averages. |
| `roast show ID` | Show one roast, its details, and linked cuppings. |
| `cupping add` | Log cupping scores for a roast. |
| `cupping list [--roast ID]` | List cupping scores. |
| `cupping show ID` | Show one cupping's category scores and notes. |
| `suggest [--lot ID]` | Show next-roast adjustments from prior batches. |
| `export --format csv\|markdown [--out PATH]` | Export logs to a file or stdout. |
| `summarize [--lot ID] [--llm]` | Summarize notes and trends locally, or with an optional LLM. |

Use `--db PATH` before the command to keep the database somewhere else:

```bash
python3 -m coffeeroast --db ~/coffee/roastlog.db lot list
```

The global option must come before the subcommand. You can also set `COFFEE_ROAST_DB` in the environment:

```bash
COFFEE_ROAST_DB=~/coffee/roastlog.db python3 -m coffeeroast lot list
```

If a lot is running low, correct the count after a physical weigh-in:

```bash
python3 -m coffeeroast lot adjust 1 --remaining 320
```

## How suggestions work

The suggestion engine uses transparent heuristics and your own history. It is a starting point for the next batch, not a universal roasting rule.

1. **Best cupped baseline.** If you have cupping scores, it picks the roast with the highest average cupping total and recommends repeating that batch while changing only one variable.
2. **Weight-loss window.** It uses a 13-18% heuristic window for the baseline roast. Below 13%, it suggests extending the roast or raising drop temperature. Above 18%, it suggests shortening the roast or lowering charge temperature.
3. **Development ratio.** When first-crack and total time are present, it calculates `(total - first crack) / total`. It suggests moving toward 18-25% development when outside that range. If the roast is missing first-crack or total time and has a linked profile, the profile's first-crack and development values are used as a fallback.
4. **Charge temperature.** It carries forward the baseline roast charge temperature, falling back to the linked profile's charge temperature when needed.
5. **Inventory coverage.** When you scope suggestions to a lot, it reports remaining grams and roughly how many batches remain at the baseline charge size.
6. **Confidence and trend.** Confidence rises with the number of cupped roasts. With four or more cupped roasts, it compares early and late cupping averages and reports whether scores are trending up, down, or stable.

Different beans, roast styles, and equipment need different targets. Treat the output as a structured prompt for your own tasting and adjust gradually.

## Working with your data

The SQLite database contains four tables:

- `green_lots`: inventory, origin details, and remaining green weight.
- `profiles`: reusable roast settings and timings.
- `roasts`: batch weights, temperatures, timings, level, and notes.
- `cuppings`: eight 0-10 category scores, date, and notes.

Weight loss and cupping totals are derived from logged values, so they cannot drift out of sync.

To back up the log, stop the CLI and copy the `.db` file. For example:

```bash
cp roastlog.db roastlog-backup.db
```

Keep backups somewhere safe. The file contains only the coffee data you entered.

## Troubleshooting

- **`lot #1 does not exist`**: add the lot first or check `lot list` for the correct ID.
- **`only has N g remaining`**: adjust the lot with `lot adjust` after a recount, or log a smaller charge weight.
- **`drop weight must be less than charge weight`**: the drop weight must be below the charge weight and greater than zero.
- **Date errors**: use `YYYY-MM-DD`, for example `2026-02-01`.
- **`No roasts logged yet`**: log a roast before running `suggest` or `summarize`.
- **Ollama warning**: make sure Ollama is running (`ollama serve`) and the model is available (`ollama pull llama3.2`). The local summary still works without it.
- **`--db` not recognized after the subcommand**: put `--db` before the subcommand, or set `COFFEE_ROAST_DB`.
- **`pytest` not found**: install it with `python3 -m pip install pytest`, or run `python3 -m pytest` if it is already installed.

## What this tool does not do

- It does not control a roaster, import Artisan curves, or draw live roast graphs.
- It does not edit or delete logged roasts, profiles, or cuppings yet. You can correct lot remaining weight with `lot adjust`.
- It does not use origin-specific roast targets. The suggestion windows are broad heuristics.
- It does not provide cloud sync, accounts, or multi-user access.
- It is not a medical or dietary tool.

## Project layout

```text
coffeeroast/
  cli.py         command-line parsing and output
  db.py          SQLite connection and schema
  store.py       validation and data access
  suggest.py     next-roast heuristics
  export.py      CSV and Markdown reports
  summary.py     local summary and optional LLM request
tests/           offline pytest suite
```

## Testing

The suite uses pytest and makes no network requests. It passes offline.

```bash
python3 -m pip install pytest
python3 -m pytest
```

Expected result: all 35 tests pass.

The tests cover schema creation, lot validation, inventory deduction, roast validation, profile fallback, cupping totals, suggestion rules, CSV and Markdown exports, local summaries, optional LLM success and fallback paths, and CLI behavior.

## Privacy

- All data stays in the SQLite file you choose.
- No telemetry, accounts, or remote services are used by default.
- The optional `--llm` flag is the only feature that makes a network request.
- Do not put API keys in files. Use environment variables for optional bearer tokens.

## Exit codes

- `0`: success.
- `2`: invalid input, missing record, or database/export error.

## License

MIT License. See [LICENSE](LICENSE).

Copyright (c) 2026 Asdale Dynamics, LLC.

Built and maintained by **Asdale Dynamics, LLC**. Learn more at [dylanasdale.github.io](https://dylanasdale.github.io).
