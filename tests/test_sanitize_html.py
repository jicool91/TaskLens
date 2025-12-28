import unittest

from utils.text import sanitize_html


class SanitizeHtmlTests(unittest.TestCase):
    def test_basic_markdown_conversion(self):
        text = "Hello **bold** and *italic*"
        sanitized = sanitize_html(text)
        self.assertIn("<b>bold</b>", sanitized)
        self.assertIn("<i>italic</i>", sanitized)

    def test_strips_unsupported_tags(self):
        text = "<h1>Title</h1><script>alert(1)</script>"
        sanitized = sanitize_html(text)
        self.assertNotIn("<h1>", sanitized)
        self.assertNotIn("<script>", sanitized)
        self.assertIn("Title", sanitized)


if __name__ == "__main__":
    unittest.main()
