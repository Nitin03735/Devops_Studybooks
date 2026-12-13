"""
Build HTML + PDF from a Module markdown file using python-markdown + MS Edge headless.
Usage: python build_pdf.py <input.md> [<output_basename>] [--compact]
"""
import sys, os, subprocess, pathlib, time, shutil

import markdown

HERE = pathlib.Path(__file__).parent.resolve()
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

COMPACT_CSS = r"""
<style>
  :root { --fg:#1f2328; --muted:#656d76; --accent:#0969da; --code-bg:#f6f8fa; --border:#d0d7de; --heading:#0b1220; }
  * { box-sizing: border-box; }
  html, body { margin:0; padding:0; }
  body {
    font-family: -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    color: var(--fg); line-height: 1.32; font-size: 8.8pt;
    padding: 8px 12px 14px 12px;
  }
  h1, h2, h3, h4 { color: var(--heading); line-height: 1.15; margin: .4em 0 .2em 0; }
  h1 { font-size: 15pt; border-bottom: 1px solid var(--border); padding-bottom: 2px; margin-top: 0; }
  h2 { font-size: 11pt; border-bottom: 1px solid var(--border); padding-bottom: 1px; margin-top: .6em; }
  h3 { font-size: 10pt; color: var(--accent); margin-top: .5em; }
  h4 { font-size: 9pt; }
  p  { margin: .2em 0; }
  ul, ol { padding-left: 1.1em; margin: .2em 0; }
  li { margin: 0; }
  code { font-family: "Cascadia Code", Consolas, monospace; background: var(--code-bg);
         padding: .05em .25em; border-radius: 3px; font-size: 90%; }
  pre { background: var(--code-bg); padding: 4px 6px; border-radius: 4px; border: 1px solid var(--border);
        overflow-x: auto; font-size: 7.6pt; line-height: 1.22; page-break-inside: avoid; margin: .25em 0; }
  pre code { background: transparent; padding: 0; font-size: inherit; }
  table { border-collapse: collapse; margin: .2em 0; width: 100%; font-size: 8pt; page-break-inside: avoid; }
  th, td { border: 1px solid var(--border); padding: 2px 5px; text-align: left; vertical-align: top; }
  th { background: #f6f8fa; }
  hr { border: none; border-top: 1px solid var(--border); margin: .5em 0; }
  @page { size: A4; margin: 8mm 8mm 10mm 8mm; }
  h1, h2, h3 { page-break-after: avoid; }
  pre, table { page-break-inside: avoid; }
  .doc-header { border: 1px solid var(--border); border-radius: 4px;
                padding: 4px 8px; background: #f8fafc; margin-bottom: 6px; font-size: 9pt; }
  .two-col { column-count: 2; column-gap: 12px; }
  .two-col h2, .two-col h3 { break-after: avoid; }
</style>
"""

CSS = r"""
<style>
  :root { --fg:#1f2328; --muted:#656d76; --accent:#0969da; --code-bg:#f6f8fa;
          --border:#d0d7de; --heading:#0b1220; --kbd:#1f2937; }
  * { box-sizing: border-box; }
  html, body { margin:0; padding:0; }
  body {
    font-family: -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    color: var(--fg); line-height: 1.55; font-size: 11.5pt;
    padding: 28px 44px 60px 44px;
  }
  h1, h2, h3, h4 { color: var(--heading); line-height: 1.25; margin-top: 1.6em; }
  h1 { font-size: 26pt; border-bottom: 2px solid var(--border); padding-bottom: 8px; margin-top: 0; }
  h2 { font-size: 18pt; border-bottom: 1px solid var(--border); padding-bottom: 6px; }
  h3 { font-size: 14pt; }
  h4 { font-size: 12pt; color: var(--accent); }
  p  { margin: .6em 0; }
  a  { color: var(--accent); text-decoration: none; }
  strong { color: #111; }
  blockquote {
    margin: 1em 0; padding: .4em 1em; color: var(--muted);
    border-left: 4px solid var(--border); background: #f8fafc;
  }
  ul, ol { padding-left: 1.4em; }
  li { margin: .18em 0; }
  code {
    font-family: "Cascadia Code", Consolas, "SF Mono", Menlo, monospace;
    background: var(--code-bg); padding: .12em .35em; border-radius: 4px;
    font-size: 92%;
  }
  pre {
    background: var(--code-bg); padding: 12px 14px; border-radius: 6px;
    border: 1px solid var(--border); overflow-x: auto; font-size: 9.5pt; line-height: 1.45;
    page-break-inside: avoid;
  }
  pre code { background: transparent; padding: 0; font-size: inherit; }
  table {
    border-collapse: collapse; margin: 1em 0; width: 100%; font-size: 10.5pt;
    page-break-inside: avoid;
  }
  th, td { border: 1px solid var(--border); padding: 6px 10px; text-align: left; vertical-align: top; }
  th { background: #f6f8fa; }
  tr:nth-child(2n) td { background: #fbfcfd; }
  hr { border: none; border-top: 1px solid var(--border); margin: 2em 0; }

  /* Question headings look (bold inline) */
  p strong:first-child { color: #0b1220; }

  /* Print tweaks */
  @page { size: A4; margin: 14mm 14mm 16mm 14mm; }
  h1, h2, h3 { page-break-after: avoid; }
  pre, table, blockquote { page-break-inside: avoid; }

  /* Title header */
  .doc-header {
    border: 1px solid var(--border); border-radius: 8px;
    padding: 14px 18px; background: linear-gradient(180deg,#f8fafc,#ffffff);
    margin-bottom: 20px;
  }
  .doc-header .meta { color: var(--muted); font-size: 10pt; margin-top: 4px; }
</style>
"""


def md_to_html(md_path: pathlib.Path, compact: bool = False) -> str:
    text = md_path.read_text(encoding="utf-8")
    html_body = markdown.markdown(
        text,
        extensions=[
            "fenced_code",
            "tables",
            "toc",
            "codehilite",
            "sane_lists",
        ],
        extension_configs={
            "codehilite": {"guess_lang": False, "noclasses": True, "pygments_style": "friendly"}
        },
        output_format="html5",
    )
    title = md_path.stem.replace("-", " ")
    css = COMPACT_CSS if compact else CSS
    header = (
        f'<div class="doc-header"><div style="font-weight:700;">'
        f"DevOps Interview Study Book &amp; Fast-Track Runbook</div>"
        f'<div class="meta">File: {md_path.name}</div></div>'
    )
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{title}</title>{css}</head><body>"
        f"{header}{html_body}</body></html>"
    )


def html_to_pdf(html_path: pathlib.Path, pdf_path: pathlib.Path):
    if not os.path.exists(EDGE):
        raise FileNotFoundError(f"Edge not found at {EDGE}")
    url = html_path.resolve().as_uri()
    cmd = [
        EDGE,
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={str(pdf_path.resolve())}",
        url,
    ]
    print("Running:", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if r.returncode != 0:
        print("STDOUT:", r.stdout)
        print("STDERR:", r.stderr)
        raise RuntimeError(f"Edge exited {r.returncode}")
    # Edge sometimes writes asynchronously; small wait to ensure flush.
    for _ in range(20):
        if pdf_path.exists() and pdf_path.stat().st_size > 1024:
            return
        time.sleep(0.25)
    raise RuntimeError("PDF not produced")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    compact = "--compact" in sys.argv[1:]
    if not args:
        print(__doc__); sys.exit(2)
    md_path = pathlib.Path(args[0]).resolve()
    base = args[1] if len(args) > 1 else md_path.stem
    out_dir = md_path.parent
    html_path = out_dir / f"{base}.html"
    pdf_path = out_dir / f"{base}.pdf"
    html_path.write_text(md_to_html(md_path, compact=compact), encoding="utf-8")
    print(f"HTML -> {html_path}  ({html_path.stat().st_size:,} bytes)  compact={compact}")
    html_to_pdf(html_path, pdf_path)
    print(f"PDF  -> {pdf_path}  ({pdf_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
