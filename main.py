"""
BrainLoop backend — FastAPI app.

Run with: uvicorn main:app --reload --port 8000

Endpoints:
  POST /family                      create a family account
  POST /family/{family_id}/profile  add a profile (kid or adult) to a family
  GET  /family/{family_id}/profiles list profiles in a family
  GET  /puzzle/daily                get (or generate) today's puzzle for a type + age_band
  POST /puzzle/{puzzle_id}/answer   submit an answer, update streak
"""
from datetime import date
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import database as db
import puzzle_engine

app = FastAPI(title="BrainLoop API")

# Loosen this to your actual app's origin before shipping to production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

db.init_db()


# ---------- Request/response models ----------

class CreateFamilyRequest(BaseModel):
    name: str


class AddProfileRequest(BaseModel):
    display_name: str
    age_band: str  # kid_5_9 | kid_10_13 | teen_14_17 | adult


class AnswerRequest(BaseModel):
    profile_id: str
    selected_index: int | None = None   # for multiple choice puzzle types
    guessed_value: float | None = None  # for estimate-type puzzles


# ---------- Family & profile endpoints ----------

@app.post("/family")
def create_family(req: CreateFamilyRequest):
    return db.create_family(req.name)


@app.post("/family/{family_id}/profile")
def add_profile(family_id: str, req: AddProfileRequest):
    valid_bands = {"kid_5_9", "kid_10_13", "teen_14_17", "adult"}
    if req.age_band not in valid_bands:
        raise HTTPException(400, f"age_band must be one of {valid_bands}")
    return db.add_profile(family_id, req.display_name, req.age_band)


@app.get("/family/{family_id}/profiles")
def list_profiles(family_id: str):
    return db.get_family_profiles(family_id)


# ---------- Puzzle endpoints ----------

@app.get("/puzzle/daily")
def get_daily_puzzle(profile_id: str, puzzle_type: str = "pattern"):
    profile = db.get_profile(profile_id)
    if not profile:
        raise HTTPException(404, "Profile not found")

    today = date.today().isoformat()
    age_band = profile["age_band"]

    cached = db.get_cached_puzzle(today, puzzle_type, age_band)
    if cached:
        return cached

    try:
        content = puzzle_engine.generate_puzzle(puzzle_type, age_band)
    except ValueError as e:
        raise HTTPException(502, f"Puzzle generation failed: {e}")

    stored = db.store_puzzle(today, puzzle_type, age_band, content)
    return stored


@app.post("/puzzle/{puzzle_id}/answer")
def submit_answer(puzzle_id: str, req: AnswerRequest):
    puzzle = db.get_puzzle_by_id(puzzle_id)
    if not puzzle:
        raise HTTPException(404, "Puzzle not found")

    content = puzzle["content"]
    is_correct = False

    if "correct_index" in content and req.selected_index is not None:
        is_correct = req.selected_index == content["correct_index"]
    elif "correct_value" in content and req.guessed_value is not None:
        # within 10% counts as correct for estimate puzzles
        actual = content["correct_value"]
        margin = abs(actual) * 0.10
        is_correct = abs(req.guessed_value - actual) <= margin

    result = db.record_answer(req.profile_id, puzzle_id, is_correct)
    result["explanation"] = content.get("explanation")
    return result


@app.get("/health")
def health():
    return {"status": "ok"}
