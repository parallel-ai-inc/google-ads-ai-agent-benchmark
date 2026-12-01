# AdsBench (`v1.2.0`) — Google Ads AI Agent Benchmark 2027

> **Research page & interactive breakdown:** [withparallel.ai/research/google-ads-ai-agent-benchmark-2027](https://www.withparallel.ai/research/google-ads-ai-agent-benchmark-2027)
> **Live Prime Intellect Hub & Public Leaderboard:** [app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench) (`prime env install parallel-ai/adsbench`)
> **Version history & corrections:** See [`ERRATA.md`](ERRATA.md) for the complete `v1.1.0` -> `v1.2.0` changelog, frozen `v1.1.0` sensitivity analysis, and archival pointers (`git checkout v1.1.0` / [`v1.1-archive/results/`](v1.1-archive/results/)).

**AdsBench** is an open, MIT-licensed analytical benchmark by Parallel AI measuring how AI models and tool-using coding agents perform on **25 agency-scale Google Ads analysis tasks** across **5,995 rows** of synthetic campaign data and **131 strictly typed fields**.

Tasks test deterministic Google Ads domain rules and multi-file export reconciliation — including 30.4x monthly spending limits, mid-month budget edits, negative keyword matching and change-history replay, GA4 vs. Google Ads conversion-window bridges, Smart Bidding Data Exclusion 14-day caps, Performance Max placement waste, and Google Ads API v26 / v26.2 validation — packaged both as a standalone Python benchmark and as the Prime Intellect `verifiers` v1 environment [`environments/adsbench/`](environments/adsbench/).

> **Reading the results (plain English)**
> - **25 questions, 3 attempts each (`75` rollouts per model).** Scores show first-try accuracy (`pass@1`), solved at least once (`pass@3`), and how many questions a model got 100% right all three times in a row (`pass^3`, reliability).
> - **All or nothing.** Each question has about five graded figures, and one wrong dollar amount or rule fails the entire attempt.
> - **Core and Recent Changes (`Currency`).** Core (`B01`–`B23`) tests evergreen Google Ads math and rules. API Currency (`B24`, `B25`) tests late-2026 platform changes — "Currency" measures how current a model's training is, not account money.
> - **What is tested.** AI models working alone in a sealed workspace with Python and no internet. No live Google Ads account and no Parallel product were tested.

## Prime Intellect Hosted Leaderboard (`v1.2.0`, 3 Attempts × 25 Tasks = 75 Rollouts / Model)

All 7 models below were evaluated on **Nov 30, 2026** in a **single identical offline `verifiers` v1 Python sandbox harness** (`parallel-ai/adsbench@1.2.0`, `workspace_files` mode, network egress blocked, `0.0%` infrastructure error across **525 total rollouts**). Full per-rollout traces and scores are public on [Prime Intellect Hub](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals) and exported in [`results/prime-hosted-v1.2-summary.json`](results/prime-hosted-v1.2-summary.json), [`results/prime-hosted-v1.2-leaderboard.csv`](results/prime-hosted-v1.2-leaderboard.csv), and [`results/prime-hosted-v1.2-rollouts.csv`](results/prime-hosted-v1.2-rollouts.csv).

| Rank | Model | First-Try Pass (`pass@1`) | Core (`B01`–`B23`) | Recent Changes (`B24`–`B25`, API Currency) | Any Try (`pass@3`) | All 3 Tries (`pass^3`) | Figures Correct (mean field acc.) | Median Time | Public Traces |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `google/gemini-4-neon` | **94.7%** (`71/75`) | 95.7% (`66/69`) | **83.3%** (`5/6`) | **96.0%** (`24/25`) | **92.0%** (`23/25`) | **98.1%** | 104.8s | [Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/o28hf6rbikzqxb2znx2avixa) |
| 2 | `google/gemini-4-carbon` | **88.0%** (`66/75`) | 95.7% (`66/69`) | 0.0% (`0/6`) | 92.0% (`23/25`) | 84.0% (`21/25`) | 88.0% | 141.7s | [Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/n9h9rjjtgbv6edlb3ibkg3jr) |
| 3 | `google/gemini-4-hydrogen` | **88.0%** (`66/75`) | 94.2% (`65/69`) | 16.7% (`1/6`) | 92.0% (`23/25`) | 84.0% (`21/25`) | 91.4% | 53.1s | [Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/g03hvseuh4csuimrkqy6h9no) |
| 4 | `anthropic/claude-opus-5.5` | **86.7%** (`65/75`) | 94.2% (`65/69`) | 0.0% (`0/6`) | 88.0% (`22/25`) | 84.0% (`21/25`) | 91.3% | **25.5s** | [Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/hj8ui2a78x1a62nn2e04ga6u) |
| 5 | `anthropic/claude-sonnet-5.5` | **80.0%** (`60/75`) | 87.0% (`60/69`) | 0.0% (`0/6`) | 80.0% (`20/25`) | 80.0% (`20/25`) | 87.9% | 26.9s | [Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/xys5kma3mv9m0ppfnuue9v50) |
| 6 | `openai/gpt-6-luna` | **72.0%** (`54/75`) | 78.3% (`54/69`) | 0.0% (`0/6`) | 76.0% (`19/25`) | 68.0% (`17/25`) | 82.0% | 35.7s | [Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/mgszb1v6rp0khdjd4504pf9q) |
| 7 | `deepseek/deepseek-v4.1-flash-1017` | **66.7%** (`50/75`) | 72.5% (`50/69`) | 0.0% (`0/6`) | 76.0% (`19/25`) | 56.0% (`14/25`) | 79.3% | 49.6s | [Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/slzdh7fzgz6zn3h2977xr94o) |

Key findings verified directly from the 525 public traces:

- **Core parity vs. recent-changes cliff:** On the 23 evergreen **Core** tasks (`B01`–`B23`), the top four frontier models cluster within 1.5 percentage points (`94.2%`–`95.7%`), and **zero models reach 100%**. On the 2 late-2026 **Recent Changes (`API Currency`)** tasks (`B24`, `B25`) run strictly offline, 5 of 7 models score **0.0% (`0/6`)** while `google/gemini-4-neon` scores **83.3% (`5/6`)** and `google/gemini-4-hydrogen` scores **16.7% (`1/6`)**.
- **Lab-specific Google Ads rule failures:** On **`B02`** (a daily budget drops from `$135` to `$95` on the 22nd — the maximum Google can spend that day is `$270`, twice the `$135` budget active that morning), `anthropic/claude-opus-5.5` and `anthropic/claude-sonnet-5.5` both answered `$190` in all 3 attempts (`0/3`), while `openai/gpt-6-luna` answered `$270` correctly and missed the revised monthly spending limit in all 3 attempts (`0/3`); all three Gemini 4 models passed `B02` (`3/3`). Conversely, on **`B15`** (one Smart Bidding data exclusion covers at most 14 days and the outage affected 16 days, requiring `2`), `google/gemini-4-neon` and `google/gemini-4-hydrogen` both returned `null` in all 3 attempts (`0/3`), whereas Claude Opus 5.5, Claude Sonnet 5.5, Gemini 4 Carbon, GPT-6 Luna, and DeepSeek V4.1 Flash all passed `B15` (`3/3`).
- **Reasoning timeout tradeoff:** `google/gemini-4-carbon` passed `95.7%` of Core attempts (`23/23` Core `pass@3`, zero Google Ads rule misses) but hit the 10-minute hosted rollout timeout on 8 attempts (`B04` 2/3, `B24` 3/3, `B25` 3/3).
- **Omitted OpenAI Gateway models:** `openai/gpt-6.2-sol` and `openai/gpt-6.2-astra` were omitted from this first Prime Hosted batch because Prime's shared OpenAI Gateway returned sustained rate-limit errors (`85%`–`91%` error rate even at concurrency 2) during the Nov 30, 2026 evaluation window; `openai/gpt-6-luna` completed cleanly with `0.0%` errors.
- **Historical `v1.1.0` archive (`2026-11-26 UTC`, 10 configurations, 250 single-attempt tool-comparison runs across provider CLIs):** Preserved unmodified at Git tag `v1.1.0` and under [`v1.1-archive/results/`](v1.1-archive/results/) (never mixed into `v1.2.0` results). See [`ERRATA.md` — Historical `v1.1.0` Sensitivity Table](ERRATA.md#historical-v110-sensitivity-table).

## Benchmark Structure (`v1.2.0`)

| Metric | Value |
| --- | --- |
| **Schema Version** | `1.2.0` |
| **Tasks** | **25 total** — **23 Core (`core`)** evergreen operational tasks (`B01`–`B23`) + **2 Recent Changes (`currency`)** tasks (`B24`, `B25`) |
| **Detail Rows** | **5,995 rows** across 5 tracks (up to 580 rows in a single task) |
| **Scored Fields** | **131 strictly typed fields** (exact `Decimal` equality; exact `±0.05` pp tolerance on `B23` rounded IS percentages) |
| **`tasks/benchmark-v1.json` SHA-256** | `0cd74c831f2f786d6d59887a91896580656b0512f1c8ec07ec0e50d177a96b0e` |
| **`answers/gold-v1.json` SHA-256** | `854cc76305878cebedba2700c1d121b5dc4d133031cdc4a274e7267b1506b26c` |
| **Canary String** | `parallel-ai-ads-benchmark:v1.2.0:7c9e4b2a-91d8-4f3a-b6e1-2a8d5f4c9012` |

> **Why Core vs. Recent Changes (`currency`) are reported separately:** Tasks `B01`–`B23` (`category: "core"`) test enduring Google Ads billing, negative matching, conversion attribution, and reporting semantics. Tasks `B24` and `B25` (`category: "currency"`) explicitly test late-2026 Google Ads API v26 / v26.2 changes whose outcomes depend on a model's knowledge cutoff ("currency" measures how current a model is, not money). `grader/grade.py` reports **Overall (`25`)**, **Core (`23`)**, and **Currency (`2`)** pass counts side by side, and the `adsbench` `verifiers` v1 environment supports `--taskset.categories core` / `currency` filtering alongside `is_core` / `is_currency` trace indicators.

## What Changed in `v1.2.0`

An independent tri-model audit before external distribution uncovered six specification, fixture, and grader defects in `v1.1.0` ([`ERRATA.md`](ERRATA.md)). Rather than silently modifying `v1.1.0`, we preserved `v1.1.0` verbatim at Git tag `v1.1.0` and under `v1.1-archive/results/`, and released `v1.2.0` with all fixes verified:

1. **`B24` wire-valid Google Ads API v26 protobuf nesting & timing:** Nested `localServicesPmaxCampaignSettings` inside `campaign.pmaxCampaignSettings` per pinned `google-ads-node@26.1.0` (`campaign.proto:516`), stringified `listingId` (`int64` proto3 JSON), labeled the outer object as a pre-flight proposal wrapper, and updated the Search language targeting retirement phrasing to late September 2026 (Google Ads Developer Blog, Aug 13, 2026).
2. **`B09` single-ledger physical conservation & authentic match-type labels:** Regenerated the 400-row Search terms export and 180-row Search keyword export from one unified synthetic ledger with zero duplicate displayed rows, accurate `Match type` values (`AI Max` per Help 16470459; `Exact match` / `Phrase match` / `Broad match` per Help 2472708), strict `parent_cost > sum(visible_child_cost)` directly verifiable in the exported CSVs (plus `parent_interactions > sum(visible_child_interactions)` enforced in the generator ledger; the exported Search terms CSV omits an Interactions column, matching Google Ads UI), and identical `Total: Account` footers (`$83,728.75`) across both CSVs.
3. **`B15` 14-day `BiddingDataExclusion` API cap:** Separated the 16-day impacted click window from Google Ads API v26's hard 14-day maximum per `BiddingDataExclusion` (`bidding_data_exclusion.proto:83`), adding `minimum_google_ads_exclusions_required: 2` (total scored fields: `130` -> `131`).
4. **`B07` documented Help 2453972 keyword-side punctuation rule:** Replaced the undocumented query-side `u.s.` case with Google Ads Help 2453972's documented keyword-side trailing period (`"fifth ave."` phrase negative matching unpunctuated queries `"fifth ave plumber emergency"` and `"fifth ave emergency plumber"`), and withdrew the earlier unverified product-defect attribution.
5. **`B02`, `B04`, `B06`, `B21`, `B23`, `B25` prompt & fixture precision:** Added Google's `"monthly spending limit"` wording (`B02`), clarified newly created `budget_id` scope (`B04`), clarified `query_id` row identity (`B06`), stripped non-proto `queryWindow` from `B21` (pure `SearchGoogleAdsResponse`), stated Google Search-only scope and exact `±0.05` pp tolerance (`B23`), and added calendar-consistent `created_date` values (`2026-10-08` for `v25.2` after its Sep 23, 2026 release; `2026-11-18` for `v26`/`v26.2`) on `B25`.
6. **Grader, runner, and independent solver hardening:** Closed off-grid decimal acceptance (e.g., `29363.364` vs. `29363.36`), guarded extreme exponents (`abs(adjusted()) > 30` preventing `Overflow` and CPU hangs), removed hidden tolerance slack and whitespace stripping on exact IDs, enforced `ordered=True` on all sorted output arrays, enforced per-response `tasks_bundle_sha256` verification under `--verify`, made multi-trial paired aggregation order-invariant, verified C3 skills commit + read-only permissions, and replaced `solver/verify_gold.py` with a complete 25-task / 131-field independent solver consuming all 40 fixtures dynamically before reading gold.

## What the 25 Tasks Test

| Track | Tasks | Category | Detail Rows | What It Tests |
| --- | --- | --- | --- | --- |
| Budgets & Billing Limits | `B01`–`B05` | `core` | 637 | 30.4x monthly spending limits, mid-month budget cuts, served vs. billed overdelivery credits, shared-budget rules, and 80-account MCC pacing |
| Search Negative Keywords & Scope | `B06`–`B10` | `core` | 1,500 | Mixed-match negative collision matrices, singular/plural/accent/trailing-period rules, intraday change-history replay, 580-row single-ledger Search terms & keyword shield joins, and multi-level scope conflicts |
| Conversions & Outage Diagnosis | `B11`–`B15` | `core` | 1,468 | Google Ads vs. GA4 reporting-window shifts, campaign/custom goals and duplicate events, One vs. Every counting, four-factor GA4 bridges, and conversion-lag Data Exclusion sizing with the 14-day API cap |
| Inventory, Waste & Return Math | `B16`–`B20` | `core` | 1,918 | Performance Max placement suitability and spend evidence, day-segmented portfolio ROAS, Shopping clicked vs. purchased cross-sell, PMax asset-group drag, and campaign-by-network mix |
| Real Exports, API v26 & GAQL | `B21`–`B23` | `core` | 458 | API v26 `SearchGoogleAdsResponse` reconciliation, GAQL v26 query validation, and Search impression share vs. Search lost top IS |
| API v26 / v26.2 Currency | `B24`–`B25` | `currency` | 14 | API v26 PMax budget & Local Services PMax payload validation (`campaign.pmaxCampaignSettings.localServicesPmaxCampaignSettings`), retired Search language targeting, and API v26.2 Demand Gen video overlay defaults |

## Official Google Ads MCP Server Audit (`v0.0.6`)

Separate from the 25-task analytical suite, we audited Google's official MCP server, [`googleads/google-ads-mcp`](https://github.com/googleads/google-ads-mcp):

- **Release tag:** `v0.0.6` (`7452a9d`, tagged 2026-11-02)
- **Audited `main` commit (`source_links_commit`):** `44ca777051` (2026-11-17, re-verified 2026-11-30; identical 7-tool / 4-resource surface)
- **Raw audit artifact:** [`mcp-audit/mcp-v0.0.6-surface.json`](mcp-audit/mcp-v0.0.6-surface.json)

| Tool | Kind | Transport | Scope |
| --- | --- | --- | --- |
| `customers_list_accessible_customers` | `read` | stdio + streamable-http | Lists customer IDs directly accessible to the authenticated Google account. |
| `metadata_get_resource_metadata` | `read` | stdio + streamable-http | Lists selectable, filterable, and sortable fields for a Google Ads API resource. |
| `search_search` | `read` | stdio + streamable-http | Builds and executes a read-only `GoogleAdsService.SearchStream` GAQL query. |
| `assets_create_asset` | `mutate` | stdio (`image_asset_path`) + streamable-http (base64 `image_asset_data`) | Creates standalone assets (`TEXT`, `IMAGE`, `YOUTUBE_VIDEO`, `SITELINK`, `CALLOUT`, `STRUCTURED_SNIPPET`) in the asset library. |
| `assets_upload_video_asset` | `mutate` | local stdio only | Uploads a local video file to YouTube in a background task so video assets can reference it. |
| `labels_manage_labels` | `mutate` | stdio + streamable-http | Creates, updates, or removes account labels. |
| `labels_manage_label_associations` | `mutate` | stdio + streamable-http | Attaches or removes labels on campaigns, ad groups, ads, or criteria. |

**Write boundary:** `assets_create_asset` creates standalone assets in the library, while `v0.0.6` / `44ca777051` exposes no registered tools to link assets to campaigns or asset groups, edit budgets, add negative keywords, pause campaigns, edit conversion settings, create Smart Bidding Data Exclusions, or toggle ad-level asset automation. Its two-step confirmation (`ads_mcp/propose_and_confirm.py`) uses an unkeyed SHA-256 parameter digest rather than a cryptographic access control. Enforcing a hard read-only setup requires disabling the `assets` and `labels` namespaces in `tools_config.yaml`.

## Verify `v1.2.0` Offline in Seconds

```bash
git clone https://github.com/parallel-ai-inc/google-ads-ai-agent-benchmark.git
cd google-ads-ai-agent-benchmark

# 1. Independently solve all 25 tasks / 131 fields from all 40 fixtures + verify invariants
python3 solver/verify_gold.py

# 2. Run adversarial unit tests for the strict Decimal grader
python3 -m unittest discover -s tests -v

# 3. Once v1.2.0 *.run.json artifacts are present in results/, verify and rebuild summary.json:
python3 grader/grade.py --replay results --verify
```

## Run as a Prime Intellect `verifiers` v1 Environment (`adsbench`)

AdsBench ships as an installable Prime Intellect `verifiers` v1 environment under [`environments/adsbench/`](environments/adsbench/):

- **Modes:**
  - `workspace_files` *(default)*: isolated container/sandbox workspace with input files pre-staged under `inputs/` and inline CSV/JSON blocks stripped from prompts (reduces large prompts like `B09` from ~60 KB to <5 KB for fast, fair multi-turn Python execution).
  - `workspace_inline`: isolated Python workspace with inline prompt payloads preserved.
  - `chat_only`: zero-tool single-turn baseline — **must be paired with the `null` harness** (`--env.agent.harness.id null` / [`environments/adsbench/configs/chat-only.toml`](environments/adsbench/configs/chat-only.toml)) so no shell or file tools are exposed.
- **Category filtering:** Run all 25 tasks (`categories=None`), `categories=["core"]` (23 evergreen tasks), or `categories=["currency"]` (2 API v26/v26.2 tasks).
- **Offline isolation:** `enforce_offline=True` attaches `NetworkPolicyConfig(allow=[])` on Docker and Prime Sandbox runtimes so evaluated models cannot query the web or fetch public answers.

See [`environments/adsbench/README.md`](environments/adsbench/README.md) for local `vf-validate`, eval TOML configs, and Prime Intellect Hosted Evaluation commands.

## Repository Layout

- `tasks/benchmark-v1.json`: Frozen `v1.2.0` participant prompts and synthetic fixture bundle (zero answers or rule spoilers)
- `tasks/files/B01`–`B25/`: Standalone copies of all 40 CSV/JSON input files
- `answers/gold-v1.json`: Separated ground truth, output schemas, official Google citations, and failure signatures
- `grader/grade.py`: Strict zero-tolerance `Decimal` grader and failure-mode classifier (with explicit `trap_signature` vs. `heuristic_fallback` provenance)
- `solver/verify_gold.py`: Complete independent 25-task / 131-field solver plus physical/protobuf invariant checks (never scored on any leaderboard)
- `environments/adsbench/`: Prime Intellect `verifiers` v1 package (`adsbench@1.2.0`, including `configs/workspace-files.toml` and `configs/chat-only.toml`)
- `runner/run_eval.py`: Local isolated workspace runner with atomic hash-verified checkpoints
- `results/`: Verified `v1.2.0` Prime Intellect Hosted Evaluation exports (`prime-hosted-v1.2-summary.json`, `prime-hosted-v1.2-leaderboard.csv`, `prime-hosted-v1.2-rollouts.csv`) and PR submission directory for `*.run.json` artifacts
- `v1.1-archive/results/`: Unmodified historical `v1.1.0` run outputs, graded files, and `summary.json` (also frozen at Git tag `v1.1.0`)
- `pilot-v1.0-archive/pilot-summary.json`: Archived `v1.0.0` small-fixture pilot
- `mcp-audit/mcp-v0.0.6-surface.json`: Pinned tool-surface audit of `googleads/google-ads-mcp` (`v0.0.6` tag `7452a9d` / `main` commit `44ca777051`)
- `tests/test_harness.py`: Adversarial unit tests for the strict `v1.2.0` grader
- `ERRATA.md`: Dated changelog and historical `v1.1.0` sensitivity table

## Methodology, Authorship & Licensing

- **Authorship disclosure:** Parallel AI builds an AI agent platform for Google Ads and authored this benchmark. No live Google Ads account was read or modified to construct the fixtures. Any future first-party evaluation of Parallel's own production harness will be explicitly labeled as a first-party system entry separate from third-party base-model baselines, pinned to a specific production commit, and run offline without task-specific modifications.
- **Failure classification provenance:** `grader/grade.py` checks documented trap signatures first (`failure_classification_source: "trap_signature"`). Unmatched misses fall back to deterministic field-type heuristics (`failure_classification_source: "heuristic_fallback"`) and are never reported as confirmed trap matches.
- **License boundary:** Everything in this repository (tasks, synthetic fixtures, strict grader, independent solver, `verifiers` v1 environment, final model outputs, and scored summaries) is **MIT licensed** (`LICENSE`). The external Skills pack referenced in historical `v1.1.0` C3 runs (`parallel-ai-inc/google-ads-skills@05e2eb7835`) is **source-available under PolyForm Shield 1.0.0** (not MIT).

## Submitting an Evaluation via Pull Request

Model providers, agent builders, and PPC engineering teams are welcome to submit `v1.2.0` evaluation runs (`results/<system-id>.run.json`):

1. Run your model or agent against frozen `v1.2.0` `tasks/benchmark-v1.json` without access to `answers/gold-v1.json`, `solver/verify_gold.py`, or the internet.
2. Record `tasks_bundle_sha256` (`0cd74c831f2f786d6d59887a91896580656b0512f1c8ec07ec0e50d177a96b0e`) on both the run header and every per-task response entry, exact model identifier, harness version, condition (`C1`/`C2`/`C3` or `verifiers` mode), and verbatim `raw_output` for all 25 tasks.
3. Verify locally with `python3 grader/grade.py --replay results --verify` and open a Pull Request.

## Citation

```bibtex
@misc{parallel2027adsbench,
  title = {AdsBench (v1.2.0): Google Ads AI Agent Benchmark 2027},
  author = {Parallel AI Research},
  year = {2026},
  month = {nov},
  howpublished = {\url{https://www.withparallel.ai/research/google-ads-ai-agent-benchmark-2027}},
  note = {MIT-licensed tasks, strict Decimal grader, independent verifier, and Prime Intellect verifiers v1 environment at https://github.com/parallel-ai-inc/google-ads-ai-agent-benchmark}
}
```
