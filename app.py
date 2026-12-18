"""AML Adverse News Check: local web app.

Run:  python app.py   then open http://127.0.0.1:5000
"""
from __future__ import annotations

import hmac
import json
import os
import threading
import uuid
import webbrowser
from datetime import date, timedelta
from pathlib import Path

from flask import Flask, Response, abort, redirect, render_template, request, url_for

from screener.engine import ALL_SOURCES, screen_batch
from screener.export import to_excel
from screener.names import Person

BASE = Path(__file__).resolve().parent
REPORTS = BASE / "reports"
app = Flask(__name__)
MAX_NAMES = 10
APP_USER = os.environ.get("APP_USER", "aml")
APP_PASSWORD = os.environ.get("APP_PASSWORD", "")


@app.before_request
def require_password():
    """When APP_PASSWORD is set (online hosting), ask for a user name and password."""
    if not APP_PASSWORD:
        return None
    a = request.authorization
    if a and hmac.compare_digest(a.username or "", APP_USER) and hmac.compare_digest(a.password or "", APP_PASSWORD):
        return None
    return Response("Login required", 401, {"WWW-Authenticate": 'Basic realm="AML Adverse News Check"'})


def _load_run(run_id: str) -> dict:
    p = REPORTS / f"{run_id}.json"
    if not run_id.replace("-", "").isalnum() or not p.exists():
        abort(404)
    return json.loads(p.read_text(encoding="utf-8"))


@app.get("/")
def index():
    today = date.today()
    past = sorted(REPORTS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:15] if REPORTS.exists() else []
    history = []
    for p in past:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            history.append({"id": p.stem, "run_at": d["run_at"], "names": ", ".join(r["display"] for r in d["results"])})
        except Exception:
            pass
    return render_template("index.html", max_names=MAX_NAMES, sources=ALL_SOURCES, history=history,
                           default_from=(today - timedelta(days=365 * 5)).isoformat(), default_to=today.isoformat())


@app.post("/screen")
def screen():
    f = request.form
    people = []
    for i in range(MAX_NAMES):
        given = f.get(f"given_{i}", "").strip()
        family = f.get(f"family_{i}", "").strip()
        native = f.get(f"native_{i}", "").strip()
        if not (given or native):
            continue
        aliases = [a.strip() for a in f.get(f"aliases_{i}", "").split(";") if a.strip()]
        people.append(Person(given=given or native, family=family, native=native, aliases=aliases))
    if not people:
        return redirect(url_for("index"))
    try:
        start = date.fromisoformat(f.get("date_from"))
        end = date.fromisoformat(f.get("date_to"))
    except (TypeError, ValueError):
        start, end = date.today() - timedelta(days=365 * 5), date.today()
    if start > end:
        start, end = end, start
    enabled = {s for s in ALL_SOURCES if f.get(f"src_{s}")} or set(ALL_SOURCES)
    run = screen_batch(people, start, end, enabled)
    run_id = uuid.uuid4().hex[:12]
    run["id"] = run_id
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / f"{run_id}.json").write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    return redirect(url_for("results", run_id=run_id))


@app.get("/results/<run_id>")
def results(run_id):
    return render_template("results.html", run=_load_run(run_id))


@app.get("/export/<run_id>.xlsx")
def export(run_id):
    run = _load_run(run_id)
    data = to_excel(run)
    name = f"aml_screening_{run['run_at'][:10]}_{run_id}.xlsx"
    return Response(data, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    if "PORT" not in os.environ:
        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    app.run(host="0.0.0.0" if "PORT" in os.environ else "127.0.0.1", port=port, debug=False)
