"""
Generate AlphaFold Server JSON input files from a CSV of designed sequences
and a FASTA file of the target protein.

Each row in the CSV produces one JSON file containing two protein chains:
  Chain A — target protein (from FASTA)
  Chain B — designed sequence (from the specified CSV column)

Usage:
    python generate_af3_json.py \\
        --csv  designs.csv \\
        --fasta target.fasta \\
        --output-dir af3_json_inputs

    # Custom column names:
    python generate_af3_json.py \\
        --csv  designs.csv \\
        --fasta target.fasta \\
        --sequence-col my_sequence_col \\
        --id-col name \\
        --rank-col rank
"""

import argparse
import csv
import json
import os
import re


def parse_args():
    p = argparse.ArgumentParser(description="Build AlphaFold Server JSON files.")
    p.add_argument("--csv",  required=True, help="CSV file with designed sequences")
    p.add_argument("--fasta", required=True, help="FASTA file for the target protein (chain A)")
    p.add_argument("--sequence-col", default="designed_chain_sequence",
                   help="Column in CSV containing the full chain sequence (default: designed_chain_sequence)")
    p.add_argument("--id-col", default="id",
                   help="Column to use as job identifier (default: id)")
    p.add_argument("--rank-col", default="final_rank",
                   help="Optional rank column; used to prefix output filenames (default: final_rank)")
    p.add_argument("--output-dir", default="af3_json_inputs",
                   help="Directory to write JSON files into (default: af3_json_inputs)")
    return p.parse_args()


def read_fasta(path):
    """Return the concatenated sequence from a FASTA file (skips header lines)."""
    seq_lines = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith(">"):
                seq_lines.append(line)
    if not seq_lines:
        raise ValueError(f"No sequence found in {path}")
    return "".join(seq_lines)


def safe_filename(text, max_len=100):
    """Sanitise a string so it can be used as a filename."""
    text = re.sub(r'[^\w\-.]', '_', text)
    return text[:max_len]


def make_af3_json(job_name, chain_a_seq, chain_b_seq):
    """Return an AlphaFold Server-compatible JSON structure (a list with one job dict)."""
    return [
        {
            "name": job_name,
            "modelSeeds": [],
            "sequences": [
                {"proteinChain": {"sequence": chain_a_seq, "count": 1}},
                {"proteinChain": {"sequence": chain_b_seq, "count": 1}},
            ],
            "dialect": "alphafoldserver",
            "version": 1,
        }
    ]


def main():
    args = parse_args()

    output_dir = args.output_dir
    os.makedirs(output_dir, exist_ok=True)

    chain_a = read_fasta(args.fasta)
    print(f"Chain A ({os.path.basename(args.fasta)}): {len(chain_a)} aa")

    written = 0
    with open(args.csv, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            design_id = row.get(args.id_col, f"design_{written+1}")
            chain_b   = row[args.sequence_col].strip()
            rank      = row.get(args.rank_col, "").strip()

            if rank:
                try:
                    fname = f"rank{int(rank):05d}_{safe_filename(design_id)}"
                except ValueError:
                    fname = safe_filename(design_id)
            else:
                fname = safe_filename(design_id)

            payload  = make_af3_json(fname, chain_a, chain_b)
            out_path = os.path.join(output_dir, f"{fname}.json")

            with open(out_path, "w") as out:
                json.dump(payload, out, indent=2)

            print(f"  {out_path}  (chain B: {len(chain_b)} aa)")
            written += 1

    print(f"\nDone — {written} JSON files written to: {output_dir}")


if __name__ == "__main__":
    main()
