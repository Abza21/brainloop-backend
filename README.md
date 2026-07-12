# BrainLoop backend

FastAPI backend that serves daily puzzles (scaled by age), manages family
accounts/profiles, and tracks streaks in SQLite.

## Costs nothing to run by default

This backend defaults to `PUZZLE_SOURCE=bank`, which serves puzzles from
the free `puzzle_bank.json` file included in this folder — no API key,
no billing, no cost. It's plenty to fully build and test the whole app.

Only switch to live AI-generated puzzles (`PUZZLE_SOURCE=api`) once you
want unlimited fresh daily content instead of the fixed bank — see
"Switching to live AI generation" below. Even then, cost is a fraction
of a cent per puzzle using Haiku 4.5.

## Setup

```bash
cd backend
python3 -m venv venv
source venv/bin/activate        # on Windows: venv\Scripts\activate
pip install -r requirements.txt
```

No API key needed for this step — the default bank mode doesn't touch
the Anthropic API at all.

## Run

```bash
uvicorn main:app --reload --port 8000
```

The API is now live at `http://localhost:8000`. Interactive docs at
`http://localhost:8000/docs`.

## Quick test flow

```bash
# 1. Create a family
curl -X POST http://localhost:8000/family -H "Content-Type: application/json" \
  -d '{"name": "The Smiths"}'
# -> returns {"id": "<family_id>", "name": "The Smiths"}

# 2. Add a kid profile
curl -X POST http://localhost:8000/family/<family_id>/profile -H "Content-Type: application/json" \
  -d '{"display_name": "Mia", "age_band": "kid_10_13"}'
# -> returns {"id": "<profile_id>", ...}

# 3. Get today's puzzle for that profile
curl "http://localhost:8000/puzzle/daily?profile_id=<profile_id>&puzzle_type=pattern"

# 4. Submit an answer
curl -X POST http://localhost:8000/puzzle/<puzzle_id>/answer -H "Content-Type: application/json" \
  -d '{"profile_id": "<profile_id>", "selected_index": 0}'
```

## Switching to live AI generation (optional, costs money)

Once you want fresh puzzles generated every day instead of the fixed
48-puzzle bank:

```bash
export ANTHROPIC_API_KEY=sk-ant-...
export PUZZLE_SOURCE=api
uvicorn main:app --reload --port 8000
```

That's it — no code changes needed. Cost is roughly $0.0002-0.0005 per
puzzle generated using Haiku 4.5 (the model this backend uses by
default), so even a few thousand puzzle generations a month costs well
under a dollar. New Anthropic accounts get a small one-time trial
credit that's more than enough to test this path before spending
anything real.

## What's real vs. what's a placeholder

- **Real**: a free 48-puzzle bank (4 types x 4 age bands x 3 puzzles each)
  that rotates daily and loops once exhausted, JSON-shape validation
  before content reaches a client, streak logic (once-per-day increment),
  SQLite persistence, and an optional live-API mode for unlimited fresh
  content.
- **Placeholder / next steps before production**:
  - No authentication yet — anyone with a family_id can add profiles.
    Add proper auth (e.g. Firebase Auth or a JWT flow) before shipping.
  - SQLite is fine for development; move to Postgres for real concurrent
    users.
  - No rate limiting on puzzle generation — add this before launch so one
    family can't accidentally hammer your Anthropic API bill.
  - `allow_origins=["*"]` in CORS is for local development only — restrict
    this to your app's real origin before shipping.

## Growing the free puzzle bank

48 puzzles (3 per type per age band) means the bank loops after about
1.5 weeks per type. To stretch that further for free, open a chat with
Claude (claude.ai, no API key needed) and ask it to write more puzzles
in the same JSON shape as an existing entry in `puzzle_bank.json` —
paste one example and ask for 20 more in that exact format, then paste
the result into the right section of the file. This costs nothing since
it uses the free chat interface, not the paid API.
