"""
Fill in median household income for block groups where the Census Bureau
doesn't publish one at block-group resolution.

Why some block groups have no median_hh_income despite having real people
living there: median_hh_income (ACS table B19013) is a *median*, which the
Bureau only publishes when there are enough sampled households in that
geography to interpolate one reliably. Simple counts (vacancy, owner-
occupancy -- ACS tables B25002/B25003) are published for almost every
block group regardless of sample size, just with wider margins of error.
So it's common to have a block group with a real housing-unit count and
vacancy rate, but a blank/null median income -- that's the Bureau
suppressing an unreliable median, not missing data in this pipeline.

Fix: fall back to the parent Census tract's median income (tracts almost
always have enough sample to publish one) whenever the block-group value
is null, same pattern already used for days-on-market. Flagged with
`income_is_tract_fallback: true` so the dashboard can label it as an
estimate rather than presenting it as block-group-precise.

Source: ACS 2020-2024 5-year estimates, table B19013, via Census Reporter
(api.censusreporter.org) -- same keyless source used for the rest of the
ACS indicators in this pipeline.
"""
import json
import subprocess

BASE = "/home/claude/el-paso-mva"

# curl rather than urllib: Census Reporter's API returns 403 to some
# default Python HTTP clients depending on the network path, but is happy
# with curl's defaults.
url = "https://api.censusreporter.org/1.0/data/show/latest?table_ids=B19013&geo_ids=140|05000US48141"
raw = subprocess.run(["curl", "-sS", url], capture_output=True, check=True, timeout=30).stdout
acs = json.loads(raw)["data"]

# keys look like "14000US48141000106" -- strip the "14000US" prefix to get
# the 11-digit tract GEOID used elsewhere in this pipeline.
tract_income = {}
for geoid_full, tabs in acs.items():
    tract_geoid = geoid_full.split("US")[-1]
    val = tabs.get("B19013", {}).get("estimate", {}).get("B19013001")
    if val is not None and val >= 0:
        tract_income[tract_geoid] = val

geo = json.load(open(f"{BASE}/data/mva_map.geojson"))

n_filled = 0
n_still_missing = 0
for f in geo["features"]:
    p = f["properties"]
    if p.get("median_hh_income") is None:
        tract = p.get("tract")
        fallback = tract_income.get(tract)
        if fallback is not None:
            p["median_hh_income"] = fallback
            p["income_is_tract_fallback"] = True
            n_filled += 1
        else:
            n_still_missing += 1
    else:
        p["income_is_tract_fallback"] = False

json.dump(geo, open(f"{BASE}/data/mva_map.geojson", "w"))
print(f"Filled {n_filled} block groups from parent-tract income; "
      f"{n_still_missing} still missing (tract itself unpublished).")
