"""Check repository-local documentation links offline; no external availability claim."""

import argparse
import html
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]


def prose(text):
    """Ignore fenced examples and inline code, preserving line numbers."""
    lines, fence = [], None
    for line in text.splitlines(keepends=True):
        marker = re.match(r'^ {0,3}(`{3,}|~{3,})', line)
        if marker:
            token = marker[1]
            if fence is None:
                fence = token
            elif (token[0] == fence[0] and len(token) >= len(fence)
                  and re.fullmatch(r' {0,3}' + re.escape(token) + r'\s*', line)):
                fence = None
            lines.append('\n')
        else:
            lines.append('\n' if fence else line)
    return ''.join(lines)


def anchors(text):
    text = prose(text)
    result = set(re.findall(r'<a\b[^>]*\b(?:id|name)=["\']([^"\']+)["\']', text, re.I))
    used = set()
    lines = text.splitlines()
    for index, line in enumerate(lines):
        heading = re.match(r'^ {0,3}#{1,6}\s+(.+?)(?:\s+#+)?\s*$', line)
        title = heading[1] if heading else None
        if title is None and index + 1 < len(lines) and line.strip():
            if re.fullmatch(r' {0,3}(?:=+|-+)\s*', lines[index + 1]):
                title = line.strip()
        if title is None:
            continue
        title = re.sub(r'\[([^]]+)\]\([^)]*\)', r'\1', title)
        title = html.unescape(re.sub(r'<[^>]*>', '', title)).replace('`', '')
        slug = re.sub(r'[^\w -]', '', title.lower().strip()).replace(' ', '-')
        candidate, suffix = slug, 0
        while candidate in used:
            suffix += 1
            candidate = f'{slug}-{suffix}'
        used.add(candidate)
        result.add(candidate)
    return result


def destination(text, offset):
    if offset < len(text) and text[offset] == '<':
        end = text.find('>', offset + 1)
        return text[offset + 1:end] if end >= 0 else None
    depth, start = 0, offset
    for index in range(offset, len(text)):
        char = text[index]
        if char == '(':
            depth += 1
        elif char == ')':
            if not depth:
                return text[start:index]
            depth -= 1
        elif char.isspace() and depth == 0:
            return text[start:index]
    return None


def links(text):
    text = prose(text)
    text = re.sub(r'(`+)(.+?)\1', lambda match: '\n' * match[0].count('\n'), text, flags=re.S)
    found = []
    for match in re.finditer(r'!?\[[^\]\n]*\]\(\s*', text):
        target = destination(text, match.end())
        if target is not None:
            found.append((text.count('\n', 0, match.start()) + 1, target))
    definitions = {}
    for match in re.finditer(r'^ {0,3}\[([^]\n]+)\]:\s*', text, re.M):
        target = destination(text + '\n', match.end())
        if target is not None:
            definitions[match[1].casefold()] = target
            found.append((text.count('\n', 0, match.start()) + 1, target))
    for match in re.finditer(r'\[([^]\n]+)\]\[([^]\n]*)\]', text):
        reference = (match[2] or match[1]).casefold()
        if reference not in definitions:
            found.append((text.count('\n', 0, match.start()) + 1, None))
    return found


def check(root):
    root = Path(root).resolve()
    sources = [root / 'README.md', root / 'SECURITY.md', *sorted((root / 'docs').rglob('*.md'))]
    errors, checked, skipped = [], 0, 0
    cache = {}

    def error(source, line, reason):
        errors.append(dict(source=source.relative_to(root).as_posix(), line=line, error=reason))

    for source in sources:
        try:
            if not source.resolve().is_relative_to(root):
                raise ValueError()
            text = source.read_text(encoding='utf-8')
        except (OSError, UnicodeError, ValueError):
            error(source, 1, 'unreadable_or_outside_source')
            continue
        for line, href in links(text):
            if href is None:
                error(source, line, 'undefined_reference')
                continue
            try:
                url = urlsplit(html.unescape(href))
                if url.scheme in {'http', 'https', 'mailto'} or not url.scheme and url.netloc:
                    skipped += 1
                    continue
                if url.scheme or url.path.startswith(('\\', '/')):
                    raise ValueError()
                target = (source.parent / unquote(url.path)).resolve() if url.path else source.resolve()
                if not target.is_relative_to(root):
                    raise ValueError()
            except (ValueError, OSError):
                error(source, line, 'unsupported_or_outside_target')
                continue
            checked += 1
            if not target.exists():
                error(source, line, 'missing_target')
            elif url.fragment and target.suffix.lower() == '.md':
                try:
                    if target not in cache:
                        cache[target] = anchors(target.read_text(encoding='utf-8'))
                    if unquote(url.fragment) not in cache[target]:
                        error(source, line, 'missing_anchor')
                except (OSError, UnicodeError):
                    error(source, line, 'unreadable_target')
    return dict(schema_version=1, scope='Offline README, SECURITY and docs Markdown targets/Markdown anchors; '
                'not full GitHub rendering or external availability.', passed=not errors,
                source_files=len(sources), checked_local_links=checked, external_links_skipped=skipped, errors=errors)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args(argv)
    result = check(args.root)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
