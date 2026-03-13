"""
UC-0A — Complaint Classifier
Deterministic rule-based classifier built using the
RICE → agents.md → skills.md → CRAFT workflow.

Categories (exact strings):
  Pothole, Flooding, Streetlight, Waste, Noise,
  Road Damage, Heritage Damage, Heat Hazard, Drain Blockage, Other

Priority levels:
  Urgent  — if any severity keyword found
  Standard — default
  Low     — minor / cosmetic issues

Severity keywords that trigger Urgent:
  injury, child, school, hospital, ambulance, fire, hazard, fell, collapse
"""
import argparse
import csv
import re
import sys


# ── keyword → category mapping ───────────────────────────────────────────
# Order matters: first match wins.  More specific patterns come first.
CATEGORY_RULES = [
    # Heat Hazard — melting, temperature, burns, heat, bubbling surfaces
    {
        "category": "Heat Hazard",
        "keywords": [
            "melting", "temperature", "°c", "heat", "burns",
            "bubbling", "heatwave", "unbearable", "storing heat",
            "dangerous temperatures", "sticking", "full sun",
        ],
    },
    # Heritage Damage — heritage, historic, lamp post, cobblestones, museum, defaced
    {
        "category": "Heritage Damage",
        "keywords": [
            "heritage", "historic", "lamp post", "cobblestone",
            "museum", "defaced", "billboard", "heritage stone",
            "ancient step well", "heritage zone",
        ],
    },
    # Drain Blockage — drain blocked, drain blockage, stormwater drain
    {
        "category": "Drain Blockage",
        "keywords": [
            "drain blocked", "drain blockage", "blocked drain",
            "stormwater drain", "drain completely blocked",
            "mosquito breeding", "draining directly",
            "main drain blocked",
        ],
    },
    # Flooding — flooded, flooding, floods, knee-deep, rainwater, submerged
    {
        "category": "Flooding",
        "keywords": [
            "flooded", "flooding", "floods", "knee-deep",
            "flood", "rainwater", "submerged",
            "standing in water", "channel rainwater",
        ],
    },
    # Pothole — pothole, potholes, tyre damage, tyre blowout
    {
        "category": "Pothole",
        "keywords": [
            "pothole", "potholes",
            "tyre damage", "tyre blowout",
        ],
    },
    # Streetlight — streetlight, unlit, lights out, darkness, substation, wiring theft, sparking, flickering
    {
        "category": "Streetlight",
        "keywords": [
            "streetlight", "street light", "unlit", "lights out",
            "darkness", "substation", "wiring theft",
            "sparking", "flickering", "very dark",
        ],
    },
    # Noise — music, noise, amplifier, drilling, band playing, idling engines
    {
        "category": "Noise",
        "keywords": [
            "music", "noise", "amplifier", "drilling",
            "band playing", "idling", "engines on",
            "audible", "midnight",
        ],
    },
    # Waste — waste, garbage, overflowing", rubbish, bins, dead animal, not removed, not cleared
    {
        "category": "Waste",
        "keywords": [
            "waste", "garbage", "overflowing", "rubbish",
            "bins", "dead animal", "not removed",
            "not cleared", "dump", "dumped",
            "health risk", "health concern",
        ],
    },
    # Road Damage — road surface, subsidence, cracked, sinking, collapsed, buckled,
    #               crater, broken bench, upturned paving, manhole, footpath
    {
        "category": "Road Damage",
        "keywords": [
            "road surface", "subsidence", "subsided",
            "cracked", "sinking", "collapsed", "buckled",
            "crater", "broken bench", "upturned paving",
            "manhole", "footpath", "paving", "road collapsed",
            "road dividers", "split branches", "fall risk",
            "broken", "roof glass broken", "irrigation system broken",
        ],
    },
]

# Severity keywords that MUST trigger Urgent priority (from README)
SEVERITY_KEYWORDS = [
    "injury", "child", "school", "hospital",
    "ambulance", "fire", "hazard", "fell", "collapse",
]


def _lower(text: str) -> str:
    """Lowercase + collapse whitespace."""
    return re.sub(r"\s+", " ", text.lower().strip())


def classify_complaint(row: dict) -> dict:
    """
    Classify a single complaint row.
    Returns dict with keys: complaint_id, category, priority, reason, flag
    """
    complaint_id = row.get("complaint_id", "")
    description = (row.get("description") or "").strip()

    # ── handle empty / null description ──────────────────────────────────
    if not description:
        return {
            "complaint_id": complaint_id,
            "category": "Other",
            "priority": "Low",
            "reason": "No description provided",
            "flag": "NEEDS_REVIEW",
        }

    desc_lower = _lower(description)

    # ── determine category ───────────────────────────────────────────────
    category = "Other"
    matched_keyword = ""
    for rule in CATEGORY_RULES:
        for kw in rule["keywords"]:
            if kw in desc_lower:
                category = rule["category"]
                matched_keyword = kw
                break
        if category != "Other":
            break

    # ── determine priority ───────────────────────────────────────────────
    priority = "Standard"
    severity_match = ""
    for kw in SEVERITY_KEYWORDS:
        if kw in desc_lower:
            priority = "Urgent"
            severity_match = kw
            break

    # ── build reason ─────────────────────────────────────────────────────
    if matched_keyword and severity_match:
        reason = (
            f"Classified as {category} because description mentions "
            f"'{matched_keyword}'; marked Urgent due to '{severity_match}'."
        )
    elif matched_keyword:
        reason = (
            f"Classified as {category} because description mentions "
            f"'{matched_keyword}'."
        )
    else:
        reason = "No strong keyword match found in description."

    # ── determine flag ───────────────────────────────────────────────────
    flag = ""
    if category == "Other":
        flag = "NEEDS_REVIEW"

    return {
        "complaint_id": complaint_id,
        "category": category,
        "priority": priority,
        "reason": reason,
        "flag": flag,
    }


def batch_classify(input_path: str, output_path: str):
    """
    Read input CSV, classify each row, write results CSV.
    Must: flag nulls, not crash on bad rows, produce output even if some rows fail.
    """
    # ── read input ───────────────────────────────────────────────────────
    try:
        with open(input_path, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            fieldnames = list(reader.fieldnames or [])
            records = list(reader)
    except Exception as e:
        print(f"Error reading {input_path}: {e}", file=sys.stderr)
        sys.exit(1)

    if not fieldnames:
        print(f"Error: {input_path} has no column headers.", file=sys.stderr)
        sys.exit(1)

    # ── prepare output columns ───────────────────────────────────────────
    extra_cols = ["category", "priority", "reason", "flag"]
    out_fieldnames = fieldnames + [c for c in extra_cols if c not in fieldnames]

    # ── classify and write ───────────────────────────────────────────────
    with open(output_path, mode="w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=out_fieldnames)
        writer.writeheader()

        for idx, row in enumerate(records, start=1):
            try:
                result = classify_complaint(row)
            except Exception as e:
                print(f"Row {idx} failed ({e}), writing fallback.", file=sys.stderr)
                result = {
                    "complaint_id": row.get("complaint_id", ""),
                    "category": "Other",
                    "priority": "Low",
                    "reason": f"Classification error: {e}",
                    "flag": "NEEDS_REVIEW",
                }

            out_row = dict(row)
            out_row["category"] = result.get("category", "Other")
            out_row["priority"] = result.get("priority", "Standard")
            out_row["reason"] = result.get("reason", "")
            out_row["flag"] = result.get("flag", "")

            writer.writerow(out_row)

    print(f"Classified {len(records)} rows -> {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="UC-0A Complaint Classifier")
    parser.add_argument("--input", required=True, help="Path to test_[city].csv")
    parser.add_argument("--output", required=True, help="Path to write results CSV")
    args = parser.parse_args()
    batch_classify(args.input, args.output)
    print(f"Done. Results written to {args.output}")
