"""Command-line screening, e.g.:
python screen_cli.py --given Somchai --family Phommachanh --native "ສົມໃຈ ພົມມະຈັນ" --from 2020-01-01 --to 2026-12-31
"""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path

from screener.engine import screen_batch
from screener.export import to_excel
from screener.names import Person

ap = argparse.ArgumentParser()
ap.add_argument("--given", required=True)
ap.add_argument("--family", default="")
ap.add_argument("--native", default="")
ap.add_argument("--aliases", default="", help="semicolon separated")
ap.add_argument("--from", dest="start", default=(date.today() - timedelta(days=365 * 5)).isoformat())
ap.add_argument("--to", dest="end", default=date.today().isoformat())
ap.add_argument("--xlsx", default="")
a = ap.parse_args()
p = Person(a.given, a.family, a.native, [x.strip() for x in a.aliases.split(";") if x.strip()])
run = screen_batch([p], date.fromisoformat(a.start), date.fromisoformat(a.end))
r = run["results"][0]
print(f"{r['display']}: {r['rating']}  ({r['queries_run']} searches)")
for c in r["categories"]:
    for h in c["hits"][:10]:
        print(f"  [{c['label']}] {h['match']} {h['match_score']}% | {h['date'] or '----------'} | {h['title'][:90]} | {h['url']}")
for s in r["social"][:10]:
    print(f"  [Social: {s['platform']}] {s['title'][:80]} | {s['url']}")
for e in r["errors"]:
    print(f"  ! {e['source']}: {e['error']}")
if a.xlsx:
    Path(a.xlsx).write_bytes(to_excel(run))
    print("Saved", a.xlsx)
