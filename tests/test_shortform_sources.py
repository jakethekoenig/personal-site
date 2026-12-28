import sys
import tempfile
import unittest
from pathlib import Path


BUILD_SCRIPTS = Path(__file__).parents[1] / "scripts" / "build"
sys.path.insert(0, str(BUILD_SCRIPTS))

from content import generate_content
from shortform_render import render_short_content, source_links_html


class ShortFormRenderingTest(unittest.TestCase):
    def test_plain_text_on_page_and_feed(self):
        text = "# Heading\n* item **bold** _italic_ `code` <tag> &amp; [[literal]]"
        expected = "<p># Heading<br>* item **bold** _italic_ `code` &lt;tag&gt; &amp; [[literal]]</p>"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "post.md"
            path.write_text(text)
            data = {"Template": "tweet.temp", "Content": str(path)}
            self.assertEqual(generate_content(data, []), expected)
            feed = generate_content(
                {"Template": "tweets.temp", "Content": "shortform.py"},
                {"short": [("post", data)]},
            )
            self.assertIn(expected, feed)

    def test_bluesky_thread_preserves_imported_html(self):
        first = '<p>*wink* <a href="https://example.org">_link_</a></p>'
        second = '<p>**literal**<br>&lt;3</p>'
        thread = f"# Thread\n\n## Tweet 1\n\n{first}\n\n---\n\n## Tweet 2\n\n{second}\n\n---"
        rendered = render_short_content(thread, {"is_thread": True, "bluesky_uri": "at://example"})
        self.assertEqual(rendered.count('class="thread-tweet"'), 2)
        self.assertIn(first, rendered)
        self.assertIn(second, rendered)

    def test_archive_attachments_and_quotes(self):
        text = (
            "[literal](url)\n\n> [Quote tweet of @user](https://x.com/user/status/1)\n\n"
            "![Tweet image](/asset/photo.jpg)\n\n[Video: /asset/movie.mp4](/asset/movie.mp4)"
        )
        rendered = render_short_content(text, {})
        self.assertIn("<p>[literal](url)</p>", rendered)
        self.assertIn('href="https://x.com/user/status/1"', rendered)
        self.assertIn('src="/asset/photo.jpg"', rendered)
        self.assertIn('src="/asset/movie.mp4"', rendered)


class ShortformSourceLinksTest(unittest.TestCase):
    def test_platform_fields_render_independently(self):
        bluesky_url = "https://bsky.app/profile/example/post/123"
        twitter_url = "https://x.com/example/status/456"

        bluesky_only = source_links_html({"posts": [[bluesky_url]]})
        self.assertIn(bluesky_url, bluesky_only)
        self.assertIn("tweet-bluesky-link", bluesky_only)
        self.assertIn('/asset/icon/bluesky.svg', bluesky_only)
        self.assertIn('alt="Bluesky"', bluesky_only)
        self.assertNotIn(">Bluesky</span>", bluesky_only)
        self.assertNotIn("tweet-twitter-link", bluesky_only)

        both = source_links_html({"posts": [[bluesky_url, twitter_url]]})
        self.assertIn(bluesky_url, both)
        self.assertIn(twitter_url, both)
        self.assertIn("tweet-bluesky-link", both)
        self.assertIn("tweet-twitter-link", both)


if __name__ == "__main__":
    unittest.main()
