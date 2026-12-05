# Personal Trainer

Local training coach: reads Garmin data, checks recovery, builds today's workout with a local LLM (`qwen3:8b` via Ollama).

## Status

**Done**
- Garmin login (`garmin_connect/garmin_connector.py`)
- `get_user_current_condition`: stress, body battery, resting HR vs baseline, HRV, Training Readiness, sleep, VO2max, weight, last workout
- `save_snapshot_to_file`
- `get_historical_workout_data_past_month`: all activities from the last 30 days, summarized (breathwork skipped)
- `get_best_activity_records`: personal records for all sports, with dates
- `qwen3:8b` downloaded, runs via Ollama
- `build_workout`: asks `qwen3:8b` for a running or strength workout from a free-text request
- Converts it to Garmin's format (`garmin_connect/workout_format.py`), asks for confirmation, uploads and schedules it for today

**Not tested yet**
- Uploading to a real Garmin account

## Next steps

**Goal:** build a workout of the requested type (run, strength, ...) on demand, based on today's condition and recent activities, and send it to Garmin.

Approach still to be decided.

**Later:** weekly plan, progression, chat, UI
