"""Deterministic review rendering is not semantic review or an approval workflow."""

from contextlib import redirect_stderr,redirect_stdout
from hashlib import sha256
from html.parser import HTMLParser
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx

from rehearsal import development_review as review,evaluate


class ReviewPacketTests(unittest.TestCase):
    def test_complete_bilingual_packet_binds_exact_dataset_and_keeps_fields_blank(self):
        text=review.render()
        digest=sha256((review.ROOT/review.PACK).read_bytes()).hexdigest()
        self.assertIn(digest,text)
        self.assertEqual(text.count('\n## Pair '),18)
        self.assertEqual((text.count('dir="rtl"'),text.count('dir="ltr"')),(18,18))
        self.assertEqual(text.count('<summary>Author key — unreviewed</summary>'),18)
        self.assertEqual(text.count('English answer: `[not recorded]`'),18)
        self.assertIn('not enforced blinding',text)
        self.assertIn('Overall release remains blocked',text)
        for pair in text.split('\n## Pair ')[1:]:
            before,key=pair.split('<details>',1)
            self.assertNotIn('Author rationale:',before)
            self.assertIn('Author rationale:',key)
        self.assertEqual(review.render(),text)

    def test_render_reads_only_development_pack_without_writes_clients_or_model(self):
        reader=Path.read_bytes
        def read(path):
            self.assertEqual(path.name,'bilingual-stress-v1.json')
            return reader(path)
        with patch.object(Path,'read_bytes',autospec=True,side_effect=read),\
                patch.object(Path,'write_bytes',side_effect=AssertionError('No writes')) as binary,\
                patch.object(Path,'write_text',side_effect=AssertionError('No writes')) as text,\
                patch.object(evaluate,'sample',side_effect=AssertionError('No model')) as sample,\
                patch.object(httpx,'AsyncClient',side_effect=AssertionError('No client')) as client:
            review.render()
        for mock in (binary,text,sample,client):mock.assert_not_called()

    def test_embedded_html_markdown_and_newlines_stay_literal_and_capture_drift_refuses(self):
        doc=json.loads((review.ROOT/review.PACK).read_bytes())
        injected='<img src="https://PRIVATE.invalid/x"> ![x](https://PRIVATE.invalid)\n\n</div><script>BAD</script>'
        doc['cases'][0]['prompt']+=' '+injected
        doc['pair_notes'][0]['author_rationale']+=' '+injected
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);path=root/review.PACK;path.parent.mkdir(parents=True);path.write_text(json.dumps(doc),encoding='utf-8')
            text=review.render(root)
        tags=[]
        class Scan(HTMLParser):
            def handle_starttag(self,tag,attrs):tags.append(tag)
        Scan().feed(text)
        self.assertNotIn('img',tags);self.assertNotIn('script',tags)
        self.assertNotIn('![x]',text)
        self.assertIn('&lt;img',text)
        with patch.object(review,'coverage',return_value={'dataset_sha256':'0'*64}),self.assertRaises(ValueError):review.render()

    def test_cli_check_reports_text_drift_without_approving_or_editing_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);path=root/review.REVIEW_PACKET;path.parent.mkdir(parents=True);path.write_text('packet\n',encoding='utf-8')
            with patch.object(review,'ROOT',root),patch.object(review,'render',return_value='packet\n'):
                out=StringIO()
                with redirect_stdout(out):self.assertEqual(review.main(['--check']),0)
                self.assertIn('no label approval',out.getvalue())
                path.write_text('reviewer feedback\n',encoding='utf-8')
                err=StringIO()
                with redirect_stderr(err):self.assertEqual(review.main(['--check']),1)
                self.assertEqual(path.read_text(),'reviewer feedback\n')
                self.assertIn('status is unchanged',err.getvalue())
        out,err=StringIO(),StringIO()
        with patch.object(review,'render',side_effect=ValueError('PRIVATE/path/token')),redirect_stdout(out),redirect_stderr(err):
            self.assertEqual(review.main([]),2)
        self.assertEqual(out.getvalue(),'');self.assertNotIn('PRIVATE',err.getvalue())


if __name__=='__main__':unittest.main()
