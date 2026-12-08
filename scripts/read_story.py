#!/usr/bin/env python3
"""Read a user story from a local file and print it as Markdown.

Phase 1 (requirements) of the SDLC pipeline uses this to turn a story source
into text the agent can analyse. Supported inputs:

  .docx          Word document: headings, paragraphs, lists and tables
  .md / .txt     passed through unchanged

Jira and Confluence sources are planned; until then, export the issue or page
to Word (or copy it into a .md file) and pass that file.

Uses only the Python standard library.

Usage:
  python scripts/read_story.py path/to/story.docx
"""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {
    "w": W_NS,
    "dc": "http://purl.org/dc/elements/1.1/",
    "cp": "http://schemas.openxmlformats.org/package/2006/metadata/core-properties",
}
W = "{%s}" % W_NS

TEXT_SUFFIXES = {".md", ".markdown", ".txt"}


class StoryReadError(Exception):
    """The story file cannot be read."""


def _run_text(paragraph: ET.Element) -> str:
    """Text of a paragraph, keeping tabs and line breaks.

    Deleted text in tracked changes is stored as w:delText, so it is skipped;
    inserted text and hyperlinks are ordinary runs and are kept.
    """
    parts: list[str] = []
    for el in paragraph.iter():
        if el.tag == W + "t" and el.text:
            parts.append(el.text)
        elif el.tag == W + "tab":
            parts.append("\t")
        elif el.tag in (W + "br", W + "cr"):
            parts.append("\n")
    return "".join(parts)


def _style_map(zf: zipfile.ZipFile) -> dict[str, str]:
    """Map style ids to style names, e.g. 'Heading1' -> 'heading 1'."""
    try:
        root = ET.fromstring(zf.read("word/styles.xml"))
    except KeyError:
        return {}
    styles = {}
    for style in root.findall("w:style", NS):
        sid = style.get(W + "styleId")
        name = style.find("w:name", NS)
        if sid and name is not None:
            styles[sid] = (name.get(W + "val") or "").lower()
    return styles


def _paragraph_md(p: ET.Element, styles: dict[str, str]) -> str:
    text = _run_text(p).strip()
    if not text:
        return ""
    ppr = p.find("w:pPr", NS)
    style_id = ""
    is_list = False
    level = 0
    if ppr is not None:
        pstyle = ppr.find("w:pStyle", NS)
        if pstyle is not None:
            style_id = pstyle.get(W + "val") or ""
        numpr = ppr.find("w:numPr", NS)
        if numpr is not None:
            is_list = True
            ilvl = numpr.find("w:ilvl", NS)
            if ilvl is not None:
                level = int(ilvl.get(W + "val") or 0)
    style = styles.get(style_id, style_id).lower()

    if style == "title":
        return f"# {text}"
    m = re.match(r"heading\s*(\d)", style)
    if m:
        return f"{'#' * min(int(m.group(1)) + 1, 6)} {text}"
    if is_list or "list" in style:
        return f"{'  ' * level}- {text}"
    return text


def _cell_text(cell: ET.Element) -> str:
    texts = [_run_text(p).strip() for p in cell.iter(W + "p")]
    text = "<br>".join(t for t in texts if t)
    return text.replace("|", "\\|").replace("\n", "<br>")


def _table_md(tbl: ET.Element) -> str:
    rows = []
    for tr in tbl.findall("w:tr", NS):
        rows.append([_cell_text(tc) for tc in tr.findall("w:tc", NS)])
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + " --- |" * width]
    lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(lines)


def _core_title(zf: zipfile.ZipFile) -> str:
    try:
        root = ET.fromstring(zf.read("docProps/core.xml"))
    except KeyError:
        return ""
    title = root.find("dc:title", NS)
    return (title.text or "").strip() if title is not None else ""


def docx_to_markdown(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as zf:
            try:
                document = ET.fromstring(zf.read("word/document.xml"))
            except KeyError:
                raise StoryReadError(f"{path} is not a Word document (no word/document.xml)")
            styles = _style_map(zf)
            title = _core_title(zf)
    except zipfile.BadZipFile:
        raise StoryReadError(
            f"{path} is not a .docx file. Old .doc files must be saved as .docx first."
        )

    body = document.find("w:body", NS)
    blocks: list[str] = []
    if title:
        blocks.append(f"<!-- document title: {title} -->")
    for child in list(body) if body is not None else []:
        if child.tag == W + "p":
            md = _paragraph_md(child, styles)
        elif child.tag == W + "tbl":
            md = _table_md(child)
        else:
            continue
        if md:
            blocks.append(md)

    # Keep consecutive list items together; separate other blocks with a blank line.
    out: list[str] = []
    for block in blocks:
        if out and not (block.lstrip().startswith("- ") and out[-1].lstrip().startswith("- ")):
            out.append("")
        out.append(block)
    return "\n".join(out).strip() + "\n"


def read_story(path: Path) -> str:
    if not path.is_file():
        raise StoryReadError(f"File not found: {path}")
    suffix = path.suffix.lower()
    if suffix == ".docx":
        text = docx_to_markdown(path)
    elif suffix in TEXT_SUFFIXES:
        text = path.read_text(encoding="utf-8-sig")
    elif suffix == ".doc":
        raise StoryReadError("Legacy .doc files are not supported: save the file as .docx.")
    else:
        raise StoryReadError(
            f"Unsupported file type '{suffix}'. Use .docx, .md or .txt "
            "(export Jira issues and Confluence pages to Word for now)."
        )
    if not text.strip():
        raise StoryReadError(f"{path} contains no text.")
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", type=Path, help="Story file (.docx, .md or .txt)")
    args = parser.parse_args(argv)
    try:
        text = read_story(args.path)
    except StoryReadError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
