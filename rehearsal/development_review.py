"""Render an unreviewed development label packet; no approval, inference or state writes."""

import argparse
from hashlib import sha256
from html import escape
from pathlib import Path
import sys

from rehearsal.development_coverage import PACK,ROOT,analyse as coverage
from rehearsal.evidence_json import strict_loads


REVIEW_PACKET = Path('docs/BILINGUAL-DEVELOPMENT-LABEL-REVIEW.md')


def literal(value):
    """Keep source text literal inside generated HTML, including Markdown syntax/newlines."""
    encoded=escape(value,quote=True)
    return encoded.translate({ord(char):f'&#{ord(char)};' for char in '\\`*_{}[]()!|#:/\r\n'})


def render(root=ROOT):
    checked=coverage(root)
    raw=(Path(root)/PACK).read_bytes()
    if sha256(raw).hexdigest()!=checked['dataset_sha256']:
        raise ValueError('Development pack changed during review capture.')
    document=strict_loads(raw)
    pairs={}
    for case in document['cases']:
        pairs.setdefault(case['id'].rsplit('-',1)[0],{})[case['language']]=case
    notes={row['pair_id']:row['author_rationale'] for row in document['pair_notes']}
    lines=['# Development label review packet','',
        '**DEVELOPMENT ONLY — UNREVIEWED. No owner or independent review is recorded.**','',
        f"Dataset: `{checked['dataset']}`",'',f"Dataset SHA-256: `{checked['dataset_sha256']}`",'',
        '18 annotated English–Arabic pairs / 36 assistant-authored synthetic cases. This packet performs no model execution and contains no model score.',
        '', 'This packet is for the separate published development set. The original 30-pair held-out review/inference remain pending.',
        '', 'Record your English and Arabic answers and concerns before opening each author key. The key is already public and only collapsed for convenience; this is not enforced blinding or proof of independent review.',
        '', 'Reviewer name/reference: `[not recorded]`','', 'Review date/time: `[not recorded]`','',
        'Review disposition: `[not recorded]`','',
        'Check equivalence, factual support, requested field, ambiguity and output format. Legitimate corrections should be versioned; never relabel merely to satisfy structural counts.',
        '', '[Pack scope, offline commands and limits](BILINGUAL-DEVELOPMENT-STRESS.md).','']
    for number,(pair_id,pair) in enumerate(sorted(pairs.items()),1):
        lines.extend([f'## Pair {number:02d}','',f"<p>Pair ID: <code>{literal(pair_id)}</code> — task metadata: <code>{literal(pair['en']['category'])}</code></p>",'',
            '**English**','',f"<div dir=\"ltr\"><p>{literal(pair['en']['prompt'])}</p></div>",'',
            '**Arabic**','',f"<div dir=\"rtl\"><p>{literal(pair['ar']['prompt'])}</p></div>",'',
            '**Reviewer draft — record before opening the author key**','',
            '- English answer: `[not recorded]`','- Arabic answer: `[not recorded]`',
            '- Equivalence/support/ambiguity concerns: `[not recorded]`',
            '- Proposed correction and reason: `[not recorded]`','',
            '<details>','<summary>Author key — unreviewed</summary>','',
            f"<p>Annotated English answer: <code>{literal(pair['en']['expected'])}</code><br>Annotated Arabic answer: <code>{literal(pair['ar']['expected'])}</code></p>",'',
            f"<div><p>Author rationale: {literal(notes[pair_id])}</p></div>",'', '</details>',''])
    lines.extend(['## Recording feedback','',
        'Record reviewer identity, date/reference, exact dataset SHA and per-pair corrections in a separate review record. Filling this document or matching generated text does not approve labels, edit the source pack or authorize a model run.',
        '', 'The generator remains read-only. Review feedback needs a versioned data/coverage update and a separately reviewed development plan with viable supervised hardware. This published pack is never fresh acceptance data.','',
        'Frozen candidate/policy/corpus and held-out review status are unchanged. Overall release remains blocked.'])
    return '\n'.join(lines)+'\n'


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='Compare the checked-in generated packet; this does not approve labels.')
    args=parser.parse_args(argv)
    try:
        output=render()
        if args.check:
            if (ROOT/REVIEW_PACKET).read_text(encoding='utf-8')!=output:
                print('Generated review text differs; label review status is unchanged.',file=sys.stderr)
                return 1
            print('Packet matches the current unreviewed development version; no label approval is recorded.')
        else:
            print(output,end='')
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        print('Development review inputs could not be verified.',file=sys.stderr)
        return 2
    return 0


if __name__=='__main__':raise SystemExit(main())
