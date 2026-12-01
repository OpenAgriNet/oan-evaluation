# Inference

For the 569-question suite, use the **[combined benchmark guide](../data/combined_20261123/README.md)**.
It documents the current commands, required files, evidence export and judging.

`run_capability_comparison.py` calls `run_simulated_scenario.py --goal-driven` and
exports per-turn tool evidence from Redis. Each farmer profile in `SIM_SPECS` has
planned `user_messages` (sent verbatim) and `facts` (used for generated replies).
Use this wrapper when the answers will be judged. `--fixed-questions` instead
replays every CSV row literally; it is a different experiment.

`session_id` controls bot history. `judge_group` is read afterward by
`transform_capability_sessions.py`; it is not sent as the API session ID. Generated
replies inherit their originating `planned_question_id`'s judge group.

Generates model answers by calling a live bot (bharat-oan-api / mh-oan-api-family
`/api/chat/`), so `evaluation/` has something to score. 

Copy `.env.example` to `.env` in this folder and fill in `TOKEN`/`BASE_URL` before
running anything. 

## Scripts

- **`run_text_inference.py`** — schedules CSV rows independently. Reads a
  benchmark CSV, calls `/api/chat/` per row (per configured language "pass"), writes
  the answer + TTFB/latency back to the output CSV. Repeated input `session_id`
  values reuse the same API session and can race; use a scenario runner for multi-turn data.
- **`run_sequential_scenario.py`** — real multi-turn conversations: groups CSV rows by
  `session_id` and sends them in order, so each question is answered in the context of
  the previous ones in that session (server-side history, no simulator). Despite the
  name, the current implementation hardcodes `en/en` language flags and sorts IDs
  lexicographically. Use the multilingual simulated runner for the combined suite.
- **`run_simulated_scenario.py`** — supports `--goal-driven` and `--fixed-questions`
  as described above. Without either flag, it sends the first question literally
  and generates follow-ups grounded in the CSV questions. The simulator plays the
  farmer; the bot API answers the questions.
- **`run_audio_vs_text_comparison.py`** — for a fixed set of TTS'd questions, runs both
  the text pipeline and the transcribe-then-chat audio pipeline per question, side by
  side, for direct comparison. Needs its `sarvam_tts/` manifest + audio fixture, not
  yet migrated (see below).

All four are async, bounded-concurrency, and take `--base-url`/`--token` (or the `TOKEN`/
`BASE_URL` env vars) the same way. Outputs default into `output/<script>/` —
`output/text_inference/`, `output/sequential_scenario/`, `output/simulated_scenario/`,
`output/audio_vs_text/` — created automatically if missing. **`output/` is always
gitignored**, regardless of which script wrote into it — regenerate by rerunning, don't
commit. Inputs (fixture CSVs like `benchmark_questions.csv`, or a `per_lang_csvs/`
folder you populate yourself) are separate and stay tracked.
