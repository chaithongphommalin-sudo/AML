"""Excel export of a screening run."""
from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HEAD = PatternFill("solid", fgColor="1F3A5F")
RATING_FILL = {"High": "F8D7DA", "Medium": "FFF3CD", "Low": "E2E8F0", "No adverse hits found": "D4EDDA"}


def _sheet(ws, headers, rows, widths):
    ws.append(headers)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = HEAD
        c.alignment = Alignment(vertical="center", wrap_text=True)
    for r in rows:
        ws.append(r)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=True)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def to_excel(run: dict) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    rows = []
    for r in run["results"]:
        c = r["counts"]
        rows.append([r["display"], r["rating"], c["sanction"], c["prosecution"], c["court_action"], c["allegation"],
                     c["adverse_media"], c["other"], len(r["social"]), r["period"]["from"], r["period"]["to"],
                     ", ".join(r["searched_names"]), "; ".join(f"{e['source']}: {e['error']}" for e in r["errors"])])
    _sheet(ws, ["Name", "Rating", "Local/regional sanction", "Prosecution", "Court action", "Allegation",
                "Adverse media", "Other mentions", "Social profiles", "From", "To", "Names searched", "Source errors"],
           rows, [28, 14, 12, 12, 12, 12, 12, 12, 10, 12, 12, 40, 50])
    for i, r in enumerate(run["results"], 2):
        ws.cell(row=i, column=2).fill = PatternFill("solid", fgColor=RATING_FILL.get(r["rating"], "FFFFFF"))
    ws.cell(row=len(rows) + 3, column=1, value=f"Run at {run['run_at']}. Results are leads for analyst review, not confirmed matches.")

    hs = wb.create_sheet("Hits")
    rows = []
    for r in run["results"]:
        for cat in r["categories"]:
            for h in cat["hits"]:
                rows.append([r["display"], cat["label"], h["risk_score"], h["match"], h["match_score"], h["title"],
                             h.get("snippet", ""), h.get("date", ""), h.get("source", ""), h["url"],
                             ", ".join(h["keywords"]), ", ".join(h["all_categories"]), h["found_by"], "", ""])
    _sheet(hs, ["Name", "Category", "Risk score", "Match", "Match score", "Headline", "Snippet", "Date", "Source",
                "Link", "Risk keywords", "All categories", "Found by", "Analyst decision", "Analyst notes"],
           rows, [24, 22, 9, 18, 9, 50, 60, 11, 20, 45, 30, 30, 26, 18, 30])
    for row in hs.iter_rows(min_row=2, min_col=10, max_col=10):
        for c in row:
            if c.value:
                c.hyperlink = c.value
                c.font = Font(color="0563C1", underline="single")

    ss = wb.create_sheet("Social media")
    rows = []
    for r in run["results"]:
        for s in r["social"]:
            rows.append([r["display"], s["platform"], s["match"], s["title"], s.get("snippet", ""), s["url"]])
        for im in r["images"]:
            rows.append([r["display"], "Photo (image search)", "Unverified", im.get("title", ""), im.get("source", ""), im.get("url", "")])
    _sheet(ss, ["Name", "Platform", "Match", "Title", "Snippet", "Link"], rows, [24, 18, 14, 45, 60, 50])
    bio = BytesIO()
    wb.save(bio)
    return bio.getvalue()
