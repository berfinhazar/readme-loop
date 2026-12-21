import unittest

from living_readme.reporting import markdown, render_report
from living_readme.workflow import run


class ReportingTests(unittest.TestCase):
    def test_untrusted_markdown_cannot_embed_active_html(self):
        output = markdown('# Title\n<script>alert(1)</script>\n[x](javascript:alert(1))\n![track](https://example.com/pixel)')
        self.assertIn("<h1>Title</h1>", output)
        self.assertNotIn("<script>", output)
        self.assertNotIn('<a href="javascript:', output)
        self.assertNotIn("<img", output)

    def test_report_handles_clean_repository_and_escapes_names(self):
        result = run("# Example\n\n`hello`", {"scripts": [], "files": [], "env_names": []})
        output = render_report(result, {"repo_name": '<img src=x onerror="alert(1)">', "security_proposals": []}, "")
        self.assertNotIn('<img src=x', output)
        self.assertIn("Kontroller tamamlandı", output)
        self.assertIn('data-view="proposed"', output)
        self.assertIn("<h1>Example</h1>", output)

    def test_no_progress_state_is_not_presented_as_success(self):
        result = run("`npm run missing`", {"scripts": ["start"], "files": [], "env_names": []})
        output = render_report(result, {"security_proposals": []}, "")
        self.assertIn("İnceleme gerekiyor", output)
        self.assertIn('class="pill amber"', output)
