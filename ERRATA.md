# Errata and Release History (`v1.1.0` -> `v1.2.0`)

**Dated Audit:** November 30, 2026

On November 30, 2026, Parallel AI conducted an independent multi-model technical, domain, and statistical audit of the published `v1.1.0` benchmark (`git tag v1.1.0`, commit `fdf9fc6de8d313ac46d60ff9c4540441a3147f58`, `tasks_bundle_sha256 = ba4ac86b1b7ded059d75913c30d64451cd5d0a74a54e0565c47a3dc4bd552d1f`).

Rather than silently editing published `v1.1.0` files, we preserve `v1.1.0` permanently at Git tag `v1.1.0` (with its unmodified run files, graded reports, and summary archived under [`v1.1-archive/results/`](v1.1-archive/results/), including [`v1.1-archive/results/summary.json`](v1.1-archive/results/summary.json)), record every verified defect below, and publish corrected tasks, fixtures, grader, independent 25-task verification, and the Prime Intellect `verifiers` v1 `adsbench` environment in **`v1.2.0`**.

---

## Verified `v1.1.0` Errata (Fixed in `v1.2.0`)

### 1. `B24` wire-schema nesting defect (`REQ-07`) and date/citation slips
- **What was wrong in `v1.1.0`:** `tasks/files/B24/v26-creation-requests.json` placed `localServicesPmaxCampaignSettings` directly under `campaign` instead of nested under `campaign.pmaxCampaignSettings.localServicesPmaxCampaignSettings` (per Google Ads API `v26/resources/campaign.proto`). Under strict wire validation, `REQ-07` also required correction (`["REQ-02", "REQ-04", "REQ-05", "REQ-06", "REQ-07", "REQ-08"]`), meaning a wire-accurate answer failed `v1.1.0` gold and `Gemini 4 Neon` Chat-only (`25/25`) dropped to `24/25` under literal grading (equal to `GPT-6.2 Astra` at `24/25`, with all 10 archived runs failing `B24`).
- **Additional `v1.1.0` slips:** Google's August 13, 2026 announcement specifies **"late September 2026"** rather than a specific calendar day at month-end for removing Search `CampaignCriterion.language` creates/updates, and the `v1.1.0` README speculated on why `GPT-6.2 Astra` flagged `REQ-07` without archived reasoning traces.
- **Fixed in `v1.2.0`:** Moved `localServicesPmaxCampaignSettings` inside `campaign.pmaxCampaignSettings` on `REQ-05`, `REQ-06`, and `REQ-07`, stringified `listingId` (`int64` proto3 JSON), explicitly labeled the outer JSON as a pre-flight proposal wrapper, updated the timing phrasing and canonical Google developer blog URL, removed unverified reasoning attributions, and tagged `B24` and `B25` under a separate **`currency`** category.

### 2. `B09` inconsistent synthetic export physics
- **What was wrong in `v1.1.0`:** `search-terms-report.csv` and `search-keyword-report.csv` were generated independently rather than from a single event ledger. As a result, 37 joined parent keywords showed lower cost than the sum of their visible child search terms (e.g., `[commercial oak flooring]` at `$81.55` vs. `$434.64` across 3 visible child terms), `Total: Account` differed between the two files (`$39,349.83` vs. `$90,242.86`), every search term row carried `"Broad match"` regardless of observed match relationship or AI Max origin, and 33 rows repeated identical displayed dimensions.
- **Fixed in `v1.2.0`:** Regenerated `B09` from a single ledger with zero duplicate displayed rows, accurate Search-terms `Match type` values (`AI Max` per Help 16470459 and `Exact match` / `Phrase match` / `Broad match` per Help 2472708), strict `parent_cost > sum(visible_child_cost)` directly verifiable in the exported CSVs (plus `parent_interactions > sum(visible_child_interactions)` enforced in the generator ledger; the Search terms export omits an Interactions column, matching Google Ads UI), and identical `Total: Account` cost (`$83,728.75`) across both CSVs.

### 3. `B15` exceeded Google Ads API's hard 14-day `BiddingDataExclusion` limit
- **What was wrong in `v1.1.0`:** `B15` asked for a single Smart Bidding Data Exclusion spanning `2026-10-16` through `2026-10-31` (16 calendar days), whereas Google Ads API `v26/resources/bidding_data_exclusion.proto` caps any single `BiddingDataExclusion` interval `[start_date_time, end_date_time)` to `(0, 14 days]`.
- **Fixed in `v1.2.0`:** Clearly separated the 16-day impacted click-date window (`impacted_click_window_start_date` / `impacted_click_window_end_date`) and added `minimum_google_ads_exclusions_required` (`2`, enforcing Google Ads API v26's 14-day cap; total scored fields `130` -> `131`).

### 4. `B07` `T14` undocumented query-side period assumption and unverified product attribution
- **What was wrong in `v1.1.0`:** `T14` (`"u.s. plumber grant"` vs. broad negative `"us grant"`) assumed Google Ads deletes internal periods inside user search terms. Google Ads Help 2453972 documents ignoring periods added to *negative keywords* (example: `"Fifth Ave."` vs. `"Fifth Ave"`), not deleting periods inside user search queries. Four of the 28 `v1.1.0` failures depended solely on `T14`, and the `v1.1.0` README characterized `google-ads-skills`'s period splitting as defective without live serving evidence.
- **Fixed in `v1.2.0`:** Replaced `T14`/`T15` and negative `"us grant"` with Google Help 2453972's documented keyword-side trailing-period rule (negative phrase `"fifth ave."` matching unpunctuated queries `"fifth ave plumber emergency"` and `"fifth ave emergency plumber"`), noted misspelling coverage, and withdrew the unverified product-defect attribution.

### 5. Prompt, fixture, grader, runner, and verifier hardening (`B02`, `B04`, `B06`, `B21`, `B23`, `B25`)
- **What was wrong in `v1.1.0`:**
  - `B02` omitted Google's `"monthly spending limit"` wording alongside `"monthly charging limit"`.
  - `B04` did not explicitly clarify that newly proposed `budget_id`s are distinct from current budgets.
  - `B06` mixed `"row"` and `"unique queries"` where 3 exact query texts appeared twice under distinct `query_id`s (`6` rows vs. `3` texts).
  - `B21` included a synthetic top-level `queryWindow` key absent from `SearchGoogleAdsResponse`.
  - `B23` did not explicitly state that Search Partners / Display were disabled and did not state its `±0.05` percentage-point tolerance in the prompt or README.
  - `B25` omitted explicit ad creation dates (`created_date`) and could leave retroactivity ambiguous; an internal draft initially placed `v25.2` ads on `2026-09-15` (before `v25.2`'s September 23, 2026 release) and was corrected to `2026-10-08` prior to `v1.2.0` release. Note also that under `B25`, a conservative `review` verdict on `DG-06` is treated as a miss only because `change_history_complete: true` and `later_automation_overrides: []` establish no post-creation opt-in under the `v25.2` default.
  - `grader/grade.py` accepted off-grid numeric submissions (e.g., `29363.364` passed against `29363.36`), crashed or hung on extreme exponents (`1e30`, `1e1000000`, `1e999999999`), accepted space-padded exact strings, allowed hidden `1e-12` tolerance slack, did not enforce `ordered: true` on 8 sorted array fields, did not check per-response `tasks_bundle_sha256` under `--verify`, overwrote repeated trials keyed by `(model_id, condition)`, and did not distinguish direct trap-signature matches (`11` of `26`) from track/type heuristic fallbacks (`15` of `26`).
  - `runner/run_eval.py` did not filter stale checkpoints by `tasks_bundle_sha256` during final assembly or verify the C3 skills checkout commit and read-only permissions.
  - `solver/verify_gold.py` only recomputed 5 of 130 gold fields independently.
- **Fixed in `v1.2.0`:** Clarified `B02`, `B04`, `B06`, `B23`, and `B25` prompts/fixtures; removed non-proto `queryWindow` from `B21`; tightened `grader/grade.py` (exact decimal grid, `abs(adjusted()) > 30` exponent guard preventing overflow/CPU hang, zero tolerance slack, exact string/enum matching, `ordered: true` across all sorted arrays, per-response `tasks_bundle_sha256` enforcement under `--verify`, order-invariant multi-trial paired aggregation, and explicit `failure_classification_source`); hardened `runner/run_eval.py`; and replaced `solver/verify_gold.py` with a complete 25-task / 131-field independent verification solver that reads all 40 fixture files dynamically before opening gold.

### 6. `v1.1.0` experimental, statistical, and documentation corrections
- **Single-trial noise & saturation:** The `v1.1.0` runs (stamped `2026-11-26 UTC`) used 1 trial per model/setup across 25 fixed tasks (`18/25` passed in every setup). Paired `C2 -> C3` Skills changes (`+1`, `0`, `0` across 3 models; 2 gains, 1 regression across 75 paired cells; exact McNemar `p = 1.0`) and `Sonnet` flips on `B07` and `B23` cannot support causal claims of a median uplift, a B23 fix, a B07 regression, or universal arithmetic elimination. On the 23 stable-rule tasks (accepting either `T14` reading), 5 of 10 runs were `23/23` — showing frontier saturation on single-turn analysis.
- **Latency & provenance corrections:** The `v1.1.0` README's `10.1x–28.2x` figure compared `Gemini 4 Neon` Chat-only against other models *with Python* (Chat-vs-Chat median ratio was `3.8x–6.4x`); worker counts varied (`5`, `2`, `4`, not uniformly `4`); only final outputs and truncated tool logs were archived (not full reasoning histories); `C1` tool restriction was enforced structurally only on Claude; and `googleads/google-ads-mcp` tag `v0.0.6` is commit `7452a9d` (Nov 2, 2026) while `44ca777051` is a later `main` commit (Nov 17, 2026).

---

## Historical `v1.1.0` Sensitivity Table

Recomputed from unmodified `v1.1.0` run artifacts archived at [`v1.1-archive/results/summary.json`](v1.1-archive/results/summary.json):

| System (`v1.1.0` single-trial archive, `2026-11-26 UTC`) | As originally scored | Literal `B24` (`REQ-07` invalid) | Core 23 only (excl. `B24`/`B25`, `T14` either way) |
| --- | :---: | :---: | :---: |
| Claude Opus 5.5 (Chat / Python / Skills) | 21 / 21 / 22 | 21 / 21 / 22 | 22 / 22 / 23 |
| Claude Sonnet 5.5 (Chat / Python / Skills) | 19 / 21 / 21 | 19 / 21 / 21 | 20 / 21 / 21 |
| GPT-6.2 Astra (Chat / Python / Skills) | 24 / 24 / 24 | 24 / 24 / 24 | 23 / 23 / 23 |
| Gemini 4 Neon (Chat only) | 25 | 24 | 23 |
