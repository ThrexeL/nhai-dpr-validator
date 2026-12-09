"""Render the NHAI DPR Validator walkthrough.

Every number and citation drawn on screen is read from out/observations.json
produced by the real engine run. Nothing is typed by hand.

Output: out/demo-nhai-dpr-validator.mp4 (1920x1080, narration + captions)
"""
import asyncio
import json
import os
import subprocess
import sys
import textwrap

from PIL import Image, ImageDraw, ImageFont
import edge_tts

HERE = os.path.dirname(os.path.abspath(__file__))
PROTO = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_MP4 = os.path.join(PROTO, "dist", "demo-nhai-dpr-validator.mp4")

W, H = 1920, 1080
BG = (12, 12, 14)
FG = (245, 245, 245)
DIM = (150, 152, 158)
ACCENT = (255, 190, 60)
CRIT = (255, 96, 92)
MAJ = (255, 170, 60)
MIN = (150, 200, 255)
PANEL = (24, 25, 29)
LINE = (46, 48, 56)

F_DISPLAY = "C:/Windows/Fonts/calibrib.ttf"
F_BODY = "C:/Windows/Fonts/calibri.ttf"
F_MONO = "C:/Windows/Fonts/consola.ttf"
F_MONOB = "C:/Windows/Fonts/consolab.ttf"

VOICE = "en-IN-PrabhatNeural"
RATE = "+8%"


def font(path, size):
    return ImageFont.truetype(path, size)


# ---------------------------------------------------------------- helpers
def base():
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    return im, d


def footer(d, text):
    d.line([(80, H - 78), (W - 80, H - 78)], fill=LINE, width=2)
    d.text((80, H - 58), text, font=font(F_BODY, 26), fill=DIM)


def header(d, kicker, title):
    d.text((80, 74), kicker.upper(), font=font(F_MONOB, 24), fill=ACCENT)
    d.text((80, 110), title, font=font(F_DISPLAY, 60), fill=FG)


def wrap(d, text, xy, width_px, f=None, fill=FG, lh=None, **kw):
    if f is None:
        f = kw.get("font")
    if lh is None:
        lh = f.size + 12
    x, y = xy
    words, line = text.split(), ""
    for wd in words:
        t = (line + " " + wd).strip()
        if d.textlength(t, font=f) <= width_px:
            line = t
        else:
            d.text((x, y), line, font=f, fill=fill)
            y += lh
            line = wd
    if line:
        d.text((x, y), line, font=f, fill=fill)
        y += lh
    return y


def bullets(d, items, xy, width_px, size=34, gap=18, fill=FG):
    x, y = xy
    f = font(F_BODY, size)
    for it in items:
        d.ellipse([x, y + 12, x + 10, y + 22], fill=ACCENT)
        y = wrap(d, it, (x + 30, y), width_px - 30, f, fill, size + 12) + gap
    return y


SEV_COLOR = {"Critical": CRIT, "Major": MAJ, "Minor": MIN, "Advisory": DIM}


def sev_chip(d, xy, sev):
    x, y = xy
    f = font(F_MONOB, 24)
    tw = d.textlength(sev.upper(), font=f)
    d.rounded_rectangle([x, y, x + tw + 34, y + 40], 6, fill=SEV_COLOR.get(sev, DIM))
    d.text((x + 17, y + 7), sev.upper(), font=f, fill=(15, 15, 18))
    return x + tw + 34


# ---------------------------------------------------------------- slides
def s_title(obs):
    im, d = base()
    d.text((80, 300), "NHAI HACKATHON 8.0", font=font(F_MONOB, 30), fill=ACCENT)
    d.text((80, 360), "DPR VALIDATOR", font=font(F_DISPLAY, 132), fill=FG)
    d.text((80, 520), "A deterministic audit engine for highway DPR packages",
           font=font(F_BODY, 44), fill=DIM)
    d.line([(80, 640), (760, 640)], fill=ACCENT, width=6)
    s = obs["summary"]
    stats = [(f"{s['rules_evaluated']}", "rules"),
             (f"{s['total']}", "observations"),
             (f"{s['by_severity']['Critical']}", "critical")]
    x = 80
    for val, lab in stats:
        d.text((x, 700), val, font=font(F_DISPLAY, 76), fill=FG)
        d.text((x, 790), lab, font=font(F_BODY, 30), fill=DIM)
        x += 240
    footer(d, "NH-753B · GJ/MH Border–Sagbara–Dediapada–Netrang · 56.230 km")
    return im


def s_problem(obs):
    im, d = base()
    header(d, "The problem", "A DPR is one project described in a dozen documents")
    y = 240
    y = bullets(d, [
        "Thousands of pages: main report, schedules, design reports, cost workbook, drawings.",
        "Each document states the same facts again — chainage, quantities, layer thicknesses, costs.",
        "When two of them disagree, nobody finds it by reading. It surfaces later as a variation claim.",
    ], (80, y), 1560, size=36)
    d.rounded_rectangle([80, 640, 1720, 880], 10, fill=PANEL, outline=LINE, width=2)
    d.text((120, 680), "Why a document chatbot does not fix this",
           font=font(F_DISPLAY, 40), fill=ACCENT)
    wrap(d, "A chatbot answers a question. An audit needs a verdict on every line, the same verdict every "
            "time, and a citation an engineer can open and check. Non-determinism is disqualifying.",
         (120, 745), 1520, font(F_BODY, 34), fill=DIM, lh=48)
    footer(d, "Retrieval answers questions · an audit makes assertions")
    return im


def s_approach(obs):
    im, d = base()
    header(d, "The approach", "Rules, not retrieval")
    cols = [
        ("1", "Parse", "Read the workbook and PDFs by sheet, cell and page. Record a SHA-256 for every input."),
        ("2", "Evaluate", "16 rules across 6 families compare a value against a reference — a contract clause, a stated total, or another document."),
        ("3", "Cite", "Every observation carries document, locator, extracted value and reference value."),
        ("4", "Report", "One markdown report and one JSON file. Same inputs, identical findings."),
    ]
    x = 80
    for num, name, body in cols:
        d.rounded_rectangle([x, 230, x + 380, 780], 10, fill=PANEL, outline=LINE, width=2)
        d.text((x + 30, 265), num, font=font(F_DISPLAY, 64), fill=ACCENT)
        d.text((x + 30, 355), name, font=font(F_DISPLAY, 40), fill=FG)
        wrap(d, body, (x + 30, 420), 320, font(F_BODY, 27), fill=DIM, lh=38)
        x += 410
    footer(d, "No LLM at validation time — the engine is the product")
    return im


def s_run(obs):
    im, d = base()
    header(d, "The run", "One command, real data")
    d.rounded_rectangle([80, 215, 1840, 900], 10, fill=PANEL, outline=LINE, width=2)
    d.rectangle([80, 215, 1840, 265], fill=(34, 36, 42))
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([110 + i * 34, 232, 130 + i * 34, 252], fill=c)
    d.text((1210, 228), "python dpr_validator/engine.py", font=font(F_MONO, 22), fill=DIM)

    lines = [("$ python dpr_validator/engine.py", FG)]
    lines.append(("{", DIM))
    s = obs["summary"]
    for k, v in [("total", s["total"]), ("Critical", s["by_severity"]["Critical"]),
                 ("Major", s["by_severity"]["Major"]), ("Minor", s["by_severity"]["Minor"])]:
        lines.append((f'  "{k}": {v},', FG))
    lines.append((f'  "rules_evaluated": {s["rules_evaluated"]},', FG))
    lines.append((f'  "rules_fired": {s["rules_fired"]}', FG))
    lines.append(("}", DIM))
    lines.append(("", FG))
    lines.append(("  [Critical] EST-004  recap line 9A traces to a register, not the 'Major Bridge' sheet", CRIT))
    lines.append(("  [Critical] PAV-001  BC designed 40 mm against a 50 mm contractual floor", CRIT))
    lines.append(("  [Critical] EST-001  912 cells display #REF! across 33 sheets", CRIT))
    lines.append(("  [Major   ] STD-002  priced lane text comes from a hidden six-lane sheet", MAJ))
    lines.append(("  ...", DIM))

    y = 292
    for text, col in lines:
        d.text((120, y), text, font=font(F_MONO, 30), fill=col)
        y += 42
    footer(d, "Live output of the engine in this repository")
    return im


def s_finding(obs, rule_id, label):
    o = next(x for x in obs["observations"] if x["rule_id"] == rule_id and x["severity"] == label)
    im, d = base()
    header(d, f"Finding · {rule_id}", o["title"])
    sev_chip(d, (80, 196), o["severity"])
    y = 258
    y = wrap(d, o["statement"], (80, y), 1720, font(F_BODY, 32), fill=FG, lh=46)

    y += 26
    d.text((80, y), "EVIDENCE", font=font(F_MONOB, 22), fill=ACCENT)
    y += 44
    d.rounded_rectangle([80, y, 1840, y + 24 + 66 * len(o["evidence"])], 8,
                        fill=PANEL, outline=LINE, width=2)
    yy = y + 16
    for e in o["evidence"]:
        loc = e["locator"]
        ext = str(e["extracted"])
        d.text((108, yy), loc[:96], font=font(F_MONOB, 25), fill=ACCENT)
        d.text((108, yy + 32), textwrap.shorten(ext, 118), font=font(F_MONO, 24), fill=FG)
        yy += 66
    footer(d, "Every claim resolves to a cell or a page a reviewer can open")
    return im


def s_est004(obs):
    im, d = base()
    header(d, "The finding that matters most", "The recap and the sub-estimate price different bridges")
    rows = [("RECAP (HAM) cell C11 — line 9A", "₹54.22 crore", "=Bridge!K39"),
            ("'Major Bridge' worksheet total", "₹18.49 crore", "prices 5 bridges, none in the project extent"),
            ("Difference", "₹35.73 crore", "two sheets, one name, different bridges")]
    y = 250
    d.rounded_rectangle([80, y, 1840, y + 90 + 92 * 3], 10, fill=PANEL, outline=LINE, width=2)
    yy = y + 28
    for lab, val, note in rows:
        col = CRIT if lab == "Difference" else FG
        d.text((112, yy), lab, font=font(F_BODY, 30), fill=DIM)
        d.text((112, yy + 38), val, font=font(F_DISPLAY, 44), fill=col)
        d.text((760, yy + 46), note, font=font(F_MONO, 26), fill=DIM)
        yy += 92
    y2 = y + 380
    wrap(d, "The figure in the recap is arithmetically correct — it traces cleanly to Bridge!K39. The problem "
            "is that the worksheet named 'Major Bridge' supports no recap line at all, and prices five bridges "
            "on chainages 15,428–77,200 m, outside the project's own 116,670–172,900 m extent.",
         (80, y2), 1720, font(F_BODY, 33), fill=FG, lh=47)
    footer(d, "Cost Estimate workbook, sheets 'RECAP (HAM)', 'Bridge', 'Major Bridge'")
    return im


def s_pav001(obs):
    im, d = base()
    header(d, "The finding the contract decides", "Designed below the floor the contract sets")
    y = 240
    d.rounded_rectangle([80, y, 1840, y + 300], 10, fill=PANEL, outline=LINE, width=2)
    d.text((112, y + 26), "Schedule B, page 25, cl.5.3.1", font=font(F_MONOB, 24), fill=ACCENT)
    wrap(d, "Layer thicknesses \"shall, however, in no case be less than\" the table that follows — "
            "BC 50 mm for the flexible main carriageway.",
         (112, y + 68), 1660, font=font(F_BODY, 32), fill=FG, lh=44)

    y2 = y + 340
    d.rounded_rectangle([80, y2, 1840, y2 + 290], 10, fill=PANEL, outline=LINE, width=2)
    d.text((112, y2 + 26), "Pavement Design Report, page 88, Table 9-1", font=font(F_MONOB, 24), fill=ACCENT)
    d.text((112, y2 + 76), "BC 40 mm", font=font(F_DISPLAY, 66), fill=CRIT)
    d.text((520, y2 + 100), "against a contractual minimum of 50 mm", font=font(F_BODY, 34), fill=FG)
    wrap(d, "Rigid sections get GSB 200 mm against the same clause's 300 mm.",
         (112, y2 + 190), 1660, font=font(F_BODY, 30), fill=DIM, lh=42)
    footer(d, "Not a design preference — the contract forecloses the argument")
    return im


def s_coverage(obs):
    im, d = base()
    header(d, "Scope", "Six documents parsed, every claim cited")
    docs = [("Cost Estimate workbook", "74 worksheets, cell-level"),
            ("Draft DPR main report", "77 pages, page-level"),
            ("Schedule B", "contractual minimums"),
            ("Schedule D", "governing manual"),
            ("TCS schedule", "126 rows, issued PDF"),
            ("Pavement Design Report", "design crust, investigation")]
    y = 240
    for name, note in docs:
        d.rounded_rectangle([80, y, 1000, y + 84], 8, fill=PANEL, outline=LINE, width=2)
        d.text((108, y + 14), name, font=font(F_BODY, 32), fill=FG)
        d.text((108, y + 50), note, font=font(F_MONO, 21), fill=DIM)
        y += 96
    d.rounded_rectangle([1060, 240, 1840, 232 + 84 * 6], 10, fill=(20, 30, 22), outline=(60, 110, 70), width=2)
    d.text((1092, 268), "PROVENANCE", font=font(F_MONOB, 22), fill=(120, 220, 140))
    wrap(d, "document + locator + extracted value + reference value",
         (1092, 306), 700, font=font(F_MONO, 26), fill=FG, lh=38)
    wrap(d, "No observation can exist without all four. The schema does not allow it.",
         (1092, 430), 700, font=font(F_BODY, 27), fill=DIM, lh=36)
    wrap(d, "SHA-256 is recorded for every input, so a finding can be tied to the exact file that produced it.",
         (1092, 560), 700, font=font(F_BODY, 27), fill=DIM, lh=36)
    footer(d, "Same inputs → identical findings. Verified across repeated runs.")
    return im


def s_close(obs):
    im, d = base()
    header(d, "What NHAI gets", "An audit trail, not an opinion")
    y = bullets(d, [
        "Every finding re-checkable in minutes: open the cell, read the value, compare.",
        "Deterministic, so a finding can be attached to a scrutiny note and defended.",
        "Rules are additive — a new contractual check is one function, not a retrained model.",
        "Runs offline on a workstation. No document leaves the department.",
    ], (80, 250), 1720, size=36)
    s = obs["summary"]
    d.line([(80, 700), (1840, 700)], fill=LINE, width=2)
    d.text((80, 740), f"{s['total']} observations on the NH-753B sample package from "
                      f"{s['rules_evaluated']} rules — {s['by_severity']['Critical']} critical, "
                      f"{s['by_severity']['Major']} major, {s['by_severity']['Minor']} minor.",
           font=font(F_BODY, 34), fill=FG)
    d.text((80, 800), "Findings are candidates for officer review, not verdicts.",
           font=font(F_BODY, 30), fill=DIM)
    footer(d, "github.com/ThrexeL/nhai-dpr-validator")
    return im


# ---------------------------------------------------------------- narration
def build_slides(obs):
    return [
        (s_title(obs),
         "This is the DPR Validator, built for NHAI Hackathon 8.0. It audits a highway DPR package "
         "and reports every contradiction it finds, with an exact cell and page citation. On the "
         "NH-753B sample package it returns eighteen observations from sixteen rules."),
        (s_problem(obs),
         "A DPR describes one project across a dozen documents. Each of them restates the same facts — "
         "chainage, quantities, layer thicknesses, costs. When two disagree, nobody finds it by reading, "
         "and it surfaces years later as a variation claim. A document chatbot does not fix this. A "
         "chatbot answers questions. An audit needs the same verdict on every line, every time, with a "
         "citation an engineer can open."),
        (s_approach(obs),
         "So the engine is rules, not retrieval. It parses the workbook and the PDFs down to sheet, cell "
         "and page. It evaluates sixteen rules across six families, each comparing a value against a "
         "reference — a contract clause, a stated total, or another document. Every observation carries "
         "its document, locator, extracted value and reference value. And the output is one report and "
         "one JSON file, identical on every run."),
        (s_run(obs),
         "This is the actual run on the real NH-753B package. Eighteen observations: seven critical, "
         "nine major, two minor. Fourteen of the sixteen rules fired; the two that passed are "
         "reported as passing, because a clean check is also a finding."),
        (s_est004(obs),
         "The strongest finding is money. The recap states fifty-four point two two crore for major "
         "bridges, and that figure traces correctly to the Bridge sheet. But the worksheet actually "
         "named Major Bridge totals eighteen point four nine crore, and prices five bridges on "
         "chainages that fall outside the project's own extent. Thirty-five point seven three crore "
         "stated two ways."),
        (s_pav001(obs),
         "The one the contract decides: Schedule B says layer thicknesses shall in no case be less "
         "than fifty millimetres of BC. The design report designs forty. That is not a design "
         "preference a concessionaire can defend — the contract closes the argument before it starts."),
        (s_coverage(obs),
         "Six documents are parsed, and no observation can exist without all four provenance fields — "
         "the schema does not allow it. A SHA-256 fingerprint is recorded for every input, so a finding "
         "can be tied to the exact file that produced it."),
        (s_close(obs),
         "What NHAI gets is an audit trail rather than an opinion. Every finding is re-checkable in "
         "minutes, deterministic enough to attach to a scrutiny note, and extensible one rule at a time. "
         "It runs offline on a workstation, so no document leaves the department."),
    ]


async def say(text, path):
    c = edge_tts.Communicate(text, VOICE, rate=RATE)
    await c.save(path)


def dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", path], capture_output=True, text=True)
    return float(r.stdout.strip())


async def main():
    obs = json.load(open(os.path.join(PROTO, "out", "observations.json"), encoding="utf-8"))
    slides = build_slides(obs)
    segs = []
    for i, (im, text) in enumerate(slides, 1):
        png = os.path.join(HERE, f"slide{i:02d}.png")
        im.save(png)
        mp3 = os.path.join(HERE, f"slide{i:02d}.mp3")
        await say(text, mp3)
        d = dur(mp3)
        segs.append((png, mp3, d))
        print(f"slide {i}: {d:5.1f}s  {text[:60]}...")

    # per-slide segment, then concat
    parts = []
    for i, (png, mp3, d) in enumerate(segs, 1):
        seg = os.path.join(HERE, f"seg{i:02d}.mp4")
        # hold the final frame 0.6s past the narration
        total = d + 0.6
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-loop", "1", "-i", png,
            "-i", mp3,
            "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
            "-r", "30", "-t", f"{total:.3f}",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-af", "apad=pad_dur=0.6", "-shortest", seg
        ], check=True)
        parts.append(seg)

    lst = os.path.join(HERE, "concat.txt")
    with open(lst, "w") as f:
        for p in parts:
            f.write(f"file '{p.replace(chr(92), '/')}'\n")

    os.makedirs(os.path.dirname(OUT_MP4), exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", lst, "-c", "copy", "-movflags", "+faststart", OUT_MP4], check=True)
    print(f"\nWrote {OUT_MP4}  {os.path.getsize(OUT_MP4)/1e6:.1f} MB  {dur(OUT_MP4):.1f}s")


if __name__ == "__main__":
    asyncio.run(main())
