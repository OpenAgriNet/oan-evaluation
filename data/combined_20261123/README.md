# Combined 569-question benchmark

**569 question rows, 213 conversations, 13 languages, 308 use-case judge groups.**
The original 527 questions remain intact. The November 30 revision separated
use-case scores; December 1 adds 42 rows in five FFS conversations. Historical
`runs6` / `cb6` results used 263 groups and have not been rescored.

For installation, mock startup and the paired-run controller, see the
[branch setup guide](../../docs/bv-dev-v0.md).

## Find the questions

| `source` | Questions | Conversations | Coverage |
|---|---:|---:|---|
| `current-long` | 120 | 5 | Five 24-row conversations spanning several use cases |
| `current-short` | 53 | 17 | Focused capabilities, consent and interruptions |
| `mined` | 91 | 39 | Cases derived from production failures |
| `full` | 211 | 141 | Original benchmark sessions after removing overlap |
| `ffs` | 94 | 11 | Normal and difficult FFS purchase flows |

There are 124 single-row and 89 multi-row conversations. There is no difficulty column.

- [text.csv](text.csv): column A `session_id`; E `judge_group`; F `source`; I `question_english`.
- [groups.json](groups.json): each group's question IDs, readable label, tools, skills and expected behavior.
- [sim_specs.json](sim_specs.json): simulated-farmer profiles for the 89 multi-row conversations.
- [report.json](report.json): counts and provenance.
- [Audit findings](JUDGE_GROUP_AUDIT.md) and [every group's review](judge_group_review.csv).
- [New voice-derived FFS scenarios](FFS_VOICE_PROD_20261126.md): sessions `4007`–`4011`, mock profiles and expected behavior.

## Conversation IDs and judge IDs

`session_id` is the conversation boundary during inference. `judge_group` is the
scoring boundary afterward. It identifies the turns to send together to a judge;
the ID itself does not select a tool, model or rubric.

IDs are neutral and stable: `jg-<first question_id>`. Labels live separately in
`groups.json`. Inserting another group does not renumber existing groups.

| Conversation | Questions scored together | Judge group | Use case |
|---|---|---|---|
| `901` | `901-1` | `jg-901-1` | Mandi prices |
| `901` | `901-2` | `jg-901-2` | Weather |
| `901` | `901-8`, `901-9` | `jg-901-8` | PM-KISAN status, including OTP |
| `901` | `901-12`–`901-14` | `jg-901-12` | PM-KISAN complaint-filing request |
| `901` | `901-15`, `901-16` | `jg-901-15` | PM-KISAN complaint status |
| `3013` | `3013-3`, `3013-5`, `3013-9` | `jg-3013-3` | Mandi comparison resumed after interruptions |

Splitting scores does not clear the bot's history. Authentication, missing-detail
replies and confirmation stay with the request they support. A return to the same
use case belongs to its earlier group, even when another topic intervenes.

`transform_capability_sessions.py` reads the fixture's `judge_group` and assigns
generated replies through their `planned_question_id`. One judge row contains:

1. `conversation_history`: this group's scored questions and answers.
2. `tool_calls_evidence`: this group's own tool calls and results.
3. `earlier_context`: preceding/intervening turns and tool results, explicitly
   context only. This permits reuse of an earlier soil report or verified login.
   Turn numbers prohibit using later evidence to justify an earlier answer.
4. The product contract and the group's coverage goals / reviewed expectations.

In judge `data.json`, **`judge_group` and the compatibility field `session_id` both
contain the judge ID**; **`inference_session` contains the original conversation
ID**. Both identities survive CSV export. This older field naming explains why
past results had `session_id=901-mandi` rather than `901`.

## What the farmer sends

Use `--goal-driven`: `user_messages` are sent verbatim, in order; `facts` supply
answers when the bot asks for details. A generated reply such as `901-8.r1` stays
with the request `901-8`, hence group `jg-901-8`.

The 569 fixture rows are not a required API-call count. Prepared answer rows become
facts and generated clarification turns are added. Single-row conversations send
one question without simulated follow-ups. `--fixed-questions` is a separate,
literal-replay experiment. Inspect actual turns and errors, not just row count.

## Prerequisites

Inference calls an **already-running OAN text bot**, not a bare model endpoint.
You need its `/api/chat/`, `/api/token`, `/api/health/live`, Redis container/database,
history-key prefix and source worktree path.
The evidence exporter needs Docker read access to Redis.

Use a bounded test Gemma gateway with `/health`, `/v1/chat/completions` and model
`google/gemma-4-31b-it`. `BENCHMARK_LIMIT` must match the gateway health response.
Configure the bot's own model routing too: the runner's gateway setting controls
the farmer and judge, not the already-running bot.

Point transactional tools at mocks, including FFS. The fixture contains booking
and complaint requests, which the bot can execute against its configured providers.
The local FFS mock is `mock_server/ffs_mock/mock_ffs.py`.

The adjacent `variants.example.json` and `models.yaml` are configuration examples.
Set them to your actual isolated test services. Use one bounded test gateway shared
by the bots, farmers and judges so its concurrency limit covers all calls.

## 1. Prepare a fresh experiment

All commands below run from the repository root. Replace the gateway placeholder
with your running test service and set its actual concurrency limit.

```bash
# From your oan-evaluation checkout, after installing requirements-bv-dev.txt:
export EVAL_PY="$PWD/.venv/bin/python"
export BENCHMARK_GATEWAY="http://127.0.0.1:<test-gateway-port>"
export BENCHMARK_LIMIT=1
export BENCHMARK_SESSION_CONCURRENCY=1
export RUN_DATA="$PWD/data/combined_runs/my_candidate_v1"
mkdir -p "$PWD/data/combined_runs"
mkdir "$RUN_DATA"  # fails if this experiment already exists
cp data/combined_20261123/{text.csv,groups.json,sim_specs.json} "$RUN_DATA/"
```

Create `$RUN_DATA/variants.json` describing the actual test bot; replace these
example values to match your setup:

```json
[
  {
    "repo": "text",
    "variant": "candidate",
    "port": 18060,
    "redis_container": "my-eval-redis",
    "redis_db": 0,
    "worktree_path": "/absolute/path/to/my-chat-eval",
    "redis_key_prefix": "my-eval-"
  }
]
```

The exported Redis key is
`<prefix><run_uuid>_<language_code>_<session_id>_<history_suffix>`.
The default suffix is `_SVA`, including the leading underscore; this yields
`__SVA` at the end. Match the bot exactly. The default prefix, if omitted, is
`cap-<repo>-<variant>-`.

Place a credential-free copy of the test bot's actual model configuration at
`$RUN_DATA/models.yaml`. It is hashed for provenance, not installed by the runner.
Set `FIXTURE_ASSETS` to the matching directory containing `mock_config.json`,
`common_registry.json` and `catalog.json`. The original suite used:

```bash
export FIXTURE_ASSETS="$PWD/data/history_window_20261120"
```

## 2. Run inference and export evidence

```bash
"$EVAL_PY" inference/run_capability_comparison.py \
  --data-dir "$RUN_DATA" --fixture-assets-dir "$FIXTURE_ASSETS" \
  --repos text --variants candidate --languages English,Hindi --label runs
```

The wrapper selects `--goal-driven`, loads the profiles, mints the bot token and
exports evidence. Run English first: the non-English judges use matching English
calls as comparison evidence, never as a gold answer.

For all languages, pass
`English,Hindi,Marathi,Gujarati,Malayalam,Kannada,Tamil,Telugu,Bengali,Assamese,Odia,Punjabi,Maithili`.
For a paired comparison, add a second bot to `variants.json` and use
`--variants baseline,candidate`, with the same fixture and mocks.

Look under `$RUN_DATA/runs/text/candidate/<language>/`:

| File | Meaning |
|---|---|
| `<language>_chatgemma_scenario.csv` | Actual questions, answers and timing |
| `fixture.csv`, `groups.json` | Input and judge-boundary snapshots |
| `per_turn.json` | Exact per-turn calls, returns and retries |
| `<session_id>_history.json` | Bot history and rendered product prompt |
| `summary.json` | Export status, errors, source identity and tool counts |
| `run.log`, `source_hashes.json` | Progress and provenance |

Check errors before judging. Completed matching passes are skipped on rerun;
changed fixtures require a fresh label. A completed file does not imply every
turn succeeded. Keep failed runs available for diagnosis.

## 3. Transform and judge

```bash
export JUDGE_GROUPS="$RUN_DATA/groups.json"
export JUDGE_CONTRACT=core
export JUDGE_CORE_FILE="$PWD/data/history_window_20261120/judge_core.json"
export JUDGE_TOTAL_TOKENS=85000
export BENCHMARK_ENGLISH_REFERENCE="$RUN_DATA/runs/text/candidate/english"
export BENCHMARK_ALLOW_UNPAIRED=1  # one candidate; omit for paired comparisons
export BENCHMARK_JUDGE_VARIANTS=candidate

"$EVAL_PY" inference/run_capability_judges.py \
  --run-dir "$RUN_DATA/runs" --prefix my_candidate_v1 --languages English,Hindi
```

The core file is the suite's saved product contract; verify it matches the behavior
being tested. To use each candidate's captured full prompt instead, unset
`JUDGE_CONTRACT` and `JUDGE_CORE_FILE`. A shared core keeps paired judging consistent.
Large tool outputs can be trimmed to the budget with explicit omission markers.

The wrapper calls `transform_capability_sessions.py` using the run's group snapshot,
then `orchestrate_eval.py` with `pipeline_config_capabilities`. Nine text metrics
cover accuracy, tool calls, fabrication, translation, language purity, grammar,
context fit, relevance and safety.

Outputs are in `data/models/my_candidate_v1_text_candidate_english/` and the
corresponding `_hindi/` folder. Inspect `data.json` to see exactly what the judge
receives, `evaluation.json` for scores/reasons, and `judge_status.json` for nulls.
English translation can legitimately be null; inspect other nulls instead of
counting them as zero.

Use a fresh prefix after changing grouping or rubrics. Existing `data.json` and
completed scores are reused, not automatically regenerated. For paired judging,
set `BENCHMARK_JUDGE_VARIANTS=baseline,candidate`, unset `BENCHMARK_ALLOW_UNPAIRED`
and choose one completed English reference pass shared by both variants.

**Do not use `transform_per_lang_csv.py` or `scripts/run_batch_eval.sh` for this
suite:** they collapse whole conversations and ignore `judge_group`.

## 4. Export this experiment's scores

```bash
"$EVAL_PY" -m data_transformation.collate_all_models \
  --model-names my_candidate_v1_text_candidate_english my_candidate_v1_text_candidate_hindi \
  --out "$RUN_DATA/scores.csv"
```

Join `judge_group` to `groups.json`; use `inference_session` to find the conversation.
Do not pool old 263-group and new 308-group averages as if their scoring units were
identical. `previous_group` records the old mapping; an old combined score cannot
be copied to each new child group.

## Optional inference-only smoke check

With a bot `TOKEN` in the environment or `inference/.env`, run one question:

```bash
SCENARIO_INPUT_CSV="$PWD/data/combined_20261123/text.csv" \
SIM_SPECS="$PWD/data/combined_20261123/sim_specs.json" \
SCENARIO_OUTPUT_DIR="$PWD/inference/output/combined_smoke_v1" \
SCENARIO_GEMMA_BASE_URL="$BENCHMARK_GATEWAY/v1" \
SCENARIO_GEMMA_MODEL=openai/google/gemma-4-31b-it \
"$EVAL_PY" inference/run_simulated_scenario.py \
  --base-url "http://127.0.0.1:<test-bot-port>" \
  --api-kind text --goal-driven --languages English --session 2002 --concurrency 1
```

Session `2002` is one question; `901` exercises a long conversation. Use a fresh
output directory each time. This saves a CSV but does not export Redis evidence;
use the wrapper for the full judging path.

## Maintain and validate

`build_combined.py` applies the reviewed boundaries in `judge_plan.py`. Rebuilding
is offline. Translation and farmer-profile generation scripts make model calls;
they are not needed to run the existing fixture.

```bash
"$EVAL_PY" data/combined_20261123/build_combined.py
"$EVAL_PY" data/combined_20261123/test_judge_plan.py
"$EVAL_PY" -m unittest data_transformation.test_capability_sessions data_transformation.test_collate_all_models inference.test_ffs_scenarios mock_server.ffs_mock.test_mock_ffs
```

New FFS profiles have an optional `instructions` field: it tells the farmer when
to send a planned shop choice or OTP interruption, even while the bot awaits a
reply. Existing profiles retain their original behavior. Inspect actual turns to
confirm the challenge happened; this does not reproduce partial-speech timing.

New requests need a stable `question_id`, group membership and a farmer profile
that actually sends them. Keep archived run snapshots and judgments unchanged.
