"""Turn the model's simple workout JSON into a Garmin Connect workout.

The model answers in our own simple format (see WORKOUT_SCHEMA in garmin_connector.py).
This module checks that answer and converts it with garminconnect's workout builders,
which know Garmin's real format.
"""

import re

from garminconnect.exercises import EXERCISES
from garminconnect.workout import (
    PaceTarget,
    RunningWorkout,
    StrengthWorkout,
    WorkoutSegment,
    create_cooldown_step,
    create_interval_step,
    create_recovery_step,
    create_repeat_group,
    create_strength_set,
    create_strength_timed_set,
    create_warmup_step,
    pace_to_mps,
)

RUN_STEP_BUILDERS = {
    "warmup": create_warmup_step,
    "interval": create_interval_step,
    "recovery": create_recovery_step,
    "cooldown": create_cooldown_step,
}


# --- Strength: matching exercise names to Garmin's catalogue ---

def _words(name):
    """'Bodyweight Squats' -> ['bodyweight', 'squat'] (lower case, simple plural removed)."""
    words = re.findall(r"[a-z0-9]+", name.lower())
    # Applied to both sides of a comparison, so it only has to be consistent, not perfect English
    return [w[:-1] if len(w) > 2 and w.endswith("s") and not w.endswith("ss") else w for w in words]


def match_exercise(name):
    """The catalogue entry whose name means the same as `name`, or None.

    Ignores case, hyphens and plurals: "push ups" matches "Push-up".
    """
    wanted = _words(name)
    for entry in EXERCISES:
        if _words(entry["name"]) == wanted:
            return entry
    return None


def close_exercises(name, limit=15):
    """Catalogue names sharing the most words with `name`, best first (shorter names win ties)."""
    wanted = set(_words(name))
    scored = []
    for entry in EXERCISES:
        shared = len(wanted & set(_words(entry["name"])))
        if shared:
            scored.append((-shared, len(entry["name"]), entry["name"]))
    return [name for _, _, name in sorted(scored)[:limit]]


# Words that mean an exercise is held still for time, not counted in reps.
# Checked against all 1527 catalogue names (2026-12-05). When unsure, the exercise is
# NOT flagged: the model's choice then stands, so a miss is harmless.
HELD_WORDS = {"stretch", "pose", "static", "isometric"}    # anywhere: "Hamstring Stretch"
HELD_LAST_WORDS = {"plank", "sit", "hold", "carry"}        # "Side Plank", "Wall Sit" (not "Plank Jack", "Sit-up")
# Words meaning there's movement too: "Curl with Static Hold", "Rolling Side Plank",
# "Isometric-explosive Push-up", "Inchworm to Side Plank" are counted in reps
MOVING_WORDS = {"with", "to", "and", "explosive", "plyometric", "rolling", "inching", "kick", "spiderman", "three"}


def is_held_exercise(name):
    """True if the exercise is clearly held for time (so it needs seconds, not reps)."""
    words = _words(name)
    if not words or MOVING_WORDS & set(words):
        return False
    return bool(HELD_WORDS & set(words)) or words[-1] in HELD_LAST_WORDS


# Sanity limits per set: anything outside is a mistake, not a training choice
AMOUNT_LIMITS = {"reps": (1, 100), "seconds": (5, 600)}


# --- Running: pace ranges ---

def _pace_seconds(pace):
    """'6:30' -> 390 (seconds per km)."""
    minutes, seconds = pace.split(":")
    return int(minutes) * 60 + int(seconds)


def _pace_target(pace_range):
    """'6:30-7:00' -> PaceTarget in m/s. The slower pace is the lower speed limit."""
    slowest, fastest = sorted(pace_range.split("-"), key=_pace_seconds, reverse=True)
    for pace in (slowest, fastest):
        if not 120 <= _pace_seconds(pace) <= 1200:  # 2:00-20:00 /km: anything else is a typo
            raise ValueError(f"Pace {pace}/km in '{pace_range}' is not a realistic running pace")
    return PaceTarget(
        lower_limit=pace_to_mps(*divmod(_pace_seconds(slowest), 60), units="km"),
        upper_limit=pace_to_mps(*divmod(_pace_seconds(fastest), 60), units="km"),
    )


def _run_step(step, order):
    if step["minutes"] <= 0:
        raise ValueError(f"Step '{step['type']}' has {step['minutes']} minutes")
    target = _pace_target(step["pace"])
    built = RUN_STEP_BUILDERS[step["type"]](
        step["minutes"] * 60,
        order,
        target_type={
            "workoutTargetTypeId": target.target_type,
            "workoutTargetTypeKey": target.target_type_key,
            "displayOrder": 1,
        },
    )
    built.targetValueOne = target.lower_limit
    built.targetValueTwo = target.upper_limit
    return built


# --- Converting a whole workout ---

def to_garmin_workout(workout):
    """Convert the model's workout (exercise names already matched) into a Garmin workout."""
    if workout["sport"] == "running":
        return _to_running_workout(workout)
    if workout["sport"] == "strength":
        return _to_strength_workout(workout)
    raise ValueError(f"Sport '{workout['sport']}' can't be sent to Garmin yet")


def _to_running_workout(workout):
    steps, order, total_seconds = [], 1, 0
    for step in workout["steps"]:
        if "repeat" in step:
            if step["repeat"] < 1 or not step["steps"]:
                raise ValueError(f"Invalid repeat block: {step}")
            group_order = order
            order += 1
            inner = []
            for inner_step in step["steps"]:
                inner.append(_run_step(inner_step, order))
                order += 1
                total_seconds += inner_step["minutes"] * 60 * step["repeat"]
            steps.append(create_repeat_group(step["repeat"], inner, group_order))
        else:
            steps.append(_run_step(step, order))
            order += 1
            total_seconds += step["minutes"] * 60
    return RunningWorkout(
        workoutName=workout["name"],
        description=workout["why"][:500],
        estimatedDurationInSecs=round(total_seconds),
        workoutSegments=[WorkoutSegment(
            segmentOrder=1,
            sportType={"sportTypeId": 1, "sportTypeKey": "running"},
            workoutSteps=steps,
        )],
    )


def _to_strength_workout(workout):
    steps, order, total_seconds = [], 1, 0
    for item in workout["exercises"]:
        entry = match_exercise(item["exercise"])
        if entry is None:
            raise ValueError(f"'{item['exercise']}' is not in Garmin's exercise catalogue")
        if item["sets"] < 1:
            raise ValueError(f"'{item['exercise']}' has {item['sets']} sets")
        if item["unit"] == "reps" and is_held_exercise(item["exercise"]):
            raise ValueError(f"'{item['exercise']}' is held for time but has {item['amount']} reps")
        low, high = AMOUNT_LIMITS[item["unit"]]
        if not low <= item["amount"] <= high:
            raise ValueError(f"'{item['exercise']}': {item['amount']} {item['unit']} per set is not realistic")
        if item["unit"] == "seconds":
            steps.append(create_strength_timed_set(
                entry["category"], order, item["sets"], item["amount"], item["rest_seconds"],
                exercise_name=entry["exercise"],
            ))
            work_seconds = item["amount"]
        else:
            steps.append(create_strength_set(
                entry["category"], order, item["sets"], item["amount"], item["rest_seconds"],
                exercise_name=entry["exercise"],
            ))
            work_seconds = item["amount"] * 3  # rough estimate: ~3 s per rep
        order += 3  # each set block uses 3 step numbers (group, exercise, rest)
        total_seconds += item["sets"] * (work_seconds + item["rest_seconds"])
    return StrengthWorkout(
        workoutName=workout["name"],
        description=workout["why"][:500],
        estimatedDurationInSecs=round(total_seconds),
        workoutSegments=[WorkoutSegment(
            segmentOrder=1,
            sportType={"sportTypeId": 5, "sportTypeKey": "strength_training"},
            workoutSteps=steps,
        )],
    )


# --- Showing it to the user ---

def describe_workout(workout):
    """Readable text version of the model's workout, for checking before sending."""
    lines = [f"{workout['name']}  ({workout['sport']})", f"Why: {workout['why']}", ""]
    if workout["sport"] == "running":
        for step in workout["steps"]:
            if "repeat" in step:
                lines.append(f"  {step['repeat']} x:")
                for inner in step["steps"]:
                    lines.append(f"      {inner['type']:9} {inner['minutes']:g} min @ {inner['pace']} /km")
            else:
                lines.append(f"  {step['type']:13} {step['minutes']:g} min @ {step['pace']} /km")
    else:
        for item in workout["exercises"]:
            amount = f"{item['amount']} s" if item["unit"] == "seconds" else f"{item['amount']} reps"
            lines.append(f"  {item['exercise']:40} {item['sets']} x {amount}, rest {item['rest_seconds']} s")
    return "\n".join(lines)
