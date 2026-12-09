"""Rebuild the submission zip. Maps each source file on disk to its name inside the archive."""
import zipfile, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "nhai-dpr-validator.zip")

ENTRIES = [
    ("README.md", "README.md"),
    ("dpr_validator/engine.py", "dpr_validator/engine.py"),
    ("out/report.md", "out/report.md"),
    ("out/observations.json", "out/observations.json"),
    ("docs/01-concept-note.md", "docs/01-concept-note.md"),
    ("docs/02-technical-documentation.md", "docs/02-technical-documentation.md"),
    ("docs/03-sample-outputs.md", "docs/03-sample-outputs.md"),
    ("docs/04-scoring-alignment.md", "docs/04-scoring-alignment.md"),
    ("cross-document-reviewer-cross-document.md", "reviews/cross-document-reviewer-cross-document.md"),
    ("domain-review.md", "reviews/domain-review.md"),
    ("arithmetic-reviewer-pav-verification.md", "reviews/arithmetic-reviewer-pav-verification.md"),
    ("arithmetic-verification.md", "reviews/arithmetic-verification.md"),
    ("dist/demo-nhai-dpr-validator.mp4", "demo/demo-nhai-dpr-validator.mp4"),
    ("tools/make_video.py", "tools/make_video.py"),
]

missing = [s for s, a in ENTRIES if not os.path.isfile(os.path.join(ROOT, s))]
if missing:
    sys.exit("missing: " + ", ".join(missing))

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for s, a in sorted(ENTRIES, key=lambda x: x[1]):
        z.write(os.path.join(ROOT, s), a)

print("wrote", OUT, os.path.getsize(OUT), "bytes,", len(ENTRIES), "entries")
