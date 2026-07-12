"""
Puzzle generation engine.

Two sources, controlled by the PUZZLE_SOURCE environment variable:

  PUZZLE_SOURCE=bank (default, costs nothing)
    Pulls from puzzle_bank.json, a free static set of puzzles. Rotates
    deterministically by day-of-year so every family sees the same puzzle
    on a given day, and the bank loops once exhausted. No API key needed.

  PUZZLE_SOURCE=api (optional, costs a fraction of a cent per puzzle)
    Calls the Anthropic API live to generate a fresh puzzle every day.
    Requires ANTHROPIC_API_KEY to be set. Switch to this once you want
    unlimited fresh content instead of the fixed bank.

Start on "bank" while you build and test for free. Flip to "api" later
without changing any other code.
"""
import os
import json
from datetime import date

PUZZLE_SOURCE = os.environ.get("PUZZLE_SOURCE", "bank")

BANK_PATH = os.path.join(os.path.dirname(__file__), "puzzle_bank.json")

MODEL = "claude-haiku-4-5-20251001"  # cheapest current model, plenty capable for short puzzles

# Age bands drive vocabulary, subject matter, and complexity — not just difficulty.
AGE_BAND_GUIDANCE = {
    "kid_5_9": "Use very simple vocabulary, bright everyday objects (animals, toys, food, shapes). "
               "One clear logical step. No scary, violent, or abstract themes.",
    "kid_10_13": "Use everyday vocabulary a 10-13 year old knows. Two logical steps at most. "
                "Topics like school, sports, animals, space are good.",
    "teen_14_17": "Age-appropriate vocabulary, can include light abstraction, wordplay, or multi-step logic.",
    "adult": "Can use full vocabulary, abstract reasoning, multi-step logic, and general knowledge.",
}

PUZZLE_TYPE_TEMPLATES = {
    "pattern": (
        "Create a pattern-recognition puzzle. Show a sequence of items (numbers, shapes, or objects "
        "described in words) with one clear rule, then ask what comes next. {age_guidance}\n\n"
        "Return ONLY this JSON structure, no other text:\n"
        '{{"prompt": "the sequence and question, as a string", '
        '"options": ["A", "B", "C", "D"], '
        '"correct_index": 0, '
        '"explanation": "one sentence explaining the rule"}}'
    ),
    "riddle": (
        "Create a short riddle. {age_guidance}\n\n"
        "Return ONLY this JSON structure, no other text:\n"
        '{{"prompt": "the riddle text", '
        '"options": ["A", "B", "C", "D"], '
        '"correct_index": 0, '
        '"explanation": "one sentence explaining the answer"}}'
    ),
    "logic": (
        "Create a short logic puzzle (e.g. 'who owns the cat' style, or a simple deduction). {age_guidance}\n\n"
        "Return ONLY this JSON structure, no other text:\n"
        '{{"prompt": "the puzzle setup and question", '
        '"options": ["A", "B", "C", "D"], '
        '"correct_index": 0, '
        '"explanation": "one sentence walking through the deduction"}}'
    ),
    "estimate": (
        "Create an estimate-the-number puzzle about a real, verifiable fact (e.g. distance, size, "
        "population, price) that a curious person would find interesting. {age_guidance}\n\n"
        "Return ONLY this JSON structure, no other text:\n"
        '{{"prompt": "the question, phrased so the player guesses a number", '
        '"correct_value": 12345, '
        '"unit": "km", '
        '"explanation": "one sentence of context for the real answer"}}'
    ),
}


def _load_bank() -> dict:
    with open(BANK_PATH) as f:
        return json.load(f)


def _generate_from_bank(puzzle_type: str, age_band: str) -> dict:
    bank = _load_bank()
    pool = bank.get(puzzle_type, {}).get(age_band)
    if not pool:
        raise ValueError(f"No bank puzzles for type={puzzle_type}, age_band={age_band}")

    # Deterministic daily rotation: same puzzle for everyone on a given day,
    # loops back to the start once the bank is exhausted.
    day_index = date.today().toordinal()
    puzzle = dict(pool[day_index % len(pool)])
    puzzle["type"] = puzzle_type
    puzzle["age_band"] = age_band
    return puzzle


def _generate_from_api(puzzle_type: str, age_band: str) -> dict:
    # Imported here, not at module load, so the "bank" path never requires
    # the anthropic package or an API key to be configured.
    from anthropic import Anthropic

    client = Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

    prompt = PUZZLE_TYPE_TEMPLATES[puzzle_type].format(
        age_guidance=AGE_BAND_GUIDANCE[age_band]
    )

    response = client.messages.create(
        model=MODEL,
        max_tokens=500,
        messages=[{"role": "user", "content": prompt}],
    )

    raw_text = response.content[0].text.strip()
    raw_text = raw_text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()

    try:
        puzzle_content = json.loads(raw_text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Model did not return valid JSON: {e}\nRaw output: {raw_text}")

    if "prompt" not in puzzle_content or "explanation" not in puzzle_content:
        raise ValueError(f"Puzzle content missing required fields: {puzzle_content}")

    puzzle_content["type"] = puzzle_type
    puzzle_content["age_band"] = age_band
    return puzzle_content


def generate_puzzle(puzzle_type: str, age_band: str) -> dict:
    if puzzle_type not in PUZZLE_TYPE_TEMPLATES:
        raise ValueError(f"Unknown puzzle_type: {puzzle_type}")
    if age_band not in AGE_BAND_GUIDANCE:
        raise ValueError(f"Unknown age_band: {age_band}")

    if PUZZLE_SOURCE == "api":
        return _generate_from_api(puzzle_type, age_band)
    return _generate_from_bank(puzzle_type, age_band)
