#!/usr/bin/env python3
"""Tests for strip_jsonc in the ssh-sync-files plugin script.

Run from the repository root with either:

    python3 plugins/ssh-sync-files/tests/test_ssh_sync_files.py
    python3 -m unittest discover -s plugins/ssh-sync-files/tests
"""
import json
import os
import sys
import unittest

SCRIPTS_DIR = os.path.normpath(
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..",
        "scripts",
    )
)
sys.path.insert(0, SCRIPTS_DIR)

import ssh_sync_files  # noqa: E402

strip_jsonc = ssh_sync_files.strip_jsonc


class StripJsoncTests(unittest.TestCase):
    def check(self, source, expected=None):
        """strip_jsonc keeps length and newline positions; result parses."""
        out = strip_jsonc(source)
        self.assertEqual(len(out), len(source), "output must keep the input length")
        self.assertEqual(
            [i for i, ch in enumerate(source) if ch == "\n"],
            [i for i, ch in enumerate(out) if ch == "\n"],
            "newline positions must be unchanged",
        )
        if expected is not None:
            self.assertEqual(out, expected)
        json.loads(out)
        return out

    def test_plain_json_unchanged(self):
        self.assertEqual(strip_jsonc('{"a": 1, "b": [2, 3]}'), '{"a": 1, "b": [2, 3]}')

    def test_line_comment_blank(self):
        self.check('{ // c\n"a": 1 }', '{     \n"a": 1 }')

    def test_block_comment_blank(self):
        self.check('{"a": 1 /* one */}', '{"a": 1          }')

    def test_multiline_block_comment_keeps_newlines(self):
        self.check('/* multi\nline */{"a":1}', '        \n       {"a":1}')

    def test_trailing_comma_in_object(self):
        self.check('{"a": 1, }', '{"a": 1  }')

    def test_trailing_comma_in_array(self):
        self.check('[1, 2,]', '[1, 2 ]')

    def test_trailing_comma_with_comment_before_brace(self):
        self.check('{"a": 1, /* c */ }', '{"a": 1          }')

    def test_trailing_comma_keeps_newline(self):
        self.check('{"a": 1,\n}', '{"a": 1 \n}')

    def test_comma_before_trailing_comma_is_kept(self):
        # Only the comma directly before } or ] is trailing.
        self.check('[1, /* x */ 2,]', '[1,         2 ]')

    def test_comma_and_bracket_inside_string_untouched(self):
        # Regression: the old re.sub-based pass rewrote ", ]" inside strings.
        self.check('{"s": "a, ]"}', '{"s": "a, ]"}')
        self.check('{"s": ",}"}', '{"s": ",}"}')

    def test_comment_markers_inside_string_untouched(self):
        self.check('{"a": "/* not comment */"}', '{"a": "/* not comment */"}')
        self.check('{"a": "//x"}', '{"a": "//x"}')

    def test_string_with_escapes_untouched(self):
        source = '{"a": "quote \\" and ,] backslash \\\\"}'
        self.assertEqual(self.check(source), source)

    def test_bom_replaced_with_space(self):
        self.check('\ufeff{"a": 1}', ' {"a": 1}')

    def test_bom_inside_string_preserved(self):
        self.check('\ufeff{"a": "\ufeff"}', ' {"a": "\ufeff"}')

    def test_non_leading_bom_left_alone(self):
        source = ' {"a":\ufeff1}'
        self.assertEqual(self.check_raw(source), source)
        with self.assertRaises(json.JSONDecodeError):
            json.loads(strip_jsonc(source))

    def check_raw(self, source):
        """Check length/newline invariants without requiring valid JSON."""
        out = strip_jsonc(source)
        self.assertEqual(len(out), len(source))
        self.assertEqual(
            [i for i, ch in enumerate(source) if ch == "\n"],
            [i for i, ch in enumerate(out) if ch == "\n"],
        )
        return out

    def test_line_comment_then_crlf(self):
        self.check('{"a":1}\r\n// c\r\n', '{"a":1}\r\n    \r\n')

    def test_multiline_block_comment_with_crlf(self):
        self.check('/* a\r\nb */{"x":1}', '    \r\n    {"x":1}')

    def test_line_comment_at_end_of_file(self):
        self.check('{"a":1} // done', '{"a":1}        ')

    def test_trailing_comma_after_line_comment(self):
        self.check('{"a": "b",// x\n"c":"d",}', '{"a": "b",    \n"c":"d" }')

    def test_trailing_comma_before_line_comment(self):
        self.check('[1, // c\n]', '[1      \n]')

    def test_trailing_comma_with_consecutive_comments(self):
        self.check('[1, /*a*/ /*b*/]', '[1' + ' ' * 13 + ']')
        self.check('[1, /*a*/ // b\n]', '[1' + ' ' * 12 + '\n]')

    def test_lone_slash_and_unterminated_block_comment(self):
        self.assertEqual(self.check_raw('/'), '/')
        self.assertEqual(self.check_raw('{"a":1}/'), '{"a":1}/')
        with self.assertRaises(ValueError) as caught:
            strip_jsonc('/*/')
        self.assertEqual(
            str(caught.exception), "unterminated block comment at line 1 column 1"
        )

    def test_error_position_matches_original_text(self):
        # The reported line must refer to the source layout, not the blanked text.
        with self.assertRaises(json.JSONDecodeError) as caught:
            json.loads(strip_jsonc('{\n  // trailing\n  "a": 1,\n'))
        self.assertEqual(caught.exception.lineno, 4)

    def test_error_position_after_multiline_block_comment(self):
        source = '{\n  /* multi\nline */\n  "a": oops\n}'
        with self.assertRaises(json.JSONDecodeError) as caught:
            json.loads(strip_jsonc(source))
        error = caught.exception
        self.assertEqual(error.lineno, 4)
        self.assertEqual(source[error.pos:error.pos + 4], "oops")

    def test_dangling_comma_passes_through(self):
        # strip_jsonc itself only rewrites trivia; the parse error comes from json.
        self.assertEqual(strip_jsonc('{"a": 1,'), '{"a": 1,')
        with self.assertRaises(json.JSONDecodeError):
            json.loads(strip_jsonc('{"a": 1,'))

    def test_unterminated_block_comment_raises(self):
        with self.assertRaises(ValueError) as caught:
            strip_jsonc('{\n  "a": /*oops')
        self.assertEqual(
            str(caught.exception), "unterminated block comment at line 2 column 8"
        )

    def test_unterminated_block_comment_in_trailing_comma_lookahead(self):
        with self.assertRaises(ValueError) as caught:
            strip_jsonc('{"a": 1, /*oops}')
        self.assertEqual(
            str(caught.exception), "unterminated block comment at line 1 column 10"
        )


if __name__ == "__main__":
    unittest.main()
