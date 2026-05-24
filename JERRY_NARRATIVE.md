# Jerry.ai Application Narrative — VehicleIQ

## Jerry Application Narrative

Car ownership is full of information asymmetry: dealers know what's wrong with your vehicle before you do, and most people only discover open recalls when something fails. I built VehicleIQ to flip that — an agent that chains three NHTSA APIs (VIN decode, recalls, complaints) with a Claude synthesis layer to produce a structured health report in under 10 seconds. When I dug into Jerry's product after building it, I realized I'd independently arrived at the same core insight behind GarageGuard: vehicle health features aren't a revenue center, they're a moat — free utility that keeps owners in your app between renewal cycles and protects the insurance commission flywheel that actually drives the business. The interesting engineering decision was structuring the Claude prompt to output typed JSON with urgency classifications, so the frontend could render recalls as CRITICAL/HIGH/MEDIUM without a second LLM call to format them. What I'd build next inside a product like Jerry: a lightweight model that scores each user's "churn risk at renewal" based on their engagement with GarageGuard features — owners who actively track maintenance are far more likely to re-bind, and that signal should be feeding the retention team.

---

## LinkedIn Featured blurb (shorter, for caption)

Built VehicleIQ — an AI agent that decodes your VIN, fetches live NHTSA recall data, and generates a prioritized vehicle health report in seconds. Real government data + Claude AI synthesis → health score, recall urgency, maintenance schedule, and a 3-item action plan. Live demo: [link]

---

## Notes on customization

- Swap "Claude" for "an LLM" if you want to sound stack-agnostic
- The "what surprised me" hook (NHTSA complaint volume) is specific and true — it demonstrates you actually built and ran it, not just described it
- The business model callout ("retention infrastructure," "commission flywheel") signals you think like a PM, not just an engineer or a user
- The "what's next" in the alt version (churn risk scoring on GarageGuard engagement) is deliberately product-specific to Jerry — it shows you've thought about their roadmap, not just the technology
- If space is tight, cut the business model sentence — the technical detail is the minimum; the business model line is the bonus that separates you from other builder-candidates
