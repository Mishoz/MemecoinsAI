# Dataset Attributions & Licence Compliance

Provenance: this is a compliance record, not an analysis. It inventories every
third-party dataset and source used by this repository's research, states the licence
obligations, and carries the changes-made statement required by the pump.fun corpus
licence. Compiled 2026-12-10 (T22). Inline `[n]` refer to the citation ledger; [53]
and its quotes were added for this record.

## 1. PumpFun Launch Corpus — CC BY 4.0 (attribution REQUIRED)

- Canonical source: `https://huggingface.co/datasets/Slinky21/Pumpfun_Memecoin_Corpus`
  (author `Slinky21`, ungated, parquet format) [53].
- Mirror: `HYUKI5/Slinky21__Pumpfun_Memecoin_Corpus` [13]. Relationship to the canonical
  repo CONFIRMED 2026-12-10 via the mirror's HF API tag
  `source_datasets:Slinky21/Pumpfun_Memecoin_Corpus` (this resolves the
  "relationship UNVERIFIED" note formerly in `research_sources.md`).
- Local copy: `~/Documents/AI WORK/Datasets/pumpfun_corpus/` (~6.3 GB: `tokens.parquet`,
  `snapshots.parquet`, `postgard_snapshots.parquet`, `postgard_outcomes.parquet`,
  `migrations.parquet`, `trades/` 18 shards, `wallet_stats.parquet`). Window
  2026-06-05 → 2026-07-14; 798,430 unique mints; 5,689 graduates (0.7125%).
- Licence status — discrepancy noted: the HF repo tag and the README frontmatter say
  `license:mit`, but the README's licence section states (verbatim, including the
  source's own "dapt" typo):

  > **License**: CC BY 4.0. You are free to use, share, and dapt this dataset for any
  > purpose, including commercially, as long as you give appropriate credit — cite this
  > dataset (see Citation below) and indicate if changes were made.

  The prose section is the more specific and more restrictive statement, so this project
  complies with **CC BY 4.0** (the conservative reading).
- Required citation (verbatim, README citation block):

  > Slink Dev (slink21taken). PumpFun Launch Corpus. 2026.

- Changes-made statement (CC BY 4.0 attribution requirement): **no changes were made to
  the dataset.** All analyses are read-only in-memory DuckDB queries. No raw, transformed,
  or derived row-level data is redistributed; the only form in which corpus data leaves
  this project is aggregate statistics (rates, bucket tables, lifts) inside the research
  notes listed below.
- Findings notes that derive statistics from this dataset:
  - `early_window_microstructure.md` (F21–F24) — snapshots/trades
  - `whale_concentration.md` (F33–F35) — trades shards
  - `ticker_reuse.md` (F36) — tokens.parquet
  - `postgraduation_lottery.md` (F37) — postgard_snapshots
  - `pumper_predictability.md` (F38 + T20 robustness section) — tokens + postgard join
  - `mayhem_mode.md` (F42) — tokens.parquet platform flags
  - `suspect_exclusion_check.md` (T17/T18) — tokens.parquet
  - `orangie_claims.md` (C1 walk-forward + kill-test) — trades shards
  - `bundle_detection.md` (F28–F29) — corpus joins
  - `dev_sell_signal.md` (F30–F32) — trades
  - `smugcalls_signal.md` (F40) — corpus join for graduation labels
  - `redpump_launch_features.md` (its corpus cross-check section) — tokens.parquet
  - `redpump_social_presence.md` (F25–F27) — corpus cross-reference
  - `bulk_file_scout.md` (F41) — migrations.parquet (plus non-corpus research_scan files)

## 2. RED-PUMP-2026 (red_pump) — NO LICENCE DECLARED

- Source: Zenodo concept DOI `10.5281/zenodo.20633486`, latest version recid 23018519,
  published 2026-09-28 [40]. Title (verbatim from the Zenodo API): "RED-PUMP-2026-v1: A
  public benchmark of 860,213 pump.fun token launches with collector-generated terminal
  labels (May–June 2026 regime)".
- Local copy: `~/Documents/AI WORK/Datasets/red_pump/reconstructed_mint_observation_windows_v1.parquet`
  (87.6 MB, 860,194 rows, 57 columns; window 2026-05-08 → 2026-06-10).
- Licence status: the Zenodo record metadata declares **no rights** (`rights: None` via
  the API, checked 2026-12-10). Treated as public benchmark data for **internal research
  only**; nothing is redistributed. Re-check if the depositor adds a licence.
- Findings notes: `redpump_social_presence.md` (F25–F27), `redpump_launch_features.md`
  (F39 + the description_length section), `high_mcap_profitability.md` (F43),
  `orangie_claims.md` (cross-reference).

## 3. smugcalls.jsonl — scraped, no licence found

Scraped from `smugcalls.com` into `Datasets/research_scan_20261208/smugcalls.jsonl`
(14,746 rows; 2026-06-30 → 2026-12-07). No licence or terms were recorded at scrape
time; the site is deliberately not in the citation ledger. Used internally by
`smugcalls_signal.md` (F40) only; not redistributed.

## 4. Orangie YouTube transcripts [43]–[50] — third-party copyrighted content

Eight YouTube transcripts fetched for research (`Datasets/orangie_transcripts/`).
Copyright remains with the creator. Used solely to extract and test claimed rules in
`orangie_claims.md` and `memecoin_guide_summary.md`; the transcripts are not
redistributed from this repo. Vendor performance figures therein are marked EXCLUDED.

## 5. pump.fun documentation [51][52]

`mayhem_mode.md` (F42) quotes two pump.fun docs pages; the quotes are short, attributed,
and carry verbatim evidence in the ledger.

## 6. Undocumented-provenance local files

- `research_scan_20261208/`: `tick_sample.parquet` (500 rows, file dates 2026-12-05/06),
  `gh.json`, `zenodo.json` — no README, provenance unrecorded. Used in
  `fresh_window_features.md` and `bulk_file_scout.md` for directional observations only.
- `memelaunch/` and the fengwbd / pumpdata.fun public stats JSON — public endpoints,
  internal use only.

## 7. Standing obligations

1. Any publication of corpus-derived statistics must carry the citation in §1.
2. No redistribution of corpus rows in any form; aggregates in notes only.
3. The Zenodo red_pump record declares no licence — do not redistribute its rows.
4. If the corpus author reconciles the `license:mit` frontmatter with the CC BY 4.0
   prose, re-check this file. Until then the conservative CC BY 4.0 reading governs.

Sources:
[13] https://huggingface.co/datasets/HYUKI5/Slinky21__Pumpfun_Memecoin_Corpus
[40] https://zenodo.org/records/20633486
[43] https://www.youtube.com/watch?v=snLPN-KKHrg
[44] https://www.youtube.com/watch?v=_JshJ1g4ibg
[45] https://www.youtube.com/watch?v=XKrDD5CG2ao
[46] https://www.youtube.com/watch?v=CNx4I-ySEp4
[47] https://www.youtube.com/watch?v=Uh777mcVd3Y
[48] https://www.youtube.com/watch?v=gi-qv-Q19d8
[49] https://www.youtube.com/watch?v=Q0gu9yH2O0s
[50] https://www.youtube.com/watch?v=SMq_68sHoEQ
[51] https://pump.fun/docs/mayhem-mode
[52] https://pump.fun/docs/mayhem-mode-disclaimer
[53] https://huggingface.co/datasets/Slinky21/Pumpfun_Memecoin_Corpus