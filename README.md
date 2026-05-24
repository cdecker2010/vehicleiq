# VehicleIQ 🚗

**AI-powered vehicle health advisor.** Enter a VIN and mileage — VehicleIQ decodes your vehicle via the NHTSA API, fetches live safety recall data, and runs a Claude-powered agent to generate a prioritized action plan: what's overdue, what's coming up, and what recalls you need to act on today.

**[Live demo →](https://vehicleiq.onrender.com)**

![VehicleIQ screenshot](https://i.imgur.com/placeholder.png)

---

## What it does

1. **VIN decode** — Calls the free NHTSA vPIC API to identify exact year/make/model/trim/engine
2. **Recall fetch** — Pulls live open safety recalls from NHTSA (updated in real-time)
3. **AI synthesis** — Claude analyzes the vehicle data and generates a structured health report:
   - Overall health score (0–100) with rationale
   - Recalls ranked by urgency (CRITICAL / HIGH / MEDIUM / LOW) with plain-English actions
   - Maintenance schedule items sorted by priority and mileage status
   - Top 3 actions to take this week
   - Personalized advisor note

No NHTSA API key required. Just a free Anthropic API key.

---

## Run locally (2 minutes)

```bash
git clone https://github.com/your-username/vehicleiq.git
cd vehicleiq

# Install dependencies
pip install -r requirements.txt

# Set your Anthropic API key
cp .env.example .env
# Edit .env and add your key: ANTHROPIC_API_KEY=sk-ant-...

# Run
uvicorn main:app --reload
```

Open [http://localhost:8000](http://localhost:8000)

---

## Deploy to Render (free, ~3 minutes)

1. Push this repo to GitHub
2. Go to [render.com](https://render.com) → New → Web Service
3. Connect your GitHub repo
4. Render auto-detects `render.yaml` — click **Deploy**
5. Add your `ANTHROPIC_API_KEY` in the Environment tab
6. Done — you get a public URL like `https://vehicleiq.onrender.com`

> **Free tier note:** Render spins down idle services after 15 minutes. First request after idle takes ~30 seconds. Upgrade to Starter ($7/mo) to avoid cold starts.

---

## Architecture

```
Browser (HTML/CSS/JS)
    │
    ▼ POST /analyze {vin, mileage}
FastAPI (main.py)
    │
    ├── NHTSA vPIC API  → decode VIN (make/model/year/trim/engine)
    ├── NHTSA Recalls API → open safety recalls
    └── NHTSA Complaints API → complaint count
    │
    ▼ all three fetched concurrently with asyncio.gather()
Claude claude-sonnet-4-6
    │  system prompt → structured JSON output
    └── health score, recall urgency, maintenance schedule, actions
    │
    ▼ JSON response
Browser renders results
```

## Stack

- **Backend:** Python, FastAPI, httpx, Anthropic Python SDK
- **Frontend:** Vanilla HTML/CSS/JS (zero dependencies, single file)
- **APIs:** NHTSA vPIC (VIN decode) + NHTSA Recalls + NHTSA Complaints — all free, no key
- **AI:** Claude (claude-sonnet-4-6) via Anthropic API
- **Deploy:** Render (free tier)

---

## Sample VINs to try

| VIN | Vehicle |
|-----|---------|
| `1HGBH41JXMN109186` | Honda Civic |
| `1FTFW1ET5DFA26513` | Ford F-150 |
| `5YJSA1DG9DFP14662` | Tesla Model S |
| `WAUFFAFL4CA134466` | Audi A4 |

---

## What I'd build next

- **OBD-II integration** — connect a Bluetooth OBD dongle to pull live fault codes directly into the analysis
- **Push recall alerts** — monitor for new NHTSA recalls on saved vehicles and notify owners via SMS/email
- **Service shop finder** — after generating the action plan, find the three nearest shops that service your make, with Google rating + current wait times
- **Maintenance history log** — let owners log completed services so recommendations update in real time

---

Built by [Chris Decker](https://linkedin.com/in/your-profile) · MIT License
