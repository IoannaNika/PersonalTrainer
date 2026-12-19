# Personal Trainer

Local training coach: reads your Garmin data, asks a local LLM (`qwen3:8b` via Ollama) for today's running or strength workout, and sends it to Garmin Connect.

## Setup

Requires Python 3.13 and about 5 GB of disk space for the model.

1. Get the code and go into the folder:
   ```
   git clone <repo url>
   cd PesonalTrainer
   ```
2. Install the Python packages:
   ```
   pip install -r requirements.txt
   ```
3. Install [Ollama](https://ollama.com/download) and open it, so it runs in the background.
4. Download the model (about 5 GB):
   ```
   ollama pull qwen3:8b
   ```
5. Check that it's there: `ollama list` should show `qwen3:8b`.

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

- Workout templates for training sessions

**Later:** weekly plan, progression, chat, UI
