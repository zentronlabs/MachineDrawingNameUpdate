import csv
import glob
import os

import pymupdf

BASE = r"D:\Drawing Editor\Output"
OUTDIR = os.path.join(BASE, "Stamped_v2")
REPORT = os.path.join(OUTDIR, "Odoo_Stamping_Report.csv")
ARIAL = r"C:\Windows\Fonts\arial.ttf"
FONT = pymupdf.Font(fontfile=ARIAL)

MAPPING = [
    ("20-032-09-008", "HT-01-G-CO-1/3-08", None),
    ("20-002-25-002", "HT-02-01-TE-02", None),
    ("20-009-40-001", "HT-02-03-D-1/1-01", None),
    ("20-002-06-001", "HT-02-03-S5-01", None),
    ("20-002-06-002", "HT-02-03-S5-02", "HT-02-01-S5-02"),
    ("20-004-02-057", "HT-04-02-S1-31", None),
    ("20-004-03-010", "HT-04-02-S2-10", None),
    ("20-004-04-029", "HT-04-02-S3-029", None),
    ("20-004-05-019", "HT-04-02-S4-19", None),
    ("20-004-01-017", "HT-04-02-SI-18", None),
    ("20-008-13-047", "HT-W-02-DR-57", None),
]


def line_art(page):
    vs, hs = [], []
    for dr in page.get_drawings():
        rr = dr["rect"]
        if rr.width < 1.2 and rr.height > 2:
            vs.append((rr.x0, rr.y0, rr.y1))
        if rr.height < 1.2 and rr.width > 2:
            hs.append((rr.y0, rr.x0, rr.x1))
    return vs, hs


def find_cell(page, label, vs, hs):
    lx0, ly0, lx1, ly1 = label
    lefts = [v for v in vs if v[0] <= lx0 + 0.6 and v[1] <= ly0 + 1 and v[2] >= ly1 - 1]
    rights = [v for v in vs if v[0] >= lx1 - 0.6 and v[1] <= ly0 + 1 and v[2] >= ly1 - 1]
    if not lefts or not rights:
        return None
    L = max(lefts, key=lambda v: v[0])[0]
    R = min(rights, key=lambda v: v[0])[0]
    tops = [h for h in hs if h[0] <= ly0 + 0.6 and h[1] <= L + 1 and h[2] >= R - 1]
    bots = [h for h in hs if h[0] >= ly1 - 0.6 and h[1] <= L + 1 and h[2] >= R - 1]
    if not tops or not bots:
        return None
    T = max(tops, key=lambda h: h[0])[0]
    B = min(bots, key=lambda h: h[0])[0]
    return pymupdf.Rect(L, T, R, B)


def span_for_rect(page, rect):
    best = None
    for b in page.get_text("dict")["blocks"]:
        if b.get("type") != 0:
            continue
        for l in b["lines"]:
            for s in l["spans"]:
                sr = pymupdf.Rect(s["bbox"])
                if sr.intersects(rect):
                    inter = sr & rect
                    area = inter.width * inter.height
                    if best is None or area > best[0]:
                        best = (area, s)
    return best[1] if best else None


def plan_page(page, part, old_display, typo):
    labels = page.search_for("DWG NO:")
    if not labels:
        return [], ["No DWG NO: label found"]
    vs, hs = line_art(page)
    plans = []
    notes = []
    for label in labels:
        cell = find_cell(page, label, vs, hs)
        if cell is None:
            notes.append("DWG NO: label found but cell borders not found")
            continue
        found = []
        for code in [old_display] + ([typo] if typo else []):
            for r in page.search_for(code, clip=cell):
                found.append((code, r))
        if not found:
            notes.append("DWG NO cell is blank; skipped")
            continue
        uniq = []
        for code, r in found:
            if not any(
                abs(r.x0 - u[1].x0) < 0.5 and abs(r.y0 - u[1].y0) < 0.5
                for u in uniq
            ):
                uniq.append((code, r))
        for code, old_rect in uniq:
            sp = span_for_rect(page, old_rect)
            base_size = sp["size"] if sp else 12.0
            new_line = part + " @ " + old_display
            plans.append(
                dict(
                    label=label,
                    cell=cell,
                    old_code=code,
                    old_rect=old_rect,
                    base_size=base_size,
                    new_line=new_line,
                )
            )
    return plans, notes


def place_text(font, text, base_size, label, cell):
    margin_x = 2.0
    margin_y = 2.0
    avail_w = cell.width - 2 * margin_x
    base_w = font.text_length(text, base_size)
    size = base_size if base_w <= avail_w else base_size * avail_w / base_w
    w = font.text_length(text, size)
    x = cell.x0 + (cell.width - w) / 2.0
    area_top = label.y1 + margin_y
    area_bottom = cell.y1 - margin_y
    h = (font.ascender - font.descender) * size
    if h > (area_bottom - area_top):
        size *= (area_bottom - area_top) / h
        w = font.text_length(text, size)
        x = cell.x0 + (cell.width - w) / 2.0
        h = (font.ascender - font.descender) * size
    top = area_top + ((area_bottom - area_top) - h) / 2.0
    baseline = top + font.ascender * size
    return x, baseline, size, w


def verify_page(page, part, old_display, typo, expectations, cell, label):
    issues = []
    if not page.search_for("DWG NO:"):
        issues.append("label missing after processing")
    spans = []
    for b in page.get_text("dict")["blocks"]:
        if b.get("type") != 0:
            continue
        for l in b["lines"]:
            for s in l["spans"]:
                sr = pymupdf.Rect(s["bbox"])
                if sr.intersects(cell):
                    spans.append(s)
    for exp in expectations:
        new_line = exp["new_line"]
        hits = [s for s in spans if new_line in s["text"]]
        if not hits:
            issues.append("new line not found: %s" % new_line)
        else:
            sb = pymupdf.Rect(hits[0]["bbox"])
            if not cell.contains(sb):
                issues.append("new line outside cell: %s" % [round(v, 2) for v in sb])
            if sb.intersects(label):
                issues.append("new line overlaps DWG NO: label")
            exp["new_bbox"] = sb
        if typo and page.search_for(typo):
            issues.append("typo still present: %s" % typo)
        old_hits = [
            s
            for s in spans
            if old_display in s["text"] and not s["text"].strip().startswith(part)
        ]
        if old_hits:
            issues.append("standalone old number still present")
    return issues


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    rows = []
    errors = []
    total_files = 0
    total_occurrences = 0
    total_typos = 0
    total_skipped = 0

    for part, old_display, typo in MAPPING:
        src = glob.glob(os.path.join(BASE, part + " *"))
        if len(src) != 1:
            errors.append("Source lookup failed for %s: %d matches" % (part, len(src)))
            continue
        src = src[0]
        total_files += 1
        dst = os.path.join(OUTDIR, os.path.basename(src))
        doc = pymupdf.open(src)
        print("Processing", os.path.basename(src), "pages", len(doc))
        for pno, page in enumerate(doc):
            plans, notes = plan_page(page, part, old_display, typo)
            if not plans:
                total_skipped += 1
                for note in notes:
                    rows.append(
                        dict(
                            source=os.path.basename(src),
                            page=pno + 1,
                            odoo_part=part,
                            original_number="",
                            corrected_number=old_display,
                            new_line="",
                            font_size="",
                            cell="",
                            new_bbox="",
                            status="SKIPPED",
                            notes=note,
                        )
                    )
                continue
            for pl in plans:
                page.add_redact_annot(pl["old_rect"], fill=None)
            page.apply_redactions(
                images=pymupdf.PDF_REDACT_IMAGE_NONE,
                graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
                text=pymupdf.PDF_REDACT_TEXT_REMOVE,
            )
            for pl in plans:
                if page.search_for(pl["old_code"], clip=pl["cell"]):
                    errors.append(
                        "Redaction failed on %s page %d for %s"
                        % (os.path.basename(src), pno + 1, pl["old_code"])
                    )
            placements = []
            for pl in plans:
                x, baseline, size, w = place_text(
                    FONT, pl["new_line"], pl["base_size"], pl["label"], pl["cell"]
                )
                page.insert_text(
                    (x, baseline),
                    pl["new_line"],
                    fontname="Arial",
                    fontfile=ARIAL,
                    fontsize=size,
                    color=(0, 0, 0),
                    set_simple=1,
                )
                placements.append(
                    dict(pl=pl, x=x, baseline=baseline, size=size, width=w)
                )
            issues = verify_page(
                page, part, old_display, typo, plans, plans[0]["cell"], plans[0]["label"]
            )
            for pl, pl_info in zip(plans, placements):
                status = "OK"
                note = ""
                if issues:
                    status = "CHECK"
                    note = "; ".join(issues)
                if pl["old_code"] != old_display:
                    note = (note + "; " if note else "") + "typo corrected from %s" % pl["old_code"]
                    total_typos += 1
                bbox = pl.get("new_bbox")
                rows.append(
                    dict(
                        source=os.path.basename(src),
                        page=pno + 1,
                        odoo_part=part,
                        original_number=pl["old_code"],
                        corrected_number=old_display,
                        new_line=pl["new_line"],
                        font_size=round(pl_info["size"], 2),
                        cell="[%.2f, %.2f, %.2f, %.2f]" % tuple(pl["cell"]),
                        new_bbox="" if bbox is None else "[%.2f, %.2f, %.2f, %.2f]" % tuple(bbox),
                        status=status,
                        notes=note,
                    )
                )
                total_occurrences += 1
        doc.save(dst, garbage=4, deflate=True)
        doc.close()
        print("  saved", dst)

    with open(REPORT, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "source",
                "page",
                "odoo_part",
                "original_number",
                "corrected_number",
                "new_line",
                "font_size",
                "cell",
                "new_bbox",
                "status",
                "notes",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    print("files", total_files, "occurrences", total_occurrences, "typos", total_typos, "skipped", total_skipped)
    print("errors", len(errors))
    for e in errors:
        print("ERROR:", e)
    print("report", REPORT)


if __name__ == "__main__":
    main()
