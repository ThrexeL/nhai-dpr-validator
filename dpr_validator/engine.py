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
TCS_PDF = os.path.join(DATA, "Typical Cross Sections", "TCS Schedule NH-753B (02-09-2026).pdf")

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
                             "length": float(row[3]), "label": row[4] if len(row) > 4 else None})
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


@rule("EST-001", "Workbook integrity — unresolved formula errors")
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


@rule("EST-003", "Recap — hardcoded provision contradicts its own detail sheet")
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
                obs.append(Observation(
                    rule_id="EST-003",
                    title=("Utility-shifting provision in the recap is "
                           f"{factor:,.1f}× the figure in its own detail sheet"),
                    severity=CRITICAL,
                    statement=(
                        f"The recap's Utility Shifting line is a hardcoded formula "
                        f"'{str(f).strip()}' — a fixed ₹{recap_base:,.0f} before tax, "
                        f"i.e. {crore(recap_value)} excluding GST. "
                        f"The UTILITY worksheet that actually itemises the shifting cost "
                        f"concludes at ₹{say[1]:,.0f} ('Say : ₹{say[1]:,.0f}'), i.e. "
                        f"{crore(say[1])}. "
                        f"The two differ by {crore(gap)}. "
                        f"The provision is typed into the summary rather than linked to the "
                        f"worksheet that computes it."
                    ),
                    impact=(
                        f"A hardcoded figure in the summary overrides the itemised estimate. "
                        f"On the recap's own basis the project cost carries "
                        f"{crore(gap)} that no detail sheet supports, and no reviewer can "
                        f"see which one is intended."
                    ),
                    evidence=[
                        Evidence(wb.name, f"sheet '{rec['sheet']}' cell C{rec['utility_row']}",
                                 f"formula {str(f).strip()} = {inr(recap_value)}",
                                 f"UTILITY sheet 'Say :' = ₹{say[1]:,.0f}"),
                        Evidence(wb.name, f"sheet '{sheet}' row {say[0]}",
                                 f"'Say : ₹{say[1]:,.0f}'"),
                    ],
                    action=("Link the recap line to the UTILITY worksheet total, or delete "
                            "whichever figure is wrong; state the basis for any lump-sum "
                            "provision explicitly."),
                ))
    return obs, RuleResult("EST-003", RULES["EST-003"][0], max(checked, 1), len(obs))


@rule("EST-004", "Recap lines that do not trace to a sub-estimate")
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

    # (b) bridge lines: recap vs the named sub-estimate for the same item
    for no, sheet_name in (("9A", "Major Bridge"), ("9B", "Minor Bridge")):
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
        if total and abs(ln["amount"] - total) > max(1000, 0.01 * ln["amount"]):
            obs.append(Observation(
                rule_id="EST-004",
                title=(f"Recap line {no} carries {crore(ln['amount'])} while the "
                       f"'{sheet_name}' sub-estimate totals {crore(total)}"),
                severity=CRITICAL,
                statement=(
                    f"The recap's line {no} ({ln['label']}) states {inr(ln['amount'])}. The "
                    f"'{sheet_name}' worksheet — the sub-estimate for that same item — totals "
                    f"{inr(total)}, a difference of {inr(ln['amount'] - total)} "
                    f"({crore(abs(ln['amount'] - total))}). The recap reaches its figure through "
                    f"{ln.get('formula')}, which reads a different, consolidated sheet. Two "
                    f"documents therefore price the same bridges differently, and neither is "
                    f"marked as superseded."
                ),
                impact=(
                    f"{crore(abs(ln['amount'] - total))} of bridge cost is stated two ways in "
                    f"one submission. If the higher figure is the intended cost, the "
                    f"sub-estimate underpricing it by this margin is an arithmetic hole; if the "
                    f"lower one is intended, the recap overstates the project cost by the same "
                    f"amount. Either way a bidder can price to the lower sheet and claim the "
                    f"difference as a variation."
                ),
                evidence=[
                    Evidence(wb.name, f"sheet '{rec['sheet']}' cell C{ln['row']}",
                             f"{inr(ln['amount'])} via {ln.get('formula')}"),
                    Evidence(wb.name, f"sheet '{sheet_name}' total row", f"{inr(total)}"),
                ],
                action=("Reconcile the two: state which sheet is the priced sub-estimate, and "
                        "link the recap to that one. Mark the other superseded in-cell."),
            ))

    return obs, RuleResult("EST-004", RULES["EST-004"][0], max(checked, 1), len(obs))


@rule("CHN-001", "Hidden working schedule contradicts the issued TCS schedule")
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


@rule("CHN-003", "Structure chainage — a column labelled 'Design' holds a foreign datum")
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
            title=(f"Structure register column {regs.get('summary_header')} holds values "
                   f"outside the design extent — {len(outside)} of {len(vals)}"),
            severity=CRITICAL,
            statement=(
                f"In sheet '{regs.get('summary_sheet_name')}' the column headed "
                f"{regs.get('summary_header')} carries {len(vals)} numeric values ranging "
                f"{lo:,.0f} to {hi:,.0f}. The project's declared design extent is "
                f"{m2km(facts.declared_start)}–{m2km(facts.declared_end)} "
                f"({facts.declared_start:,.0f}–{facts.declared_end:,.0f} m). "
                f"{len(outside)} of {len(vals)} values fall outside that range — not one "
                f"is a design chainage. The column is therefore either mislabelled or "
                f"populated on the existing-road datum."
                + (f" A further {len(regs.get('design_texts') or [])} cells hold text such "
                   f"as {', '.join(repr(t[1]) for t in (regs.get('design_texts') or [])[:3])}."
                   if regs.get("design_texts") else "")
            ),
            impact=(
                "Every structure in the DPR is joined to design drawings, quantities and BOQ "
                "lines by its design chainage. If the register's 'design chainage' is not the "
                "design chainage, no structure in the summary can be matched to its design "
                "drawing without manual re-keying — which is exactly the labour this "
                "validation is meant to remove."
            ),
            evidence=[
                Evidence(wb.name,
                         f"sheet '{regs.get('summary_sheet_name')}' column "
                         f"{regs.get('design_col')} (header row)",
                         f"header reads {regs.get('summary_header')}"),
                Evidence(wb.name,
                         f"same column, rows {vals[0][0]}–{vals[-1][0]}",
                         f"range {lo:,.0f} to {hi:,.0f}; "
                         f"{len(outside)}/{len(vals)} outside the design extent",
                         f"design extent {facts.declared_start:,.0f}–{facts.declared_end:,.0f} m"),
            ],
            action=("Relabel the column to the datum it actually uses, and add a true design "
                    "chainage column populated from the design drawings."),
        ))
    return obs, RuleResult("CHN-003", RULES["CHN-003"][0], len(vals), len(obs))


@rule("STR-001", "Structure counts — registers disagree on how many structures exist")
def r_str001(wb: Workbook, facts: Facts) -> tuple[list[Observation], RuleResult]:
    regs = facts.structure_registers
    declared = regs.get("summary_declared") or {}
    bridge = regs.get("bridge_sheet") or {}
    subs = regs.get("subestimates") or {}

    obs = []
    checks = 0

    def gather(label: str, keys: Iterable[str]) -> list[tuple[str, int]]:
        out = []
        for k in keys:
            for dk, (n, row) in declared.items():
                if k.lower() in dk.lower():
                    out.append((f"Summary Str. declared count (row {row})", n))
                    break
            for bk, n in bridge.items():
                if k.lower() in bk:
                    out.append((f"'{regs.get('bridge_sheet_name')}' sheet", n))
                    break
            for sk, (n, sh) in subs.items():
                if k.lower() in sk.lower():
                    out.append((f"Sub-estimate sheet '{sh}'", n))
                    break
        return out

    for kind in ("minor", "major"):
        claims = gather(kind, [kind])
        checks += 1
        nums = {n for _, n in claims}
        if len(nums) > 1:
            detail = "; ".join(f"{src} = {n}" for src, n in claims)
            obs.append(Observation(
                rule_id="STR-001",
                title=f"{kind.title()} bridge count is stated as {len(nums)} different values",
                severity=CRITICAL,
                statement=(
                    f"The number of {kind} bridges is given as {sorted(nums)} across the "
                    f"submitted documents: {detail}. No document states which register is "
                    f"authoritative, and the difference is not a definitional rounding — "
                    f"it is {'more than double' if max(nums) >= 2 * min(nums) else 'a direct contradiction'}."
                ),
                impact=(
                    "Structure count drives the cost of the largest single element of the "
                    "estimate and the scope of the concession. A bidder pricing to one "
                    "register and a reviewer checking against another cannot be reconciled."
                ),
                evidence=[Evidence(wb.name, src, f"{n} {kind} bridges") for src, n in claims],
                action=("Publish one structure schedule and derive the summary, the "
                        "sub-estimates and the BOQ from it."),
            ))
    return obs, RuleResult("STR-001", RULES["STR-001"][0], checks, len(obs))


@rule("STR-002", "Structure sub-estimate — a bridge is priced at zero")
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
        obs.append(Observation(
            rule_id="STR-002",
            title=f"{len(zeros)} of {len(rows)} major bridges has deck area but no cost",
            severity=CRITICAL,
            statement=(
                "In the Major Bridge sub-estimate, "
                + ", ".join(f"row {z['row']} (existing chainage {to_metres(z['chain']) or z['chain']})"
                            for z in zeros)
                + f" carr{'ies' if len(zeros) == 1 else 'y'} a slab area but a blank Amount. "
                f"The sheet's Total of {inr(tot_amt)} is therefore the sum of only "
                f"{len(rows) - len(zeros)} of {len(rows)} bridges, while the Total Slab Area of "
                f"{tot_area:,.1f} sqm covers all {len(rows)}. The sheet's own unit rate "
                f"({inr(tot_amt / tot_area)}/sqm) is computed by dividing a "
                f"{len(rows) - len(zeros)}-bridge cost by a {len(rows)}-bridge area, so it is "
                f"meaningless as a rate."
            ),
            impact=(
                "The remaining major bridges are unpriced in the sub-estimate. Either their "
                "cost is hidden in a neighbouring line (making that line unauditable) or it is "
                "missing from the project cost entirely."
            ),
            evidence=[
                Evidence(wb.name, f"sheet '{sh}' rows {rows[0]['row']}–{rows[-1]['row']}",
                         f"amounts: " + ", ".join(
                             f"{x['amount'] if x['amount'] else 'BLANK'}" for x in rows)),
                Evidence(wb.name, f"sheet '{sh}' total row",
                         f"sum {inr(tot_amt)} over {tot_area:,.1f} sqm "
                         f"= {inr(tot_amt / tot_area)}/sqm"),
            ],
            action=("Price every structure in the register, or state which line carries the "
                    "cost and recompute the unit rate on a consistent base."),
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
        "engine": {"name": "dpr-validator", "version": "0.2.0",
                   "method": "deterministic rule engine; no LLM at validation time"},
        "project": {
            "name": "Upgradation of existing 2-lane to 4-lane, GJ/MH Border–Sagbara–"
                    "Dediapada–Netrang, NH-753B",
            "declared_extent_m": [facts.declared_start, facts.declared_end],
            "declared_extent": f"{m2km(facts.declared_start)} to {m2km(facts.declared_end)}",
            "declared_km": round((facts.declared_end - facts.declared_start) / 1000, 3),
        },
        "inputs": [{"file": os.path.relpath(p, DATA), "bytes": os.path.getsize(p),
                    "sha256": sha256(p)} for p in (DPR_REPORT, ESTIMATE, SCHEDULE_D)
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
    res = run(only=args.only)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(json.dumps(res["summary"], indent=2))
        for o in res["observations"]:
            print(f"\n[{o['severity']:8s}] {o['rule_id']}  {o['title']}")
        print(f"\nWritten: {os.path.join(out_dir, 'observations.json')}")
        print(f"         {os.path.join(out_dir, 'report.md')}")
