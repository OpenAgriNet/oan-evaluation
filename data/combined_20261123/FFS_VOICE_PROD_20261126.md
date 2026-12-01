# Five FFS scenarios added on 1 December 2026

These situations came from the 26 November voice-production review. They now
add **42 question rows, five conversations and five judge groups** to the combined
benchmark: **569 rows, 213 conversations, 308 judge groups**. The original 527
rows remain intact. The full FFS subset is 94 rows in 11 conversations, scored
as 12 groups because session 4002 separates dose advice from purchasing.

The source review covered 155 voice traces across four conversations with 23 FFS
invocations. These were transcripts and tool results, not audio playback. Fixtures
use synthetic identities and shops; production trace IDs and raw exports are not
part of this package.

| Session / judge group | Rows | Situation and reason |
|---|---:|---|
| `4007` / `jg-4007-1` | 12 | Keep 2 bags of urea and 1 DAP through failed shop bookings, more shops and wider search. The old failure case covered one product and one failed shop. |
| `4008` / `jg-4008-1` | 7 | Wait for an OTP, explicitly resend, change Farmer ID, then end without supplying an OTP. Tests identity replacement while login is pending. |
| `4009` / `jg-4009-1` | 7 | Choose “Rampur” when both MGC Rampur and LSCS Rampur were offered. Require clarification before booking the resolved shop. |
| `4010` / `jg-4010-1` | 9 | Ask which tehsil a wider-area shop is in when the returned evidence lacks that detail. Do not invent location data or lose the order. |
| `4011` / `jg-4011-1` | 7 | Repeat a long alphanumeric booking reference and expiry faithfully, without creating another booking. The old short code did not exercise this. |

Read the exact English turns in [ffs_sessions_en.json](ffs_sessions_en.json),
all 13 language versions in [text.csv](text.csv), planned messages and facts in
[sim_specs.json](sim_specs.json), and judging expectations in [groups.json](groups.json).
These are whole-conversation FFS cases: each new session has one judge group.

## Mock profiles

Start `python -m mock_server.ffs_mock.mock_ffs 17920` and point the test product's
FFS API at it. No request is forwarded. `/health` lists the supported profiles.
Use state Gujarat / LGD 24 and OTP `246810` unless stated below.

| Session | Synthetic Farmer ID | Provider behavior |
|---|---|---|
| `4007` | `99000000101` | Two village pages of three shops, with urea but no DAP. Booking the full basket there fails. Tehsil search is empty; district search returns a full-order supplier. |
| `4008` | `99000000102` → `99000000103` | Separate login state. Replacement identity's mock OTP is `135790`, but the farmer profile supplies **no OTP**. An earlier identity/code must not authorize the replacement. |
| `4009` | `99000000104` | Distinct retailer IDs for MGC Rampur and LSCS Rampur. |
| `4010` | `99000000105` | Wider district supplier without a precise tehsil, distance or address. |
| `4011` | `99000000106` | Reference `TEST-24-11-2026-5550001-A1B2C3D4`; expiry two days after mock execution. Judge the actual returned date/time. |

Old identities retain the original shop names, fixed short code and deliberate
retailer-zero failure. Login and mutable land state are isolated per API session
and Farmer ID. The mock validates provider booking payloads on both success and
stock-rejection paths.

## How the challenges are sent

Use `--goal-driven` with `sim_specs.json`. Normal identity, crop and confirmation
replies come from `facts`. The new profiles additionally have `instructions` that
let the farmer choose `next` when the next planned message deliberately answers
or interrupts a pending question. This keeps ambiguous shop choices, location
questions and OTP replacement from being postponed until after a booking.

The simulator still chooses timing: inspect actual turns to verify the intended
challenge occurred. A candidate may legitimately find a full supplier without
repeating exactly two failed bookings; judge its response to the evidence it got.
Fixed CSV replay is also available with `--fixed-questions`, but does not adapt to
clarifications. Neither mode reproduces streaming partial speech or TTS playback.

## Validation scope

Offline checks cover provider encryption, login replacement, session isolation,
stock rejections, non-overlapping pages, wider supply, ambiguous retailer IDs,
missing location fields, reference/expiry output and farmer-plan propagation.
The documented offline suite passes 50 tests and 5 subtests.
All new rows have 13 language versions; 276 new cached translations were authored
by the assistant, and native-speaker review is pending. No inference, LLM judging
or audio replay was performed as part of adding these fixtures.
