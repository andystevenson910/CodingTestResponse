# Backend (FastAPI + SQLite)

## Setup
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

## Run
```bash
uvicorn main:app --reload --port 8000
```

Then visit `http://localhost:8000/health` to verify the server is running.

A `contracts.db` SQLite file will be created in this directory for persistence.



---

## Implementation Summary

### Stretch Goals

#### 1. Auto-Expire by End Date
- Background scheduler runs every 24 hours (configurable in code) but for the purposes of this test its set to run every minute for testing so you can see it in action.
- Automatically updates contracts to "expired" status when end_date passes

#### 2. CSV Export
- Download all contracts as CSV file with timestamp
- Properly escapes commas, quotes, and special characters
- Includes all contract fields including AI summaries

#### 3. Simple Validation
- **Frontend:** Required field checks, date logic validation, user-friendly alerts
- **Backend:** Positive value validation, date range validation, proper error responses
- Prevents invalid data from being saved

#### 4. AI Notes Summary Endpoint
- OpenAI GPT-4o-mini integration for intelligent contract summaries
- Auto-generates summary on first view (click "▼ Summary")
- Summaries saved in database to minimize API costs
- Cleared automatically when any contract data changes, needing a regeneration

### Additional Features
- Expandable Notes and Summary sections for clean UI
- Start date and end date tracking
- Visual status indicators with action buttons

## OpenAI API Key Setup

The AI summary feature requires an OpenAI API key. I have included my .env in this attachement but it has $5 as a limit, and will stop working sometime next week.

**For Evaluators:** An API key with usage limits has been provided separately for testing purposes.

