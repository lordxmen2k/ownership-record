import re
import subprocess
import pathlib
import sys
from playwright.sync_api import sync_playwright
from pypdf import PdfWriter, PdfReader

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import figures

ROOT = pathlib.Path(__file__).resolve().parents[1]
BUILD = ROOT / ".paper-build"
BUILD.mkdir(exist_ok=True)

OUT = ROOT / "Ownership-Record-A-Pre-Threat-Custody-Record-for-Bearer-Assets.pdf"

md = (ROOT / "PAPER.md").read_text(encoding="utf-8")
lines = md.split("\n")

full_title = lines[0][2:].strip()
main_title, _, subtitle = full_title.partition(": ")
main_title = main_title.strip()
subtitle = subtitle.strip()

body_start = next(i for i, ln in enumerate(lines) if ln.startswith("## "))
meta = {}
for ln in lines[1:body_start]:
    m = re.match(r"^\*\*(.+?):\*\*\s*(.*)$", ln.strip())
    if m:
        meta[m.group(1).strip()] = m.group(2).strip()

body_md = "\n".join(lines[body_start:])

contents = []
for m in re.finditer(r"^## (.+)$", body_md, re.M):
    heading = m.group(1).strip()
    if heading.lower() == "abstract":
        continue
    num, _, name = heading.partition(". ")
    contents.append((num.strip(), name.strip()))

(BUILD / "body.md").write_text(body_md, encoding="utf-8")
subprocess.run(
    ["pandoc", str(BUILD / "body.md"), "-t", "html5", "-o", str(BUILD / "frag.html")],
    check=True,
)
frag = (BUILD / "frag.html").read_text(encoding="utf-8")

mm = re.search(r"(<h2[^>]*>\s*References\s*</h2>)(.*)$", frag, re.S)
if mm:
    frag = frag[: mm.start()] + mm.group(1) + '<div class="references">' + mm.group(2) + "</div>"

SKIP_DROPCAP = ("contents", "references", "data availability", "abstract")
targets = []
for m in re.finditer(r"<h2[^>]*>(.*?)</h2>", frag, re.S):
    title = re.sub(r"<[^>]+>", "", m.group(1)).strip().lower()
    if any(title.startswith(s) for s in SKIP_DROPCAP):
        continue
    pm = re.search(r"<p>", frag[m.end():])
    if pm:
        targets.append(m.end() + pm.start())
for start in sorted(targets, reverse=True):
    frag = frag[:start] + '<p class="dropcap">' + frag[start + 3:]

for _name, _fn in figures.FIGURES.items():
    _marker = "<!-- figure:" + _name + " -->"
    if _marker not in frag:
        raise SystemExit(
            "build_paper.py: figure marker '" + _marker + "' is missing from "
            "the source markdown. Add it, or remove the figure from "
            "tools/figures.py, so the two cannot drift apart."
        )
    frag = frag.replace(_marker, _fn())

KEYWORDS = (
    '<div class="keywords">'
    '<p><span class="k">Keywords</span> '
    "cryptography; blockchain; digital assets; timestamping; post-quantum cryptography; "
    "cybersecurity; digital forensics; evidence law; key management; open standards; "
    "ownership record; proof of ownership; chain of custody; Bitcoin; secp256k1; "
    "BIP-322; OpenTimestamps; bearer asset; quantum sunset; conformance test vectors.</p>"
    '<p><span class="k">Artefacts</span> '
    "Reference implementation, format description and conformance test vectors accompany "
    "this paper under Apache-2.0, at https://github.com/lordxmen2k/ownership-record. "
    "An implementation is conformant if it reproduces every "
    "value in the vector file from the record alone.</p></div>"
)

mi = re.search(r"<h2[^>]*>\s*1\.\s*Introduction\s*</h2>", frag)
if mi:
    frag = frag[: mi.start()] + KEYWORDS + frag[mi.start():]

contents_html = '<section class="contents"><h2>Contents</h2><ol>'
for num, name in contents:
    contents_html += (
        '<li><span class="num">' + num + '</span><span class="name">' + name + "</span></li>"
    )
contents_html += "</ol></section>"

CSS = """
@page { size: A4; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body {
  font-family: 'Bitstream Charter', Charter, 'DejaVu Serif', serif;
  font-size: 10.5pt;
  line-height: 1.55;
  color: #1a1a1a;
  text-align: justify;
  hyphens: auto;
  -webkit-hyphens: auto;
}
h2 {
  break-before: page;
  font-size: 17pt;
  font-weight: normal;
  letter-spacing: 0.01em;
  color: #1d4a63;
  margin: 0 0 7mm 0;
  padding-bottom: 3mm;
  border-bottom: 1pt solid #d8d2c6;
  text-align: left;
}
h3 {
  font-size: 11.5pt;
  font-style: italic;
  font-weight: normal;
  color: #233038;
  margin: 7mm 0 2.5mm 0;
  break-after: avoid;
  text-align: left;
}
p { margin: 0 0 3.2mm 0; orphans: 3; widows: 3; }
a { color: #1d4a63; text-decoration: none; border-bottom: 0.4pt solid #b9cdd6; }
code {
  font-family: 'DejaVu Sans Mono', monospace;
  font-size: 8.8pt;
  background: #f1eee7;
  padding: 0.4pt 1.6pt;
  border-radius: 1.5pt;
}
.dropcap::first-letter {
  float: left;
  font-size: 34pt;
  line-height: 0.86;
  padding: 1mm 1.8mm 0 0;
  color: #1d4a63;
}
.contents { break-after: page; }
.contents ol { list-style: none; margin: 0; padding: 0; }
.contents li {
  display: flex;
  gap: 5mm;
  padding: 2.6mm 0;
  border-bottom: 0.4pt dotted #d8d2c6;
  font-size: 10.5pt;
}
.contents .num { color: #1d4a63; min-width: 11mm; }
.references { font-size: 8.6pt; line-height: 1.45; }
.references p {
  margin: 0 0 2.2mm 0;
  padding-left: 7mm;
  text-indent: -7mm;
  break-inside: avoid;
  word-break: break-word;
}
.references a { border-bottom: none; }
.keywords {
  margin-top: 11mm;
  border-top: 0.5pt solid #d8d2c6;
  padding-top: 5mm;
  font-size: 9.4pt;
  line-height: 1.65;
}
.keywords p { margin: 0 0 3.4mm 0; text-align: left; }
.keywords .k {
  font-variant: small-caps;
  letter-spacing: 0.09em;
  color: #1d4a63;
}
figure { margin: 7mm auto; max-width: 158mm; break-inside: avoid; }
figure svg { width: 100%; height: auto; display: block; }
figcaption {
  margin-top: 3.5mm;
  font-size: 8.7pt;
  line-height: 1.5;
  color: #333333;
  text-align: left;
}
figcaption b {
  font-variant: small-caps;
  letter-spacing: 0.08em;
  color: #1d4a63;
  font-weight: normal;
}
.flow { display: flex; align-items: stretch; }
.stage {
  flex: 1 1 0;
  border: 0.6pt solid #c9c2b4;
  background: #faf8f4;
  padding: 3mm 2.5mm;
}
.stage .n {
  font-variant: small-caps;
  letter-spacing: 0.08em;
  color: #1d4a63;
  font-size: 7.8pt;
}
.stage .t {
  font-size: 8.5pt;
  line-height: 1.36;
  margin-top: 1.4mm;
  text-align: left;
  hyphens: none;
  -webkit-hyphens: none;
}
.arrow {
  flex: 0 0 5mm;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #1d4a63;
  font-size: 10pt;
}
.flow-note {
  margin-top: 3mm;
  font-size: 8.5pt;
  font-style: italic;
  color: #444444;
  line-height: 1.45;
}
"""

BODY = (
    "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
    "<title>" + full_title + "</title>\n<style>" + CSS + "</style>\n</head>\n<body>\n"
    + contents_html + "\n" + frag + "\n</body>\n</html>\n"
)

PLACEHOLDER_PREFIXES = ("TODO", "TBD", "XXX", "FIXME", "[", "<")


def _reject_placeholder(field, value, allow_empty):
    if not value:
        if allow_empty:
            return value
        raise SystemExit(
            "build_paper.py: '" + field + "' is missing. Refusing to build a "
            "document with an empty metadata line."
        )
    if value.upper().startswith(PLACEHOLDER_PREFIXES):
        raise SystemExit(
            "build_paper.py: '" + field + "' still looks like a placeholder ('"
            + value + "'). Refusing to build a document that would carry one. "
            "Fill it in the source markdown, or remove the line, then rebuild."
        )
    return value


def required(field):
    return _reject_placeholder(field, (meta.get(field) or "").strip(), False)


def optional(field):
    return _reject_placeholder(field, (meta.get(field) or "").strip(), True)


author = required("Author")
affil = optional("Affiliation")
doi = required("DOI")
repository = required("Repository")
date = optional("Date") or "6 December 2026"

COVER = (
    "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<style>"
    "@page { size: A4; margin: 0; }"
    "html,body { margin:0; padding:0; -webkit-print-color-adjust:exact; print-color-adjust:exact; }"
    "body { width:210mm; height:297mm; background:#f6f3ec;"
    " font-family:'Bitstream Charter', Charter, 'DejaVu Serif', serif; color:#1b1b1b; }"
    ".frame { position:absolute; top:13mm; right:13mm; bottom:13mm; left:13mm;"
    " border:1.4pt solid #1d4a63; }"
    ".frame:after { content:''; position:absolute; top:2.6mm; right:2.6mm; bottom:2.6mm; left:2.6mm;"
    " border:0.5pt solid #1d4a63; opacity:0.5; }"
    ".inner { position:absolute; top:30mm; right:28mm; bottom:26mm; left:28mm;"
    " display:flex; flex-direction:column; }"
    ".kicker { font-size:8.5pt; letter-spacing:0.34em; text-transform:uppercase; color:#1d4a63; }"
    ".rule { width:34mm; height:2pt; background:#1d4a63; margin:8mm 0 9mm 0; }"
    "h1 { font-size:47pt; line-height:1.04; font-weight:normal; margin:0; letter-spacing:-0.012em; }"
    ".subtitle { font-size:16.5pt; font-style:italic; color:#333; margin-top:6mm; max-width:122mm; line-height:1.36; }"
    ".spacer { flex:1; }"
    ".claim { font-size:11pt; font-style:italic; color:#3c3c3c; border-top:0.5pt solid #c9c2b4;"
    " padding-top:6mm; max-width:128mm; line-height:1.5; }"
    ".meta { margin-top:9mm; font-size:9.5pt; line-height:1.75; color:#2e2e2e; }"
    ".meta span.k { font-variant:small-caps; letter-spacing:0.09em; color:#1d4a63; }"
    ".meta span.ph { font-style:italic; color:#7a756b; }"
    ".foot { margin-top:10mm; font-size:7.5pt; letter-spacing:0.16em; text-transform:uppercase; color:#857f74; }"
    "</style></head><body><div class=\"frame\"><div class=\"inner\">"
    "<div class=\"kicker\">Paper and reference specification</div>"
    "<div class=\"rule\"></div>"
    "<h1>" + main_title + "</h1>"
    "<div class=\"subtitle\">" + subtitle + "</div>"
    "<div class=\"spacer\"></div>"
    "<div class=\"claim\">proof of ownership of X, anchored at time T, corroborated by Y</div>"
    + "<div class=\"meta\">"
    + "<div><span class=\"k\">Author</span> &nbsp; " + author + "</div>"
    + ("<div><span class=\"k\">Affiliation</span> &nbsp; " + affil + "</div>" if affil else "")
    + "<div><span class=\"k\">DOI</span> &nbsp; " + doi + "</div>"
    + "<div><span class=\"k\">Repository</span> &nbsp; " + repository + "</div>"
    + "</div>"
    + "<div class=\"foot\">Code Apache-2.0 &nbsp;&middot;&nbsp; Prose CC BY 4.0 &nbsp;&middot;&nbsp; " + date + "</div>"
    "</div></div></body></html>\n"
)

HEADER = (
    '<div style="width:100%;font-family:\'Bitstream Charter\',serif;font-size:7.5pt;'
    "color:#8a8378;padding:0 20mm;display:flex;justify-content:space-between;"
    '-webkit-print-color-adjust:exact;">'
    "<span>" + main_title + "</span><span>" + subtitle + "</span></div>"
)

FOOTER = (
    '<div style="width:100%;font-family:\'Bitstream Charter\',serif;font-size:8pt;'
    "color:#8a8378;text-align:center;-webkit-print-color-adjust:exact;\">"
    '<span class="pageNumber"></span></div>'
)

(BUILD / "cover.html").write_text(COVER, encoding="utf-8")
(BUILD / "body.html").write_text(BODY, encoding="utf-8")

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.set_content(COVER, wait_until="load")
    page.wait_for_timeout(500)
    page.pdf(
        path=str(BUILD / "cover.pdf"),
        format="A4",
        print_background=True,
        margin={"top": "0", "bottom": "0", "left": "0", "right": "0"},
    )
    page.set_content(BODY, wait_until="load")
    page.wait_for_timeout(800)
    page.pdf(
        path=str(BUILD / "body.pdf"),
        format="A4",
        print_background=True,
        display_header_footer=True,
        header_template=HEADER,
        footer_template=FOOTER,
        margin={"top": "24mm", "bottom": "20mm", "left": "20mm", "right": "20mm"},
    )
    browser.close()

writer = PdfWriter()
for part in ("cover.pdf", "body.pdf"):
    for pg in PdfReader(str(BUILD / part)).pages:
        writer.add_page(pg)
with open(OUT, "wb") as fh:
    writer.write(fh)

print("wrote", OUT.name)
print("pages:", len(PdfReader(str(OUT)).pages))
print("contents entries:", len(contents))
