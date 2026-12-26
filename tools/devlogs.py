#!/usr/bin/env python3
"""Tidies every dev log so they all look the same. Safe to run any time.

A dev log is a list of running build notes. Each project has one.

    python3 tools/devlogs.py          # tidy the files
    python3 tools/devlogs.py --check  # only report problems, change nothing

What it does, for each dev log on the pages listed in PAGES:
- puts the newest entry first
- shows only the newest, and hides the rest behind a "show older entries" button
- writes dates like 13 Nov 2026. If only the month is known, it's Nov 2026.

It does the same for every DEVLOG.md file in the repo. Their entries start with
a heading like "## Entry 012" (sorted by number) or "### 2026-11-13: title"
(sorted by date).

Why it exists: so nobody has to keep the order, the button and the count right
by hand. To add an entry, paste it anywhere in the log and run this. On a page,
its date line looks like this:

    <span class="timestamp">2026-11-13 (dash) what happened</span>

What it connects to: index.html, pregvoice.html and every DEVLOG.md. The button
it writes is made to work by toggleDevlog on those two pages. tools/audit.py
runs this file's checks too.

A trap: each log is taken apart and rebuilt from its header and entries.
Anything else inside it, such as a comment between two entries, is lost. The
rest of the page is left exactly as it was.
"""
import os
import re
import sys

# The main folder of the repo, one level up from this file.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ['index.html', 'pregvoice.html']
MONTHS = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()

# Patterns for finding things in text, called regular expressions. In order:
# the date line of an entry; a computer-style date such as 2026-11-13, with any
# words after it; and a date this script has already tidied.
TS_RE = re.compile(r'<span class="timestamp">\s*(.*?)\s*</span>', re.S)
ISO_RE = re.compile(r'^(\d{4})-(\d{2})(?:-(\d{2}))?\s*(?:[—:–-]\s*)?(.*)$', re.S)
TIME_RE = re.compile(r'^<time datetime="([\d-]+)">[^<]*</time>\s*(?:—\s*)?(.*)$', re.S)


def block_end(html, start):
    """Finds where a block of the page ends.

    A <div> is a box in the page, and boxes can sit inside boxes. So the first
    closing tag we meet may not be ours. This finds the one that is.
    """
    # Walk through the opening and closing tags. Each opening <div> adds one and
    # each closing one takes one away. Back at zero, we've found the matching end.
    depth = 0
    for m in re.finditer(r'<div\b|</div>', html[start:]):
        depth += 1 if m.group() == '<div' else -1
        if depth == 0:
            return start + m.end()
    raise ValueError(f'unclosed <div> at {start}')


def child_blocks(html, cls):
    """Gives back every box with a certain style name, in page order."""
    out, pos = [], 0
    pat = re.compile(r'<div class="%s"' % re.escape(cls))
    while True:
        m = pat.search(html, pos)
        if not m:
            return out
        end = block_end(html, m.start())
        out.append(html[m.start():end])
        pos = end


def entry_date(entry):
    """Reads an entry's date line.

    Gives back the date for computers (2026-11-13), the date for people
    (13 Nov 2026), and any words after it. Gives back None if there's no date.
    """
    # Find the date line. It may be tidied already, or still in the computer
    # style. Work out the date either way.
    m = TS_RE.search(entry)
    if not m:
        return None
    text = m.group(1)
    t = TIME_RE.match(text)
    if t:
        iso, rest = t.group(1), t.group(2)
    else:
        d = ISO_RE.match(text)
        if not d:
            return None
        y, mo, day, rest = d.groups()
        iso = f'{y}-{mo}' + (f'-{day}' if day else '')
    # Write the date the friendly way. A date with only a month has no day.
    parts = iso.split('-')
    display = (f'{int(parts[2])} ' if len(parts) == 3 else '') + f'{MONTHS[int(parts[1]) - 1]} {parts[0]}'
    return iso, display, rest.strip()


def sort_key(iso):
    """Makes a date sortable. One with only a month goes below that month's days."""
    return iso if iso.count('-') == 2 else iso + '-00'


def restamp(entry):
    """Rewrites an entry's date line in our usual style."""
    got = entry_date(entry)
    if not got:
        return entry
    iso, display, rest = got
    new = f'<span class="timestamp"><time datetime="{iso}">{display}</time>' + \
          (f' — {rest}' if rest else '') + '</span>'
    return TS_RE.sub(lambda _: new, entry, count=1)


def reindent(block, indent):
    """Moves a block left or right so it lines up with what's around it."""
    lines = block.strip('\n').split('\n')
    # The block was cut out starting at "<div", so its first line has lost its
    # spaces. The least-indented of the other lines tells us how far in the
    # whole block used to be.
    rest = [l for l in lines[1:] if l.strip()]
    base = min((len(l) - len(l.lstrip()) for l in rest), default=0)
    out = [indent + lines[0].strip()]
    for l in lines[1:]:
        if not l.strip():
            out.append('')
        elif len(l) - len(l.lstrip()) >= base:
            out.append(indent + l[base:])
        else:
            out.append(indent + l.lstrip())
    return '\n'.join(out)


def rebuild(block, indent):
    """Tidies one dev log. Gives back the new version and a list of what was wrong."""
    # Take the block apart: its opening tag, its header, and its entries.
    problems = []
    open_tag = block[:block.index('>') + 1]
    inner = block[len(open_tag):]
    header = child_blocks(inner, 'devlog-header')
    entries = child_blocks(inner, 'devlog-entry')
    dates = [entry_date(e) for e in entries]
    # If any entry has no proper date we can't sort safely, so leave it alone.
    if any(d is None for d in dates):
        problems.append('an entry has no ISO date in its timestamp; left unsorted')
        return block, problems
    # Put the newest first. A log written oldest first is flipped whole before
    # sorting. That way, entries from the same day keep the right order.
    isos = [d[0] for d in dates]
    keys = [sort_key(i) for i in isos]
    if keys and keys[0] < keys[-1]:
        problems.append('oldest first')
        entries, keys = entries[::-1], keys[::-1]
    order = sorted(range(len(entries)), key=lambda i: keys[i], reverse=True)
    if order != list(range(len(entries))):
        if 'oldest first' not in problems:
            problems.append('entries out of date order')
    # Tidy the dates, and note anything that was wrong for the report.
    entries = [restamp(entries[i]) for i in order]
    if any('<time ' not in TS_RE.search(e).group(1) for e in child_blocks(inner, 'devlog-entry')):
        problems.append('dates not in day-month-year form')
    visible = len(re.findall(r'<div class="devlog-entry"', inner.split('<div class="devlog-overflow"')[0]))
    if len(entries) > 1 and visible != 1:
        problems.append(f'{visible} entries showing before the drop-down (should be 1)')

    # Put the block back together: header, newest entry, the button, then the
    # older entries inside a hidden part. Anything else that was in the block
    # isn't copied, and that includes comments. i3 isn't used.
    i1, i2, i3 = indent + '    ', indent + '        ', indent + '            '
    parts = [open_tag]
    for h in header:
        parts.append(reindent(h, i1))
    if entries:
        parts.append('')
        parts.append(reindent(entries[0], i1))
    older = entries[1:]
    if older:
        word = 'entry' if len(older) == 1 else 'entries'
        parts.append('')
        parts.append(f'{i1}<button class="devlog-toggle" onclick="toggleDevlog(this)">+ show {len(older)} older {word}</button>')
        parts.append('')
        parts.append(f'{i1}<div class="devlog-overflow">')
        parts.append('\n\n'.join(reindent(e, i2) for e in older))
        parts.append(f'{i1}</div>')
    parts.append(f'{indent}</div>')
    return '\n'.join(parts), problems


def process(path, write):
    """Tidies every dev log on one page.

    Gives back the problems found, and whether the page needed changing. It only
    saves the page if write is True.
    """
    # Go through the page one dev log at a time. Copy everything between them
    # exactly as it is, and swap in the tidied version of each log.
    html = open(path, encoding='utf-8').read()
    out, pos, report = [], 0, []
    for m in re.finditer(r'<div class="devlog"', html):
        if m.start() < pos:
            continue
        end = block_end(html, m.start())
        block = html[m.start():end]
        if '<div class="devlog-entry"' not in block:
            continue
        line_start = html.rfind('\n', 0, m.start()) + 1
        indent = html[line_start:m.start()]
        new, problems = rebuild(block, indent)
        # For the report, name the log by the last id that comes before it.
        where = re.findall(r'id="([^"]+)"', html[:m.start()])
        label = where[-1] if where else '?'
        for p in problems:
            report.append(f'{path}: {label}: {p}')
        out.append(html[pos:m.start()])
        out.append(new)
        pos = end
    out.append(html[pos:])
    # Only save if we're allowed to and something changed.
    new_html = ''.join(out)
    if write and new_html != html:
        open(path, 'w', encoding='utf-8').write(new_html)
    return report, new_html != html


# ─── DEVLOG.md files ───
# The same job for markdown files (plain text with simple marks, such as "##" in
# front of a heading). These patterns find an entry's heading, a computer-style
# date, and the "Show older entries" part this script added last time.
MD_ENTRY = re.compile(r'^(## Entry (\d+)\b.*|### (\d{4}-\d{2}-\d{2}|\d{1,2} [A-Z][a-z]{2} \d{4})\b.*)$', re.M)
MD_ISO = re.compile(r'(?<![\w/.-])(\d{4})-(\d{2})-(\d{2})(?![\w/-])')
DETAILS_OPEN = re.compile(r'\n*<details>\s*\n<summary>Show \d+ older entr(?:y|ies)</summary>\s*\n', re.M)
DETAILS_CLOSE = re.compile(r'\n*</details>\s*\n?', re.M)


def euro(iso_match):
    """Turns 2026-11-13 into 13 Nov 2026."""
    y, m, d = iso_match.groups()
    return f'{int(d)} {MONTHS[int(m) - 1]} {y}'


def md_date_key(heading):
    """Finds the date in a heading, in either style, and makes it sortable."""
    m = re.search(r'(\d{4})-(\d{2})-(\d{2})', heading)
    if m:
        return '-'.join(m.groups())
    m = re.search(r'(\d{1,2}) ([A-Z][a-z]{2}) (\d{4})', heading)
    return f'{m.group(3)}-{MONTHS.index(m.group(2)) + 1:02d}-{int(m.group(1)):02d}'


def process_markdown(path, write):
    """Tidies one DEVLOG.md file. Works like process, above."""
    # Take off the "older entries" wrapper from last time, so we start from a
    # plain list. With fewer than two entries there's nothing to sort or hide.
    text = open(path, encoding='utf-8').read()
    problems = []
    body = DETAILS_CLOSE.sub('\n', DETAILS_OPEN.sub('\n', text))
    heads = list(MD_ENTRY.finditer(body))
    if len(heads) < 2:
        return problems, False
    # Cut the file into its introduction and one chunk per entry. "---" is a
    # line across the page. We note whether the file uses them between entries,
    # so we can put them back.
    preamble = body[:heads[0].start()].rstrip()
    chunks = [body[h.start():(heads[i + 1].start() if i + 1 < len(heads) else len(body))]
              for i, h in enumerate(heads)]
    uses_rules = bool(re.search(r'\n---\s*$', preamble)) or any(re.search(r'\n---\s*$', c) for c in chunks[:-1])
    # A closing note after the last entry (after its final ---) stays at the bottom.
    footer = ''
    last = chunks[-1]
    cut = last.rfind('\n---\n')
    if uses_rules and cut != -1 and '\n#' not in last[cut:]:
        footer, chunks[-1] = last[cut + 5:].strip(), last[:cut]
    chunks = [re.sub(r'(\s*\n---\s*)+$', '', c.rstrip()).rstrip() for c in chunks]
    if preamble.endswith('---'):
        preamble = preamble[:-3].rstrip()

    # Sort by entry number if they all have one. Otherwise sort by date.
    numbered = [h.group(2) for h in heads]
    if all(numbered):
        keys = [int(n) for n in numbered]
    else:
        keys = [md_date_key(h.group(0)) for h in heads]
        if keys[0] < keys[-1]:
            problems.append('oldest first')
            chunks, keys = chunks[::-1], keys[::-1]
    order = sorted(range(len(chunks)), key=lambda i: keys[i], reverse=True)
    if 'oldest first' not in problems and order != list(range(len(chunks))):
        problems.append('oldest first' if keys[0] < keys[-1] else 'entries out of order')
    chunks = [chunks[i] for i in order]
    # Note anything else that was wrong, and tidy the dates.
    if MD_ISO.search(text):
        problems.append('dates not in day-month-year form')
    if '<details>' not in text:
        problems.append(f'{len(chunks) - 1} older ' + ('entry' if len(chunks) == 2 else 'entries') + ' not collapsed')
    chunks = [MD_ISO.sub(euro, c) for c in chunks]

    # Put it back together. <details> is a part of a page that opens when you
    # click its <summary>, so older entries stay out of the way.
    sep = '\n\n---\n\n' if uses_rules else '\n\n'
    n = len(chunks) - 1
    word = 'entry' if n == 1 else 'entries'
    out = preamble + sep + chunks[0] + '\n\n' + \
        f'<details>\n<summary>Show {n} older {word}</summary>\n\n' + \
        sep.join(chunks[1:]) + '\n\n</details>\n'
    if footer:
        out += '\n---\n\n' + footer + '\n'
    changed = out != text
    if write and changed:
        open(path, 'w', encoding='utf-8').write(out)
    return problems, changed


def markdown_logs():
    """Lists every DEVLOG.md in the repo."""
    found = []
    for dirpath, dirnames, files in os.walk(ROOT):
        # Skip hidden folders and node_modules, which holds other people's code.
        dirnames[:] = [d for d in dirnames if not d.startswith('.') and d != 'node_modules']
        if 'DEVLOG.md' in files:
            found.append(os.path.relpath(os.path.join(dirpath, 'DEVLOG.md'), ROOT))
    return sorted(found)


def main():
    """Runs the whole job on every page and every DEVLOG.md."""
    # "--check" means look but don't change anything.
    check = '--check' in sys.argv
    os.chdir(ROOT)
    problems, changed = [], []
    for page in PAGES:
        rep, did = process(page, write=not check)
        problems += rep
        if did:
            changed.append(page)
    for md in markdown_logs():
        rep, did = process_markdown(md, write=not check)
        problems += [f'{md}: {p}' for p in rep]
        if did:
            changed.append(md)
    # Say what was found. Ending with 1 tells other programs that a check
    # failed. 0 means all is well.
    for p in problems:
        print(('FAIL ' if check else 'fixed ') + p)
    if not check:
        print('rewrote: ' + (', '.join(changed) or 'nothing (already in house style)'))
    sys.exit(1 if check and problems else 0)


if __name__ == '__main__':
    main()
