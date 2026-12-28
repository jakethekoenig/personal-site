import sys
import unittest
from pathlib import Path


BUILD_SCRIPTS = Path(__file__).parents[1] / "scripts" / "build"
sys.path.insert(0, str(BUILD_SCRIPTS))

from content import md2html


class MarkdownEmphasisTest(unittest.TestCase):
    def test_both_marker_styles(self):
        self.assertEqual(
            md2html("*one*, _two_, **three** and __four__."),
            "<p><em>one</em>, <em>two</em>, <strong>three</strong> and <strong>four</strong>.</p>\n",
        )

    def test_nested_emphasis(self):
        self.assertEqual(
            md2html("***both*** and **bold with *italics***"),
            "<p><em><strong>both</strong></em> and <strong>bold with <em>italics</em></strong></p>\n",
        )

    def test_inline_contexts(self):
        self.assertEqual(
            md2html("# *Title*\n* **item**\n> _quote_\n> - **author**"),
            '<h1 id="*title*"><em>Title</em></h1><ul><li><strong>item</strong></li>\n</ul>'
            '<blockquote class="quote epigraph"><p><em>quote</em></p>'
            '<p class="quote-attribution"><strong>author</strong></p></blockquote>',
        )

    def test_link_and_code(self):
        self.assertEqual(
            md2html("[**link**](/a/_b_/c) and *`a ** b`*"),
            '<p><a href=/a/_b_/c><strong>link</strong></a> and '
            '<em><code class="inline">a ** b</code></em></p>\n',
        )
        self.assertEqual(md2html("```\n# *literal*\n```"), "<pre><code># *literal*\n</code></pre>\n")

    def test_literal_markers(self):
        for line in ("snake_case_name", "2*3*4", "a * b * c", "*unclosed", r"\(x_i + y_j\)"):
            with self.subTest(line=line):
                self.assertEqual(md2html(line), f"<p>{line}</p>\n")
        self.assertEqual(md2html(r"\*literal\*"), "<p>*literal*</p>\n")
