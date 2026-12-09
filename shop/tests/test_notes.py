"""IT-2: C-1 note validation, one test per rule (BR-1 to BR-5, BR-9; NFR-5, NFR-6, NFR-7)."""

import unittest

from shop.errors import NoteValidationError
from shop.notes import MSG_CONTROL_CHARACTERS, normalise_note

NFR1_INPUTS = ["<script>alert(1)</script>", "<b>x</b>", '"><img src=x onerror=alert(1)>', "&amp;"]
NFR5_INPUTS = ["Côté jardin", "門の横", "🚪 side door"]
# 250 code points mixing ASCII, CJK and emoji (emoji are 2 UTF-16 units each).
MIXED_250 = ("門の横🚪" * 50) + ("a" * 50)


class NoteValidationTest(unittest.TestCase):
    def test_br1_none_empty_whitespace_is_no_note(self):
        """BR-1, AC-2: missing, empty and whitespace-only notes mean no note."""
        for raw in (None, "", "   ", " \u3000 \u00a0"):
            with self.subTest(raw=raw):
                self.assertIsNone(normalise_note(raw))

    def test_br2_trims_leading_trailing(self):
        """BR-2, AC-4."""
        self.assertEqual(normalise_note("  Leave with number 12  "), "Leave with number 12")

    def test_br2_trailing_newline_trimmed(self):
        """BR-2 before BR-4 (A-8): a line break at an end is whitespace and is trimmed."""
        self.assertEqual(normalise_note("Side gate\n"), "Side gate")
        self.assertEqual(normalise_note("\tSide gate\r\n"), "Side gate")

    def test_br3_250_accepted(self):
        """BR-3, AC-3: exactly 250 code points is accepted unchanged."""
        self.assertEqual(len(MIXED_250), 250)
        for note in ("x" * 250, MIXED_250):
            with self.subTest(sample=note[:5]):
                self.assertEqual(normalise_note(note), note)

    def test_br3_251_rejected(self):
        """BR-3, AC-3, NFR-7: 251 is rejected, never truncated; the message names 250 and 251."""
        for note in ("x" * 251, MIXED_250 + "門"):
            with self.subTest(sample=note[:5]):
                with self.assertRaises(NoteValidationError) as caught:
                    normalise_note(note)
                self.assertEqual(caught.exception.rule, "BR-3")
                self.assertEqual(
                    caught.exception.message,
                    "The delivery note can be at most 250 characters (you entered 251).")

    def test_br3_length_counted_after_trim(self):
        """BR-2, BR-3: padding does not count towards the limit."""
        self.assertEqual(normalise_note("   " + "x" * 250 + "   "), "x" * 250)

    def test_br4_internal_newline_rejected(self):
        """BR-4, AC-5, NFR-7."""
        with self.assertRaises(NoteValidationError) as caught:
            normalise_note("Side\ngate")
        self.assertEqual(caught.exception.rule, "BR-4")
        self.assertEqual(caught.exception.message, MSG_CONTROL_CHARACTERS)

    def test_br4_internal_tab_rejected(self):
        """BR-4, AC-5."""
        with self.assertRaises(NoteValidationError) as caught:
            normalise_note("Side\tgate")
        self.assertEqual(caught.exception.rule, "BR-4")

    def test_br4_other_cc_rejected(self):
        """BR-4: any Unicode Cc character inside the note."""
        for ch in ("\x00", "\x7f", "\x85", "\r", "\x1b"):
            with self.subTest(ch=repr(ch)):
                with self.assertRaises(NoteValidationError) as caught:
                    normalise_note(f"Side{ch}gate")
                self.assertEqual(caught.exception.rule, "BR-4")

    def test_br3_checked_before_br4(self):
        """A-8 order: a note that is too long and has a control character reports BR-3."""
        with self.assertRaises(NoteValidationError) as caught:
            normalise_note("a\nb" * 100)
        self.assertEqual(caught.exception.rule, "BR-3")

    def test_br5_markup_and_quotes_kept_verbatim(self):
        """BR-5: markup, ampersands and quotes are stored exactly as entered."""
        for note in NFR1_INPUTS + ['<script>alert(1)</script> & "gate"', "it's 'here'"]:
            with self.subTest(note=note):
                self.assertEqual(normalise_note(note), note)

    def test_br9_any_script_unchanged(self):
        """BR-9, NFR-5, AC-12: any script is returned unchanged, without normalisation."""
        decomposed = "Cote\u0301"  # combining accent: must not be NFC-normalised
        for note in ["門の横 🚪 Côté jardin", decomposed] + NFR5_INPUTS:
            with self.subTest(note=note):
                self.assertEqual(normalise_note(note), note)


if __name__ == "__main__":
    unittest.main()
