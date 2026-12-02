Status 2 December 2026: The prospective collection in prereg-v1 was stopped before the first scheduled retrieval. An exploratory pilot (vintages of 29 June and 9 September 2026, ENTSO-E A75 for 2025, zones NO1–NO5 and SE1–SE4) found 0 revised hourly values out of 450,344 and no change in production-based carbon intensity. Revisions within the first months after the operating hour could not be observed. No confirmatory study is planned.

# khepri-revisjon

Preregistered measurement of revisions in Nordic power data, and what they do to production-based carbon intensity.

**Status:** The method is locked in the signed tag `prereg-v1`. There are no results in this tag.

## What it does
Once a day it saves the raw answers from ENTSO-E (A75, A65, A11) and Elhub for the latest 60 days. Each day gets a list of file hashes with an OpenTimestamps stamp. Later, the same hour can be compared across days.

- Plan: [PREREG.md](PREREG.md)
- Design: [adr/KRV-0001](adr/KRV-0001-design.md)
- Collection: [adr/KRV-0002](adr/KRV-0002-innsamling-og-tidsstempling.md)
- Check against published Khepri v1.5 figures: [anker/](anker/)

The ADRs are in Norwegian. The plan is in English.

## Requirements
- macOS and Python 3. Tested with Python 3.15 only. The collector uses only the standard library.
- `ots` (OpenTimestamps client) at `/opt/homebrew/bin/ots`.
- An ENTSO-E API key in `~/.config/khepri/entsoe.env`, as `ENTSOE_API_TOKEN=...`. The key is never written to logs or data files.

The paths are constants at the top of `src/collect.py`.

## Use
One trial run, kept apart from the study:

    python3 -I src/collect.py --trial

Daily run, as launchd does it:

    python3 -I src/collect.py

Each run makes a new folder under `~/khepri-revisjon-data/`. The trial run made 271 requests and took 85 minutes. The collector waits 5 seconds between requests. A run is cut off after 180 minutes, and what is left is logged as "timeout". It stops if the folder exists.

| File | Content |
|---|---|
| `*.xml.gz`, `*.json.gz`, `*.csv.gz` | response bodies, unchanged |
| `requests.tsv` | time, status, tries, size and sha256 per request |
| `run.json` | window, start, end and counts |
| `SHA256SUMS`, `SHA256SUMS.ots` | hashes and the stamp |

The launchd file in `launchd/` is not installed by this repository.

## Tests

    python3 -I tests/test_collect.py
    uv run --no-project --python 3.12 --with pandas==3.0.2 --with numpy==2.4.2 python tests/test_analyse.py

The tests use no network and only made-up data. The second line needs Khepri v1.5 (tag v1.5) in `~/khepri-v15`, or in the folder named by `KHEPRI_V15`.

## Analysis
`src/analyse.py` is run once, after collection has ended:

    uv run --no-project --python 3.12 --with pandas==3.0.2 --with numpy==2.4.2 python src/analyse.py --data ~/khepri-revisjon-data --khepri ~/khepri-v15 --start YYYY-MM-DD --out results --collection-has-ended

## Reproduce the check against Khepri v1.5

    uv run --no-project --python 3.12 --with pandas==3.0.2 --with numpy==2.4.2 python anker/anker_v15.py <khepri v1.5> <khepri-data>

It needs the archived June 2026 files, which are not in this repository.

## Not included
Raw data are not in git. Code for the exploratory pilot is not written yet.

## Contribute or report a problem
Open an issue in this repository.

## License
Code: Apache-2.0 (`LICENSE`). Text and the author's own data: CC BY 4.0 (`LICENSE-DATA`). Source data keep their own terms.

## Use of AI
Drafting and code support: Claude Opus 5.5 (Anthropic).

The author made the methodological choices, had every figure checked against its source, and is responsible for the content.
