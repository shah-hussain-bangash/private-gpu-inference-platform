"""Synthetic Markdown checks; no browser, network, model or services."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rehearsal.documentation_links import check, main


class DocumentationLinkTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.write('README.md', '# Project\n')
        self.write('SECURITY.md', '# Security\n')

    def write(self, name, content):
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding='utf-8')

    def test_renamed_section_blocks_until_old_anchor_is_preserved(self):
        self.write('README.md', '[checkpoint](docs/acceptance.md#current-verification-checkpoint)')
        self.write('docs/acceptance.md', '## Historical verification checkpoint\n')
        self.assertEqual(check(self.root)['errors'][0]['error'], 'missing_anchor')
        self.write('docs/acceptance.md', '<a id="current-verification-checkpoint"></a>\n'
                   '## Historical verification checkpoint\n')
        self.assertTrue(check(self.root)['passed'])

    def test_same_page_fragment_is_checked(self):
        self.write('README.md', '# Present\n[missing](#absent)\n')
        self.assertEqual(check(self.root)['errors'][0]['error'], 'missing_anchor')

    def test_unicode_and_duplicate_heading_suffixes(self):
        self.write('README.md', '# العربية\n## Again!\n## Again!\n'
                   '[arabic](README.md#%D8%A7%D9%84%D8%B9%D8%B1%D8%A8%D9%8A%D8%A9) '
                   '[second](README.md#again-1)\n')
        self.assertTrue(check(self.root)['passed'])

    def test_examples_and_inline_code_do_not_create_links_or_headings(self):
        self.write('README.md', '```markdown\n# Fake\n[example](missing.md)\n```\n'
                   '`[example](missing.md)`\n## Real `code`\n[real](README.md#real-code)\n'
                   '[fake](README.md#fake)')
        result = check(self.root)
        self.assertEqual(result['checked_local_links'], 2)
        self.assertEqual([r['error'] for r in result['errors']], ['missing_anchor'])

    def test_missing_file_and_missing_section_are_distinct(self):
        self.write('README.md', '[file](missing.md) [anchor](SECURITY.md#absent)')
        self.assertEqual([r['error'] for r in check(self.root)['errors']],
                         ['missing_target', 'missing_anchor'])

    def test_balanced_paths_angle_paths_titles_and_reference_definitions(self):
        self.write('docs/guide (v1).md', '# A heading\n')
        self.write('README.md', '[one](docs/guide%20(v1).md#a-heading) '
                   '[two](<docs/guide (v1).md#a-heading> "Title")\n'
                   '[three][guide]\n[guide]: <docs/guide (v1).md#a-heading> "Title"\n')
        result = check(self.root)
        self.assertTrue(result['passed'], result)
        self.assertEqual(result['checked_local_links'], 3)

    def test_outside_targets_and_unsupported_schemes_are_rejected(self):
        self.write('README.md', '[outside](../PRIVATE.md) [scheme](javascript:PRIVATE)')
        result = check(self.root)
        self.assertEqual([r['error'] for r in result['errors']],
                         ['unsupported_or_outside_target'] * 2)
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_required_front_pages_must_exist(self):
        (self.root / 'SECURITY.md').unlink()
        self.assertEqual(check(self.root)['errors'][0]['error'], 'unreadable_or_outside_source')

    def test_cli_pass_and_failure_are_machine_readable(self):
        for content, exit_code in (('# Valid', 0), ('[bad](missing.md)', 1)):
            self.write('README.md', content)
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(['--root', str(self.root)]), exit_code)
            self.assertEqual(json.loads(output.getvalue())['passed'], exit_code == 0)

    def test_named_html_anchor_setext_heading_and_undefined_reference(self):
        self.write('docs/guide.md', '<a name="legacy"></a>\nTitle\n=====\n')
        self.write('README.md', '[named](docs/guide.md#legacy) [setext](docs/guide.md#title) '
                   '[bad][undefined]')
        self.assertEqual([r['error'] for r in check(self.root)['errors']], ['undefined_reference'])

    def test_external_links_are_counted_but_never_contacted(self):
        self.write('README.md', '[remote](https://example.invalid/path) '
                   '[mail](mailto:test@example.invalid) [relative](//example.invalid/path)')
        with patch('socket.create_connection', side_effect=AssertionError('No network permitted')):
            result = check(self.root)
        self.assertTrue(result['passed'])
        self.assertEqual(result['external_links_skipped'], 3)


if __name__ == '__main__':
    unittest.main()
