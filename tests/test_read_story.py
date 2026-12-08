"""Tests for scripts/read_story.py. Run with: python -m unittest discover tests"""

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from read_story import StoryReadError, read_story  # noqa: E402

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'

STYLES = f"""<?xml version="1.0" encoding="UTF-8"?>
<w:styles {W}>
  <w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/></w:style>
  <w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/></w:style>
  <w:style w:type="paragraph" w:styleId="ListParagraph"><w:name w:val="List Paragraph"/></w:style>
</w:styles>"""

DOCUMENT = f"""<?xml version="1.0" encoding="UTF-8"?>
<w:document {W}><w:body>
  <w:p><w:pPr><w:pStyle w:val="Title"/></w:pPr><w:r><w:t>PAY-101 Save a card</w:t></w:r></w:p>
  <w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Story</w:t></w:r></w:p>
  <w:p><w:r><w:t xml:space="preserve">As a shopper, I want </w:t></w:r>
       <w:ins><w:r><w:t>to save</w:t></w:r></w:ins>
       <w:del><w:r><w:delText>to delete</w:delText></w:r></w:del>
       <w:r><w:t xml:space="preserve"> my card.</w:t></w:r></w:p>
  <w:p><w:pPr><w:pStyle w:val="ListParagraph"/><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr><w:r><w:t>First rule</w:t></w:r></w:p>
  <w:p><w:pPr><w:numPr><w:ilvl w:val="1"/><w:numId w:val="1"/></w:numPr></w:pPr><w:r><w:t>Nested rule</w:t></w:r></w:p>
  <w:p/>
  <w:tbl>
    <w:tr><w:tc><w:p><w:r><w:t>Field</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Rule</w:t></w:r></w:p></w:tc></w:tr>
    <w:tr><w:tc><w:p><w:r><w:t>Expiry</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>MM|YY</w:t></w:r></w:p></w:tc></w:tr>
  </w:tbl>
</w:body></w:document>"""


def make_docx(path: Path, document: str = DOCUMENT, styles: str | None = STYLES) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("word/document.xml", document)
        if styles:
            zf.writestr("word/styles.xml", styles)
    return path


class ReadStoryTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_docx_structure(self):
        md = read_story(make_docx(self.tmp / "story.docx"))
        self.assertIn("# PAY-101 Save a card", md)
        self.assertIn("## Story", md)
        self.assertIn("As a shopper, I want to save my card.", md)
        self.assertNotIn("to delete", md)
        self.assertIn("- First rule\n  - Nested rule", md)
        self.assertIn("| Field | Rule |", md)
        self.assertIn("| Expiry | MM\\|YY |", md)

    def test_docx_without_styles_part(self):
        md = read_story(make_docx(self.tmp / "story.docx", styles=None))
        self.assertIn("# PAY-101 Save a card", md)  # style ids still recognised

    def test_markdown_passthrough(self):
        path = self.tmp / "story.md"
        path.write_text("# Story\n\nAs a user...\n", encoding="utf-8")
        self.assertEqual(read_story(path), "# Story\n\nAs a user...\n")

    def test_errors(self):
        with self.assertRaises(StoryReadError):
            read_story(self.tmp / "missing.docx")
        bad = self.tmp / "bad.docx"
        bad.write_text("not a zip")
        with self.assertRaises(StoryReadError):
            read_story(bad)
        other = self.tmp / "story.pdf"
        other.write_text("x")
        with self.assertRaises(StoryReadError):
            read_story(other)
        empty = self.tmp / "empty.md"
        empty.write_text("  \n")
        with self.assertRaises(StoryReadError):
            read_story(empty)


if __name__ == "__main__":
    unittest.main()
