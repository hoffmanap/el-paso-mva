"""
Convert the accumulating foreclosures_history.csv snapshot archive into a
small JSON point layer for the dashboard.

Background: El Paso County's foreclosure search form is CAPTCHA-gated and
only returns legal descriptions (see README). The county's Foreclosure
Map feed is open and geocoded but only ever shows the *next* posted sale
cycle (Texas law requires 21+ days' posting notice), so it's not a
historical archive on its own -- foreclosures/fetch_foreclosures.py snapshots
it monthly via .github/workflows/monthly-foreclosure-pull.yml and this
script turns whatever has accumulated so far into a map layer, independent
of whether there's enough history yet to use as a clustering input.

Fields kept per point: street/city/zip, sale date, and the date it was
first seen in a snapshot (so recently-added vs. long-standing postings can
be told apart later, once there's enough history for that to matter).
"""
import csv
import json

BASE = "/home/claude/el-paso-mva"

rows = list(csv.DictReader(open(f"{BASE}/foreclosures/foreclosures_history.csv")))

points = []
for r in rows:
    try:
        lat, lon = float(r["Latitude"]), float(r["Longitude"])
    except (ValueError, KeyError):
        continue
    points.append({
        "foreclosure_id": r.get("ForeclosureId"),
        "street": (r.get("Street") or "").strip(),
        "city": (r.get("City") or "").strip(),
        "zip": (r.get("ZipCode") or "").strip(),
        "sale_date": r.get("SaleDate"),
        "first_seen": r.get("snapshot_date"),
        "lat": lat, "lon": lon,
    })

snapshot_dates = sorted(set(p["first_seen"] for p in points if p["first_seen"]))

out = {
    "points": points,
    "n_snapshots": len(snapshot_dates),
    "snapshot_dates": snapshot_dates,
    "note": "Accumulating monthly snapshots of El Paso County's open Foreclosure "
            "Map feed. Not yet used as a clustering input -- shown as a standalone "
            "overlay while history builds up.",
}
json.dump(out, open(f"{BASE}/data/foreclosures.json", "w"), indent=0)
print(f"Wrote {len(points)} foreclosure points from {len(snapshot_dates)} snapshot(s): "
      f"{snapshot_dates}")
