#!/usr/bin/env python3
"""Builds the web page for every playbook.

What it does: each playbook is written in a markdown file. Markdown is plain
text with simple marks, such as "## " in front of a heading. This script turns
each one into a finished web page called index.html, in the same folder.

Why it exists: so the words live in one place. Change the markdown, run this,
and the page matches. Never edit those index.html files by hand, because the
next run would wipe your change.

What it connects to:
- The markdown files in crisis-playbook/ and people-practice-playbook/.
- pandoc, a free program that turns markdown into HTML. HTML is the language
  web pages are written in. You need pandoc installed to run this.
- index.html in the main folder, where each playbook has a card that links to
  its page.

To run it, from the main folder:

    python3 tools/build-playbooks.py

To publish a new version of a playbook: find it in the PLAYBOOKS list below,
update its source, version and changelog_section, then run this.

What tripped us up: this used to be seven scripts, one in each playbook's
folder, and almost all of it was copied. Any change to the look had to be made
seven times. Now the shared part is written once, and only the differences are
listed for each playbook.
"""
import html
import os
import re
import subprocess
import sys

# The main folder of the repo. This file sits in tools/, so it's one level up.
# Working it out here means the script runs from any folder.
MAIN_FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Details that are the same on every page.
SITE_URL = 'https://iamspecious.github.io/portfolio/'
REPO_URL = 'https://github.com/iamspecious/portfolio'
CREDIT = 'Specious Coda-Bishop'
EMAIL = 'work.specious@gmail.com'

# The two licences. A licence says what other people may do with the work.
# Both allow sharing and changing it with credit. "SA" (share alike) adds that
# changed versions must stay open on the same terms.
SHARE_ALIKE_LICENCE = {
    'name': 'CC BY-SA 4.0',
    'url': 'https://creativecommons.org/licenses/by-sa/4.0/',
    'terms': 'Take it, change it and share it. Credit it and keep your version '
             'open on the same terms.',
}
CREDIT_ONLY_LICENCE = {
    'name': 'CC BY 4.0',
    'url': 'https://creativecommons.org/licenses/by/4.0/',
    'terms': 'Take it, adapt it and rebuild on it. Internal credit is fine '
             'and cost is never a blocker; full terms are in section 9.',
}

# Styles that only some pages need. A page gets one of these only if its name
# is in that playbook's "extra_styles" list. These are CSS, the language that
# sets how a page looks.
#
# small_headings: for headings one level below a sub-heading. Vol. 1 was the
# first to use them. Without a style, the browser drew them in its own plain
# look, which didn't match the page.
#
# diagrams: keeps drawings inside the page width, in the page's text colour.
# Only Vol. 2 has a drawing today. Vols. 3 to 6 were copied from it, so they
# carry the style too.
#
# callouts: a box with an orange edge, for text that must stand out. Vols. 5
# and 6 have no callouts today. Their old scripts kept the style so the volumes
# matched, so they still have it.
#
# code_and_checklists: grey boxes for text to copy, and neat tick-box lists.
#
# phone_code: slightly smaller text in those grey boxes on a phone.
#
# templates: the crisis playbook's blue-edged boxes, for messages to copy.
#
# history_line: small grey text for the "Version history" line at the bottom.
EXTRA_STYLES = {
    'small_headings': '''        .doc-body h4 {
            font-size: 0.95rem; font-weight: 700; color: #e6edf3;
            margin: 28px 0 10px; scroll-margin-top: 20px;
        }
''',
    'diagrams': '''        .doc-body img { display: block; max-width: 100%; height: auto; margin: 20px auto 24px; }
        .doc-body .diagram { margin: 20px 0 24px; color: #c9d1d9; }
        .doc-body .diagram svg { display: block; width: 100%; max-width: 680px; height: auto; margin: 0 auto; }
''',
    'callouts': '''        /* Callouts, such as the "help right now" box in Vol. 4. */
        .doc-body blockquote {
            background: #161b22; border: 1px solid #30363d; border-left: 4px solid #f0883e;
            border-radius: 0 6px 6px 0; padding: 14px 18px; margin: 10px 0 24px;
        }
        .doc-body blockquote p:last-child { margin-bottom: 0; }

''',
    'code_and_checklists': '''        .doc-body pre {
            background: #161b22; border: 1px solid #30363d; border-radius: 6px;
            padding: 14px 16px; margin: 10px 0 20px; overflow-x: auto;
            -webkit-overflow-scrolling: touch;
        }
        .doc-body pre code {
            font-family: 'Consolas', 'SFMono-Regular', Menlo, monospace;
            font-size: 0.82rem; line-height: 1.6; color: #e6edf3; white-space: pre;
        }
        .doc-body ul.task-list { list-style: none; padding-left: 4px; }
        .doc-body .task-list label { display: flex; gap: 10px; align-items: baseline; }
        .doc-body .task-list input {
            flex-shrink: 0; width: 15px; height: 15px; margin: 0; position: relative; top: 2px;
            accent-color: #b392f0; opacity: 1;
        }

''',
    'phone_code': '''            .doc-body pre code { font-size: 0.78rem; }
''',
    'templates': '''        /* Templates (section 4): a blockquote reads as a distinct,
           copy-pasteable block rather than a quotation. */
        .doc-body blockquote {
            background: #0f1318; border: 1px solid #30363d; border-left: 4px solid #388bfd;
            border-radius: 0 6px 6px 0; padding: 4px 20px; margin: 14px 0 24px;
        }
        .doc-body blockquote p { font-size: 0.88rem; }

''',
    'history_line': '''        .doc-footer .history { font-size: 0.82rem; color: #8b949e; margin-top: 18px; }
''',
}

# One block of settings for each playbook.
#
# folder: where it lives. Its page is made there too.
# source: the markdown file the page is made from.
# version: shown on the download button.
# title and description: shown by search engines and in link previews.
# label: the small line above the page's main heading.
# licence: one of the two licences above.
# changelog_section: the number of the section that lists past changes.
# header_links: extra links under the page's main heading.
# footer_links: the same links at the bottom, often with shorter names.
# history_links: extra links in the "Version history" line at the bottom. Each
#   has a file name, the words people click, and any words to show after it.
#   None leaves that line out. Only Vol. 1 does this. Reason unknown.
# table_width and column_width: the narrowest a table can get on a phone, in
#   pixels (screen dots). Past that it scrolls sideways. The crisis playbook
#   uses smaller numbers than the rest. Reason unknown.
# extra_styles: which of the styles above the page needs.
PLAYBOOKS = [
    {
        'folder': 'crisis-playbook',
        'source': 'crisis-playbook-v1.0.md',
        'version': '1.0',
        'title': 'Surviving Cancellation: A Crisis Playbook',
        'description': (
            'An openly licensed crisis communications and moderation kit for '
            'studios, open-source projects and community teams: a six-class '
            'incident taxonomy, a five-role command structure and eight response '
            'templates, with a printable one-page quick reference.'
        ),
        'label': 'Crisis Communications · Community & Incident Response',
        'licence': CREDIT_ONLY_LICENCE,
        'changelog_section': 9,
        'header_links': [
            ('', 'one-page.html', 'Printable one-page quick reference'),
        ],
        'footer_links': [
            ('', 'one-page.html', 'Printable one-page quick reference'),
        ],
        'history_links': [],
        'table_width': 480,
        'column_width': 140,
        'extra_styles': [
            'code_and_checklists',
            'phone_code',
            'templates',
            'history_line',
        ],
    },
    {
        'folder': 'people-practice-playbook',
        'source': 'people-practice-playbook-v0.2.md',
        'version': '0.2',
        'title': 'People Practice Playbook, Vol. 1: Job Architecture and Levelling',
        'description': (
            'An open, living playbook for anyone stuck on job levels at a 50 to 500 '
            'person company. It starts with working out which problem you actually '
            'have, and leans on research where it exists and says so where it '
            "doesn't."
        ),
        'label': 'People Practice · Job Architecture',
        'licence': SHARE_ALIKE_LICENCE,
        'changelog_section': 10,
        'header_links': [
            ('Next volume: ', 'vol-2/', 'Vol. 2: Onboarding New Hires'),
        ],
        'footer_links': [
            ('', 'vol-2/', 'Next volume'),
        ],
        'history_links': None,
        'table_width': 560,
        'column_width': 160,
        'extra_styles': [
            'small_headings',
        ],
    },
    {
        'folder': 'people-practice-playbook/vol-2',
        'source': 'people-practice-playbook-vol2-v0.1.1.md',
        'version': '0.1.1',
        'title': 'People Practice Playbook, Vol. 2: Onboarding New Hires',
        'description': (
            'An open, living playbook for building onboarding from offer accepted '
            'to six months in. It covers what the research says, where it runs out, '
            "and what I'd do, with templates you can copy."
        ),
        'label': 'People Practice · Onboarding',
        'licence': SHARE_ALIKE_LICENCE,
        'changelog_section': 12,
        'header_links': [
            ('Previous volume: ', '../', 'Vol. 1: Job Architecture and Levelling'),
        ],
        'footer_links': [
            ('', '../', 'Previous volume'),
        ],
        'history_links': [
            ('people-practice-playbook-vol2-v0.1.md',
             'the first full draft (v0.1) on GitHub', ', to compare'),
        ],
        'table_width': 560,
        'column_width': 160,
        'extra_styles': [
            'diagrams',
            'history_line',
        ],
    },
    {
        'folder': 'people-practice-playbook/vol-3',
        'source': 'people-practice-playbook-vol3-v0.1.1.md',
        'version': '0.1.1',
        'title': 'People Practice Playbook, Vol. 3: Building HR Tools with AI',
        'description': (
            'An open, living playbook for anyone being asked to approve, fund or '
            'build an HR tool with AI. It explains vibe coding versus AI-assisted '
            'engineering, what building really costs, and the guardrails to put in '
            'place if you go ahead anyway.'
        ),
        'label': 'People Practice · Building HR Tools with AI',
        'licence': SHARE_ALIKE_LICENCE,
        'changelog_section': 13,
        'header_links': [
            ('Previous volume: ', '../vol-2/', 'Vol. 2: Onboarding New Hires'),
        ],
        'footer_links': [
            ('', '../vol-2/', 'Previous volume'),
        ],
        'history_links': [],
        'table_width': 560,
        'column_width': 160,
        'extra_styles': [
            'diagrams',
            'code_and_checklists',
            'phone_code',
            'history_line',
        ],
    },
    {
        'folder': 'people-practice-playbook/vol-4',
        'source': 'people-practice-playbook-vol4-v0.3.1.md',
        'version': '0.3.1',
        'title': 'People Practice Playbook, Vol. 4: Safety Plans',
        'description': (
            'An open, living playbook on safety plans: what they are, why everyone '
            'should have one, what goes in one, and what HR should do when someone '
            'comes to them, scaled from no HR to multi-country, including around '
            'pregnancy, fertility and loss. Includes checked crisis and support '
            'services for Canada, the US, the UK, Ireland, Germany and Australia.'
        ),
        'label': 'People Practice · Safety Plans',
        'licence': SHARE_ALIKE_LICENCE,
        'changelog_section': 10,
        'header_links': [
            ('Previous volume: ', '../vol-3/', 'Vol. 3: Building HR Tools with AI'),
            ('Next volume: ', '../vol-5/', 'Vol. 5: Menstruation and Menopause at Work'),
        ],
        'footer_links': [
            ('', '../vol-3/', 'Previous volume'),
            ('', '../vol-5/', 'Next volume'),
        ],
        'history_links': [],
        'table_width': 560,
        'column_width': 160,
        'extra_styles': [
            'diagrams',
            'callouts',
            'code_and_checklists',
            'phone_code',
            'history_line',
        ],
    },
    {
        'folder': 'people-practice-playbook/vol-5',
        'source': 'people-practice-playbook-vol5-v0.1.1.md',
        'version': '0.1.1',
        'title': 'People Practice Playbook, Vol. 5: Menstruation and Menopause at Work',
        'description': (
            'An open, living playbook on supporting periods, perimenopause, '
            'menopause and related conditions at work. It covers what the evidence '
            'shows and where it runs out, the choices an organisation has to make, '
            'how to have the conversation, and how to make support work without '
            'anyone having to explain themselves.'
        ),
        'label': 'People Practice · Menstruation and Menopause at Work',
        'licence': SHARE_ALIKE_LICENCE,
        'changelog_section': 11,
        'header_links': [
            ('Previous volume: ', '../vol-4/', 'Vol. 4: Safety Plans'),
            ('Next volume: ', '../vol-6/', 'Vol. 6: Pregnancy, Pregnancy Loss and Fertility at Work'),
        ],
        'footer_links': [
            ('', '../vol-4/', 'Previous volume'),
            ('', '../vol-6/', 'Next volume'),
        ],
        'history_links': [],
        'table_width': 560,
        'column_width': 160,
        'extra_styles': [
            'diagrams',
            'callouts',
            'code_and_checklists',
            'phone_code',
            'history_line',
        ],
    },
    {
        'folder': 'people-practice-playbook/vol-6',
        'source': 'people-practice-playbook-vol6-v0.1.1.md',
        'version': '0.1.1',
        'title': 'People Practice Playbook, Vol. 6: Pregnancy, Pregnancy Loss and Fertility at Work',
        'description': (
            'An open, living playbook on supporting fertility treatment, pregnancy '
            'and every way a pregnancy can end at work. It covers what the evidence '
            'shows and where it runs out, the choices an organisation has to make, '
            'how to have the conversation, and how to make support work without '
            'anyone having to explain themselves or be judged for how they feel.'
        ),
        'label': 'People Practice · Pregnancy, Pregnancy Loss and Fertility at Work',
        'licence': SHARE_ALIKE_LICENCE,
        'changelog_section': 11,
        'header_links': [
            ('Previous volume: ', '../vol-5/', 'Vol. 5: Menstruation and Menopause at Work'),
        ],
        'footer_links': [
            ('', '../vol-5/', 'Previous volume'),
        ],
        'history_links': [],
        'table_width': 560,
        'column_width': 160,
        'extra_styles': [
            'diagrams',
            'callouts',
            'code_and_checklists',
            'phone_code',
            'history_line',
        ],
    },
]


def markdown_to_html(markdown):
    """Hands markdown to pandoc and gives back HTML.

    "gfm" is GitHub's kind of markdown, which allows tables and tick boxes.
    "-smart" stops pandoc swapping plain quote marks for curly ones, so the
    text stays exactly as written. "--wrap=none" stops it adding line breaks.
    If pandoc reports a problem, check=True stops this script too.
    """
    result = subprocess.run(
        ['pandoc', '-f', 'gfm-smart', '-t', 'html5', '--wrap=none'],
        input=markdown, capture_output=True, text=True, check=True,
    )
    return result.stdout


def remove_tags(text):
    """Takes the HTML tags out of some text and leaves the words.

    A tag is a mark such as <strong>. The odd-looking pattern means "a <, then
    anything up to the next >". html.unescape turns codes such as &amp; back
    into the character they stand for, here &.
    """
    return html.unescape(re.sub(r'<[^>]+>', '', text))


def make_anchor_name(text):
    """Turns a heading into a name that works in a link.

    For example, "What's in one?" becomes "whats-in-one". Apostrophes go, and
    anything else that isn't a letter or number becomes a dash.
    """
    text = remove_tags(text).lower()
    text = re.sub(r"[’']", '', text)
    return re.sub(r'[^a-z0-9]+', '-', text).strip('-')


def add_heading_links(body):
    """Gives every heading its own link, and collects the contents list.

    An anchor is a named spot on a page that a link can jump to. Section 3 gets
    "section-3". A sub-heading inside it gets "section-3-" and its own name.
    Why: people link to these. A sub-heading's link stays the same even if
    other sections gain headings.

    Gives back three things: the changed page body, the contents list, and
    every anchor name in order.
    """
    contents = []
    anchors = []
    section_number = None

    # This inner function handles one heading. re.sub, below, runs it on each
    # heading in turn and swaps in what it gives back. "nonlocal" lets it
    # remember which section we're in from one heading to the next.
    def link_one_heading(match):
        nonlocal section_number
        level = match.group(1)
        words = match.group(3)

        # Level 2 headings start a section and look like "3. What to do".
        # We split the number from the title, because the contents list shows
        # them separately.
        if level == '2':
            number_and_title = re.match(r'(\d+)\.\s*(.*)', remove_tags(words))
            section_number = number_and_title.group(1)
            title = number_and_title.group(2)
            anchor = 'section-' + section_number
            contents.append((anchor, section_number, title))
        else:
            anchor = 'section-' + section_number + '-' + make_anchor_name(words)

        # Two headings can have the same words. A link can only go to one
        # place, so the second one gets "-2" on the end, the third "-3".
        first_choice = anchor
        copy_number = 2
        while anchor in anchors:
            anchor = f'{first_choice}-{copy_number}'
            copy_number += 1
        anchors.append(anchor)

        # The "#" appears when you point at a heading, so you can copy its link.
        return (f'<h{level} id="{anchor}">{words}'
                f'<a class="anchor" href="#{anchor}" aria-label="Link to this section">#</a>'
                f'</h{level}>')

    # The pattern finds level 2 and level 3 headings, whether or not pandoc
    # already gave them a name.
    body = re.sub(r'<h([23])( id="[^"]*")?>(.*?)</h\1>', link_one_heading, body)
    return body, contents, anchors


def place_diagrams(body, folder):
    """Puts each diagram's drawing straight into the page.

    The diagrams are SVG files, which are drawings written as text.
    What tripped us up: they're drawn in "whatever colour the text is". As a
    normal picture that means black, which disappears on our dark page. Inside
    the page itself, they pick up the page's light text colour.
    """
    # Swaps one picture for its drawing. re.sub, below, calls this once for each picture it finds.
    def place_one_diagram(match):
        file_name = html.unescape(match.group(1))
        spoken_description = match.group(2)
        path = os.path.join(MAIN_FOLDER, folder, file_name)
        drawing = open(path, encoding='utf-8').read().strip()

        # The first line of an SVG file says what kind of file it is. It isn't
        # allowed in the middle of a page, so it goes.
        drawing = re.sub(r'<\?xml[^>]*>\s*', '', drawing)

        # The names "t" and "d" inside the file are too short to be safe on a
        # big page, so we add the file's name to them. Screen readers, which
        # read pages aloud, use these to describe the drawing.
        name = re.sub(r'[^a-z0-9]+', '-', os.path.splitext(file_name)[0].lower())
        drawing = drawing.replace('id="t"', f'id="{name}-title"')
        drawing = drawing.replace('id="d"', f'id="{name}-desc"')
        drawing = drawing.replace(
            'aria-labelledby="t d"',
            f'aria-label="{spoken_description}" aria-describedby="{name}-desc"', 1)
        return f'<figure class="diagram">{drawing}</figure>'

    return re.sub(r'<p><img src="([^"]+\.svg)" alt="([^"]*)" /></p>',
                  place_one_diagram, body)


def make_links(links):
    """Turns a list of links from the settings into HTML, with dots between.

    Each link has three parts: any words to show before it, the address it
    goes to, and the words people click.
    """
    return ''.join(f' · {before}<a href="{address}">{html.escape(words)}</a>'
                   for before, address, words in links)


def build_page(playbook):
    """Makes one playbook's page and saves it as index.html in its folder."""
    folder = playbook['folder']
    licence = playbook['licence']
    source_path = os.path.join(MAIN_FOLDER, folder, playbook['source'])
    lines = open(source_path, encoding='utf-8').read().split('\n')

    # Split the markdown in two. The first line is the title. The next line
    # with words on it is the byline (who wrote it, and when). Both go in the
    # page header. Everything from the first "## " heading on is the body.
    body_start = 0
    while not lines[body_start].startswith('## '):
        body_start += 1
    heading = lines[0].lstrip('# ').strip()
    byline = ''
    for line in lines[1:body_start]:
        if line.strip():
            byline = line
            break

    # The byline can hold a link, so it goes through pandoc too. Pandoc wraps
    # it in paragraph tags. The template has its own, so we take those off.
    byline = markdown_to_html(byline).strip()
    byline = byline.removeprefix('<p>').removesuffix('</p>')

    body = markdown_to_html('\n'.join(lines[body_start:]))
    body, contents, anchors = add_heading_links(body)
    body = place_diagrams(body, folder)

    # Pandoc makes tick boxes that visitors could click. Their ticks wouldn't
    # be saved, so we switch the boxes off and show them as part of the text.
    body = body.replace('<input type="checkbox" />', '<input type="checkbox" disabled="" />')

    # Wide tables don't fit on a phone. We put each one in a box that scrolls
    # sideways, so the columns stay readable. "tabindex" lets people scroll it
    # with a keyboard, and "aria-label" tells screen readers what it is.
    body = body.replace('<table>', '<div class="table-wrap" role="region" tabindex="0" '
                        'aria-label="Table, scrolls sideways"><table>')
    body = body.replace('</table>', '</table></div>')

    # The contents list. ":02d" writes 3 as 03, so the numbers line up.
    contents_lines = []
    for anchor, number, title in contents:
        contents_lines.append(
            f'            <li><a href="#{anchor}"><span class="toc-num">{int(number):02d}</span>'
            f'{html.escape(title)}</a></li>')

    # Find the changelog to link to. It's usually a sub-heading, so we look for
    # that first. If there isn't one, we link to the top of its section.
    section = playbook['changelog_section']
    changelog = f'section-{section}'
    for anchor in anchors:
        if anchor.startswith(f'section-{section}-changelog'):
            changelog = anchor
            break

    # The way back to the main site: one "../" for each folder we're inside.
    # It lands on this playbook's own card, whose name comes from the folder.
    # What tripped us up: this was typed by hand in each copied script, so a
    # new volume could easily send people back to the wrong card.
    main_page = '../' * (folder.count('/') + 1) + 'index.html'
    card_link = main_page + '#doc-' + folder.replace('/', '-')

    # The "Version history" line at the bottom, for playbooks that have one.
    history = ''
    if playbook['history_links'] is not None:
        repo_folder = f'{REPO_URL}/blob/main/{folder}/'
        history = (f'        <p class="history">Version history: '
                   f'<a href="#{changelog}">changelog in section {section}</a> · '
                   f'<a href="{repo_folder}DEVLOG.md">dev log on GitHub</a>')
        for file_name, words, words_after in playbook['history_links']:
            history += f' · <a href="{repo_folder}{file_name}">{words}</a>{words_after}'
        history += '</p>\n'

    # Everything that fills a gap in the template. html.escape makes characters
    # such as & and < safe to show, because HTML gives them special meanings.
    gaps = {
        'title': html.escape(playbook['title']),
        'description': html.escape(playbook['description']),
        'page_url': SITE_URL + folder + '/',
        'label': html.escape(playbook['label']) + ' · ' + licence['name'],
        'heading': html.escape(heading),
        'byline': byline,
        'version': playbook['version'],
        'source': playbook['source'],
        'licence_url': licence['url'],
        'licence_line': (f'<a href="{licence["url"]}">{licence["name"]}</a>. '
                         f'Credit: {CREDIT}. {licence["terms"]}'),
        'credit': CREDIT,
        'repo_url': REPO_URL,
        'email': EMAIL,
        'changelog': changelog,
        'changelog_section': str(section),
        'header_links': make_links(playbook['header_links']),
        'footer_links': make_links(playbook['footer_links']),
        'history': history,
        'card_link': card_link,
        'table_width': str(playbook['table_width']),
        'column_width': str(playbook['column_width']),
        'contents': '\n'.join(contents_lines),
    }
    # A style the page doesn't need becomes nothing, so its gap just closes.
    for name, style in EXTRA_STYLES.items():
        gaps[name] = style if name in playbook['extra_styles'] else ''

    # Fill the gaps. The body goes in last, so nothing in the playbook's own
    # words can be mistaken for a gap.
    page = TEMPLATE
    for name, value in gaps.items():
        page = page.replace('[[' + name + ']]', value)
    page = page.replace('[[body]]', body)

    page_path = os.path.join(MAIN_FOLDER, folder, 'index.html')
    open(page_path, 'w', encoding='utf-8').write(page)

    # House style: no em dashes (the long dash) in the playbooks. The page is
    # already saved here, so you can open it and find the dash.
    if '—' in page:
        sys.exit(f'Em dash found in {folder}/index.html. Remove it before publishing.')
    print(f'Built {folder}/index.html: {len(contents)} sections, {len(anchors)} anchors')


# The page every playbook shares. Anything in [[double brackets]] is a gap that
# build_page fills in. The part between <style> tags is CSS and sets the look.
# The rest is the page itself: header, licence box, contents, body, footer.
#
# Notes about this page go here and not inside it, because anything inside is
# copied into all seven pages.
TEMPLATE = '''<!DOCTYPE html>
<html lang="en-GB">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>[[title]] · Specious Coda-Bishop</title>
    <meta name="description" content="[[description]]">
    <meta property="og:type" content="article">
    <meta property="og:site_name" content="Specious Coda Bishop, Portfolio">
    <meta property="og:title" content="[[title]]">
    <meta property="og:description" content="[[description]]">
    <meta property="og:url" content="[[page_url]]">
    <meta name="twitter:card" content="summary">
    <link rel="license" href="[[licence_url]]">
    <!-- Built from [[source]] by tools/build-playbooks.py. Edit the markdown, then rebuild. -->
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        html { scroll-behavior: smooth; }
        body {
            background: #0d1117;
            color: #c9d1d9;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.7;
            font-size: 15px;
        }
        a { color: #b392f0; }
        a:hover { color: #d2b3ff; }
        .doc-container { max-width: 860px; margin: 0 auto; padding: 40px 24px 80px; }

        .back-link {
            color: #b392f0; text-decoration: none; font-size: 0.82rem;
            display: inline-flex; align-items: center; gap: 6px; margin-bottom: 40px;
        }

        .doc-header { border-bottom: 2px solid #30363d; padding-bottom: 28px; margin-bottom: 28px; }
        .doc-label {
            font-size: 0.65rem; font-weight: 700; text-transform: uppercase;
            letter-spacing: 0.12em; color: #b392f0; margin-bottom: 10px; display: block;
        }
        .doc-title { font-size: 1.75rem; font-weight: 700; color: #e6edf3; line-height: 1.3; margin-bottom: 6px; }
        .doc-subtitle { font-size: 0.92rem; color: #8b949e; margin-bottom: 4px; }
        .doc-version { font-size: 0.82rem; color: #8b949e; }
        .doc-version a { text-decoration: none; }

        .licence-box {
            background: #161b22; border: 1px solid #30363d; border-left: 4px solid #b392f0;
            border-radius: 0 6px 6px 0; padding: 18px 22px; margin-bottom: 32px;
        }
        .licence-box .note-label {
            font-size: 0.63rem; font-weight: 700; text-transform: uppercase;
            letter-spacing: 0.1em; color: #b392f0; margin-bottom: 8px; display: block;
        }
        .licence-box p { font-size: 0.88rem; line-height: 1.7; margin-bottom: 10px; }
        .licence-box p:last-child { margin-bottom: 0; }
        .download {
            display: inline-block; background: #6e40c9; color: #fff; font-weight: 700;
            font-size: 0.82rem; text-decoration: none; padding: 8px 14px; border-radius: 5px;
        }
        .download:hover { background: #8957e5; color: #fff; }

        .toc {
            background: #161b22; border: 1px solid #30363d; border-radius: 6px;
            padding: 20px 24px; margin-bottom: 52px;
        }
        .toc-label {
            font-size: 0.63rem; font-weight: 700; text-transform: uppercase;
            letter-spacing: 0.1em; color: #8b949e; margin-bottom: 12px; display: block;
        }
        .toc ol { list-style: none; }
        .toc li { border-bottom: 1px solid #21262d; }
        .toc li:last-child { border-bottom: none; }
        .toc a { display: flex; gap: 14px; padding: 8px 0; color: #e6edf3; text-decoration: none; font-size: 0.9rem; }
        .toc a:hover { color: #b392f0; }
        .toc-num { font-family: 'Consolas', monospace; color: #b392f0; font-weight: 700; flex-shrink: 0; }

        .doc-body h2 {
            font-size: 1.2rem; font-weight: 700; color: #e6edf3; line-height: 1.35;
            border-bottom: 2px solid #30363d; padding-bottom: 10px;
            margin: 64px 0 20px; scroll-margin-top: 20px;
        }
        .doc-body h2:first-child { margin-top: 0; }
        .doc-body h3 {
            font-size: 0.82rem; font-weight: 700; color: #b392f0; text-transform: uppercase;
            letter-spacing: 0.08em; margin: 36px 0 14px; scroll-margin-top: 20px;
        }
[[small_headings]]        .doc-body .anchor {
            margin-left: 8px; color: #484f58; text-decoration: none; font-weight: 400;
            opacity: 0; transition: opacity 0.15s;
        }
        .doc-body h2:hover .anchor, .doc-body h3:hover .anchor,
        .doc-body .anchor:focus { opacity: 1; }
        .doc-body p, .doc-body li { font-size: 0.92rem; color: #c9d1d9; line-height: 1.75; }
        .doc-body p { margin-bottom: 14px; }
        .doc-body ul, .doc-body ol { padding-left: 22px; margin: 10px 0 20px; }
        .doc-body li { margin-bottom: 8px; padding-left: 4px; }
        .doc-body strong { color: #e6edf3; }
        .doc-body em { color: #8b949e; }
        .doc-body a { overflow-wrap: anywhere; }
[[diagrams]]
[[callouts]][[code_and_checklists]][[templates]]        .table-wrap {
            overflow-x: auto; -webkit-overflow-scrolling: touch;
            margin: 14px 0 24px; border: 1px solid #30363d; border-radius: 6px;
        }
        .table-wrap:focus { outline: 2px solid #b392f0; outline-offset: 2px; }
        .table-wrap table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
        .table-wrap th {
            background: #161b22; color: #e6edf3; font-weight: 700; font-size: 0.72rem;
            text-transform: uppercase; letter-spacing: 0.06em; padding: 10px 14px;
            text-align: left; border-bottom: 1px solid #30363d; vertical-align: bottom;
        }
        .table-wrap td {
            padding: 10px 14px; border-bottom: 1px solid #21262d; color: #c9d1d9;
            vertical-align: top; line-height: 1.6;
        }
        .table-wrap tr:last-child td { border-bottom: none; }
        .table-wrap tbody tr:nth-child(even) td { background: #0f1318; }
        .table-wrap td a { overflow-wrap: normal; }

        .doc-footer {
            border-top: 1px solid #30363d; margin-top: 64px; padding-top: 28px;
        }
        .doc-footer .links { font-size: 0.82rem; color: #8b949e; margin-top: 18px; }
        .doc-footer .links a { text-decoration: none; }
[[history_line]]
        @media (max-width: 600px) {
            .doc-container { padding: 28px 16px 64px; }
            .doc-title { font-size: 1.35rem; }
            /* Columns keep a readable width; the wrapper scrolls instead. */
            .table-wrap table { min-width: [[table_width]]px; }
            .table-wrap th, .table-wrap td { min-width: [[column_width]]px; }
            .doc-body .anchor { opacity: 1; }
[[phone_code]]        }
    </style>
</head>
<body>
<div class="doc-container">
    <a class="back-link" href="[[card_link]]">&larr; Back to Portfolio</a>

    <header class="doc-header">
        <span class="doc-label">[[label]]</span>
        <h1 class="doc-title">[[heading]]</h1>
        <p class="doc-subtitle">[[byline]]</p>
        <p class="doc-version"><a href="#[[changelog]]">Changelog and version history</a> in section [[changelog_section]][[header_links]]</p>
    </header>

    <div class="licence-box">
        <span class="note-label">Licence</span>
        <p>[[licence_line]]</p>
        <p><a class="download" href="[[source]]" download>Download the markdown (v[[version]])</a></p>
    </div>

    <nav class="toc" aria-label="Contents">
        <span class="toc-label">Contents</span>
        <ol>
[[contents]]
        </ol>
    </nav>

    <main class="doc-body">
[[body]]
    </main>

    <footer class="doc-footer">
        <div class="licence-box">
            <span class="note-label">Licence</span>
            <p>[[licence_line]]</p>
            <p><a class="download" href="[[source]]" download>Download the markdown (v[[version]])</a></p>
        </div>
[[history]]        <p class="links">[[credit]] · <a href="[[repo_url]]">Suggest a correction on GitHub</a> · <a href="mailto:[[email]]">[[email]]</a>[[footer_links]] · <a href="[[card_link]]">Back to portfolio</a></p>
    </footer>
</div>
</body>
</html>
'''

# Start here: build every page, one after another.
for playbook in PLAYBOOKS:
    build_page(playbook)
