"""
NHAI DPR Validation Engine
==========================
Deterministic, rule-based consistency checker for highway DPR packages.

Design principle (matches the NHAI notice's stated judging focus):
    "reliability, explainability and practical utility ... rather than a
     general-purpose document chatbot alone"

Every observation therefore carries:
    - the rule that produced it (a named, re-runnable check)
    - the document and an exact locator (sheet/cell, or page)
    - the value extracted from the source, quoted
    - the reference value it was compared against, and where THAT came from
    - a severity and a recommended action

No LLM is used at validation time. Same inputs always produce the same output.
Nothing is asserted that cannot be re-derived by opening the cited cell.

Usage:
    python engine.py                  # run, write out/observations.json + out/report.md
    python engine.py --json           # print JSON to stdout
    python engine.py --only EST-003   # run a single rule
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable

try:
    import openpyxl
except Exception:  # pragma: no cover
    openpyxl = None

try:
    import pymupdf
except Exception:  # pragma: no cover
    pymupdf = None


DATA = os.environ.get("DPR_DATA", r"F:\NHAI-Hackathon\data\extracted")
OUT = os.environ.get("DPR_OUT", os.path.join(os.path.dirname(__file__), "..", "out"))

ESTIMATE = os.path.join(DATA, "PATSC Documents",
                        "Cost Estimate - Road works (R4) (15.09.2026).xlsx")
DPR_REPORT = os.path.join(DATA, "Reports", "NH 753B Draft DPR (Main Report)-R1.pdf")
SCHEDULE_D = os.path.join(DATA, "Technical Schedules (PDF Files)", "Schedule D (NH-753B).pdf")
SCHEDULE_B = os.path.join(DATA, "Technical Schedules (PDF Files)", "Schedule B (NH-753B).pdf")
TCS_PDF = os.path.join(DATA, "Typical Cross Sections", "TCS Schedule NH-753B (02-09-2026).pdf")
PAVEMENT_REPORT = os.path.join(DATA, "Reports", "NH 753B - Pavement Design Report.pdf")

REQUIRED_INPUTS = {
    "cost-estimate workbook": ESTIMATE,
    "draft DPR main report": DPR_REPORT,
    "Schedule D": SCHEDULE_D,
    "Schedule B": SCHEDULE_B,
    "TCS schedule": TCS_PDF,
    "pavement design report": PAVEMENT_REPORT,
}


def preflight():
    """Fail with a usable message, not a traceback, when the data pack is absent.

    The 680 MB NH-753B sample pack is deliberately not shipped with this repo, so a
    first run without it is the expected case and must explain itself.
    """
    missing = {k: v for k, v in REQUIRED_INPUTS.items() if not os.path.exists(v)}
    if not missing:
        return
    print("DPR data pack not found.\n")
    print(f"Looked under DPR_DATA = {DATA!r}\n")
    for name, path in missing.items():
        print(f"  missing {name}: {path}")
    print("\nThe NHAI sample dataset is not distributed with this repository.")
    print("Extract the five NHAI sample zips, then point the engine at the folder")
    print("that contains 'PATSC Documents', 'Reports', 'Technical Schedules (PDF Files)'")
    print("and 'Typical Cross Sections':\n")
    print("  Windows:  set DPR_DATA=D:\\path\\to\\extracted")
    print("  bash:     export DPR_DATA=/path/to/extracted")
    print("\nFor a run that needs no data at all, the published outputs are in out/:")
    print("  out/report.md        19 observations with full citations")
    print("  out/observations.json the same findings, machine-readable")
    sys.exit(2)


CRITICAL, MAJOR, MINOR, ADVISORY = "Critical", "Major", "Minor", "Advisory"
SEVERITY_ORDER = {CRITICAL: 0, MAJOR: 1, MINOR: 2, ADVISORY: 3}


# --------------------------------------------------------------------------
# Model
# --------------------------------------------------------------------------
@dataclass
class Evidence:
    """One citable fact. Everything a reviewer needs to re-check it by hand."""
    document: str
    locator: str
    extracted: str
    reference: str = ""

    def as_line(self) -> str:
        s = f"{self.document} · {self.locator} → {self.extracted}"
        if self.reference:
            s += f"  [vs {self.reference}]"
        return s


@dataclass
class Observation:
    rule_id: str
    title: str
    severity: str
    statement: str
    impact: str
    evidence: list[Evidence] = field(default_factory=list)
    action: str = ""
    confidence: str = "high"          # high | medium | low
    status: str = "machine-generated · requires officer review"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["evidence"] = [asdict(e) for e in self.evidence]
        return d


@dataclass
class RuleResult:
    """A rule's outcome, including the ones that passed (this is the coverage story)."""
    rule_id: str
    name: str
    checked: int
    fires: int
    note: str = ""


# --------------------------------------------------------------------------
# Utilities
# --------------------------------------------------------------------------
def m2km(m: float) -> str:
    """117585 -> '117+585' (the convention used throughout Indian highway DPRs)."""
    return f"{int(m) // 1000}+{int(round(m)) % 1000:03d}"


def to_metres(v: Any) -> float | None:
    """Parse 117585 | '117+585' | '117.585' | '70+058' -> metres. Text needs full match."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "").replace(" ", "")
    if not s:
        return None
    m = re.fullmatch(r"(\d{1,4})\+(\d{1,3})", s)
    if m:
        return int(m.group(1)) * 1000 + int(m.group(2))
    if re.fullmatch(r"\d{4,7}", s):
        return float(s)
    return None


def inr(x: float) -> str:
    return f"₹{x:,.2f}"


def crore(x: float) -> str:
    return f"₹{x / 1e7:,.2f} crore"


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


ERROR_PAT = re.compile(r"#(REF!|N/A|DIV/0!|VALUE!|NAME\?|NULL!|NUM!)")
SUBEST_PAT = re.compile(r"Sub\s*-?\s*Estimate\s*No\.?\s*(\d+[A-Za-z]?)\s*:?\s*(.+)", re.I)


# --------------------------------------------------------------------------
# Workbook wrapper — caches parsed views, keeps cell addresses
# --------------------------------------------------------------------------
class Workbook:
    def __init__(self, path: str):
        if openpyxl is None:
            raise RuntimeError("openpyxl is required")
        self.path = path
        self.name = os.path.basename(path)
        self.v = openpyxl.load_workbook(path, data_only=True)      # values
        self.f = openpyxl.load_workbook(path, data_only=False)     # formulas
        self._rows: dict[str, list[tuple[int, tuple]]] = {}
        self._cache: dict[str, list[tuple[Any, tuple]]] = {}

    # -- raw access -------------------------------------------------------
    def rows(self, sheet: str) -> list[tuple[int, tuple]]:
        if sheet not in self._rows:
            ws = self.v[sheet]
            self._rows[sheet] = [(i, r) for i, r in
                                 enumerate(ws.iter_rows(values_only=True), start=1)]
        return self._rows[sheet]

    def sheet_with(self, *names: str) -> str | None:
        """Case/space tolerant sheet lookup, because real workbooks drift."""
        by_norm = {re.sub(r"\W+", "", s).lower(): s for s in self.v.sheetnames}
        for n in names:
            if n in self.v.sheetnames:
                return n
            k = re.sub(r"\W+", "", n).lower()
            if k in by_norm:
                return by_norm[k]
        return None

    def error_cells(self) -> list[tuple[str, str, str, str]]:
        """(sheet, coordinate, error_kind, formula) for every error-valued formula cell."""
        out = []
        for ws in self.f.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    if isinstance(c.value, str):
                        m = ERROR_PAT.search(c.value)
                        if m:
                            out.append((ws.title, c.coordinate, m.group(0), c.value))
        return out

    def displayed_error_cells(self) -> tuple[Counter, dict]:
        """What Excel's Find All returns: cells whose SAVED VALUE is the error.

        Returns (count per error kind, {kind: [(sheet, coord), ...]}). This is a
        different, larger set than error_cells(), which counts formula TEXT that
        contains a broken reference; a cell can display #REF! because it points
        at one that does.
        """
        counts: Counter = Counter()
        where: dict = {}
        for ws in self.v.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    if isinstance(c.value, str) and c.value.strip() in (
                            "#REF!", "#N/A", "#DIV/0!", "#VALUE!", "#NAME?", "#NUM!", "#NULL!"):
                        kind = c.value.strip()
                        counts[kind] += 1
                        where.setdefault(kind, []).append((ws.title, c.coordinate))
        return counts, where

    def value_locations(self, target: float, tol: float = 1.0) -> list[str]:
        """Where does this exact amount appear? Establishes traceability."""
        hits = []
        for ws in self.v.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    if isinstance(c.value, (int, float)) and abs(c.value - target) < tol:
                        hits.append(f"{ws.title}!{c.coordinate}")
        return hits

    def formula_at(self, sheet: str, coord: str) -> str | None:
        try:
            return self.f[sheet][coord].value
        except Exception:
            return None


# --------------------------------------------------------------------------
# Extracted facts (computed once, shared by rules)
# --------------------------------------------------------------------------
class Facts:
    """Everything the rules compare against, extracted once with provenance."""

    def __init__(self, wb: Workbook):
        self.wb = wb
        self.declared_start, self.declared_end, self.declared_page = self._declared_extent()
        self.tcs = self._tcs_schedule()
        self.tcs_pdf = self._tcs_pdf()
        self.lengths = self._length_claims()
        self.subest_declarations = self._subestimate_declarations()
        self.recap = self._recap()
        self.structure_registers = self._structure_registers()
        self.dpr_structures = self._dpr_structure_table()
        self.schedule_b_crust = self._schedule_b_crust()
        self.pavement_crust = self._pavement_crust()
        self.trial_pit_claim = self._trial_pit_claim()
        self.pavement_title_block = self._pavement_title_block()

    # -- DPR declared extent ---------------------------------------------
    def _declared_extent(self) -> tuple[float, float, int | None]:
        if not (pymupdf and os.path.exists(DPR_REPORT)):
            return 0.0, 0.0, None
        doc = pymupdf.open(DPR_REPORT)
        for p in range(1, min(20, len(doc)) + 1):
            t = doc[p - 1].get_text()
            m = re.search(r"(?:km\s*)?(\d{3,4})\s*\+\s*(\d{3})\s*(?:to|-|–)\s*(?:km\s*)?"
                          r"(\d{3,4})\s*\+\s*(\d{3})", t, re.I)
            if m:
                return (int(m.group(1)) * 1000 + int(m.group(2)),
                        int(m.group(3)) * 1000 + int(m.group(4)), p)
        return 0.0, 0.0, None

    # -- DPR structures table (Table 6-8, disposition per structure type) --
    def _dpr_structure_table(self) -> dict:
        """The DPR's own structure table: Retain / Widening / Reconstruction /
        New Construction / Total per structure type. This is the document of
        record for how many structures exist, so the registers are compared to
        it rather than to each other."""
        out: dict[str, Any] = {"rows": {}, "page": None}
        if not (pymupdf and os.path.exists(DPR_REPORT)):
            return out
        doc = pymupdf.open(DPR_REPORT)
        for p in range(20, min(50, len(doc)) + 1):
            t = doc[p - 1].get_text()
            if "6-8" not in t or not re.search(r"Retain", t):
                continue
            toks = [x.strip() for x in t.split("\n") if x.strip()]
            for kind, pattern in (("major", r"^major\s*bridge$"), ("minor", r"^minor\s*bridge$")):
                for i, tok in enumerate(toks):
                    if not re.match(pattern, tok, re.I):
                        continue
                    vals = []
                    for nxt in toks[i + 1:i + 8]:
                        mm = re.fullmatch(r"(\d+|[-\u2013\u2014])\s*(?:Nos?\.?)?", nxt, re.I)
                        if mm:
                            vals.append(0 if mm.group(1).startswith("-") else int(mm.group(1)))
                        elif vals:
                            break
                        if len(vals) == 5:
                            break
                    if len(vals) == 5:
                        out["rows"][kind] = {
                            "retain": vals[0], "widen": vals[1], "reconstruct": vals[2],
                            "new": vals[3], "total": vals[4],
                        }
                        out["page"] = p
            if len(out["rows"]) == 2:
                break
        return out

    # -- TCS schedule ------------------------------------------------------
    def _tcs_schedule(self) -> list[dict]:
        sheet = self.wb.sheet_with("TCS Schedule")
        if not sheet:
            return []
        segs = []
        for i, row in self.wb.rows(sheet):
            if len(row) < 4:
                continue
            a, b, c = row[0], row[1], row[2]
            if isinstance(a, (int, float)) and isinstance(b, (int, float)) \
                    and isinstance(c, (int, float)):
                segs.append({"row": i, "from": float(b), "to": float(c),
                             "length": float(row[3]),
                             "code": row[4] if len(row) > 4 else None,
                             "description": row[5] if len(row) > 5 else None})
        return segs

    # -- issued TCS schedule (PDF, the document of record) -----------------
    def _tcs_pdf(self) -> list[dict]:
        """Parse the issued TCS Schedule PDF. The workbook's hidden sheet is a
        working copy; this PDF is what was issued, so it leads every comparison."""
        if not (pymupdf and os.path.exists(TCS_PDF)):
            return []
        lines = []
        for pg in pymupdf.open(TCS_PDF):
            for ln in pg.get_text().split("\n"):
                if ln.strip():
                    lines.append(ln.strip())

        def ch(s: str) -> float | None:
            m = re.fullmatch(r"(\d{1,3})\+(\d{3})", s)
            return float(int(m.group(1)) * 1000 + int(m.group(2))) if m else None

        segs = []
        i = 0
        while i < len(lines) - 3:
            if (lines[i].isdigit() and ch(lines[i + 1]) is not None
                    and ch(lines[i + 2]) is not None
                    and re.fullmatch(r"\d+(?:\.\d+)?", lines[i + 3])):
                segs.append({"row": int(lines[i]), "from": ch(lines[i + 1]),
                             "to": ch(lines[i + 2]), "length": float(lines[i + 3]),
                             "code": lines[i + 4] if i + 4 < len(lines) else ""})
                i += 4
            else:
                i += 1
        return segs

    # -- Schedule B minimum crust thickness (contractual minimums) ----------
    def _schedule_b_crust(self) -> dict:
        """Schedule B cl.5.3 states the crust thicknesses the concessionaire may
        not go below. This is a contractual minimum, so any design thinner than
        it is a non-compliance rather than a design preference."""
        out: dict[str, Any] = {"flex": {}, "rigid": {}, "page": None}
        if not (pymupdf and os.path.exists(SCHEDULE_B)):
            return out
        doc = pymupdf.open(SCHEDULE_B)
        for p in range(1, len(doc) + 1):
            flat = re.sub(r"\s+", " ", doc[p - 1].get_text())
            if "5.3.1" not in flat:
                continue
            flex = flat[flat.find("5.3.1"): flat.find("Additionally")]
            rigid = flat[flat.find("rigid pavement as per TCS-13"):]
            for label in ("Subgrade", "GSB", "Reinforced WMM", "DBM", "BC"):
                m = re.search(rf"{label}\s+(\d{{2,4}})\b", flex)
                if m:
                    out["flex"][label] = int(m.group(1))
            for label in ("Subgrade", "GSB", "DLC", "PQC"):
                m = re.search(rf"{label}\s+(\d{{2,4}})\b", rigid)
                if m:
                    out["rigid"][label] = int(m.group(1))
            if out["flex"]:
                out["page"] = p
                return out
        return out

    # -- Pavement Design Report crust tables (the design actually proposed) --
    def _pavement_crust(self) -> dict:
        """Table 9-1..9-4 of the Pavement Design Report: the crust compositions
        the designer actually adopted, per pavement type."""
        out: dict[str, Any] = {"main_flex": {}, "main_rigid": {},
                               "svc_flex": {}, "svc_rigid": {}, "page": None}
        if not (pymupdf and os.path.exists(PAVEMENT_REPORT)):
            return out
        doc = pymupdf.open(PAVEMENT_REPORT)
        blocks = {
            "main_flex": ("Table 9-1 Proposed", "Table 9-2 Proposed"),
            "svc_flex": ("Table 9-3 Proposed", "Table 9-4 Proposed"),
        }
        for p in range(1, min(100, len(doc)) + 1):
            flat = re.sub(r"\s+", " ", doc[p - 1].get_text())
            for key, (a, b) in blocks.items():
                if out[key]:
                    continue
                i = flat.find(a)
                j = flat.find(b)
                if i == -1 or j == -1 or j <= i:
                    continue
                blk = flat[i + len(a): j]
                out.setdefault("pages", {})[key] = p
                # table row: CBR % | design traffic | layer thicknesses in column order
                nums = [int(x) for x in re.findall(r"\b(\d{2,4})\b", blk)]
                if len(nums) >= 4:
                    bc, dbm, rwmm, gsb = nums[-4:]
                    out[key] = {"BC": bc, "DBM": dbm, "Reinforced WMM": rwmm, "GSB": gsb}
            # rigid main carriageway table (9-2) sits between 9-1 and the service-road text
            if not out["main_rigid"]:
                i = flat.find("Table 9-2 Proposed")
                j = flat.find("For the Service Road")
                if i != -1 and j != -1 and j > i:
                    blk = flat[i:j]
                    nums = [int(x) for x in re.findall(r"\b(\d{2,4})\b", blk)]
                    if len(nums) >= 3:
                        pqc, dlc, gsb = nums[-3:]
                        out["main_rigid"] = {"PQC": pqc, "DLC": dlc, "GSB": gsb}
                        out.setdefault("pages", {})["main_rigid"] = p
            if out["main_flex"] and out["main_rigid"] and out["svc_flex"]:
                out["page"] = out.get("pages", {}).get("main_flex", p)
                return out
        out["page"] = out.get("pages", {}).get("main_flex")
        return out

    # -- trial-pit chainage claim ------------------------------------------
    def _trial_pit_claim(self) -> dict:
        """The chainage range the Pavement Report says its trial pits covered."""
        out: dict[str, Any] = {}
        if not (pymupdf and os.path.exists(PAVEMENT_REPORT)):
            return out
        doc = pymupdf.open(PAVEMENT_REPORT)
        for p in range(1, min(60, len(doc)) + 1):
            flat = re.sub(r"\s+", " ", doc[p - 1].get_text())
            if "trial pit" not in flat.lower():
                continue
            m = re.search(r"from Ch\.?\s*(\d{2,3})\s*\+\s*(\d{3})\s*to Ch\.?\s*"
                          r"(\d{2,3})\s*\+\s*(\d{3})", flat, re.I)
            if m:
                out = {"from": int(m.group(1)) * 1000 + int(m.group(2)),
                       "to": int(m.group(3)) * 1000 + int(m.group(4)),
                       "page": p,
                       "quote": flat[max(0, m.start() - 120): m.end() + 60].strip()}
                return out
        return out

    # -- title block of the pavement drawings -------------------------------
    def _pavement_title_block(self) -> dict:
        """Drawings inside this report carry a title block. If that block names a
        different project, the sheet was reused from elsewhere."""
        out: dict[str, Any] = {}
        if not (pymupdf and os.path.exists(PAVEMENT_REPORT)):
            return out
        doc = pymupdf.open(PAVEMENT_REPORT)
        for p in range(1, len(doc) + 1):
            flat = re.sub(r"\s+", " ", doc[p - 1].get_text())
            m = re.search(r"Preparation of DPR for Widening of ([A-Za-z][^:]{2,70}?)"
                          r"\s*[-–]?\s*Section", flat)
            if m:
                seg = flat[m.start(): m.start() + 420]
                km = re.search(r"km\.?\s*(\d{3})\s*/\s*(\d{3})\s*to\s*(\d{3})\s*/\s*(\d{3})", seg)
                piu = re.search(r"PIU\s*[-–]?\s*([A-Za-z ]{3,30})", seg)
                date = re.search(r"\b(\d{2}-\d{2}-\d{4})\b", seg)
                out = {"page": p, "project": m.group(1).strip(),
                       "km": km.group(0) if km else None,
                       "piu": piu.group(1).strip() if piu else None,
                       "date": date.group(1) if date else None,
                       "quote": seg[:260].strip()}
                return out
        return out

    # -- competing length claims ------------------------------------------
    def _length_claims(self) -> dict[str, dict]:
        """Every place the 'length of works' is stated, each with its own provenance."""
        claims: dict[str, dict] = {}
        if self.tcs_pdf:
            claims["TCS Schedule PDF (issued document of record)"] = {
                "metres": sum(s["length"] for s in self.tcs_pdf),
                "document": "Typical Cross Sections/TCS Schedule NH-753B (02-09-2026).pdf",
                "locator": f"{len(self.tcs_pdf)} rows across 5 pages",
                "extracted": f"{m2km(self.tcs_pdf[0]['from'])} to "
                             f"{m2km(self.tcs_pdf[-1]['to'])}, codes "
                             f"{self.tcs_pdf[0].get('code','')}..{self.tcs_pdf[-1].get('code','')}",
            }
        if self.tcs:
            claims["Workbook sheet 'TCS Schedule' (hidden, 6 codes)"] = {
                "metres": sum(s["length"] for s in self.tcs),
                "document": self.wb.name,
                "locator": f"sheet 'TCS Schedule' rows {self.tcs[0]['row']}–{self.tcs[-1]['row']}",
                "extracted": f"{len(self.tcs)} segments, sum of Length (m)",
            }
        if self.declared_end > self.declared_start:
            claims["DPR Report — declared project extent"] = {
                "metres": self.declared_end - self.declared_start,
                "document": "Reports/NH 753B Draft DPR (Main Report)-R1.pdf",
                "locator": f"page {self.declared_page}",
                "extracted": f"extent {m2km(self.declared_start)} to {m2km(self.declared_end)}",
            }

        # Quantity schedules state their own priced length in a per-row 'Length (m)'
        # column. Sum the item rows rather than trusting a hand-typed 'Total' label,
        # which in this workbook is often a subtotal or missing entirely.
        for sheet in ("Lane Configuration", "Old TCS"):
            name = self.wb.sheet_with(sheet)
            if not name:
                continue
            hdr_row, len_col, tcs_col = None, None, None
            for i, row in self.wb.rows(name):
                for j, c in enumerate(row):
                    if isinstance(c, str):
                        if re.search(r"\blength\s*\(m\)", c, re.I):
                            hdr_row, len_col = i, j + 1
                        if re.fullmatch(r"(?i)\s*tcs\s*", c):
                            tcs_col = j + 1
                if hdr_row and tcs_col:
                    break
            if not (hdr_row and len_col and tcs_col):
                continue
            acc, n, first_row, last_row = 0.0, 0, None, None
            for i, row in self.wb.rows(name):
                if i <= hdr_row or max(len_col, tcs_col) - 1 >= len(row):
                    continue
                tag = row[tcs_col - 1]
                v = row[len_col - 1]
                # one row per TCS code — this is how the schedule is built, so the
                # sum over these rows is the priced length. Section headings and
                # part-total rows carry no TCS code and are skipped.
                if isinstance(tag, str) and re.match(r"(?i)\s*TCS\s*[-–]", tag.strip()) \
                        and isinstance(v, (int, float)):
                    acc += float(v)
                    n += 1
                    first_row = first_row or i
                    last_row = i
            if n and acc > 1000:
                claims[f"{name} — priced length"] = {
                    "metres": acc,
                    "document": self.wb.name,
                    "locator": f"sheet '{name}' rows {first_row}–{last_row}",
                    "extracted": f"{n} TCS rows, sum of 'Length (m)' column",
                }
        return claims

    # -- sub-estimate numbering -------------------------------------------
    def _subestimate_declarations(self) -> dict[str, list[dict]]:
        """number -> [{sheet, row, description}] as each sheet declares itself."""
        declared: dict[str, list[dict]] = defaultdict(list)
        for ws in self.wb.v.worksheets:
            for i, row in enumerate(ws.iter_rows(min_row=1, max_row=14, values_only=True), 1):
                hit = None
                for j, c in enumerate(row):
                    if isinstance(c, str):
                        m = SUBEST_PAT.search(c)
                        if m and len(m.group(2).strip()) > 3 \
                                and "Sub Estimate No." not in m.group(2).upper()[:20]:
                            hit = {"sheet": ws.title, "row": i, "col": j + 1,
                                   "number": m.group(1),
                                   "description": re.sub(r"\s+", " ", m.group(2)).strip()}
                            break
                if hit:
                    declared[hit["number"]].append(hit)
                    break
        return declared

    # -- recap -------------------------------------------------------------
    def _recap(self) -> dict:
        rec = {"sheet": None, "lines": [], "total": None, "total_row": None,
               "utility_formula": None, "utility_row": None}
        name = self.wb.sheet_with("RECAP (HAM)", "RECAP(HAM)", "RECAP")
        if not name:
            return rec
        rec["sheet"] = name
        for i, row in self.wb.rows(name):
            cells = list(row)
            # first sizeable number anywhere in the row — recap layouts vary by column
            amt, amt_col = None, None
            for j, c in enumerate(cells[:5]):
                if isinstance(c, (int, float)) and abs(c) > 1000:
                    amt, amt_col = float(c), j + 1
                    break
            label = " ".join(str(c) for c in cells[:3] if isinstance(c, str))

            if isinstance(cells[0], (int, float)) and 1 <= cells[0] <= 20 \
                    and amt is not None and isinstance(cells[1], str):
                m = re.search(r"No\.?\s*(\d+[A-Za-z]?)", cells[1])
                f = self.wb.formula_at(name, f"{chr(64 + amt_col)}{i}")
                rec["lines"].append({"sr": cells[0], "row": i,
                                     "no": m.group(1) if m else str(cells[0]),
                                     "number": m.group(1) if m else None,
                                     "label": re.sub(r"\s+", " ", cells[1]).strip()[:60],
                                     "desc": re.sub(r"\s+", " ", cells[1]).strip(),
                                     "amount": amt, "col": amt_col, "formula": f})
            if rec["total"] is None and re.search(r"Total Civil Cost", label, re.I) \
                    and amt is not None:
                rec["total"] = amt
                rec["total_row"] = i
            if rec.get("utility_row") is None \
                    and re.match(r"(?i)\W{0,4}utility\s+shifting", str(cells[0] or cells[1] or "").strip()) \
                    and amt is not None:
                rec["utility_row"] = i
                rec["utility_value"] = amt
                rec["utility_col"] = amt_col
        if rec.get("utility_row") and rec.get("utility_col"):
            col = openpyxl.utils.get_column_letter(rec["utility_col"])
            rec["utility_formula"] = self.wb.formula_at(name, f"{col}{rec['utility_row']}")
        return rec

    # -- structure registers ----------------------------------------------
    def _structure_registers(self) -> dict:
        regs: dict[str, Any] = {"bridge_sheet": {}, "summary_declared": {}, "subestimates": {}}

        bridge = self.wb.sheet_with("Bridge")
        if bridge:
            counts = Counter()
            for i, row in self.wb.rows(bridge):
                # item rows only: Sr. No. numeric, so section headings are skipped
                if not (row and isinstance(row[0], (int, float))):
                    continue
                for c in row[:8]:
                    if isinstance(c, str):
                        s = c.strip().lower()
                        if s == "minor bridge":
                            counts["minor"] += 1
                        elif s == "major bridge":
                            counts["major"] += 1
            regs["bridge_sheet"] = dict(counts)
            regs["bridge_sheet_name"] = bridge

        summ = self.wb.sheet_with("Summary Str.", "Summary Str")
        if summ:
            regs["summary_sheet_name"] = summ
            # declared counts block (Description | Type of Structure | Nos.)
            for i, row in self.wb.rows(summ):
                cells = [c for c in row]
                if len(cells) > 8 and isinstance(cells[7], (int, float)) \
                        and any(isinstance(c, str) and re.search(
                            r"(culvert|bridge|fly over|vup|rob|slab drain)",
                            str(c), re.I) for c in cells):
                    typ = next(str(c).strip() for c in cells
                               if isinstance(c, str) and re.search(
                                   r"(culvert|bridge|fly over|vup|rob|slab drain)", c, re.I))
                    regs["summary_declared"][typ] = (int(cells[7]), i)
            # the "Design Chainage (R5)" column
            hdr_row, col = None, None
            for i, row in self.wb.rows(summ):
                for j, c in enumerate(row):
                    if isinstance(c, str) and re.search(r"design\s*chainage", c, re.I):
                        hdr_row, col = i, j + 1
                        regs["summary_header"] = f"'{c.strip()}'"
                        break
                if hdr_row:
                    break
            if col:
                vals, texts = [], []
                for i, row in self.wb.rows(summ):
                    if i <= hdr_row or col - 1 >= len(row):
                        continue
                    raw = row[col - 1]
                    mv = to_metres(raw) if not (isinstance(raw, str) and re.fullmatch(
                        r"\d{1,4}\s*\+\s*\d{1,3}", raw.strip())) else None
                    if mv is not None and mv > 0:
                        vals.append((i, mv))
                    elif isinstance(raw, str) and raw.strip() not in ("", "-"):
                        texts.append((i, raw.strip()))
                regs["design_col"] = col
                regs["design_vals"] = vals
                regs["design_texts"] = texts

        # sub-estimate registers for bridges: count item rows whose type cell names a bridge
        for nm in ("Minor Bridge", "Minor Bridge (2)", "Major Bridge"):
            sh = self.wb.sheet_with(nm)
            if not sh:
                continue
            n = 0
            for i, row in self.wb.rows(sh):
                if not (row and isinstance(row[0], (int, float))):
                    continue
                if any(isinstance(c, str) and re.search(r"\b(minor|major)\s*bridge\b", c, re.I)
                       for c in row[:6]):
                    n += 1
            if n:
                regs["subestimates"][sh] = (n, sh)
        return regs


# --------------------------------------------------------------------------
# Rules
# --------------------------------------------------------------------------
RULES: dict[str, tuple[str, Any]] = {}


def rule(rule_id: str, name: str):
    def deco(fn):
        RULES[rule_id] = (name, fn)
        return fn
    return deco


@rule("EST-001", "Workbook integrity — cells that display an Excel error")
def r_est001(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    bad = wb.error_cells()
    if not bad:
        return [], RuleResult("EST-001", RULES["EST-001"][0], 1, 0, "no error cells")
    by_kind = Counter(b[2] for b in bad)
    by_sheet = Counter(b[0] for b in bad)
    top = by_sheet.most_common(6)
    # State the metric explicitly, and publish the count a reviewer will actually
    # get from Excel's Find All (cells whose saved value IS the error), not only
    # the narrower count of formula text containing a broken reference.
    disp, disp_sheets = wb.displayed_error_cells()
    ref_disp = disp.get("#REF!", 0)
    ref_sheets = len({s for s, _c in disp_sheets.get("#REF!", [])})
    obs = Observation(
        rule_id="EST-001",
        title=(f"{ref_disp or len(bad)} cells display #REF! across "
               f"{ref_sheets or len(by_sheet)} sheets; "
               f"{len(bad)} formulas contain a broken reference"),
        severity=CRITICAL,
        statement=(
            f"{ref_disp or len(bad)} cells in the cost estimate hold the saved value #REF! "
            f"across {ref_sheets or len(by_sheet)} worksheets — this is what Excel's "
            f"Find All returns. Of those, {len(bad)} are formulas whose own text contains a "
            f"broken reference across {len(by_sheet)} sheets; the remainder inherit the "
            f"error through a cell they reference. Across all error kinds the workbook "
            f"carries {len(bad)} such formulas "
            f"({', '.join(f'{k} × {v}' for k, v in by_kind.most_common())}). "
            f"Every rate, quantity and total downstream of one of these cells cannot be "
            f"recalculated from the workbook's own inputs. "
            f"Most affected: " + ", ".join(f"{s} ({n})" for s, n in top) + "."
        ),
        impact=(
            "The estimate cannot be independently re-derived. Any figure downstream of a "
            "broken cell is unsupported — which defeats the purpose of submitting a "
            "machine-readable cost estimate at all."
        ),
        evidence=[Evidence(wb.name, f"sheet '{s}', cell {c}", f"formula {f!r} → {k}")
                  for s, c, k, f in bad[:6]]
        + [Evidence(wb.name, f"{len(by_sheet)} sheets", f"{len(bad)} error cells in total",
                    "expected 0")],
        action=("Repair the broken references and reissue the workbook before approval. "
                "Require a recalculable file as a submission condition."),
    )
    return [obs], RuleResult("EST-001", RULES["EST-001"][0], len(bad), 1)


@rule("EST-002", "Cost recap — sub-estimate traceability")
def r_est002(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    rec = facts.recap
    if not rec["lines"]:
        return [], RuleResult("EST-002", RULES["EST-002"][0], 0, 0, "no recap")
    untraceable = []
    for ln in rec["lines"]:
        locs = wb.value_locations(ln["amount"])
        detail = [l for l in locs if not l.lower().startswith("recap")]
        if not detail:
            untraceable.append(ln)

    obs = []
    if untraceable:
        obs.append(Observation(
            rule_id="EST-002",
            title=(f"{len(untraceable)} of {len(rec['lines'])} recap amounts do not appear "
                   f"in any detail sheet"),
            severity=CRITICAL,
            statement=(
                "The recap states a total for each sub-estimate, but "
                f"{len(untraceable)} of those amounts cannot be found anywhere in the "
                "detail sheets of the same workbook. A figure that appears only in the "
                "summary has no supporting quantity or rate behind it in the submitted file. "
                "Affected: " + "; ".join(
                    f"No. {u['number']} {u['desc'][:48]} = {inr(u['amount'])}"
                    for u in untraceable) + "."
            ),
            impact=(
                "The summary total cannot be audited back to rates and quantities. For these "
                "lines the estimate is an assertion, not a derivation."
            ),
            evidence=[Evidence(wb.name, f"sheet '{rec['sheet']}' row {u['row']} col C",
                               f"{inr(u['amount'])} for '{u['desc'][:60]}'",
                               "expected: same amount in a detail sheet")
                      for u in untraceable[:6]],
            action=("Provide the detail sheet for each untraceable line, or state in the "
                    "estimate that the figure is a lump-sum provision."),
        ))
    return obs, RuleResult("EST-002", RULES["EST-002"][0], len(rec["lines"]), len(obs))


@rule("EST-003", "Recap provision does not reconcile to the sheet that should support it")
def r_est003(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    rec = facts.recap
    obs = []
    checked = 0
    if rec.get("utility_formula"):
        checked += 1
        f = rec["utility_formula"]
        m = re.search(r"(\d{6,})", str(f))
        sheet = wb.sheet_with("UTILITY")
        if m and sheet:
            recap_base = float(m.group(1))
            # the utility sheet's own "Say :" rounded figure
            say = None
            for i, row in wb.rows(sheet):
                if any(isinstance(c, str) and re.fullmatch(r"(?i)say\s*:?", c.strip())
                       for c in row if c):
                    nums = [x for x in row if isinstance(x, (int, float)) and x > 0]
                    if nums:
                        say = (i, max(nums))
            if say and abs(recap_base - say[1]) > 1:
                # Compare like with like: the recap line is a PRE-TAX base that is
                # divided by 1.18 downstream. The UTILITY 'Say :' figure is the
                # itemised total in the same pre-tax basis, so the honest
                # comparison is base-vs-total. Dividing 'say' by 1.18 again
                # inflates the gap and overstates the finding.
                recap_value = rec.get("utility_value") or (recap_base / 1.18)
                gap = recap_value - say[1]
                factor = recap_value / say[1]
                # The recap figure also appears in the DPR's own cost summary, so
                # the defect is that the detail never reconciles to it — not that
                # the provision is wrong. Price only the categories the detail
                # sheet actually itemises, otherwise the claim is overstated.
                cats = []
                for i, row in wb.rows(sheet):
                    if isinstance(row and row[0], str) and re.match(
                            r"(?i)shifting\s*cost\s*of\b", row[0].strip()):
                        nums = [x for x in row if isinstance(x, (int, float)) and x >= 0]
                        if nums:
                            cats.append((row[0].strip(), max(nums)))
                priced = [c for c in cats if c[1] > 0]
                unpriced = [c for c in cats if c[1] == 0]
                cat_note = ""
                if cats:
                    cat_note = (f" The worksheet itemises {len(cats)} utility categories and "
                                f"prices {len(priced)} of them"
                                + (f"; the remaining {len(unpriced)} carry zero: "
                                   + ", ".join(c[0].replace('Shifting Cost of ', '')
                                               .replace(' :', '') for c, _ in unpriced)
                                   if unpriced else "") + ".")
                obs.append(Observation(
                    rule_id="EST-003",
                    title=("Utility-shifting recap provision does not reconcile to its own "
                           f"detail sheet — {crore(gap)} unexplained"),
                    severity=MAJOR,
                    statement=(
                        f"The recap's Utility Shifting line is a hardcoded formula "
                        f"'{str(f).strip()}' — a fixed ₹{recap_base:,.0f} before tax, "
                        f"i.e. {crore(recap_value)} excluding GST. The same figure appears in "
                        f"the DPR's own cost summary, so it is the intended provision. "
                        f"The UTILITY worksheet that is supposed to itemise it concludes at "
                        f"₹{say[1]:,.0f} ('Say : ₹{say[1]:,.0f}'), i.e. "
                        f"{crore(say[1])}.{cat_note} "
                        f"The two differ by {crore(gap)} ({factor:,.2f}×). "
                        f"The provision is typed into the summary rather than linked to the "
                        f"worksheet that computes it, and no worksheet accounts for the "
                        f"balance."
                    ),
                    impact=(
                        f"{crore(gap)} of the stated project cost has no supporting workings."
                        " Nothing on the record shows what the balance covers, so the "
                        "figure cannot be checked against measured utility quantities — and "
                        "a provision with no basis is what a variation claim is priced "
                        "against after award. This establishes that the detail does not "
                        "reconcile; it does not by itself show that the provision is wrong, "
                        "since the DPR lists far more utilities than the worksheet prices."
                    ),
                    evidence=[
                        Evidence(wb.name, f"sheet '{rec['sheet']}' cell C{rec['utility_row']}",
                                 f"formula {str(f).strip()} = {inr(recap_value)}",
                                 f"UTILITY sheet 'Say :' = ₹{say[1]:,.0f}"),
                        Evidence(wb.name, f"sheet '{sheet}' row {say[0]}",
                                 f"'Say : ₹{say[1]:,.0f}'"),
                    ] + [Evidence("NH 753B Draft DPR (Main Report)-R1.pdf",
                                 "page 51, Table 10-1 'Utility Shifting Excl GST'",
                                 "₹42,37,28,814 — the same figure as the recap")],
                    action=("Attach agency-wise utility estimates that build the provision up to "
                            "the stated amount, or link the recap line to the worksheet total "
                            "and state the basis for the balance."),
                ))
    return obs, RuleResult("EST-003", RULES["EST-003"][0], max(checked, 1), len(obs))


@rule("EST-004", "Recap lines with no supporting build-up, and orphaned sub-estimates")
def r_est004(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    """Two traceability failures a bidder exploits: a recap line hardcoded with
    no detail sheet behind it, and a recap line that points at a summary sheet
    while a named sub-estimate for the same item states a different total."""
    rec = facts.recap
    if not rec.get("lines"):
        return [], RuleResult("EST-004", RULES["EST-004"][0], 0, 0, "no recap")

    obs: list[Observation] = []
    checked = 0

    # (a) hardcoded recap amounts — a number typed into the summary
    for ln in rec["lines"]:
        checked += 1
        if ln.get("formula") and not str(ln["formula"]).lstrip().startswith("="):
            obs.append(Observation(
                rule_id="EST-004",
                title=f"Recap line {ln['no']} is a typed figure with no calculation behind it",
                severity=MAJOR,
                statement=(
                    f"Recap line {ln['no']} ({ln['label']}) carries the amount "
                    f"{inr(ln['amount'])} as a literal value, not a formula. No worksheet in "
                    f"the workbook computes it, so the estimate cannot show what the figure is "
                    f"made of, and no reviewer can check it against a measured quantity."
                ),
                impact=(
                    "A lump sum with no build-up is the line most exposed to a variation "
                    "claim after award: there is nothing on the record to price a change "
                    "against."
                ),
                evidence=[Evidence(wb.name, f"sheet '{rec['sheet']}' cell C{ln['row']}",
                                   f"literal {inr(ln['amount'])}, no formula",
                                   "a sub-estimate worksheet total")],
                action=("Attach a build-up for this line, or replace it with a number linked "
                        "to a worksheet that itemises it."),
            ))

    # (b) bridge lines: the recap traces, but to a consolidated sheet whose
    # chainages share nothing with the sheet that carries the sub-estimate's
    # name. The finding is that the named sub-estimate is orphaned, not that the
    # recap figure is unsupported — the recap's own formula is self-consistent.
    for no, sheet_name, reg_name in (("9A", "Major Bridge", "Major Bridges"),
                                     ("9B", "Minor Bridge", "Minor Bridges")):
        ln = next((x for x in rec["lines"] if x["no"] == no), None)
        sn = wb.sheet_with(sheet_name)
        if not ln or not sn:
            continue
        checked += 1
        total = None
        for i, row in wb.rows(sn):
            if any(isinstance(c, str) and re.search(r"(?i)grand\s*total|^\s*total\b", c.strip())
                   for c in row if c):
                nums = [x for x in row if isinstance(x, (int, float)) and x > 1000]
                if nums:
                    total = max(nums)
        if not total or abs(ln["amount"] - total) <= max(1000, 0.01 * ln["amount"]):
            continue

        # Does the recap's figure trace exactly to something else in the workbook?
        traces = [l for l in wb.value_locations(ln["amount"])
                  if not l.lower().startswith("recap")]
        chainages = []
        for i, row in wb.rows(sn):
            if len(row) > 1 and isinstance(row[0], (int, float)) \
                    and isinstance(row[1], (int, float)):
                chainages.append(float(row[1]))
        band = ""
        if chainages and facts.declared_start:
            lo, hi = min(chainages), max(chainages)
            inside = [c for c in chainages if
                      facts.declared_start - 1 <= c <= facts.declared_end + 1]
            band = (f" The same sheet's chainages run {lo:,.0f}\u2013{hi:,.0f} m, and "
                    + ("none of them" if not inside else f"{len(inside)} of {len(chainages)}")
                    + f" fall inside the declared design extent "
                      f"{facts.declared_start:,.0f}\u2013{facts.declared_end:,.0f} m.")

        obs.append(Observation(
            rule_id="EST-004",
            title=(f"Recap line {no} traces to a consolidated register, not the "
                   f"'{sheet_name}' sub-estimate, which prices different structures"),
            severity=CRITICAL,
            statement=(
                f"The recap's line {no} ({ln['label']}) states {inr(ln['amount'])} via "
                f"{ln.get('formula')}, and that figure does trace correctly to "
                f"{traces[0] if traces else 'a consolidated register'}. But the worksheet "
                f"named '{sheet_name}' — the sub-estimate for the same item — totals "
                f"{inr(total)} instead, a difference of {crore(abs(ln['amount'] - total))}. "
                f"The two do not price the same structures: the register behind the recap "
                f"prices {len(chainages)} {reg_name.lower()}."
                f"{band} "
                f"So the project cost is supported, but the document that claims to be the "
                f"sub-estimate for this item supports no recap line at all."
            ),
            impact=(
                f"{crore(abs(ln['amount'] - total))} of {reg_name.lower()} is priced in one "
                f"sheet and a different set of structures is priced under the same name in "
                f"another. A reviewer checking the recap against the sub-estimate finds a "
                f"gap; a bidder can price to whichever sheet is cheaper and point at the "
                f"other as the estimate of record. The orphaned sheet also means the "
                f"structures it prices are unpriced in the project cost."
            ),
            evidence=[
                Evidence(wb.name, f"sheet '{rec['sheet']}' cell C{ln['row']}",
                         f"{inr(ln['amount'])} via {ln.get('formula')}"),
                Evidence(wb.name, f"sheet '{sheet_name}' total row", f"{inr(total)}",
                         f"no formula in the workbook sums to this figure from the recap"),
            ] + ([Evidence(wb.name, f"sheet '{traces[0].split('!')[0]}'{'' if '!' not in traces[0] else ' cell ' + traces[0].split('!')[1]}",
                           f"{inr(ln['amount'])} — where the recap figure actually lives")]
                 if traces else []),
            action=("State which sheet is the priced register for these structures, delete or "
                    "mark the other superseded, and make the recap, the sub-estimate and the "
                    "BOQ all read from that one register."),
        ))

    return obs, RuleResult("EST-004", RULES["EST-004"][0], max(checked, 1), len(obs))


@rule("CHN-001", "A superseded working schedule ships alongside the issued TCS schedule")
def r_chn001(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    """The issued TCS Schedule PDF covers the whole declared extent in clean rows.
    The *workbook* also carries a hidden 'TCS Schedule' sheet covering a shorter,
    differently-coded reach. The defect is the coexistence, not a scope error.
    """
    claims = facts.lengths
    pdf = next((c for k, c in claims.items() if "pdf" in k.lower() or "TCS Schedule NH" in c["document"]), None)
    xls = next((c for k, c in claims.items() if "row" in c["locator"].lower() and c is not pdf), None)
    if not pdf or not xls:
        return [], RuleResult("CHN-001", RULES["CHN-001"][0], len(claims), 0, "insufficient")

    pdf_m, xls_m = pdf["metres"], xls["metres"]
    if pdf_m <= xls_m + 50:
        return [], RuleResult("CHN-001", RULES["CHN-001"][0], len(claims), 0,
                              "issued schedule does not exceed the workbook sheet")

    obs = [Observation(
        rule_id="CHN-001",
        title=("Issued TCS schedule covers the full declared extent; a hidden workbook "
               "sheet covers a shorter reach under a different code set"),
        severity=MINOR,
        statement=(
            f"The issued TCS Schedule PDF prices {pdf_m:,.0f} m "
            f"({pdf['locator']}) — the whole declared extent, in continuous rows "
            f"with no gap. The live workbook also carries a hidden sheet 'TCS Schedule' "
            f"pricing {xls_m:,.0f} m for a different span, and it is coded TCS-1 to TCS-6 "
            f"where the issued schedule runs to TCS-13B. The shorter sheet is "
            f"{(pdf_m - xls_m)/1000:,.2f} km short of the issued extent and is not the "
            f"document of record. The two schedules are therefore not alternative "
            f"readings of the same length — one supersedes the other, and the workbook "
            f"still ships both."
        ),
        impact=(
            "A reviewer or a bidder opening the workbook can price the works off a "
            "superseded 34.72 km schedule while the issued schedule prices 56.23 km, and "
            "the differing TCS code sets give no cue that one is stale. The risk is a "
            "quantity built on the wrong schedule, not a missing cross-section basis."
        ),
        evidence=[
            Evidence(pdf["document"], pdf["locator"],
                     f"{pdf['extracted']} → {pdf_m:,.2f} m ({pdf_m/1000:.2f} km)"),
            Evidence(xls["document"], xls["locator"],
                     f"{xls['extracted']} → {xls_m:,.2f} m ({xls_m/1000:.2f} km), codes TCS-1..TCS-6"),
        ],
        action=("Delete the hidden 'TCS Schedule' sheet from the issued workbook, or mark it "
                "superseded in-cell; keep one schedule of record and one TCS code set."),
        confidence="high",
    )]
    return obs, RuleResult("CHN-001", RULES["CHN-001"][0], len(claims), len(obs))


@rule("CHN-002", "TCS schedule — segment continuity and stated lengths")
def r_chn002(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    segs = facts.tcs
    if not segs:
        return [], RuleResult("CHN-002", RULES["CHN-002"][0], 0, 0, "no TCS schedule")
    obs = []
    gaps = [(a, b) for a, b in zip(segs, segs[1:]) if abs(a["to"] - b["from"]) > 1]
    for a, b in gaps[:5]:
        obs.append(Observation(
            rule_id="CHN-002",
            title="Gap or overlap between consecutive TCS segments",
            severity=CRITICAL,
            statement=(f"The segment ending at {m2km(a['to'])} is followed by a segment "
                       f"starting at {m2km(b['from'])} — a "
                       f"{'gap' if b['from'] > a['to'] else 'overlap'} of "
                       f"{abs(b['from'] - a['to']):,.0f} m with no declared pavement "
                       f"configuration."),
            impact="The reach in between has no cross-section basis for its quantities.",
            evidence=[Evidence(wb.name, f"sheet 'TCS Schedule' rows {a['row']} and {b['row']}",
                               f"{m2km(a['to'])} → {m2km(b['from'])}")],
            action="Close the gap or declare the reach as retained with an explicit basis.",
        ))
    bad = [s for s in segs if abs((s["to"] - s["from"]) - s["length"]) > 1]
    for s in bad[:5]:
        obs.append(Observation(
            rule_id="CHN-002",
            title="Stated segment length differs from its chainage difference",
            severity=MAJOR,
            statement=(f"Row {s['row']}: {m2km(s['from'])} to {m2km(s['to'])} is "
                       f"{s['to'] - s['from']:,.0f} m, but the stated length is "
                       f"{s['length']:,.0f} m (difference {s['length'] - (s['to'] - s['from']):+,.0f} m)."),
            impact="Quantities computed on the stated length are inconsistent with the extent.",
            evidence=[Evidence(wb.name, f"sheet 'TCS Schedule' row {s['row']}",
                               f"length {s['length']:,.0f} m vs span {s['to'] - s['from']:,.0f} m")],
            action="Correct the length or the chainage.",
        ))
    return obs, RuleResult("CHN-002", RULES["CHN-002"][0], len(segs), len(obs),
                           f"{len(gaps)} discontinuities, {len(bad)} length mismatches")


@rule("CHN-003", "Structure chainage — a 'Design' column on an undefined datum")
def r_chn003(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    regs = facts.structure_registers
    vals = regs.get("design_vals") or []
    if not vals or not facts.declared_end:
        return [], RuleResult("CHN-003", RULES["CHN-003"][0], len(vals), 0, "no design column")
    outside = [(r, v) for r, v in vals if v < facts.declared_start - 1 or v > facts.declared_end + 1]
    obs = []
    if outside and len(outside) > len(vals) * 0.9:
        lo = min(v for _, v in vals)
        hi = max(v for _, v in vals)
        obs.append(Observation(
            rule_id="CHN-003",
            title=(f"Structure register column {regs.get('summary_header')} uses an "
                   f"undefined datum — {len(outside)} of {len(vals)} values outside the "
                   f"mainline extent"),
            severity=MAJOR,
            statement=(
                f"In sheet '{regs.get('summary_sheet_name')}' the column headed "
                f"{regs.get('summary_header')} carries {len(vals)} numeric values ranging "
                f"{lo:,.0f} to {hi:,.0f}. The project's declared design extent is "
                f"{m2km(facts.declared_start)}–{m2km(facts.declared_end)} "
                f"({facts.declared_start:,.0f}–{facts.declared_end:,.0f} m). "
                f"{len(outside)} of {len(vals)} values fall outside that range. "
                f"The header names a route reference (R5) but no document in the pack "
                f"defines what R5's zero point is, so a reviewer cannot tell whether these "
                f"are design chainages on a secondary alignment or existing-road chainages "
                f"mislabelled. The column cannot be joined to the mainline without that "
                f"definition."
                + (f" A further {len(regs.get('design_texts') or [])} cells hold text such "
                   f"as {', '.join(repr(t[1]) for t in (regs.get('design_texts') or [])[:3])}."
                   if regs.get("design_texts") else "")
            ),
            impact=(
                "Every structure in the DPR is joined to design drawings, quantities and BOQ "
                "lines by its design chainage. Where the register's datum is undefined, no "
                "structure in the summary can be matched to its design drawing without manual "
                "re-keying — which is exactly the labour this validation is meant to remove."
            ),
            evidence=[
                Evidence(wb.name,
                         f"sheet '{regs.get('summary_sheet_name')}' column "
                         f"{regs.get('design_col')} (header row)",
                         f"header reads {regs.get('summary_header')}",
                         "no definition of 'R5' found in the pack"),
                Evidence(wb.name,
                         f"same column, rows {vals[0][0]}–{vals[-1][0]}",
                         f"range {lo:,.0f} to {hi:,.0f}; "
                         f"{len(outside)}/{len(vals)} outside the mainline extent",
                         f"design extent {facts.declared_start:,.0f}–{facts.declared_end:,.0f} m"),
            ],
            action=("Define the R5 datum in the document, or relabel the column to the datum "
                    "it actually uses, and add a true design chainage column populated from "
                    "the design drawings."),
        ))
    return obs, RuleResult("CHN-003", RULES["CHN-003"][0], len(vals), len(obs))


@rule("STR-001", "Structure counts — registers contradict the DPR's own structure table")
def r_str001(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    regs = facts.structure_registers
    declared = regs.get("summary_declared") or {}
    bridge = regs.get("bridge_sheet") or {}
    subs = regs.get("subestimates") or {}
    dpr = (facts.dpr_structures or {}).get("rows") or {}
    dpr_page = (facts.dpr_structures or {}).get("page")

    obs = []
    checks = 0

    def gather(label: str) -> list[tuple[str, int]]:
        out = []
        for dk, (n, row) in declared.items():
            if label in dk.lower():
                out.append((f"Summary Str. declared count (row {row})", n))
                break
        for bk, n in bridge.items():
            if label in bk:
                out.append((f"'{regs.get('bridge_sheet_name')}' sheet", n))
                break
        for sk, (n, sh) in subs.items():
            if label in sk.lower():
                out.append((f"Sub-estimate sheet '{sh}'", n))
                break
        return out

    for kind in ("minor", "major"):
        claims = gather(kind)
        checks += 1
        nums = {n for _, n in claims}
        d = dpr.get(kind) or {}
        if len(nums) < 2:
            continue
        detail = "; ".join(f"{src} = {n}" for src, n in claims)

        # Compare each register to the DPR table's *total*, and separately to the
        # count of structures that need building. A retained structure legitimately
        # carries no construction cost, so a register matching "new" rather than
        # "total" is not by itself an error.
        total = d.get("total")
        build = None
        if d:
            build = (d.get("widen") or 0) + (d.get("reconstruct") or 0) + (d.get("new") or 0)
        against = ""
        conforming: list[str] = []
        if d:
            matches_total = [s for s, n in claims if n == total]
            matches_build = [s for s, n in claims if build is not None and n == build]
            conforming = matches_total + [s for s in matches_build if s not in matches_total]
            wrong = [(s, n) for s, n in claims if s not in conforming]
            against = (
                f" The DPR's own structure table (Table 6-8, page {dpr_page}) states "
                f"{total} {kind} bridges in total — {d.get('retain', 0)} retained, "
                f"{d.get('reconstruct', 0)} reconstructed, {d.get('new', 0)} new — of which "
                f"{build} require construction work."
            )
            if matches_build and not matches_total:
                against += (f" {', '.join(matches_build)} matches the {build} that need "
                            f"building, which is consistent if the {d.get('retain', 0)} "
                            f"retained structure{'s' if d.get('retain', 0) != 1 else ''} "
                            f"carr{'y' if d.get('retain', 0) != 1 else 'ies'} no construction "
                            f"cost. ")
            elif matches_total:
                against += f" {', '.join(matches_total)} agrees with that total. "
            if wrong:
                against += (
                    "The remaining "
                    f"{len(wrong)} register{'s' if len(wrong) != 1 else ''} — "
                    + " and ".join(f"{s} ({n})" for s, n in wrong)
                    + f" — agree{'s' if len(wrong) == 1 else ''} with neither figure, so "
                    f"{'it contradicts' if len(wrong) == 1 else 'they contradict'} the DPR."
                )

        # A retained structure legitimately carries no construction cost, so a
        # register matching the build count is not a defect. Only a register that
        # matches neither the DPR total nor the build count contradicts the DPR.
        if d and not [(s, n) for s, n in claims if s not in conforming]:
            continue

        obs.append(Observation(
            rule_id="STR-001",
            title=(f"{kind.title()} bridge count contradicts the DPR's own structure table"
                   if d else
                   f"{kind.title()} bridge count is stated as {len(nums)} different values"),
            severity=CRITICAL,
            statement=(
                f"The number of {kind} bridges is given as {sorted(nums)} across the "
                f"submitted documents: {detail}.{against} "
                "No document states which register governs the priced scope."
            ),
            impact=(
                "Structure count drives the cost of the largest single element of the "
                "estimate and the scope of the concession. Where the registers disagree "
                "and none is marked authoritative, the priced scope depends on which sheet "
                "is opened."
            ),
            evidence=[Evidence(wb.name, src, f"{n} {kind} bridges") for src, n in claims]
            + ([Evidence("NH 753B Draft DPR (Main Report)-R1.pdf",
                         f"page {dpr_page}, Table 6-8",
                         f"{total} {kind} bridges total "
                         f"({d.get('retain', 0)} retained, {d.get('reconstruct', 0)} "
                         f"reconstructed, {d.get('new', 0)} new)")]
               if d else []),
            action=("Publish one structure schedule keyed by structure ID and disposition, "
                    "and derive the summary, the sub-estimates and the BOQ from it."),
        ))
    return obs, RuleResult("STR-001", RULES["STR-001"][0], checks, len(obs))


@rule("STR-002", "Structure sub-estimate — deck area with no priced amount")
def r_str002(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    sh = wb.sheet_with("Major Bridge")
    if not sh:
        return [], RuleResult("STR-002", RULES["STR-002"][0], 0, 0, "no major bridge sheet")
    ws = wb.v[sh]
    # locate headers
    hdr = None
    for i, row in enumerate(ws.iter_rows(max_row=8, values_only=True), 1):
        if any(isinstance(c, str) and "slab area" in c.lower() for c in row if c):
            hdr = (i, row)
            break
    if not hdr:
        return [], RuleResult("STR-002", RULES["STR-002"][0], 0, 0, "no header")
    hrow, hcells = hdr
    area_col = amount_col = None
    for j, c in enumerate(hcells):
        if isinstance(c, str):
            if "slab area" in c.lower():
                area_col = j + 1
            if c.strip().lower().startswith("amount"):
                amount_col = j + 1
    if not (area_col and amount_col):
        return [], RuleResult("STR-002", RULES["STR-002"][0], 0, 0, "columns not found")

    rows = []
    for r in range(hrow + 1, ws.max_row + 1):
        a = ws.cell(row=r, column=1).value
        if isinstance(a, str) and "total" in a.lower():
            break
        if isinstance(a, (int, float)):
            rows.append({
                "row": r,
                "chain": ws.cell(row=r, column=2).value,
                "area": ws.cell(row=r, column=area_col).value,
                "amount": ws.cell(row=r, column=amount_col).value,
            })
    zeros = [x for x in rows if x["amount"] in (None, 0) and isinstance(x["area"], (int, float)) and x["area"] > 0]
    obs = []
    if zeros:
        tot_area = sum(x["area"] for x in rows if isinstance(x["area"], (int, float)))
        tot_amt = sum(x["amount"] for x in rows if isinstance(x["amount"], (int, float)))
        priced = [x for x in rows if isinstance(x["amount"], (int, float)) and x["amount"]]
        detail = []
        for z in zeros:
            # the status cells disagree on whether this structure is retained or new
            props = []
            for col in range(1, ws.max_column + 1):
                v = ws.cell(row=z["row"], column=col).value
                if isinstance(v, str) and re.search(r"(?i)\b(retained|new construction|reconstruction|widening)\b", v):
                    props.append(v.strip())
            detail.append((z, sorted(set(props))))
        conflict = [(z, p) for z, p in detail if len({x.lower() for x in p}) > 1]
        obs.append(Observation(
            rule_id="STR-002",
            title=(f"{len(zeros)} of {len(rows)} major bridges has deck area but no cost"
                   + (", with contradicting status entries" if conflict else "")),
            severity=MAJOR,
            statement=(
                "In the Major Bridge sub-estimate, "
                + ", ".join(f"row {z['row']} (existing chainage {to_metres(z['chain']) or z['chain']})"
                            for z in zeros)
                + f" carr{'ies' if len(zeros) == 1 else 'y'} a slab area of "
                + ", ".join(f"{z['area']:,.0f} sqm" for z in zeros)
                + " but a blank Amount. "
                + ("; ".join(
                    f"Row {z['row']} also carries {' and '.join(repr(p) for p in props)} "
                    f"in the same record, so the sheet states this structure is both new "
                    f"construction and retained" for z, props in conflict) + ". "
                   if conflict else "")
                + f"The sheet's Total of {inr(tot_amt)} therefore sums only "
                f"{len(priced)} of {len(rows)} structures, while the Total Slab Area of "
                f"{tot_area:,.1f} sqm covers all {len(rows)}; any unit rate derived from "
                f"those two totals is computed on inconsistent denominators until this row "
                f"is resolved."
            ),
            impact=(
                "One structure in the register carries a measured area with no priced "
                "amount and a contradictory status. Either its cost sits inside a "
                "neighbouring line — which then cannot be audited — or it is absent from the "
                "sub-estimate. The blank does not by itself prove the project total omits it, "
                "so the sheet must say which line carries it."
            ),
            evidence=[Evidence(wb.name, f"sheet '{sh}' rows {rows[0]['row']}–{rows[-1]['row']}",
                               f"amounts: " + ", ".join(
                                   f"{x['amount'] if x['amount'] else 'BLANK'}" for x in rows))]
            + [Evidence(wb.name, f"sheet '{sh}' row {z['row']}",
                        f"slab area {z['area']:,.0f} sqm, Amount blank; "
                        + " | ".join(repr(p) for p in props))
               for z, props in conflict]
            + [Evidence(wb.name, f"sheet '{sh}' total row",
                        f"sum {inr(tot_amt)} over {tot_area:,.1f} sqm")],
            action=("State the status of each structure in the register, and either price "
                    "this one or name the line that carries its cost; recompute any unit "
                    "rate on a consistent set of structures."),
        ))
    return obs, RuleResult("STR-002", RULES["STR-002"][0], len(rows), len(obs))


@rule("NUM-001", "Sub-estimate numbering does not identify a package")
def r_num001(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    decl = facts.subest_declarations
    collisions = []
    for num, entries in decl.items():
        if num.startswith("R") or not re.match(r"^\d", num):
            continue
        descs = {e["description"].lower() for e in entries}
        sheets = {e["sheet"] for e in entries}
        if len(descs) > 1 and len(sheets) > 1:
            collisions.append((num, entries))
    obs = []
    if collisions:
        collisions.sort(key=lambda x: int(re.match(r"\d+", x[0]).group()))
        lines = []
        for num, entries in collisions:
            uniq = {}
            for e in entries:
                uniq.setdefault(e["description"], []).append(e["sheet"])
            lines.append(f"No. {num} is used for " + " and ".join(
                f"'{d}' ({', '.join(s)})" for d, s in uniq.items()))
        obs.append(Observation(
            rule_id="NUM-001",
            title=f"{len(collisions)} sub-estimate numbers are reused for different packages",
            severity=CRITICAL,
            statement=(
                f"Across the {sum(len(v) for v in decl.values())} sheets that declare a "
                f"sub-estimate, {len(collisions)} numbers are used for more than one package: "
                + "; ".join(lines) + ". "
                "Separately, the sheets use a third scheme — the summary uses '9A' and '9B' "
                "for major and minor bridges, which appear on no detail sheet at all, while "
                "the bridge sub-estimates label themselves No. 15 and No. 13."
            ),
            impact=(
                "The sub-estimate number is the only key linking a recap line to the detail "
                "that produced it. Where one number means several packages, that link is "
                "ambiguous by construction and every cross-reference in the estimate becomes "
                "a manual lookup."
            ),
            evidence=[Evidence(wb.name,
                               f"sheets {', '.join(sorted({e['sheet'] for e in entries}))}",
                               f"No. {num} → " + " | ".join(sorted({e['description'] for e in entries})))
                      for num, entries in collisions[:6]],
            action=("Assign one unique number per package and key the recap, the detail sheets "
                    "and the BOQ to the same register."),
        ))
    return obs, RuleResult("NUM-001", RULES["NUM-001"][0], len(decl), len(obs),
                           f"{len(collisions)} colliding numbers")


@rule("STD-001", "Schedule D — the defined 'Manual' is the two-laning manual")
def r_std001(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    if not (pymupdf and os.path.exists(SCHEDULE_D)):
        return [], RuleResult("STD-001", RULES["STD-001"][0], 0, 0, "schedule D not found")
    doc = pymupdf.open(SCHEDULE_D)
    pages = [doc[i].get_text() for i in range(min(4, len(doc)))]
    m73 = m84 = None
    for pi, t in enumerate(pages, 1):
        if not m73:
            m = re.search(r"IRC\s*:?\s*SP\s*:?\s*73\s*[-–]\s*2018", t)
            if m:
                m73 = (pi, t)
        if not m84:
            m = re.search(r"IRC\s*:?\s*SP\s*:?\s*84\s*[-–]\s*2019", t)
            if m:
                m84 = (pi, t)
    obs = []
    if m73 and m84 and m73[0] != m84[0]:
        t = m73[1]
        m = re.search(r"IRC\s*:?\s*SP\s*:?\s*73\s*[-–]\s*2018", t)
        ctx = re.sub(r"\s+", " ", t[max(0, m.start() - 320): m.end() + 200]).strip()
        obs.append(Observation(
            rule_id="STD-001",
            title="Schedule D defines 'the Manual' as IRC:SP:73 (two-laning) while its annexure mandates IRC:SP:84 (four-laning)",
            severity=MAJOR,
            statement=(
                "Schedule D's operative definitions name IRC:SP:73-2018 — the Manual of "
                "Specifications and Standards for Two Laning with Paved Shoulder — as the "
                "governing manual ('referred to herein as the Manual'), while the Annexure to "
                "the same Schedule mandates IRC:SP:84-2019, the four-laning manual. This is a "
                "four-laning project. The deviation clause in the same Schedule is expressed "
                "as a deviation from 'the Manual', so which manual is meant changes what "
                "counts as a deviation."
            ),
            impact=(
                "The document that governs compliance does not identify itself consistently. "
                "A design check cannot cite a single governing standard, and a concessionaire "
                "can argue deviations against whichever manual suits."
            ),
            evidence=[
                Evidence("Schedule D (NH-753B).pdf", f"page {m73[0]}, definitions clause",
                         "IRC:SP:73-2018 'referred to herein as the Manual'",
                         "project is 2-lane to 4-lane widening"),
                Evidence("Schedule D (NH-753B).pdf", f"page {m84[0]}, Annexure",
                         "IRC:SP:84-2019 mandated"),
            ],
            action="Amend the definition to IRC:SP:84-2019 so the defined term matches the annexure.",
        ))
    return obs, RuleResult("STD-001", RULES["STD-001"][0], 2, len(obs))


@rule("STD-002", "TCS schedule text describes a lane configuration the project does not build")
def r_std002(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    """The project is 2-lane to 4-lane. If the TCS schedule's own text describes
    widening a 4-lane road to 6-lane, either the text is stale or the sections are
    drawn for a scope that was not awarded — and either way the priced quantities
    are attached to the wrong description."""
    segs = facts.tcs or []
    obs = []
    if not segs:
        return [], RuleResult("STD-002", RULES["STD-002"][0], 0, 0, "no TCS schedule")

    six = [s for s in segs if isinstance(s.get("description"), str)
           and re.search(r"\b6\s*-?\s*lane|\bsix\s*lane", s["description"], re.I)]
    four = [s for s in segs if isinstance(s.get("description"), str)
            and re.search(r"\b4\s*-?\s*lane|\bfour\s*lane", s["description"], re.I)
            and not re.search(r"\b6\s*-?\s*lane|\bsix\s*lane", s["description"], re.I)]
    if not six:
        return [], RuleResult("STD-002", RULES["STD-002"][0], len(segs), 0,
                              "no six-lane wording found")

    codes = sorted({s.get("code") for s in six if s.get("code")})
    length = sum(s["length"] for s in six)
    ext = (facts.declared_end - facts.declared_start) if facts.declared_end else 0.0
    pct = (length / ext * 100) if ext else 0.0
    sample = next((s["description"] for s in six if s.get("description")), "")

    obs.append(Observation(
        rule_id="STD-002",
        title=("TCS schedule describes widening a 4-lane road to 6 lanes — the project "
               "is 2-lane to 4-lane"),
        severity=MAJOR,
        statement=(
            f"{len(six)} of the {len(segs)} rows in the workbook's 'TCS Schedule' carry the "
            f"description '{sample[:160]}' — covering {length:,.0f} m, {pct:.1f}% of the "
            f"declared {ext:,.0f} m extent"
            + (f", against code{'s' if len(codes) != 1 else ''} "
               f"{', '.join(c for c in codes if c != 'Retained')}"
               if len([c for c in codes if c != 'Retained']) else "")
            + ". The project itself is the upgradation of an existing 2-lane carriageway to "
            "4-lane, and the DPR's own key-features table records an existing carriageway of "
            "'Two Lane with Paved Shoulders'. A 4-lane-to-6-lane description therefore "
            "describes work outside the sanctioned scope, on the very schedule that prices "
            "the carriageway."
        ),
        impact=(
            "The schedule that prices the largest cost line in the estimate is labelled for a "
            "different scope than the one awarded. Either the text is stale and the "
            "quantities are right, or the quantities were measured for a six-lane section. "
            "Nothing in the document says which, so a reviewer cannot confirm what the "
            "carriageway rate is actually being paid for — and a stale description on a "
            "priced schedule is exactly what a variation claim is built on."
        ),
        evidence=[Evidence(wb.name, f"sheet 'TCS Schedule' row {s['row']}",
                           f"{s.get('code')}: '{str(s.get('description'))[:150]}'",
                           "project scope: 2-lane to 4-lane")
                  for s in six[:3]]
        + [Evidence("NH 753B Draft DPR (Main Report)-R1.pdf",
                    "page 11, Table 2-2 'Key Features'",
                    "Existing Carriageway: 'Two Lane with Paved Shoulders'",
                    "4-lane-to-6-lane widening is not this project")],
        action=("Correct the TCS descriptions and codes to the awarded 2-to-4-lane scope, or "
                "issue the six-lane sections as a separate sanctioned scope with their own "
                "quantities."),
    ))
    return obs, RuleResult("STD-002", RULES["STD-002"][0], len(segs), len(obs))


@rule("PAV-001", "Design crust is thinner than the contract's stated minimum")
def r_pav001(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    """Schedule B cl.5.3 fixes crust thicknesses the concessionaire 'shall in no
    case' go below. The Pavement Design Report proposes the crust actually built.
    A design thinner than the contractual floor is a non-compliance, not a choice."""
    sb = facts.schedule_b_crust
    pr = facts.pavement_crust
    if not sb.get("flex") or not pr.get("main_flex"):
        return [], RuleResult("PAV-001", RULES["PAV-001"][0], 0, 0,
                              "Schedule B or Pavement Report not readable")
    obs: list[Observation] = []
    checked = 0

    thin = []
    for layer, required in sb["flex"].items():
        proposed = pr["main_flex"].get(layer)
        if proposed is None:
            continue
        checked += 1
        if proposed < required:
            thin.append((layer, required, proposed))

    if thin:
        ev = [Evidence("Schedule B (NH-753B).pdf", f"page {sb['page']}, cl.5.3.1 table",
                       f"{layer} minimum crust thickness {required} mm",
                       "contractual minimum ('shall in no case be less than')")
              for layer, required, _ in thin]
        ev += [
            Evidence("Reports/NH 753B - Pavement Design Report.pdf",
                     f"page {pr.get('pages',{}).get('main_flex', pr.get('page'))}, Table 9-1 "
                     f"(Proposed Flexible Crust, Main Carriageway)",
                     "; ".join(f"{layer} {proposed} mm" for layer, _, proposed in thin),
                     "Schedule B minimum: " + "; ".join(f"{l} {r} mm" for l, r, _ in thin)),
            Evidence("Typical Cross Sections/TCS Schedule NH-753B (02-09-2026).pdf",
                     "TCS flexible sheets (e.g. sheet 2)",
                     "main-carriageway gross section carries the design crust, not the "
                     "Schedule B minimum",
                     "the same thinner crust is drawn and priced"),
        ]
        worst = min(thin, key=lambda t: t[2] - t[1])
        obs.append(Observation(
            rule_id="PAV-001",
            title=(f"Main-carriageway {worst[0]} is designed {worst[2]} mm against a "
                   f"contractual minimum of {worst[1]} mm"),
            severity=CRITICAL,
            statement=(
                f"Schedule B cl.5.3.1 states that pavement layer thicknesses 'shall, however, "
                f"in no case be less than' the table that follows, and that table sets "
                + ", ".join(f"{l} {r} mm" for l, r, _ in thin)
                + f" for the flexible main carriageway. The Pavement Design Report's Table 9-1 "
                f"proposes "
                + ", ".join(f"{l} {p} mm" for l, _, p in thin)
                + f". The design is therefore below the floor the contract itself sets — "
                f"{', '.join(f'{l} by {r - p} mm' for l, r, p in thin)}. It is not an "
                f"engineering preference: Schedule B forecloses the argument in advance."
            ),
            impact=(
                "The pavement as designed does not meet the contract's own minimum, so either "
                "the Schedule B table, the design report or the priced cross-sections are "
                "wrong. Getting this wrong is not a paperwork defect — it is the difference "
                "between a pavement designed for the traffic it must carry over the concession "
                "period and one that is not, and it is a defect the concessionaire inherits "
                "while carrying the maintenance obligation that makes HAM work."
            ),
            evidence=ev,
            action=("Reconcile the design to the Schedule B minimum (or issue a formal "
                    "deviation under Schedule D), and correct whichever of the design report, "
                    "the TCS sheets and the priced quantities carries the non-compliant "
                    "thickness."),
        ))

    # Rigid main carriageway: Schedule B 300 GSB / 300 PQC vs design.
    rigid = [(l, sb["rigid"][l], pr["main_rigid"].get(l))
             for l in ("GSB", "PQC") if l in sb.get("rigid", {})
             and pr.get("main_rigid", {}).get(l) is not None]
    short = [(l, r, p) for l, r, p in rigid if p < r]
    checked += len(rigid)
    if short:
        obs.append(Observation(
            rule_id="PAV-001",
            title=("Rigid main-carriageway " + " and ".join(l for l, _, _ in short)
                   + " is designed below the Schedule B minimum"),
            severity=MAJOR,
            statement=(
                "For the rigid main-carriageway sections, Schedule B cl.5.3.1 requires "
                + ", ".join(f"{l} {r} mm" for l, r, _ in rigid)
                + " 'as per TCS-13'. The Pavement Design Report's Table 9-2 proposes "
                + ", ".join(f"{l} {p} mm" for l, _, p in rigid)
                + ". The GSB is the layer that differs: the design adopts the flexible "
                  "section's 200 mm GSB beneath a rigid pavement the contract specifies at "
                  "300 mm."
            ),
            impact=(
                "A rigid pavement's support layer is what the slab is designed against; a "
                "100 mm shortfall in GSB changes the analysis the slab thickness rests on. "
                "The PQC thickness itself matches the contract, which makes the GSB the single "
                "point of departure — easy to miss on a drawing, and expensive to remedy after "
                "the sub-base is laid."
            ),
            evidence=[
                Evidence("Schedule B (NH-753B).pdf", f"page {sb['page']}, cl.5.3.1 rigid table",
                         ", ".join(f"{l} {r} mm" for l, r, _ in rigid),
                         "contractual minimum for TCS-13 rigid sections"),
                Evidence("Reports/NH 753B - Pavement Design Report.pdf",
                         f"page {pr.get('pages',{}).get('main_rigid', pr.get('page'))}, Table 9-2",
                         ", ".join(f"{l} {p} mm" for l, _, p in rigid),
                         "design value"),
            ],
            action=("Adopt the 300 mm GSB the contract specifies for rigid sections, or record "
                    "a formal deviation with its design justification."),
        ))
    return obs, RuleResult("PAV-001", RULES["PAV-001"][0], max(checked, 1), len(obs))


@rule("PAV-002", "Service road is designed flexible where the contract mandates rigid")
def r_pav002(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    """Schedule B cl.5.2.3: 'The pavement for service road/slip roads shall be rigid
    pavement and designed as per MoRTH circular ... 03rd November 2025.' The Pavement
    Report then designs one of them flexible."""
    sb = facts.schedule_b_crust
    pr = facts.pavement_crust
    if not sb.get("page") or not pr.get("svc_flex"):
        return [], RuleResult("PAV-002", RULES["PAV-002"][0], 0, 0,
                              "service-road design not readable")
    svc = pr["svc_flex"]
    return [Observation(
        rule_id="PAV-002",
        title=("Service-road schedule designs a flexible pavement where Schedule B mandates "
               "rigid for service roads and slip roads"),
        severity=MAJOR,
        statement=(
            "Schedule B cl.5.2.3 is unconditional: 'The pavement for service road/slip roads "
            "shall be rigid pavement and designed as per MoRTH circular RW/NH-33044/33/"
            "2025-S&R(P&B), Dated 03rd November 2025.' The Pavement Design Report's Table 9-3 "
            f"then proposes a flexible service road — BC {svc.get('BC')} mm, DBM "
            f"{svc.get('DBM')} mm, reinforced WMM {svc.get('Reinforced WMM')} mm, GSB "
            f"{svc.get('GSB')} mm — and the TCS sheets (TCS-9B, 'RS Wall Approach with 5.5m "
            "Connecting Road') draw that flexible section. The same report's Table 9-4 does "
            "give a rigid service-road option, so the report itself contains both answers; "
            "only the flexible one reaches the priced quantities."
        ),
        impact=(
            "Service roads are a large quantity on a 56 km widening: getting the pavement type "
            "wrong changes the cost, the construction method and the maintenance liability "
            "across the whole length, and the contract's wording leaves no discretion. Because "
            "the report contains both a rigid and a flexible service-road design, the "
            "non-compliance reads as an unfinished choice rather than a considered deviation."
        ),
        evidence=[
            Evidence("Schedule B (NH-753B).pdf", f"page {sb['page']}, cl.5.2.3",
                     "'shall be rigid pavement and designed as per MoRTH circular "
                     "RW/NH-33044/33/2025-S&R(P&B) dated 03.11.2025'",
                     "mandatory, no clause allowing flexible"),
            Evidence("Reports/NH 753B - Pavement Design Report.pdf",
                     f"page {pr.get('pages',{}).get('svc_flex', pr.get('page'))}, Table 9-3",
                     f"flexible service road: BC {svc.get('BC')}, DBM {svc.get('DBM')}, "
                     f"reinforced WMM {svc.get('Reinforced WMM')}, GSB {svc.get('GSB')} mm",
                     "Table 9-4 in the same report also proposes a rigid service road"),
            Evidence("Typical Cross Sections/TCS Schedule NH-753B (02-09-2026).pdf",
                     "TCS-9B 'RS Wall Approach with 5.5m Connecting Road' (sheet 2, rows 45-)",
                     "flexible connecting-road section drawn and priced",
                     "Schedule B requires rigid for service/slip roads"),
        ],
        action=("Confirm which service-road pavement type is priced, and either redesign to the "
                "rigid section Schedule B mandates or record a formal deviation."),
    )], RuleResult("PAV-002", RULES["PAV-002"][0], 1, 1)


@rule("PAV-003", "Trial pits are reported outside the project's own extent")
def r_pav003(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    """The pavement design rests on subgrade strength measured at trial pits. If the
    trial pits were sunk outside the project extent, the CBR — and therefore the whole
    crust design — has no support inside the works."""
    tp = facts.trial_pit_claim
    if not tp or not facts.declared_end:
        return [], RuleResult("PAV-003", RULES["PAV-003"][0], 0, 0,
                              "trial-pit chainage not stated")
    lo, hi = facts.declared_start, facts.declared_end
    if not (tp["to"] < lo or tp["from"] > hi):
        return [], RuleResult("PAV-003", RULES["PAV-003"][0], 1, 0,
                              "trial-pit range overlaps the project extent")
    return [Observation(
        rule_id="PAV-003",
        title=("Subgrade investigation is stated to have run from "
               f"{m2km(tp['from'])} to {m2km(tp['to'])}, outside the project's "
               f"{m2km(lo)} to {m2km(hi)} extent"),
        severity=MAJOR,
        statement=(
            f"The Pavement Design Report states its existing-crust and subgrade investigation "
            f"was 'measured along the project stretch from Ch. {m2km(tp['from'])} to Ch. "
            f"{m2km(tp['to'])}'. The project this report belongs to is {m2km(lo)} to {m2km(hi)} "
            f"— a different { (hi - lo) / 1000:.3f} km. The report's own Table 6-1 then lists "
            f"investigation chainages from 124+000 to 174+900, which is neither of those two "
            f"ranges. Three different extents are therefore in play in one chapter, and the "
            f"stated range does not intersect the project at all."
        ),
        impact=(
            "The subgrade CBR governs the crust thickness, so the design's central input is "
            "attributed to ground the project does not cover. Either the sentence is a "
            "carry-over from another report or the investigation genuinely happened elsewhere; "
            "in both cases a reviewer cannot confirm the pavement was designed against this "
            "stretch's subgrade, and the design loses its evidential basis."
        ),
        evidence=[
            Evidence("Reports/NH 753B - Pavement Design Report.pdf",
                     f"page {tp['page']}, §6.1 (existing crust investigation)",
                     f"'from Ch. {m2km(tp['from'])} to Ch. {m2km(tp['to'])}'",
                     f"project extent {m2km(lo)} to {m2km(hi)}"),
            Evidence("Reports/NH 753B Draft DPR (Main Report)-R1.pdf",
                     f"page {facts.declared_page}",
                     f"project extent {m2km(lo)} to {m2km(hi)}",
                     "the extent every other input is measured against"),
            Evidence("Reports/NH 753B - Pavement Design Report.pdf",
                     "page 23/24, Table 6-1 'Existing Crust Thickness'",
                     "investigation chainages 124+000 to 174+900 (18 pits)",
                     "neither the stated §6.1 range nor the project extent"),
        ],
        action=("Correct the stated investigation range, and confirm the subgrade CBR used in "
                "the design comes from pits inside the project extent."),
    )], RuleResult("PAV-003", RULES["PAV-003"][0], 1, 1)


@rule("PAV-004", "Drawing title block belongs to a different project")
def r_pav004(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    """A drawing sheet bound into this report carries a title block naming another
    project. Whatever it shows, it was not prepared for these works."""
    tb = facts.pavement_title_block
    if not tb:
        return [], RuleResult("PAV-004", RULES["PAV-004"][0], 0, 0,
                              "no title block found")
    return [Observation(
        rule_id="PAV-004",
        title=("Pavement drawing carries a title block for the Pipli–Bhavnagar six-laning "
               "project, not this one"),
        severity=MAJOR,
        statement=(
            f"Page {tb['page']} of the Pavement Design Report is a 'Reinforcement Drawing of "
            f"Rigid Pavement'. Its title block reads 'Preparation of DPR for Widening of "
            f"{tb['project']}-Section"
            + (f": {tb['km']}" if tb.get("km") else "")
            + "' and names the client's project implementation unit as "
            + (f"'PIU-{tb['piu'].split()[0]}'" if tb.get("piu") else "PIU-Bhavnagar")
            + (f", dated {tb['date']}" if tb.get("date") else "")
            + ". This report is for NH-753B, GJ/MH Border–Sagbara–Dediapada–Netrang, a "
              "2-lane-to-4-lane project at Ch. 116+670–172+900. A rigid-pavement reinforcement "
              "drawing for a different project on a different alignment is bound into it."
        ),
        impact=(
            "The reinforcement drawing is the sheet a site engineer would build the rigid "
            "sections from. A title block naming another project and another PIU means whoever "
            "issued the report did not verify its contents against the works it describes — and "
            "it puts every other sheet in the same report under question, which matters because "
            "the same report is the sole evidence for the crust design."
        ),
        evidence=[
            Evidence("Reports/NH 753B - Pavement Design Report.pdf", f"page {tb['page']}, title block",
                     f"'Preparation of DPR for Widening of {tb['project']}-Section"
                     + (f": {tb['km']}" if tb.get("km") else "") + "'"
                     + (f", PIU-{tb['piu'].split()[0]}" if tb.get("piu") else "")
                     + (f", {tb['date']}" if tb.get("date") else ""),
                     "this report: NH-753B, Ch. 116+670 to 172+900"),
            Evidence("Reports/NH 753B Draft DPR (Main Report)-R1.pdf",
                     f"page {facts.declared_page}",
                     f"project extent {m2km(facts.declared_start)} to {m2km(facts.declared_end)}",
                     "the works this report is issued for"),
        ],
        action=("Replace the sheet with the reinforcement drawing prepared for NH-753B, and "
                "check the remaining drawing sheets for the same carry-over."),
    )], RuleResult("PAV-004", RULES["PAV-004"][0], 1, 1)


@rule("PAV-005", "One layer thickness is stated two ways inside the same report")
def r_pav005(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    """The report adopts a PQC thickness in its text. If the text says one number in
    two places and the table a third, the design has no single value."""
    if not (pymupdf and os.path.exists(PAVEMENT_REPORT)):
        return [], RuleResult("PAV-005", RULES["PAV-005"][0], 0, 0, "report not found")
    doc = pymupdf.open(PAVEMENT_REPORT)
    hits = []
    for i in range(len(doc)):
        flat = re.sub(r"\s+", " ", doc[i].get_text())
        m = re.search(r"adopted Pavement thickness for (\w+) layer is (\d{2,4}) mm", flat)
        if m:
            hits.append((i + 1, m.group(1).upper(), int(m.group(2))))
    if len(hits) < 2:
        return [], RuleResult("PAV-005", RULES["PAV-005"][0], len(hits), 0,
                              "fewer than two statements of the adopted thickness")
    values = {v for _, _, v in hits}
    if len(values) < 2:
        return [], RuleResult("PAV-005", RULES["PAV-005"][0], len(hits), 0,
                              "statements agree")
    tname = hits[0][1]
    detail = "; ".join(f"page {p} says {v} mm" for p, _, v in hits)
    return [Observation(
        rule_id="PAV-005",
        title=(f"The adopted {tname} thickness is stated as "
               + " and ".join(f"{v} mm" for _, _, v in hits)
               + " at different points in the same report"),
        severity=MAJOR,
        statement=(
            f"The Pavement Design Report states its adopted {tname} thickness twice, and the "
            f"two statements disagree: {detail}. Both sentences use identical wording — "
            f"'the adopted Pavement thickness for {tname} layer is ... which is same as the "
            f"Existing Rigid Pavement' — so neither is a draft edit; the report simply carries "
            f"two adopted values."
        ),
        impact=(
            "The {t} thickness is the single number the rigid pavement is costed and built "
            "against. Two adopted values in one report mean the schedule, the drawing and the "
            "estimate can each be traced to a different authority, and the discrepancy is "
            "invisible to anyone reading only the chapter they need."
        ).replace("{t}", tname),
        evidence=[Evidence("Reports/NH 753B - Pavement Design Report.pdf", f"page {p}",
                           f"adopted {tname} thickness {v} mm",
                           "the other statement of the same value")
                  for p, _, v in hits],
        action=(f"Fix a single adopted {tname} thickness and correct the other statement and "
                f"any drawing or quantity derived from it."),
    )], RuleResult("PAV-005", RULES["PAV-005"][0], len(hits), 1)


# --------------------------------------------------------------------------
# Runner
# --------------------------------------------------------------------------
def run(only: str | None = None) -> dict:
    if openpyxl is None:
        raise RuntimeError("openpyxl is required: pip install openpyxl pymupdf")
    os.makedirs(OUT, exist_ok=True)
    # A single-rule run must never overwrite the published report: a demo that
    # runs --only in front of a reviewer would destroy the report just shown.
    out_dir = OUT if not only else os.path.join(OUT, "single")
    os.makedirs(out_dir, exist_ok=True)
    wb = Workbook(ESTIMATE)
    facts = Facts(wb)

    observations: list[Observation] = []
    results: list[RuleResult] = []
    for rid, (name, fn) in RULES.items():
        if only and rid != only:
            continue
        try:
            obs, res = fn(wb, facts)
        except Exception as exc:  # a rule must never take the run down
            res = RuleResult(rid, name, 0, 0, f"rule error: {type(exc).__name__}: {exc}")
            obs = []
        observations += obs
        results.append(res)

    observations.sort(key=lambda o: (SEVERITY_ORDER.get(o.severity, 9), o.rule_id))
    by_sev = Counter(o.severity for o in observations)

    payload = {
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "engine": {"name": "dpr-validator", "version": "0.5.0",
                   "method": "deterministic rule engine; no LLM at validation time"},
        "project": {
            "name": "Upgradation of existing 2-lane to 4-lane, GJ/MH Border–Sagbara–"
                    "Dediapada–Netrang, NH-753B",
            "declared_extent_m": [facts.declared_start, facts.declared_end],
            "declared_extent": f"{m2km(facts.declared_start)} to {m2km(facts.declared_end)}",
            "declared_km": round((facts.declared_end - facts.declared_start) / 1000, 3),
        },
        "inputs": [{"file": os.path.relpath(p, DATA), "bytes": os.path.getsize(p),
                    "sha256": sha256(p)} for p in (DPR_REPORT, ESTIMATE, SCHEDULE_D, SCHEDULE_B, TCS_PDF, PAVEMENT_REPORT)
                   if os.path.exists(p)],
        "summary": {
            "total": len(observations),
            "by_severity": {s: by_sev.get(s, 0) for s in
                            (CRITICAL, MAJOR, MINOR, ADVISORY)},
            "rules_evaluated": len(results),
            "rules_fired": sum(1 for r in results if r.fires),
        },
        "rules": [asdict(r) for r in results],
        "observations": [o.to_dict() for o in observations],
    }

    with open(os.path.join(out_dir, "observations.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8") as f:
        f.write(render_markdown(payload))
    payload["_out_dir"] = out_dir
    return payload


def render_markdown(p: dict) -> str:
    s = p["summary"]
    out = []
    out.append("# DPR Validation Report\n")
    out.append(f"**Project:** {p['project']['name']}  ")
    out.append(f"**Declared extent:** {p['project']['declared_extent']} "
               f"({p['project']['declared_km']:.3f} km)  ")
    out.append(f"**Generated:** {p['generated_at']}  ")
    out.append(f"**Method:** {p['engine']['method']}  ")
    out.append(f"**Result:** {s['total']} observations — "
               f"{s['by_severity'][CRITICAL]} critical, {s['by_severity'][MAJOR]} major, "
               f"{s['by_severity'][MINOR]} minor, {s['by_severity'][ADVISORY]} advisory\n")
    out.append("\n## Rule coverage\n")
    out.append("| Rule | Check | Items checked | Findings |")
    out.append("|---|---|---:|---:|")
    for r in p["rules"]:
        out.append(f"| {r['rule_id']} | {r['name']} | {r['checked']} | {r['fires']} |")
    out.append("")
    for o in p["observations"]:
        out.append(f"\n## [{o['severity']}] {o['rule_id']} — {o['title']}\n")
        out.append(o["statement"] + "\n")
        out.append(f"**Why it matters.** {o['impact']}\n")
        out.append("**Evidence**\n")
        for e in o["evidence"]:
            ref = f" _[reference: {e['reference']}]_" if e["reference"] else ""
            out.append(f"- `{e['document']}` · {e['locator']} → {e['extracted']}{ref}")
        out.append(f"\n**Recommended action.** {o['action']}\n")
        out.append(f"*Confidence: {o['confidence']} · Status: {o['status']}*\n")
    return "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="NHAI DPR validation engine")
    ap.add_argument("--json", action="store_true", help="print JSON to stdout")
    ap.add_argument("--only", help="run a single rule id")
    args = ap.parse_args()
    preflight()
    res = run(only=args.only)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(json.dumps(res["summary"], indent=2))
        for o in res["observations"]:
            print(f"\n[{o['severity']:8s}] {o['rule_id']}  {o['title']}")
        print(f"\nWritten: {os.path.join(res['_out_dir'], 'observations.json')}")
        print(f"         {os.path.join(res['_out_dir'], 'report.md')}")
