"""
VehicleIQ — AI-powered vehicle health advisor
Decodes VINs, fetches live NHTSA recall data, and uses Claude to synthesize
a prioritized maintenance + recall action plan.
"""

import os
import json
import asyncio
from typing import Optional

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="VehicleIQ")
client = Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

# ---------------------------------------------------------------------------
# NHTSA API helpers
# ---------------------------------------------------------------------------

NHTSA_VIN_URL = "https://vpic.nhtsa.dot.gov/api/vehicles/decodevin/{vin}?format=json"
NHTSA_RECALLS_URL = "https://api.nhtsa.gov/recalls/recallsByVehicle?make={make}&model={model}&modelYear={year}"
NHTSA_COMPLAINTS_URL = "https://api.nhtsa.gov/complaints/complaintsByVehicle?make={make}&model={model}&modelYear={year}"


async def decode_vin(vin: str) -> dict:
    """Decode a VIN via NHTSA vPIC API. Returns key vehicle attributes."""
    async with httpx.AsyncClient(timeout=15) as http:
        r = await http.get(NHTSA_VIN_URL.format(vin=vin.strip().upper()))
        r.raise_for_status()
        data = r.json()

    results = {item["Variable"]: item["Value"] for item in data.get("Results", [])}

    def get(key, fallback="Unknown"):
        v = results.get(key)
        return v if v and v not in ("", "Not Applicable", "null", None) else fallback

    return {
        "vin": vin.upper(),
        "year": get("Model Year"),
        "make": get("Make"),
        "model": get("Model"),
        "trim": get("Trim"),
        "engine": get("Displacement (L)"),
        "cylinders": get("Engine Number of Cylinders"),
        "fuel_type": get("Fuel Type - Primary"),
        "vehicle_type": get("Vehicle Type"),
        "plant_country": get("Plant Country"),
        "error_code": get("Error Code", "0"),
    }


async def get_recalls(make: str, model: str, year: str) -> list[dict]:
    """Fetch open safety recalls from NHTSA."""
    if any(v == "Unknown" for v in [make, model, year]):
        return []
    async with httpx.AsyncClient(timeout=15) as http:
        r = await http.get(
            NHTSA_RECALLS_URL.format(
                make=make.upper(), model=model.upper(), year=year
            )
        )
        if r.status_code != 200:
            return []
        data = r.json()

    recalls = []
    for item in data.get("results", []):
        recalls.append(
            {
                "campaign_number": item.get("NHTSACampaignNumber", ""),
                "component": item.get("Component", ""),
                "summary": item.get("Summary", ""),
                "consequence": item.get("Consequence", ""),
                "remedy": item.get("Remedy", ""),
                "report_date": item.get("ReportReceivedDate", ""),
            }
        )
    return recalls


async def get_complaint_count(make: str, model: str, year: str) -> int:
    """Get total complaint count from NHTSA (used as a health signal)."""
    if any(v == "Unknown" for v in [make, model, year]):
        return 0
    try:
        async with httpx.AsyncClient(timeout=10) as http:
            r = await http.get(
                NHTSA_COMPLAINTS_URL.format(
                    make=make.upper(), model=model.upper(), year=year
                )
            )
            if r.status_code != 200:
                return 0
            return len(r.json().get("results", []))
    except Exception:
        return 0


# ---------------------------------------------------------------------------
# Claude synthesis agent
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are VehicleIQ, an expert AI automotive advisor with deep knowledge of vehicle maintenance schedules, safety recalls, and repair costs across all makes and models.

Given a vehicle's details, mileage, and live NHTSA recall data, you analyze its current health and return a concise, actionable report.

IMPORTANT: You must respond with ONLY valid JSON — no markdown, no explanation, no code fences. Use exactly this structure:

{
  "vehicle_summary": "<year make model trim — 1 sentence description>",
  "health_score": <integer 0-100>,
  "health_label": "<one of: Excellent | Good | Fair | Needs Attention | Critical>",
  "health_rationale": "<1-2 sentences explaining the score>",
  "recalls": [
    {
      "campaign_number": "<string>",
      "component": "<string>",
      "summary": "<concise 1-sentence plain-English summary>",
      "urgency": "<CRITICAL | HIGH | MEDIUM | LOW>",
      "action": "<exactly what the owner should do, e.g. 'Contact your dealer immediately to schedule free repair'>",
      "safety_risk": "<boolean: true if there is a direct safety risk>"
    }
  ],
  "maintenance_items": [
    {
      "item": "<service name>",
      "status": "<OVERDUE | DUE_NOW | DUE_SOON | OK>",
      "due_at_miles": <integer or null>,
      "estimated_cost_usd": "<e.g. '$80–$120' or 'DIY: $25'>",
      "priority": <integer 1-5, 1=most urgent>,
      "note": "<optional short tip>"
    }
  ],
  "top_actions": [
    "<action 1 — most important thing to do this week>",
    "<action 2>",
    "<action 3>"
  ],
  "advisor_note": "<2-3 sentence personalized takeaway — conversational, direct, no fluff>"
}

Maintenance schedule guidelines (use mileage to determine status):
- Oil change: every 5,000–7,500 miles (synthetic), 3,000–5,000 (conventional). OVERDUE if 1,000+ past due.
- Tire rotation: every 5,000–7,500 miles
- Air filter: every 15,000–30,000 miles
- Cabin air filter: every 15,000–25,000 miles
- Brake fluid: every 30,000 miles or 2 years
- Transmission fluid: every 30,000–60,000 miles (check type)
- Spark plugs: every 30,000 miles (conventional) or 100,000 (iridium/platinum)
- Timing belt: 60,000–100,000 miles if belt-driven (not chain)
- Coolant flush: every 30,000–50,000 miles
- Battery: typical life 3–5 years / 50,000 miles

For recalls: always rate them CRITICAL if consequence mentions fire, crash, injury, or loss of control. HIGH if significant safety risk. MEDIUM/LOW for non-safety defects.

Be precise about costs. Be honest if something is urgent. Do not pad or hedge."""


async def run_agent(vehicle: dict, recalls: list, complaint_count: int, mileage: int) -> dict:
    """Send vehicle data to Claude and parse the structured JSON response."""

    user_message = f"""Analyze this vehicle and return the JSON report:

VEHICLE:
- VIN: {vehicle['vin']}
- Year: {vehicle['year']}
- Make: {vehicle['make']}
- Model: {vehicle['model']}
- Trim: {vehicle['trim']}
- Engine: {vehicle['engine']}L {vehicle['cylinders']}-cylinder
- Fuel: {vehicle['fuel_type']}
- Current Mileage: {mileage:,} miles

NHTSA DATA:
- Open Safety Recalls: {len(recalls)} recall(s)
- NHTSA Complaint Count (this model year): {complaint_count} complaints

RECALL DETAILS:
{json.dumps(recalls, indent=2) if recalls else "No open recalls found."}

Generate the complete VehicleIQ health report JSON now."""

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    raw = response.content[0].text.strip()

    # Strip markdown code fences if Claude wraps them despite instructions
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=500,
            detail=f"Agent returned invalid JSON: {e}\n\nRaw: {raw[:500]}",
        )


# ---------------------------------------------------------------------------
# FastAPI routes
# ---------------------------------------------------------------------------


class AnalyzeRequest(BaseModel):
    vin: str
    mileage: int


class AnalyzeResponse(BaseModel):
    vehicle: dict
    report: dict
    recall_count: int
    complaint_count: int


@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze(req: AnalyzeRequest):
    vin = req.vin.strip().upper()

    if len(vin) != 17:
        raise HTTPException(status_code=400, detail="VIN must be exactly 17 characters.")
    if req.mileage < 0 or req.mileage > 999999:
        raise HTTPException(status_code=400, detail="Mileage must be between 0 and 999,999.")

    # Fetch vehicle info + recalls concurrently
    vehicle = await decode_vin(vin)

    if vehicle["error_code"] not in ("0", "Unknown") and vehicle["make"] == "Unknown":
        raise HTTPException(
            status_code=400,
            detail="Could not decode VIN. Please double-check the 17-character VIN and try again.",
        )

    recalls, complaint_count = await asyncio.gather(
        get_recalls(vehicle["make"], vehicle["model"], vehicle["year"]),
        get_complaint_count(vehicle["make"], vehicle["model"], vehicle["year"]),
    )

    report = await run_agent(vehicle, recalls, complaint_count, req.mileage)

    return AnalyzeResponse(
        vehicle=vehicle,
        report=report,
        recall_count=len(recalls),
        complaint_count=complaint_count,
    )


@app.get("/health")
async def health():
    return {"status": "ok"}


# Serve the frontend — must be last so it doesn't shadow API routes
app.mount("/", StaticFiles(directory="static", html=True), name="static")
