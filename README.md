# Personal Trainer

Local training coach: reads your Garmin data, asks a local LLM (`qwen3:8b` via Ollama) for today's running or strength workout, and sends it to Garmin Connect.

## Setup

- Python packages: `garminconnect`, `pydantic`
- [Ollama](https://ollama.com) running locally with `qwen3:8b` (`ollama pull qwen3:8b`)

## Usage

```
python3 garmin_connect/garmin_connector.py --email <garmin email> --prompt-password
```

1. Enter your Garmin password.
2. Type what you want, e.g. `easy run, about 40 min` or `upper body strength, only dumbbells`.
3. Check the workout and the model's reasoning, then type `y` to upload it and schedule it for today. Sync your watch to get it there.

## How it works

- **Data** (`garmin_connector.py`): today's condition (sleep, HRV, resting HR, stress, body battery, Training Readiness), all activities from the last 30 days (breathwork skipped) and personal records with dates.
- **Model**: gets the data and your request and decides the workout; there are no training rules in the code. Ollama forces the answer into a fixed JSON format: runs use pace ranges, strength uses sets with reps or seconds.
- **Garmin format** (`workout_format.py`): exercise names are matched to Garmin's catalogue (if a name is unknown, the model picks from the closest matches), and the workout is built with garminconnect's workout builders.

## Status

**Done**
- Garmin data: condition, last 30 days, personal records
- Workout from a free-text request (running and strength)
- Conversion to Garmin's format, confirmation, upload and scheduling for today (strength tested with a real Garmin account; running not yet)

## Next steps

**Later:** weekly plan, progression, chat, UI
