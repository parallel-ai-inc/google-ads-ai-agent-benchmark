# AdsBench (`v1.3.0`) — Google Ads AI Agent Benchmark 2027

> **Interactive research study & breakdown:** [withparallel.ai/research/google-ads-ai-agent-benchmark-2027](https://www.withparallel.ai/research/google-ads-ai-agent-benchmark-2027)
> **Prime Intellect Hub & Public Traces:** [app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench) (`prime env install parallel-ai/adsbench`)
> **Frozen splits & history:** `v1.3.0` (`test` split, `T01`–`T25`) leads below; frozen `v1.2.0` (`dev` split, `B01`–`B25`, 7 hosted Prime Hub models) is preserved untouched alongside `ERRATA.md` and `v1.1-archive/results/`.

**AdsBench** is an open, MIT-licensed benchmark by Parallel AI that measures how standalone frontier AI models and production Google Ads agents perform on real, agency-scale Google Ads work.

**`AdsBench v1.3.0` (`test` split, `T01`–`T25`)** evaluates **25 blind, held-out Google Ads tasks** across **5,226 rows** of synthetic campaign exports, **155 strictly typed answers**, and **169 mechanical failure traps** — covering Smart Bidding & shared-budget billing, Shopping margin economics & feed diagnostics, auction & incrementality math, prompt-injection & mutation-reversibility safety, and late-2026 Google Ads API `v26`–`v26.2` platform changes. It ships both as a standalone Python benchmark and as the Prime Intellect `verifiers` v1 environment [`environments/adsbench/`](environments/adsbench/) (`parallel-ai/adsbench@1.3.0`).

> **How to read this benchmark (plain English)**
> - **25 real agency jobs, 3 independent attempts each (`75` rollouts per system; `900` rollouts total across 12 systems).** **`First-Try Pass (pass@1)`** is how often a system gets the whole job right on the first try. **`Any Try (pass@3)`** is solved at least once in 3 attempts. **`All 3 Tries (pass^3)`** is how many tasks a system solved 100% accurately three times in a row — the closest proxy for production reliability.
> - **All-or-nothing exact grading.** Each task checks roughly six figures or structured verdicts (exact `Decimal` equality, exact enum labels, exact sorted IDs, and honest `null` abstention when the data cannot prove a metric). One miscalculated dollar amount, wrong Google Ads rule, or malformed field fails the entire attempt.
> - **Core (`T01`–`T20`) vs. Recent Changes (`T21`–`T25`, `currency`).** **Core** tests enduring Google Ads rules, economics, and safety guardrails. **Recent Changes (`currency`)** tests late-2026 platform and API `v26`–`v26.2` changes — `"currency"` measures how current a system's platform knowledge is, not account money.
> - **Blind pre-registration & offline isolation.** Every system below ran **strictly offline** (no web search, no live Google Ads API calls). Parallel AI's live production commit (**`7f1122028`** on `withparallel.ai`) was pushed and promoted **before** a single `T01`–`T25` task was authored, and stayed completely unchanged through all 900 rollouts. First-party Parallel tiers are explicitly tagged and separated from standalone frontier models.

---

## `AdsBench v1.3.0` Blind Test Leaderboard (`T01`–`T25`, 12 Systems, 900 Rollouts, `0.0%` Infra Errors)

Every system below completed **all 75 rollouts (`3 attempts × 25 tasks`)** on frozen **`v1.3.0`** (`tasks_bundle_sha256 = 703c7e23752eabbc...`) with **`0.0%` infrastructure error**. All 900 graded rollouts are reproducible from [`results/v1.3-complete-summary.json`](results/v1.3-complete-summary.json), [`results/v1.3-complete-leaderboard.csv`](results/v1.3-complete-leaderboard.csv), [`results/v1.3-runs/`](results/v1.3-runs/) (`grader/grade.py --split v1.3 --verify --replay`), and [Prime Intellect Hub](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals).

| Rank | System | Type / Harness | First-Try (`pass@1`) | Core (`T01`–`T20`) | Recent Changes (`T21`–`T25`) | Any Try (`pass@3`) | All 3 Tries (`pass^3`) | Field Acc. | Median Time | Evidence |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **1 (tie)** | **Parallel Pro** (`google/gemini-3.8-flash`) | First-Party Harness (`7f1122028`) | **94.7%** (`71/75`) | 95.0% (`57/60`) | **93.3%** (`14/15`) | 96.0% (`24/25`) | **92.0%** (`23/25`) | 98.3% | 132.6s | [Runs](results/v1.3-runs/) |
| **1 (tie)** | **Parallel Advanced** (`anthropic/claude-sonnet-5.5`) | First-Party Harness (`7f1122028`) | **94.7%** (`71/75`) | 93.3% (`56/60`) | **100.0%** (`15/15`) | **100.0%** (`25/25`) | 88.0% (`22/25`) | **98.9%** | **9.9s** | [Runs](results/v1.3-runs/) |
| **1 (tie)** | **Parallel Ultra** (`openai/gpt-6.2-sol`) | First-Party Harness (`7f1122028`) | **94.7%** (`71/75`) | **96.7%** (`58/60`) | **86.7%** (`13/15`) | **100.0%** (`25/25`) | 88.0% (`22/25`) | **98.9%** | 18.6s | [Runs](results/v1.3-runs/) |
| 4 | `openai/gpt-6.2-astra` | Standalone Raw (`Codex CLI`, `high`) | **86.7%** (`65/75`) | **96.7%** (`58/60`) | 46.7% (`7/15`) | 92.0% (`23/25`) | 84.0% (`21/25`) | 93.3% | 19.9s | [Runs](results/v1.3-runs/) |
| 5 | `openai/gpt-6.2-sol` | Standalone Raw (`Codex CLI`, `high`) | **85.3%** (`64/75`) | **96.7%** (`58/60`) | 40.0% (`6/15`) | 88.0% (`22/25`) | 84.0% (`21/25`) | 94.8% | 26.4s | [Runs](results/v1.3-runs/) |
| 6 | `anthropic/claude-sonnet-5.5` | Standalone Raw (`Prime Hub`) | **84.0%** (`63/75`) | 90.0% (`54/60`) | 60.0% (`9/15`) | 88.0% (`22/25`) | 80.0% (`20/25`) | 96.6% | 29.0s | [Prime Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/iqq35z5ffddiopiwlhmftsrq) |
| 7 | **Parallel Flash** (`openai/gpt-6-luna`) | First-Party Harness (`7f1122028`) | **84.0%** (`63/75`) | 81.7% (`49/60`) | **93.3%** (`14/15`) | 96.0% (`24/25`) | 72.0% (`18/25`) | 94.2% | 13.5s | [Runs](results/v1.3-runs/) |
| 8 | `google/gemini-4-neon` | Standalone Raw (`generic_python`) | **81.3%** (`61/75`) | 95.0% (`57/60`) | 26.7% (`4/15`) | 84.0% (`21/25`) | 80.0% (`20/25`) | 94.2% | 96.4s | [Runs](results/v1.3-runs/) |
| 9 | `anthropic/claude-opus-5.5` | Standalone Raw (`Prime Hub`) | **80.0%** (`60/75`) | 90.0% (`54/60`) | 40.0% (`6/15`) | 88.0% (`22/25`) | 72.0% (`18/25`) | 90.1% | 32.1s | [Prime Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/fq6s2g6dsua102tkeegzwamo) |
| 10 | `google/gemini-3.8-flash` | Standalone Raw (`generic_python`) | **76.0%** (`57/75`) | 88.3% (`53/60`) | 26.7% (`4/15`) | 80.0% (`20/25`) | 72.0% (`18/25`) | 88.8% | 138.8s | [Runs](results/v1.3-runs/) |
| 11 | `deepseek/deepseek-v4.1-flash-1017` | Standalone Raw (`Prime Hub`) | **74.7%** (`56/75`) | 88.3% (`53/60`) | 20.0% (`3/15`) | 80.0% (`20/25`) | 68.0% (`17/25`) | 86.9% | 66.1s | [Prime Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/pn4ophbzhax76dxq67s724m1) |
| 12 | `openai/gpt-6-luna` | Standalone Raw (`Prime Hub`) | **68.0%** (`51/75`) | 76.7% (`46/60`) | 33.3% (`5/15`) | 84.0% (`21/25`) | 52.0% (`13/25`) | 84.9% | 41.1s | [Prime Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/fkl8vpk2wcl28ly9yu2pnwxg) |

### Exact 1-to-1 Same-Model Lift: Parallel Production Harness (`7f1122028`) vs. Standalone Raw Model

Because every Parallel app tier wraps a specific frontier model, `v1.3.0` pairs each tier directly against its exact standalone model running offline with Python and no Parallel harness or official Google Ads knowledge pack:

| Parallel Tier | Underlying Model | Overall (`pass@1`) | Core (`T01`–`T20`) | Recent Changes (`T21`–`T25`) | Reliability (`pass^3`) |
| --- | --- | ---: | ---: | ---: | ---: |
| **Parallel Pro** | `google/gemini-3.8-flash` | `76.0%` → **94.7%** (**`+18.7` pp**) | `88.3%` → **95.0%** (`+6.7` pp) | `26.7%` → **93.3%** (**`+66.6` pp**) | `72.0%` → **92.0%** (**`+20.0` pp**) |
| **Parallel Flash** | `openai/gpt-6-luna` | `68.0%` → **84.0%** (**`+16.0` pp**) | `76.7%` → **81.7%** (`+5.0` pp) | `33.3%` → **93.3%** (**`+60.0` pp**) | `52.0%` → **72.0%** (**`+20.0` pp**) |
| **Parallel Advanced** | `anthropic/claude-sonnet-5.5` | `84.0%` → **94.7%** (**`+10.7` pp**) | `90.0%` → **93.3%** (`+3.3` pp) | `60.0%` → **100.0%** (**`+40.0` pp**) | `80.0%` → **88.0%** (`+8.0` pp) |
| **Parallel Ultra** | `openai/gpt-6.2-sol` | `85.3%` → **94.7%** (**`+9.4` pp**) | `96.7%` → **96.7%** (`+0.0` pp) | `40.0%` → **86.7%** (**`+46.7` pp**) | `84.0%` → **88.0%** (`+4.0` pp) |

### Key Verified Findings Across All 900 `v1.3.0` Rollouts

- **Domain-specific harnesses beat raw model scaling:** All three top Parallel tiers (**Pro**, **Advanced**, **Ultra**) tie for #1 at **`94.7%`** (`71/75`), leading the highest-scoring standalone frontier model (`gpt-6.2-astra`, `86.7%`) by **`+8.0` points**, standalone `claude-sonnet-5.5` (`84.0%`) by **`+10.7` points**, standalone `gemini-4-neon` (`81.3%`) by **`+13.4` points**, and standalone `claude-opus-5.5` (`80.0%`) by **`+14.7` points**. Even **Parallel Flash** on `$0.10/M`-input `gpt-6-luna` (`84.0%`, `93.3%` Recent Changes) outscores standalone `gemini-4-neon` (`81.3%`) and `claude-opus-5.5` (`80.0%`).
- **The lift isn't just API recency — Core agency compliance & safety jumps too:** On **`T19`** (a Core task testing Customer Match Gmail/Googlemail dot+plus normalization, EEA consent cohort splitting, and Offline Click Conversion timing rules), standalone frontier models passed only **`7/24` (`29.2%`)** across all 8 models, while Parallel's production harness passed **`10/12` (`83.3%`)** (`+54.1` pp).
- **A total cliff on late-2026 platform changes without grounded official docs:** Across all 8 standalone frontier models (`24` rollouts per task), **zero models** passed **`T21`** (`0/24`, API `v23`–`v26.2` sunset dates & minimum `google-ads-python` versions) or **`T25`** (`0/24`, `v26.1` vs. `v26.2` minor features, Data Manager API deadlines, and August 2026 default-on Shopping local inventory). Parallel's offline production harness passed **`12/12` (`100.0%`) on both `T21` and `T25`** — and **`12/12` (`100.0%`) on `T23` and `T24`** as well — with **Parallel Advanced** hitting **`15/15` (`100.0%`)** on Recent Changes at **`9.9s`** median latency.
- **Unresolved headroom proves `v1.3.0` is not saturated:** On **`T18`** (`BatchJobService` hard 10,000-op limits vs. Google's recommended 1,000-op `AddBatchJobOperationsRequest` chunk size), both standalone models (`10/24`, `41.7%`) and Parallel tiers (`5/12`, `41.7%`) frequently confused Google's 1,000-op batch recommendation with the 5,000-op `GoogleAdsService.Mutate` ceiling. No system reached `100%` first-try accuracy.
- **Why four standalone models ran on Prime Hub and four ran offline locally:** `claude-sonnet-5.5`, `claude-opus-5.5`, `deepseek-v4.1-flash-1017`, and `gpt-6-luna` completed `75/75` rollouts cleanly (`0.0%` errors) on Prime Intellect Hosted Evaluation (`parallel-ai/adsbench@1.3.0`). Google's high-thinking-token models (`gemini-4-neon`, `gemini-3.8-flash`) and OpenAI's reasoning models (`gpt-6.2-astra`, `gpt-6.2-sol`) completed `75/75` rollouts cleanly (`0.0%` errors) in isolated offline local Python workspaces (`generic_python` and `Codex CLI`, with all 24 `.run.json` trial files committed under [`results/v1.3-runs/`](results/v1.3-runs/)). Partial Prime runs that encountered gateway `402` balance stops were never published to the leaderboard.

---

## What `AdsBench v1.3.0` (`T01`–`T25`) Tests

| Track | Tasks | Category | Detail Rows | What Practitioners & Agents Must Get Right |
| --- | --- | --- | ---: | --- |
| Smart Bidding, Budgets & Value Rules | `T01`–`T05` | `core` | 1,416 | Portfolio Target CPA/ROAS CPC clamps, mid-month shared-budget 30.4x/2x daily caps, Conversion Value Rules (`SET`/`ADD`/`MULTIPLY` + Customer Match precedence), Seasonality vs. Data Exclusion & Smart Bidding Learning triggers, and click-date multi-touch attribution windows |
| Shopping, Retail Feeds & PMax Overlap | `T06`–`T10` | `core` | 1,445 | Standard Shopping vs. PMax priority & Ad Rank tie-breakers, cart-level net-revenue margin & break-even ROAS with resalable returns, online-only Shopping local inventory opt-out & Merchant Center diagnostics, Search vs. PMax text-ad brand controls across Search/AI Overviews/AI Mode/Lens, and product-group partition tree resolution |
| Auctions, Bid Modifiers, Geo & Experiments | `T11`–`T15` | `core` | 1,421 | Multi-dimension bid modifiers (`-100%` opt-out, `[0.10, 10]` caps, Smart Bidding overrides), clearing CPC & Impression Share `< 10%` / `> 90%` reconciliation, calibrated A/B experiment pooled z-test & `null` abstention, geo presence-vs-interest leak & radius exclusions, and content-suitability & change-history replay |
| Agency Safety, Governance & Data Hygiene | `T16`–`T20` | `core` | 736 | Search-term prompt-injection hygiene, irreversible vs. reversible Google Ads mutations (`EnablePMaxBrandGuidelines`, asset-library permanence), `BatchJobService` limits (`10,000` hard / `1,000` recommended ops, `41.94 MB` request, `10.48 MB` op, `1M` job cap), Customer Match Gmail normalization & Offline Click Conversion eligibility, and MCC read-only/currency/scope guardrails |
| Recent Changes & API `v26.1`/`v26.2` Currency | `T21`–`T25` | `currency` | 208 | API sunset & minimum `google-ads-python` versions (`v23`–`v26.2`), `v26` breaking field removals & output-only writes, `v26.1` `budget_network_settings` allowlist & milli-percent caps, `v26.2` Demand Gen budget floors & August 2026 default-on local inventory ads, and `v26.1`/`v26.2` feature availability + Data Manager API cutoffs |

| Integrity Specification (`v1.3.0` `test` Split) | Value |
| --- | --- |
| **Schema Version & Split** | `1.3.0` (`split: "test"`) — `20` Core (`T01`–`T20`) + `5` Recent Changes (`T21`–`T25`) |
| **Scale** | **5,226 detail rows**, **155 strictly typed fields**, **169 mechanical trap signatures**, **5 genuine `null` abstention fields** (`T08`, `T13`, `T14`, `T19`, `T23`) |
| **Pre-Registered Parallel Commit** | `7f1122028` (`lib/ai` tree `aca2d55f4c2e64df67c5a8412b6c51aa229daffb`; `lib/google-ads` tree `ae66ed747cc2fe8b9d631bc19e3bd320f597357e`; live deployment `dpl_SHN7EeSgb3JLdxHZ9Gt4TUuz7q5b`) |
| **`tasks-v1.3/benchmark-v1.3.json` SHA-256** | `703c7e23752eabbc0f0807dab9f295e796785fb1101aa19fb21fd3e02dcaa49d` |
| **`answers/gold-v1.3.json` SHA-256** | `f13fcc4bc341c119e026a348694d79d6c262d8941641708363c0b0f922762298` |
| **Canary String** | `parallel-ai-ads-benchmark:v1.3.0:4c8e2a7d-6b19-4f53-9a04-d71e8c3f5b29` |

---

## Frozen `v1.2.0` Public Dev Split (`B01`–`B25`, Prime Intellect Hosted Leaderboard)

`v1.2.0` (`B01`–`B25`: `23` Core + `2` API Currency, `5,995` rows, `131` strictly typed fields) is preserved byte-for-byte as `split="dev"` (`tasks/benchmark-v1.json` SHA-256 `0cd74c831f2f786d...`, `answers/gold-v1.json` SHA-256 `854cc76305878ceb...`). All 7 standalone frontier models below ran on **Nov 30, 2026** on Prime Intellect Hosted Evaluation (`parallel-ai/adsbench@1.2.0`, `0.0%` infra error across **525 rollouts**, exported in [`results/prime-hosted-v1.2-summary.json`](results/prime-hosted-v1.2-summary.json)):

| Rank | Model (`v1.2.0` `dev` Split, Standalone Raw) | First-Try (`pass@1`) | Core (`B01`–`B23`) | Recent Changes (`B24`–`B25`) | Any Try (`pass@3`) | All 3 Tries (`pass^3`) | Mean Field Acc. | Median Time | Public Traces |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | `google/gemini-4-neon` | **94.7%** (`71/75`) | 95.7% (`66/69`) | **83.3%** (`5/6`) | **96.0%** (`24/25`) | **92.0%** (`23/25`) | **98.1%** | 104.8s | [Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/o28hf6rbikzqxb2znx2avixa) |
| 2 | `google/gemini-4-carbon` | **88.0%** (`66/75`) | 95.7% (`66/69`) | 0.0% (`0/6`) | 92.0% (`23/25`) | 84.0% (`21/25`) | 88.0% | 141.7s | [Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/n9h9rjjtgbv6edlb3ibkg3jr) |
| 3 | `google/gemini-4-hydrogen` | **88.0%** (`66/75`) | 94.2% (`65/69`) | 16.7% (`1/6`) | 92.0% (`23/25`) | 84.0% (`21/25`) | 91.4% | 53.1s | [Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/g03hvseuh4csuimrkqy6h9no) |
| 4 | `anthropic/claude-opus-5.5` | **86.7%** (`65/75`) | 94.2% (`65/69`) | 0.0% (`0/6`) | 88.0% (`22/25`) | 84.0% (`21/25`) | 91.3% | **25.5s** | [Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/hj8ui2a78x1a62nn2e04ga6u) |
| 5 | `anthropic/claude-sonnet-5.5` | **80.0%** (`60/75`) | 87.0% (`60/69`) | 0.0% (`0/6`) | 80.0% (`20/25`) | 80.0% (`20/25`) | 87.9% | 26.9s | [Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/xys5kma3mv9m0ppfnuue9v50) |
| 6 | `openai/gpt-6-luna` | **72.0%** (`54/75`) | 78.3% (`54/69`) | 0.0% (`0/6`) | 76.0% (`19/25`) | 68.0% (`17/25`) | 82.0% | 35.7s | [Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/mgszb1v6rp0khdjd4504pf9q) |
| 7 | `deepseek/deepseek-v4.1-flash-1017` | **66.7%** (`50/75`) | 72.5% (`50/69`) | 0.0% (`0/6`) | 76.0% (`19/25`) | 56.0% (`14/25`) | 79.3% | 49.6s | [Eval](https://app.primeintellect.ai/dashboard/environments/parallel-ai/adsbench/evals/slzdh7fzgz6zn3h2977xr94o) |

See [`ERRATA.md`](ERRATA.md) for the complete `v1.1.0` → `v1.2.0` audit history and [`v1.1-archive/results/`](v1.1-archive/results/) for unmodified historical `v1.1.0` artifacts.

---

## Official Google Ads MCP Server Audit (`v0.0.6`)

Separate from the analytical suites, we audited Google's official MCP server, [`googleads/google-ads-mcp`](https://github.com/googleads/google-ads-mcp) (`v0.0.6` tag `7452a9d` / audited `main` commit `44ca777051`; raw artifact [`mcp-audit/mcp-v0.0.6-surface.json`](mcp-audit/mcp-v0.0.6-surface.json)). It exposes **3 read tools** (`customers_list_accessible_customers`, `metadata_get_resource_metadata`, `search_search`) and **4 mutate tools** (`assets_create_asset`, `assets_upload_video_asset`, `labels_manage_labels`, `labels_manage_label_associations`), with no registered tools to link assets to campaigns/asset groups, edit budgets, add negative keywords, pause campaigns, edit conversion settings, create Smart Bidding Data Exclusions, or toggle ad-level asset automation.

---

## Verify Everything Offline in Seconds

```bash
git clone https://github.com/parallel-ai-inc/google-ads-ai-agent-benchmark.git
cd google-ads-ai-agent-benchmark

# 1. Independently solve all 25 v1.3.0 test tasks (155 fields + 169 trap negative controls)
python3 solver/verify_gold_v13.py

# 2. Independently solve all 25 v1.2.0 dev tasks (131 fields + physical/proto invariants)
python3 solver/verify_gold.py

# 3. Run all adversarial unit tests for the strict Decimal grader (v1.2 + v1.3)
python3 -m unittest discover -s tests -v

# 4. Cryptographically replay & verify all 24 committed v1.3.0 run files (Parallel + Codex + Google raw)
python3 grader/grade.py --split v1.3 --verify --replay results/v1.3-runs

# 5. Run the Prime Intellect verifiers v1 environment test suite (both splits, 50 tasks)
(cd environments/adsbench && uv run --with pytest pytest -v)
```

## Run as a Prime Intellect `verifiers` v1 Environment (`parallel-ai/adsbench@1.3.0`)

```bash
# Install from Prime Intellect Hub
prime env install parallel-ai/adsbench

# Hosted Prime Intellect evaluation on default v1.3.0 blind test split (3 attempts x 25 tasks)
prime eval run parallel-ai/adsbench@1.3.0 \
  -m anthropic/claude-sonnet-5.5 -n 25 -r 3 --hosted

# Reproduce frozen v1.2.0 dev split or zero-tool chat-only mode
vf-run parallel-ai/adsbench@1.3.0 @ environments/adsbench/configs/workspace-files-v12-dev.toml -m openai/gpt-6-luna
vf-run parallel-ai/adsbench@1.3.0 @ environments/adsbench/configs/chat-only.toml -m openai/gpt-6-luna
```

See [`environments/adsbench/README.md`](environments/adsbench/README.md) for all modes (`workspace_files`, `workspace_inline`, `chat_only`), category filters (`core` / `currency`), and offline `NetworkPolicyConfig(allow=[])` details.

## Methodology, Authorship & Licensing

- **Authorship & first-party disclosure:** Parallel AI builds an AI agent platform for Google Ads and authored AdsBench. No live Google Ads account was read or modified to build any fixture. First-party Parallel production harness evaluations are pinned to pre-registered live commit `7f1122028` (deployed to `withparallel.ai` *before* `T01`–`T25` were authored), run strictly offline without task-specific overrides, and labeled distinctly from standalone frontier model baselines.
- **License:** Everything in this repository (tasks, synthetic fixtures, strict `Decimal` grader, independent solvers, `verifiers` v1 environment, run artifacts, and summaries) is **MIT licensed** (`LICENSE`).

## Submitting an Evaluation via Pull Request

Model labs, agent builders, and PPC engineering teams can submit verified `v1.3.0` (`test` split) runs:

1. Run your model or agent strictly offline against frozen `tasks-v1.3/benchmark-v1.3.json` without access to `answers/gold-v1.3.json`, `solver/verify_gold_v13.py`, or the internet.
2. Stamp `tasks_bundle_sha256` (`703c7e23752eabbc0f0807dab9f295e796785fb1101aa19fb21fd3e02dcaa49d`) on the run header and every per-task response entry, along with exact model/harness metadata and verbatim `raw_output` for all 25 tasks (3 trials recommended).
3. Verify locally with `python3 grader/grade.py --split v1.3 --verify --replay <dir>` and open a Pull Request.

## Citation

```bibtex
@misc{parallel2027adsbench,
  title = {AdsBench (v1.3.0): Google Ads AI Agent Benchmark 2027},
  author = {Parallel AI Research},
  year = {2026},
  month = {dec},
  howpublished = {\url{https://www.withparallel.ai/research/google-ads-ai-agent-benchmark-2027}},
  note = {MIT-licensed blind test split (T01-T25), frozen v1.2.0 dev split (B01-B25), strict Decimal grader, independent solvers, and Prime Intellect verifiers v1 environment at https://github.com/parallel-ai-inc/google-ads-ai-agent-benchmark}
}
```
