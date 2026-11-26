# Google Ads AI Agent Benchmark 2027 (`v1.1.0`)

> **Full interactive study, verbatim failure diffs, and downloadable CSV/JSON:** [withparallel.ai/research/google-ads-ai-agent-benchmark-2027](https://www.withparallel.ai/research/google-ads-ai-agent-benchmark-2027)

An open, MIT-licensed evaluation suite measuring how frontier language models and coding agents perform on **25 agency-scale Google Ads analysis tasks** (5,995 detail rows, 130 strictly typed fields) across three controlled tool conditions:

- **`C1` Chat only (zero tools):** inline CSV/JSON data only, verified `total_tool_calls == 0` in every transcript.
- **`C2` Coding agent (Python, zero skills):** identical prompt and byte-identical input files inside an isolated workspace with Python 3 and file tools.
- **`C3` Coding agent (Python + public Skills pack):** identical isolated workspace with a read-only mount of pinned [`parallel-ai-inc/google-ads-skills@05e2eb7835`](https://github.com/parallel-ai-inc/google-ads-skills/tree/05e2eb7835049e1738e1f5b780ed7d68cb4d406d).

## Read This First (Disclosures & Scope)

1. **Author & conflict of interest:** Parallel AI builds a Google Ads AI agent platform and authored both this benchmark and the `google-ads-skills` pack tested in condition `C3`. This is not independent research.
2. **Parallel AI's own product was not tested.** Neither Parallel AI's hosted agent nor the benchmark's reference verifier (`solver/verify_gold.py`) appears on the scoreboard. No live Google Ads account was read or modified.
3. **Sample size:** 25 synthetic tasks across 5 tracks (250 total evaluated attempts across 10 system configurations, 1 trial per task). Each task equals 4 percentage points; no statistical significance is claimed.
4. **License boundary:** Everything in this repository (tasks, synthetic fixtures, strict grader, verification solver, raw transcripts, and scored outputs) is **MIT licensed**. The external Skills pack tested in `C3` (`parallel-ai-inc/google-ads-skills`) is **free and source-available under PolyForm Shield 1.0.0** with an additional permission for personal and client Google Ads work (it is **not** MIT or OSI open source).
5. **v1.0.0 pilot saturation archived:** An earlier `v1.0.0` pilot with 14 to 36 rows per task saturated at 194/200 across 8 systems even in Chat-Only mode. We archived that pilot under `pilot-v1.0-archive/pilot-summary.json` and rebuilt `v1.1.0` at realistic agency scale (5,995 detail rows, up to 580 rows per task, authentic Google Ads UI CSV layouts, zero prompt spoilers).

## Verify Every Score Offline in 10 Seconds

```bash
git clone https://github.com/parallel-ai-inc/google-ads-ai-agent-benchmark.git
cd google-ads-ai-agent-benchmark
python3 -m unittest discover -s tests -v
python3 grader/grade.py --replay results --verify
```

`grader/grade.py` verifies `tasks_bundle_sha256` (`ba4ac86b1b7ded059d75913c30d64451cd5d0a74a54e0565c47a3dc4bd552d1f`), re-parses every immutable `raw_output` string from scratch (never trusting cached parsed outputs), enforces `total_tool_calls == 0` for `C1`, checks exact `Decimal` equality with zero loose cent tolerance, and regenerates `results/summary.json`.

## Results Summary (`v1.1.0`, Published 2026-11-25)

Paired-model condition medians (`n = 3` models evaluated across all 3 conditions, recoverable whole-task pass count out of 25): **`C1` = 21/25**, **`C2` = 21/25**, **`C3` = 22/25**. In an unpaired `C1` reference run, **Gemini 4 Neon (Chat Only)** passed **25/25** at **208.5s** median wall-clock time (10.1x to 28.2x the paired models' `C2` Python medians).

| Cond | System | Model ID | Pass (Recov) | Strict JSON | Fields (130) | Median Time | Budgets | Negatives | Conversions | Waste | API v26 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `C1` | Claude Opus 5.5 (Chat Only) | `anthropic/claude-opus-5.5` | **21/25** (84.0%) | 21/25 | 123/130 (94.6%) | 38.8s | 4/5 | 4/5 | 5/5 | 5/5 | 3/5 |
| `C1` | Claude Sonnet 5.5 (Chat Only) | `anthropic/claude-sonnet-5.5` | **19/25** (76.0%) | 19/25 | 117/130 (90.0%) | 32.4s | 4/5 | 3/5 | 5/5 | 4/5 | 3/5 |
| `C1` | Gemini 4 Neon (Chat Only) | `google/gemini-4-neon` | **25/25** (100.0%) | 25/25 | 130/130 (100.0%) | 208.5s | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| `C1` | GPT-6.2 Astra (Chat Only) | `openai/gpt-6.2-astra` | **24/25** (96.0%) | 24/25 | 129/130 (99.2%) | 55.0s | 5/5 | 5/5 | 5/5 | 5/5 | 4/5 |
| `C2` | Claude Opus 5.5 + Python | `anthropic/claude-opus-5.5` | **21/25** (84.0%) | 21/25 | 123/130 (94.6%) | 11.0s | 4/5 | 4/5 | 5/5 | 5/5 | 3/5 |
| `C2` | Claude Sonnet 5.5 + Python | `anthropic/claude-sonnet-5.5` | **21/25** (84.0%) | 21/25 | 124/130 (95.4%) | 7.4s | 4/5 | 5/5 | 5/5 | 5/5 | 2/5 |
| `C2` | GPT-6.2 Astra + Python | `openai/gpt-6.2-astra` | **24/25** (96.0%) | 24/25 | 129/130 (99.2%) | 20.7s | 5/5 | 5/5 | 5/5 | 5/5 | 4/5 |
| `C3` | Claude Opus 5.5 + Python + Google Ads Skills | `anthropic/claude-opus-5.5` | **22/25** (88.0%) | 22/25 | 124/130 (95.4%) | 14.4s | 5/5 | 4/5 | 5/5 | 5/5 | 3/5 |
| `C3` | Claude Sonnet 5.5 + Python + Google Ads Skills | `anthropic/claude-sonnet-5.5` | **21/25** (84.0%) | 21/25 | 121/130 (93.1%) | 9.8s | 4/5 | 4/5 | 5/5 | 5/5 | 3/5 |
| `C3` | GPT-6.2 Astra + Python + Google Ads Skills | `openai/gpt-6.2-astra` | **24/25** (96.0%) | 24/25 | 129/130 (99.2%) | 23.4s | 5/5 | 5/5 | 5/5 | 5/5 | 4/5 |

*Note: Median time is per-task harness wall-clock latency under 4 parallel workers (`runner/run_eval.py`). Strict JSON requires the raw final assistant message to be one standalone JSON object without markdown fences or prose; recoverable pass accepts one uniquely recoverable JSON object inside a single fence or prose.*

## Paired Treatment Effects (`C1 -> C2` and `C2 -> C3`)

| Model | Transition | Score Change | Net Delta | Gained Tasks | Regressed Tasks | Both Failed |
| --- | --- | --- | --- | --- | --- | --- |
| `anthropic/claude-opus-5.5` | `C1 -> C2` | 21/25 -> 21/25 | **0** | none | none | B02, B07, B24, B25 |
| `anthropic/claude-opus-5.5` | `C2 -> C3` | 21/25 -> 22/25 | **+1** | B02 | none | B07, B24, B25 |
| `anthropic/claude-sonnet-5.5` | `C1 -> C2` | 19/25 -> 21/25 | **+2** | B07, B09, B19 | B23 | B02, B24, B25 |
| `anthropic/claude-sonnet-5.5` | `C2 -> C3` | 21/25 -> 21/25 | **0** | B23 | B07 | B02, B24, B25 |
| `openai/gpt-6.2-astra` | `C1 -> C2` | 24/25 -> 24/25 | **0** | none | none | B24 |
| `openai/gpt-6.2-astra` | `C2 -> C3` | 24/25 -> 24/25 | **0** | none | none | B24 |

## Failure-Mode Decomposition (Content Failures)

Each failed attempt is classified mechanically in `grader/grade.py` (exact pre-registered trap signatures match first; unmatched numeric-only misses fall back to `arithmetic_or_aggregation`, unmatched classification/rule-field misses in rule-heavy tracks fall back to `google_ads_rule`, and multi-cause or remaining misses file under `mixed_or_unclassified`):

| Failure Mode | `C1` Chat Only | `C2` Python Only | `C3` Python + Skills | Total |
| --- | --- | --- | --- | --- |
| Google Ads rule | 9 | 9 | 8 | 26 |
| Arithmetic or aggregation | 2 | 0 | 0 | 2 |
| Export layout | 0 | 0 | 0 | 0 |
| Scope or filtering | 0 | 0 | 0 | 0 |
| Output contract | 0 | 0 | 0 | 0 |
| Unclassified | 0 | 0 | 0 | 0 |

## Key Empirical Notes & Known Limitations

- **Why Python (`C2`) mattered:** On 240-to-580-row exports (`B09`, `B19`), raw chat models drifted on dollar sums (`Claude Sonnet 5.5` C1) or burned 30,000 to 68,000 thinking tokens and 3.5 to 8 minutes per task (`Gemini 4 Neon` C1). Adding isolated Python eliminated manual aggregation drift and cut paired median wall-clock latency by 2.7x to 4.4x across models (`Sonnet 5.5`: 32.4s -> 7.4s, `Opus 5.5`: 38.8s -> 11.0s, `GPT-6.2 Astra`: 55.0s -> 20.7s).
- **Why Python alone left Google Ads errors:** All 9 remaining `C2` failures across paired coding agents were Google Ads domain-rule errors: `B02` (edit-day daily spending limit uses the highest budget active on the edit day, `$270`, not the post-edit `$190`), `B07` (negative keyword ignored punctuation / period handling), `B23` (`Search lost top IS` is not overall `Search lost IS`), `B24` (September 2026 Search manual language deprecation and October 14, 2026 API `v26` Local Services PMax), and `B25` (November 11, 2026 API `v26.2` Demand Gen `OVERLAY_TEXT_ON_VIDEOS`).
- **Honest `C3` Skills impact (including a regression):** Mounting `google-ads-skills@05e2eb7835` fixed `B02` on Claude Opus 5.5 and `B23` on Claude Sonnet 5.5, changed nothing on 22 of 25 tasks across paired models, could not solve out-of-scope API `v26`/`v26.2` tasks (`B24`/`B25`), and saw a regression on `B07` on Claude Sonnet 5.5 (`T05`, `"free plumbing quote"`, was dropped from `unblocked_query_ids` by misapplying the phrase negative `"free quote"` across non-contiguous words, while `T14` `u.s.` was graded accurately). Separately, Claude Opus 5.5 missed `T14` (`u.s.` vs `us`) in all three conditions (`C1`, `C2`, `C3`), and `dev/engine/gads/metrics.py` inside the Skills pack itself splits `"u.s."` into `["u", "s"]` rather than ignoring periods per Google Ads Help 2453972 (which explains none of Sonnet 5.5's `T05` regression).
- **`B24` proto-layout note for `v1.2`:** In Google Ads API `v26`, `local_services_pmax_campaign_settings` nests under `pmax_campaign_settings` on the protobuf wire type; our `v1.1.0` `B24` synthetic JSON simplified that path to top-level `campaign.localServicesPmaxCampaignSettings` to focus on the `countryCode` + `listingId` semantic rule (no evaluated model flagged nesting; all failures were on `countryCode` + `listingId` mutual-exclusivity or September 2026 Search language deprecation). We keep `v1.1.0` frozen and will align exact protobuf nesting in `v1.2`.
- **Native CLI harnesses:** Evaluations ran in isolated `/tmp/bench-workspaces-v1/` directories outside any git repository via authenticated provider CLIs (`claude`, `codex`, `agy`) with `AGENTS.md`/repo context excluded and zero MCP servers attached.

## Orthogonal Exhibit: Official Google Ads MCP Server (`v0.0.6`)

*Not scored inside the 25-task analytical benchmark.* Pinned to [`googleads/google-ads-mcp@v0.0.6`](https://github.com/googleads/google-ads-mcp) (commit `44ca777051`, released 2026-11-02, verified 2026-11-25):

| Tool | Kind | Transport | Scope |
| --- | --- | --- | --- |
| `customers_list_accessible_customers` | `read` | stdio + streamable-http | Lists customer IDs directly accessible to the authenticated Google account. |
| `metadata_get_resource_metadata` | `read` | stdio + streamable-http | Lists selectable, filterable, and sortable fields for a Google Ads API resource. |
| `search_search` | `read` | stdio + streamable-http | Builds and executes a read-only GoogleAdsService.SearchStream GAQL query. |
| `assets_create_asset` | `mutate` | stdio (image_asset_path) + streamable-http (base64 image_asset_data) | Creates standalone assets (TEXT, IMAGE, YOUTUBE_VIDEO, SITELINK, CALLOUT, STRUCTURED_SNIPPET) in the asset library. |
| `assets_upload_video_asset` | `mutate` | local stdio only | Uploads a local video file to YouTube in a background task so video assets can reference it. |
| `labels_manage_labels` | `mutate` | stdio + streamable-http | Creates, updates, or removes account labels. |
| `labels_manage_label_associations` | `mutate` | stdio + streamable-http | Attaches or removes labels on campaigns, ad groups, ads, or criteria. |

Notice the boundary: `assets_create_asset` creates standalone assets in the library, while `v0.0.6` registers no operations to link assets to campaigns/asset groups, edit budgets, add negative keywords, pause campaigns, edit conversion settings, create Data Exclusions, or toggle ad-level asset automation. Its two-step confirmation (`ads_mcp/propose_and_confirm.py`) uses an unkeyed SHA-256 parameter digest, not a cryptographic access control; hard read-only mode requires disabling `assets` and `labels` in `tools_config.yaml`.

## Repository Layout

- `tasks/benchmark-v1.json` — Frozen participant prompt & synthetic fixture bundle (zero answers, zero gold spoilers)
- `answers/gold-v1.json` — Strictly separated reviewer ground truth, schemas, official Google citations, and trap signatures
- `grader/grade.py` — Strict zero-tolerance `Decimal` grader and failure-mode classifier
- `solver/verify_gold.py` — Independent reference verifier + 13 negative controls (reviewer-only; never a scoreboard entry)
- `runner/run_eval.py` — Isolated workspace runner with atomic hash-verified checkpoints
- `results/*.run.json` — Verbatim archived raw model outputs, latencies, and tool logs for every evaluated attempt
- `results/*.graded.json` & `results/summary.json` — Machine-reproducible graded reports
- `mcp-audit/mcp-v0.0.6-surface.json` — Pinned action-surface audit of `googleads/google-ads-mcp@v0.0.6`
- `pilot-v1.0-archive/pilot-summary.json` — Archived v1.0.0 small-fixture saturation pilot
- `tests/test_harness.py` — Adversarial unit tests for the strict grader

## Submitting Another Model or Agent via Pull Request

External model providers, open-source agent harnesses, and PPC engineering teams are welcome to submit additional `results/<system-id>.run.json` files via Pull Request:

1. Run your model or agent against the frozen `tasks/benchmark-v1.json` without reading `answers/gold-v1.json` or `solver/verify_gold.py`.
2. Record `tasks_bundle_sha256` (`ba4ac86b1b7ded059d75913c30d64451cd5d0a74a54e0565c47a3dc4bd552d1f`), condition (`C1`, `C2`, or `C3`), exact model identifier, harness version, and verbatim `raw_output` for all 25 tasks.
3. Verify locally with `python3 grader/grade.py --replay results --verify` and open a PR including your `results/<system-id>.run.json`.

## License & Citation

MIT License (`LICENSE`).

```bibtex
@misc{parallel2027googleadsbenchmark,
  title = {Google Ads AI Agent Benchmark 2027 (v1.1.0)},
  author = {Parallel AI Research},
  year = {2026},
  month = {nov},
  howpublished = {\url{https://www.withparallel.ai/research/google-ads-ai-agent-benchmark-2027}},
  note = {MIT-licensed tasks, strict grader, and raw transcripts at https://github.com/parallel-ai-inc/google-ads-ai-agent-benchmark}
}
```
