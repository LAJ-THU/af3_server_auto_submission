# AlphaFold Server Batch Submission Pipeline

A two-step pipeline that converts a CSV of designed protein sequences + a target FASTA into AlphaFold Server JSON inputs, then automatically submits all jobs through the web interface using browser automation.

---

## Overview

```
CSV (designed sequences)  ──┐
                             ├──► generate_af3_json.py ──► JSON files ──► submit_af3_jobs.py ──► AlphaFold Server
FASTA (target protein)    ──┘
```

**Step 1 — `generate_af3_json.py`**
Reads every row in your CSV and pairs its designed sequence (chain B) with the target protein from the FASTA file (chain A). Writes one AlphaFold Server-compatible JSON file per design.

**Step 2 — `submit_af3_jobs.py`**
Opens your real Chrome browser (preserving your Google login), then uploads and submits each JSON file through the AlphaFold Server web interface automatically.

---

## Requirements

- Python 3.8+
- Google Chrome installed at the default macOS path
  (`/Applications/Google Chrome.app`)
- An [AlphaFold Server](https://alphafoldserver.com) account (free Google login)

Install Python dependencies:

```bash
pip install playwright
python -m playwright install chromium
```

---

## Step 1 — Generate JSON files

### CSV format

Your CSV must contain at least one column with the **full chain sequence** (not just the variable loop). By default the script looks for a column named `designed_chain_sequence`. Optional columns `id` and `final_rank` are used to name the output files.

Example CSV layout:

| id | final_rank | designed_chain_sequence |
|----|------------|------------------------|
| design_001 | 1 | EVQLVESGG…VSS |
| design_002 | 2 | EVQLVESGG…VSS |

### FASTA format

Standard single- or multi-header FASTA. All non-header lines are concatenated into one sequence (chain A).

### Usage

```bash
python generate_af3_json.py \
    --csv  your_designs.csv \
    --fasta target_protein.fasta
```

Output JSON files are written to `af3_json_inputs/` by default.

#### All options

| Flag | Default | Description |
|------|---------|-------------|
| `--csv` | *(required)* | CSV file with designed sequences |
| `--fasta` | *(required)* | FASTA file for the target protein (chain A) |
| `--sequence-col` | `designed_chain_sequence` | Column name containing the full chain sequence |
| `--id-col` | `id` | Column to use as job identifier |
| `--rank-col` | `final_rank` | Column for rank-based filename prefix |
| `--output-dir` | `af3_json_inputs` | Output directory for JSON files |

Example with custom column names:

```bash
python generate_af3_json.py \
    --csv  designs.csv \
    --fasta target.fasta \
    --sequence-col full_sequence \
    --id-col design_name \
    --rank-col score_rank \
    --output-dir my_jsons
```

### JSON format

Each output file follows the [AlphaFold Server JSON spec](https://github.com/google-deepmind/alphafold/blob/main/server/README.md):

```json
[
  {
    "name": "rank00001_design_001",
    "modelSeeds": [],
    "sequences": [
      { "proteinChain": { "sequence": "<target sequence>", "count": 1 } },
      { "proteinChain": { "sequence": "<designed sequence>", "count": 1 } }
    ],
    "dialect": "alphafoldserver",
    "version": 1
  }
]
```

---

## Step 2 — Submit jobs to AlphaFold Server

> **Note:** AlphaFold Server currently allows up to **20 jobs per day** per account. If you have more than 20 files, run the script on consecutive days or use multiple accounts.

### First run — login

On the first run Chrome opens a fresh window. Log in with your Google account, then press Enter in the terminal. Your login session is saved in `.chrome_af3_profile/` so subsequent runs skip the login step.

```bash
python submit_af3_jobs.py
```

### Subsequent runs

If Chrome is still open from a previous run, the script detects it and connects directly. If Chrome is closed, it relaunches with your saved profile (already logged in).

```bash
python submit_af3_jobs.py
```

#### All options

| Flag | Default | Description |
|------|---------|-------------|
| `--json-dir` | `af3_json_inputs` | Directory of JSON files to submit |
| `--cdp-port` | `9222` | Chrome DevTools Protocol port |

Example:

```bash
python submit_af3_jobs.py --json-dir my_jsons --cdp-port 9333
```

---

## Full example

```bash
# 1. Generate JSON files
python generate_af3_json.py \
    --csv  final_designs_metrics_30.csv \
    --fasta Q9UQD0.fasta

# 2. Submit all jobs
python submit_af3_jobs.py
```

---

## File structure

```
.
├── generate_af3_json.py      # Step 1: CSV + FASTA → JSON files
├── submit_af3_jobs.py        # Step 2: JSON files → AlphaFold Server
├── af3_json_inputs/          # Generated JSON files (created by step 1)
└── .chrome_af3_profile/      # Saved Chrome login session (created by step 2)
```

---

## Limitations & notes

- **macOS only** — the Chrome path and launch method are macOS-specific. Linux/Windows would need minor path adjustments.
- **Jobs are submitted as drafts** — after submission, jobs appear in your AlphaFold Server history as "Saved draft". You need to manually start them from the web interface (this step will be automated in a future update).
- The browser automation targets the current AlphaFold Server UI. If Google updates the interface, selectors in `submit_af3_jobs.py` may need updating.
