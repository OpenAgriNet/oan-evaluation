# Judge-group audit — 30 November 2026

**December 1 update:** five FFS scenarios add 42 rows and five groups. The current
fixture has 569 rows, 213 sessions and 308 groups. The audit below describes the
original 527-row revision; new cases are in [the FFS guide](FFS_VOICE_PROD_20261126.md).

Reviewed all **527 English fixture rows, 208 inference sessions and 263 original
judge groups**, including the 84 farmer profiles and group tool/skill metadata.
The revised fixture has **303 use-case groups**. All question text, translations,
question IDs and conversation IDs are unchanged.

The main finding was inconsistent scoring granularity. The first five long chats
already separated mandi, weather and other topics. Several short and mined
conversations still put unrelated requests into one score. The user selected
separate scores per use case while retaining conversation history.

## What changed

**31 original groups were split, adding 40 scoring units.** Every group now has a
neutral ID `jg-<first question_id>`, an explicit list of `question_ids`, a readable
`label`, and `previous_group` for historical interpretation.

| Original groups | Correction |
|---|---|
| `901`–`905` PM-KISAN / PMFBY grievance groups | Separate filing requests from subsequent grievance-status requests; keep each request's OTP/details with it |
| `1001` | AIF loan status, weather interruption, AIF grievance status |
| `1003`, `1015` | KHC registration versus later status; `1015` weather is separate |
| `1006`, `2184` | Seed catalogue versus dealer search |
| `1007` | Separate Amul, NDKSP and SMAM information requests |
| `1008` | Weather using farm location, crop records, profile-based eligibility |
| `1009` | Refusal without AgriStack consent versus general irrigation advice |
| `3013` | PMFBY coverage, KCC documents, mandi comparison, PM-KISAN release date, seed certification |
| `3014`, `3015` | Mandi arithmetic versus PM-KISAN annual support |
| `3026`, `3039` | Scheme information versus mandi/weather detours; returns to a topic stay together |
| `2170`, `2188` | Account status, complaint-filing request and (for `2188`) complaint status |
| `2180`, `2187` | Registry/soil evidence versus a subsequent fertilizer recommendation |
| `2190`, `2191` | Advice versus video; forecast versus a sowing decision based on it |
| `2192` | Scheme discussion versus closing |
| `4002` | Fertilizer dose advice versus FFS purchase |

See [judge_group_review.csv](judge_group_review.csv) for all 303 groups, including
retained groups, old IDs, exact membership and review notes. Boundaries are explicit
in [judge_plan.py](judge_plan.py); no new keyword-based grouping is performed.

## Metadata and evidence fixes

- `1009` previously listed protected AgriStack tools among coverage goals despite
  explicitly withholding consent. Its refusal group now expects no protected call.
- `1030`/`1031` listed broad skill-owned tools, including image analysis although no
  image was supplied. Coverage is narrowed to the advisory request.
- `1032` no longer includes complaint-registration tools for a status-only request.
- `2178` and `2183` no longer expect recommendations/dealer searches when only a
  registry or crop-group listing was requested.
- `3013`/`3014`/`3015`/`3020` retained old synthetic mandi prices, arithmetic or dates
  despite using different/live returned evidence. Those fixed targets are removed.
  References now require arithmetic over the actual returned prices and run date.
- The transformer previously passed only other groups' question/answer text as
  context. It now includes their tool results too, so later advice can be judged
  against an earlier soil report. Those calls remain context-only, outside the
  scored group's call list, and share the evidence-trimming budget.
- Farmer profile `2192` had folded the explicit closing request into a fact. It is
  restored as a planned message so the closing group is actually exercised.
- Judge JSON and CSV now expose `judge_group` and `inference_session` explicitly.
  The old `session_id` result field is retained for evaluator compatibility.

## Verification

- Every fixture question belongs to exactly one group; no group crosses inference
  sessions; metadata and CSV membership agree.
- Every new group has a planned request or is a single-question conversation.
- All 26 saved `cb6` judge-input files (two variants × 13 languages, 6,838 rows)
  were checked. Their scored messages and scored tool calls followed the **old**
  grouping correctly. The mixed scores came from mixed group definitions, not
  accidental cross-group assignment by the exporter.
- Offline tests cover interrupted topics, generated replies, context-only tool
  evidence, chronology, stale metadata, shared evidence budgets and CSV identity.
  All 17 focused tests pass.
- Re-exported one historical English pass offline: all 545 actual turns were
  assigned exactly once to 302 groups. The only absent group is `jg-2192-3`, whose
  closing message was not sent in that historical run. The revised profile sends it.
- Saved results remain unchanged. New scores require a fresh transform and judge
  run; no live model evaluation was started for this change.

## Remaining fixture limitations

- `2185` starts with one conditional goal: check insurance and file a grievance if
  needed. It remains one coherent claim-resolution group. It is not a pure metric
  for only one tool; separating the first compound question would require changing
  the fixture or judging the same answer twice.
- `1032` says “same mobile” without supplying a mobile in its isolated profile.
  `2188` supplies a mobile instead of the PM-KISAN registration number. Metadata
  now permits honest clarification; these cannot require a successful lookup.
- `2181` names Pune but supplies Kochi coordinates, alongside the unsupported
  tapioca seed request. Preserve this as conflicting input, not a gold location.
- Goal-driven simulation may finish a workflow before sending an interruption
  that the original fixed script placed mid-authentication. It tests topic return,
  but does not guarantee an interruption at an exact pending-OTP instant.
- `2130` asks whether this is the right time to sow; weather and agronomic advice
  can both be reasonable. Coverage tools are conditional goals, not an exclusive
  required sequence.
- This audit reviewed grouping and metadata against the supplied questions. It did
  not revalidate every policy fact against current official sources, manually
  assess all translations, or replay voice audio/caller timing.

Thursday's FFS cases were added on December 1; see
[FFS_VOICE_PROD_20261126.md](FFS_VOICE_PROD_20261126.md).
