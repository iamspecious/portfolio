#!/usr/bin/env python3
"""Checks that the whole portfolio fits together.

What it does: reads the page, the lists behind it and the README, and reports
anything missing, broken or out of step. It never changes a file.

Why it exists: one project is mentioned in many places. When you add or rename
one, it's easy to miss a spot. This finds it.

    python3 tools/audit.py              # the normal check
    python3 tools/audit.py --external   # also try every link to other websites

It ends with FAIL lines (fix these) and WARN lines (have a look).

The ten checks, in order:
  1. Every item in the list of work is complete and uses allowed tags
  2. The list and the page match
  3. Projects and case studies have proper dates and categories
  4. Digital Spec's messages all lead somewhere
  5. What each Digital Spec lane shows
  6. The search finds what it should
  7. Links and pictures on the page work
  8. The README lists every project
  9. The page isn't getting too big
 10. The dev logs are tidy

What it connects to: index.html, portfolio-index.json, lanes.json,
front-door-config.json, TAXONOMY.md (the allowed tags), README.md,
tools/search-lexicon.json, portfolio-search.js and tools/devlogs.py.

It needs Python 3.8 or later and one add-on, beautifulsoup4.
"""
import json
import os
import re
import sys
from collections import defaultdict

# The one add-on this script needs. It reads a web page and lets us ask for parts
# of it, such as "every project block".
from bs4 import BeautifulSoup

# Work from the main folder of the repo, wherever this is run from.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

# Every problem goes on one of these two lists, and they're printed at the end.
# A fail is something broken. A warning is something worth a look.
fails, warns = [], []


# Adds a fail. If we've already agreed to accept that problem (see
# KNOWN_EXCEPTIONS), it goes on the warnings list with the reason instead.
def fail(section, msg):
    for (sec, iid), why in KNOWN_EXCEPTIONS.items():
        if sec == section and msg.startswith(iid + ':'):
            warns.append((section, f'{msg}  [accepted: {why}]'))
            return
    fails.append((section, msg))


# Adds a warning: something worth a look, but not broken.
def warn(section, msg):
    warns.append((section, msg))


# Prints a title with lines round it, so the report is easy to scan.
def heading(t):
    print('\n' + '=' * 72 + '\n' + t + '\n' + '=' * 72)


# ─── Open the files ─────────────────────────────────────────────────────────────────
# Open every file the checks need. JSON is a plain text way of writing lists that
# code can read. "soup" is the page, ready to ask questions of.
index = json.load(open('portfolio-index.json'))
lanes = json.load(open('lanes.json'))
fd = json.load(open('front-door-config.json'))
taxonomy = open('TAXONOMY.md').read()
html = open('index.html').read()
soup = BeautifulSoup(html, 'html.parser')
readme = open('README.md').read()
lexicon_path = 'tools/search-lexicon.json'
lexicon = json.load(open(lexicon_path)) if os.path.exists(lexicon_path) else {}

# Two quick look-ups: each item by its id, and every id used on the page.
by_id = {i['id']: i for i in index}
html_ids = {el.get('id') for el in soup.find_all(id=True)}


# TAXONOMY.md lists the tags we're allowed to use. This reads them out of a table
# there, so the allowed tags are only written down in one place. It takes the
# words in backticks (`) from the first column.
def taxonomy_values(section_heading):
    m = re.search(r'^## .*' + re.escape(section_heading) + r'.*?$(.*?)(?=^## )',
                  taxonomy, re.S | re.M)
    if not m:
        return set()
    return set(re.findall(r'^\| `([a-z0-9-]+)` \|', m.group(1), re.M))


# The allowed tags, sorted by kind. Three of them sit in smaller tables inside
# section 5 of TAXONOMY.md, so those are read separately. The approved tools are
# all on one line.
VOCAB = {
    'type': taxonomy_values('Facet: `type`'),
    'domains': taxonomy_values('Facet: `domain`'),
    'evidence': taxonomy_values('Facet: `evidence`'),
    'status': taxonomy_values('Facet: `status`'),
    'stage': set(), 'level': set(), 'engagement': set(),
}
ctx = re.search(r'^## 5\..*?(?=^## 6\.)', taxonomy, re.S | re.M).group(0)
for sub in ('stage', 'level', 'engagement'):
    m = re.search(r'### `' + sub + r'`(.*?)(?=###|\Z)', ctx, re.S)
    VOCAB[sub] = set(re.findall(r'^\| `([a-z0-9-]+)` \|', m.group(1), re.M))
tools_line = re.search(r'Current approved values:\s*\n(.*?)\n', taxonomy).group(1)
VOCAB['tools'] = set(re.findall(r'`([a-z0-9-]+)`', tools_line))
# Tags that exist but mustn't be used: ones only suggested so far, and ones we've
# decided against.
PROPOSED_DOMAINS = set(re.findall(r'^\| `([a-z0-9-]+)` \| \*\(proposed', taxonomy, re.M))
DO_NOT_APPLY = {'security'}

# Problems we've looked at and accepted, each with the reason. They show as
# warnings, so they stay visible without failing the audit. When an item changes,
# take it off this list.
KNOWN_EXCEPTIONS = {
    ('anti-rule', 'denim-brand-turnaround'):
        'TAGGING-AUDIT.md crossover audit: eight work streams, each domain earned by a named section (s1–s7)',
    ('anti-rule', 'people-practice-playbook-vol-3'):
        'TAXONOMY §3 exception: openly licensed guidance whose subject is building with AI',
}

# ─── 1. The list of work ───
# Is every item in portfolio-index.json complete, and are all its tags allowed?
heading('1. Index schema + controlled vocabulary')
REQUIRED = ['id', 'title', 'type', 'domains', 'evidence', 'context', 'tools',
            'summary', 'anchor', 'relatedIds', 'status', 'dateStart', 'dateEnd']
seen = set()
date_re = re.compile(r'^\d{4}-(0[1-9]|1[0-2])$')
# Go through the items one at a time. In order, this checks: no id is used
# twice, nothing is missing, the type and status are allowed, there are the
# right number of tags, and every tag is on the allowed list.
for it in index:
    iid = it.get('id', '?')
    if iid in seen:
        fail('schema', f'{iid}: duplicate id')
    seen.add(iid)
    for k in REQUIRED:
        if k not in it:
            fail('schema', f'{iid}: missing field `{k}`')
    t = it.get('type')
    if t not in VOCAB['type']:
        fail('vocab', f'{iid}: type `{t}` not in TAXONOMY')
    st = it.get('status')
    if t in ('work', 'case-study') and st is not None:
        fail('schema', f'{iid}: status must be null for {t}')
    if t in ('project', 'document') and st not in VOCAB['status']:
        fail('vocab', f'{iid}: status `{st}` not in TAXONOMY')
    doms = it.get('domains', [])
    if not 1 <= len(doms) <= 3:
        (warn if t == 'case-study' else fail)(
            'schema', f'{iid}: {len(doms)} domains (TAXONOMY says 1–3)')
    for d in doms:
        if d in DO_NOT_APPLY:
            fail('vocab', f'{iid}: domain `{d}` is marked do-not-apply')
        elif d in PROPOSED_DOMAINS:
            fail('vocab', f'{iid}: domain `{d}` is proposed, not approved')
        elif d not in VOCAB['domains']:
            fail('vocab', f'{iid}: domain `{d}` not in TAXONOMY')
    ev = it.get('evidence', [])
    if not 1 <= len(ev) <= 4:
        warn('schema', f'{iid}: {len(ev)} evidence tags (TAXONOMY says 1–4)')
    for e in ev:
        if e not in VOCAB['evidence']:
            fail('vocab', f'{iid}: evidence `{e}` not in TAXONOMY')
    for tl in it.get('tools', []):
        if tl not in VOCAB['tools']:
            fail('vocab', f'{iid}: tool `{tl}` not in TAXONOMY §6')
    c = it.get('context') or {}
    for sub in ('stage', 'level', 'engagement'):
        if c.get(sub) not in VOCAB[sub]:
            fail('vocab', f'{iid}: context.{sub} `{c.get(sub)}` not in TAXONOMY')
    # One combination we don't allow: HR work tagged as building software too.
    # TAXONOMY.md section 3 has the rule.
    if 'people-hr' in doms and ({'ai-engineering', 'frontend-dev'} & set(doms)):
        fail('anti-rule', f'{iid}: people-hr co-tagged with a build domain')
    # Dates: written properly, in the right order, and matching the status.
    ds, de = it.get('dateStart'), it.get('dateEnd')
    if ds and not date_re.match(ds):
        fail('dates', f'{iid}: dateStart `{ds}` not YYYY-MM')
    if de and de != 'present' and not date_re.match(de):
        fail('dates', f'{iid}: dateEnd `{de}` not YYYY-MM or "present"')
    if ds and de and de != 'present' and de < ds:
        fail('dates', f'{iid}: dateEnd before dateStart')
    if st == 'complete' and de == 'present' and 'is intended alongside status complete' not in it.get('notes', ''):
        warn('dates', f'{iid}: status complete but dateEnd "present"')
    if st in ('in-progress', 'live') and de not in ('present', None) and t == 'project':
        warn('dates', f'{iid}: status {st} but dateEnd {de}')
    # Related items must exist. We also warn if A points to B but B doesn't
    # point back.
    for rid in it.get('relatedIds', []):
        if rid not in by_id:
            fail('relations', f'{iid}: relatedId `{rid}` does not exist')
        elif iid not in by_id[rid].get('relatedIds', []):
            warn('relations', f'{iid} -> {rid} is one-way')
    # Some items are forced into or out of a Digital Spec lane (a lane is one
    # kind of visitor). They need a written reason, and the lane must exist.
    if (it.get('audiencePin') or it.get('audienceExclude')) and not it.get('notes'):
        fail('overrides', f'{iid}: override set without a `notes` rationale')
    for lane in (it.get('audiencePin') or []) + (it.get('audienceExclude') or []):
        if lane not in lanes:
            fail('overrides', f'{iid}: override names unknown lane `{lane}`')
    if not it.get('summary'):
        fail('schema', f'{iid}: empty summary')
    kw = it.get('keywords', [])
    if not isinstance(kw, list) or not all(isinstance(k, str) and k.strip() for k in kw):
        fail('schema', f'{iid}: keywords must be a list of non-empty strings')

# Allowed tags that nothing uses. Not wrong, but the list may need a trim.
used_tools = {tl for it in index for tl in it.get('tools', [])}
for tl in sorted(VOCAB['tools'] - used_tools):
    warn('vocab', f'tool `{tl}` approved in TAXONOMY but used by no item')
used_domains = {d for it in index for d in it['domains']}
for d in sorted(VOCAB['domains'] - used_domains - DO_NOT_APPLY - PROPOSED_DOMAINS):
    warn('vocab', f'domain `{d}` approved but used by no item')
print(f'{len(index)} items; vocab: {len(VOCAB["domains"])} domains, '
      f'{len(VOCAB["evidence"])} evidence, {len(VOCAB["tools"])} tools')

# ─── 2. The list and the page match ───
# An anchor is a named spot on the page. Does every item in the list point to a
# real one? Then the other way round: is every block on the page in the list?
heading('2. Index <-> HTML anchors')
for it in index:
    a = it.get('anchor', '')
    if a.startswith('#'):
        if a[1:] not in html_ids:
            fail('anchors', f'{it["id"]}: anchor {a} not in index.html')
    else:
        if not os.path.exists(a.split('#')[0]):
            fail('anchors', f'{it["id"]}: file {a} does not exist')
        # Items that are separate pages also need a spot on the main page, or
        # their Digital Spec cards can't be clicked.
        pa = it.get('pageAnchor')
        if not pa:
            fail('anchors', f'{it["id"]}: standalone anchor without pageAnchor '
                            '(Digital Spec cards would be unclickable)')
        elif pa[1:] not in html_ids:
            fail('anchors', f'{it["id"]}: pageAnchor {pa} not in index.html')
    for lane, secs in (it.get('sectionsByLane') or {}).items():
        for s in secs:
            sub = f'{a[1:]}-s{s}'
            if sub not in html_ids:
                fail('anchors', f'{it["id"]}: sectionsByLane {lane} -> #{sub} missing')

# Now the other way round.
indexed_anchors = {it['anchor'].lstrip('#') for it in index} | \
                  {(it.get('pageAnchor') or '').lstrip('#') for it in index}
for el in soup.select('#projects .project, #case-studies .project, #work [id^="work-"]'):
    pid = el.get('id')
    if pid and pid not in indexed_anchors:
        fail('anchors', f'HTML #{pid} has no entry in portfolio-index.json')
for el in soup.select('#projects .project:not([id]), #case-studies .project:not([id])'):
    h = el.find(['h3', 'h4'])
    fail('anchors', f'HTML block "{h.get_text(strip=True) if h else "?"}" has no id')

# ─── 3. Projects and case studies ───
# Does every block have a proper date for sorting, and a category that has a
# filter button?
heading('3. Projects tab: blocks, dates, categories')
proj_pane = soup.find(id='projects')
filters = {b['data-filter'] for b in proj_pane.select('.project-filters .filter-btn')} - {'all'}
cat_count = defaultdict(int)
proj_rows = []
for blk in proj_pane.select('.project-block'):
    inner = blk.find(class_='project')
    pid = inner.get('id') if inner else None
    title = inner.find('h3').get_text(' ', strip=True) if inner and inner.find('h3') else '?'
    cats = (blk.get('data-category') or '').split()
    date = blk.get('data-date')
    proj_rows.append((pid, title, date, cats))
    if not date:
        fail('projects-tab', f'{pid}: no data-date (sorts as newest)')
    elif not re.match(r'^\d{4}-\d{2}-\d{2}$', date):
        fail('projects-tab', f'{pid}: data-date `{date}` not YYYY-MM-DD')
    if not cats:
        fail('projects-tab', f'{pid}: no data-category (filter JS will throw)')
    for c in cats:
        cat_count[c] += 1
        if c not in filters:
            fail('projects-tab', f'{pid}: category `{c}` has no filter button')
    # Compare the date on the page with the date in the list.
    it = next((i for i in index if i['anchor'] == '#' + (pid or '') or
               i.get('pageAnchor') == '#' + (pid or '')), None)
    if it and date and it.get('dateStart') and date[:7] != it['dateStart']:
        warn('projects-tab', f'{pid}: data-date {date} vs index dateStart {it["dateStart"]}')
for f in sorted(filters):
    if not cat_count[f]:
        fail('projects-tab', f'filter `{f}` matches no block')
print('filter counts:', dict(sorted(cat_count.items())))

# Case studies are sorted by the date the work ended.
for blk in soup.select('#case-studies .case-study-block'):
    inner = blk.find(class_='project')
    pid = inner.get('id') if inner else None
    date = blk.get('data-date')
    if not date:
        fail('case-studies-tab', f'{pid}: no data-date (sorts as newest)')
        continue
    it = next((i for i in index if i['anchor'] == '#' + (pid or '')), None)
    end = it and it.get('dateEnd')
    if end and end != 'present' and date[:7] != end:
        warn('case-studies-tab', f'{pid}: data-date {date} vs index dateEnd {end}')
for el in soup.select('#case-studies .project'):
    if not el.find_parent(class_='case-study-block'):
        fail('case-studies-tab', f'{el.get("id")}: not inside a .case-study-block (sort skips it)')

# ─── 4. Digital Spec's messages ───
# Follow every button, starting from the first message, to see which messages a
# visitor can reach. A message is called a node. Each button must lead somewhere
# real. "stack" is the list of messages still to visit.
heading('4. Digital Spec (front door) config')
nodes = fd['nodes']
if fd['startNode'] not in nodes:
    fail('front-door', f'startNode {fd["startNode"]} missing')
reachable, stack = set(), [fd['startNode'], 'contact']
lanes_used = set()
while stack:
    n = stack.pop()
    if n in reachable:
        continue
    reachable.add(n)
    for o in nodes[n]['options']:
        if 'target' in o:
            if o['target'] not in nodes:
                fail('front-door', f'node {n}: target `{o["target"]}` missing')
            else:
                stack.append(o['target'])
        if 'lane' in o:
            lanes_used.add(o['lane'])
            if o['lane'] not in lanes:
                fail('front-door', f'node {n}: lane `{o["lane"]}` not in lanes.json')
        if o.get('action') == 'find-project' and o.get('itemId') not in by_id:
            fail('front-door', f'node {n}: itemId `{o.get("itemId")}` not indexed')
        if o.get('action') == 'deeplink':
            if o['anchor'][1:] not in html_ids:
                fail('front-door', f'node {n}: deeplink {o["anchor"]} missing')
            if o.get('tab') and not soup.find(id=o['tab']):
                fail('front-door', f'node {n}: tab {o["tab"]} missing')
    # Two buttons on one message that go to the same place are probably a slip.
    targets = [(o.get('target'), o.get('lane'), o.get('anchor'), o.get('itemId'))
               for o in nodes[n]['options']]
    dupes = {t for t in targets if targets.count(t) > 1 and any(t)}
    for d in dupes:
        warn('front-door', f'node {n}: two options go to the same place {d}')
for n in nodes:
    if n not in reachable:
        warn('front-door', f'node `{n}` is unreachable')
real_lanes = {k for k in lanes if not k.startswith('_')}
for l in sorted(real_lanes - lanes_used):
    warn('front-door', f'lane `{l}` is defined but no node routes to it')
for l in sorted(real_lanes):
    if l not in fd.get('laneIntros', {}):
        warn('front-door', f'lane `{l}` has no laneIntro blurb')

# ─── 5. What each lane shows ───
# Works out which items each lane shows, and which are left out by a limit.
# A trap: this copies the rules in queryLane in front-door.js. If those change,
# change these too, or this report will be wrong.
heading('5. Digital Spec lane simulation')
ORDER = ['work', 'case-study', 'project', 'document']
gcaps = lanes.get('_bucketCaps', {})


# Makes a date sortable. Work that's still going counts as the newest.
def dkey(s):
    return '9999-99' if s == 'present' else (s or '0000-00')


# Picks one lane's items. Gives back two lists: shown and hidden.
def query_lane(lid):
    lane = lanes[lid]
    inc, boost = lane['include']['domains'], lane['boost']['evidence']
    caps = {t: lane.get('bucketCaps', {}).get(t, gcaps.get(t, 4)) for t in ORDER}
    # Keep items on the right subjects, unless they opt out of this lane.
    m = [i for i in index if any(d in inc for d in i['domains'])
         and lid not in (i.get('audienceExclude') or [])]
    buckets = defaultdict(list)
    # Put them in groups by type, noting if each is pinned (must always show) and
    # how many of the skills this lane cares about it has.
    for i in m:
        buckets[i['type']].append((lid in (i.get('audiencePin') or []),
                                   sum(e in boost for e in i['evidence']), i))
    shown, hidden = [], []
    for t in ORDER:
        # Pinned first, then most matching skills, then newest. Python sorts from
        # low to high, so the odd-looking chr(255 - ...) flips the date text to
        # make newer dates come first.
        b = sorted(buckets[t], key=lambda x: (not x[0], -x[1],
                                              ''.join(chr(255 - ord(c)) for c in dkey(x[2]['dateEnd']))))
        pinned = [x for x in b if x[0]]
        rest = [x for x in b if not x[0]]
        kept = pinned + rest[:max(0, caps[t] - len(pinned))]
        for x in b:
            (shown if x in kept else hidden).append(x[2])
    # A lane can also limit its cards overall.
    cap = lane.get('maxItems')
    if cap and len(shown) > cap:
        hidden = shown[cap:] + hidden
        shown = shown[:cap]
    return shown, hidden


# Print what each lane shows (+) and hides (-). Then warn about items that no
# lane ever shows.
in_some_lane = set()
for lid in sorted(real_lanes):
    shown, hidden = query_lane(lid)
    in_some_lane |= {i['id'] for i in shown}
    print(f'\n[{lid}] shows {len(shown)}' + (' (UNREACHABLE from dialogue)' if lid not in lanes_used else ''))
    for i in shown:
        print(f'   + {i["type"]:10} {i["id"]}')
    for i in hidden:
        print(f'   - {i["type"]:10} {i["id"]}  (capped)')
for it in index:
    if it['id'] not in in_some_lane:
        warn('lanes', f'{it["id"]} ({it["type"]}, {"/".join(it["domains"])}) '
                      'is not shown in any Digital Spec lane')

# ─── 6. Search ───
# tools/search-lexicon.json lists words that should find each item. This checks
# that they do. It reads the list of other words for our tags straight out of
# portfolio-search.js, so the two can't drift apart.
heading('6. Portfolio Search lexicon')
js = open('portfolio-search.js').read()
syn_block = re.search(r'TAG_SYNONYMS = \{(.*?)\};', js, re.S).group(1)
SYN = {k: re.findall(r"'([a-z0-9-]+)'", v)
       for k, v in re.findall(r"'([a-z0-9 -]+)':\s*\[([^\]]*)\]", syn_block)}
all_tags = VOCAB['domains'] | VOCAB['evidence'] | VOCAB['tools'] | VOCAB['type'] | \
           VOCAB['stage'] | VOCAB['level'] | VOCAB['engagement']
for k, vs in SYN.items():
    for v in vs:
        if v not in all_tags:
            fail('search', f'synonym `{k}` -> `{v}` is not a real tag')


def search_ids(q):
    """Searches the list by the same rules as portfolio-search.js.

    A word matches if something in the title, tags or summary starts with it.
    If the search changes there, change it here too.
    """
    words = q.lower().split()
    out = []
    for it in index:
        tags = ' '.join(it['domains'] + it['evidence'] + it['tools'] + it.get('keywords', []) + [it['type']] +
                        [it['context'][k] for k in ('stage', 'level', 'engagement')]).lower()
        hay = ' '.join([it['title'].lower(), it['summary'].lower(), tags])
        hit = 0
        for w in words:
            if re.search(r'(^|[^a-z0-9])' + re.escape(w), hay) or \
                    any(t in tags for t in SYN.get(w, [])):
                hit += 1
        if hit:
            out.append((hit == len(words), it['id']))
    return out


misses = 0
for iid, queries in lexicon.items():
    if iid.startswith('_'):
        continue
    if iid not in by_id:
        fail('search', f'lexicon names unknown id `{iid}`')
        continue
    for q in queries:
        res = search_ids(q)
        if not any(full and rid == iid for full, rid in res):
            misses += 1
            warn('search', f'"{q}" does not find {iid}')
for it in index:
    if it['type'] in ('project', 'document') and it['id'] not in lexicon:
        warn('search', f'{it["id"]}: no expected queries in {lexicon_path}')
print(f'{sum(len(v) for k, v in lexicon.items() if not k.startswith("_"))} expected queries, '
      f'{misses} miss')

# ─── 7. Links and pictures ───
# Does every link, picture, script and style on the main page point to something
# that exists? Pictures need a description ("alt") for people who can't see them.
# Links that open a new tab need "noopener", which stops the other site from
# controlling our page.
heading('7. Local links and assets')
for tag, attr in (('a', 'href'), ('img', 'src'), ('script', 'src'), ('link', 'href')):
    for el in soup.find_all(tag):
        v = el.get(attr)
        if not v or re.match(r'^(https?:|mailto:|tel:|#|javascript:|data:)', v):
            if v and v.startswith('#') and len(v) > 1 and v[1:] not in html_ids:
                fail('links', f'in-page link {v} has no target')
            continue
        path = v.split('#')[0].split('?')[0]
        if path.startswith('./'):
            path = path[2:]
        if path.endswith('/'):
            path += 'index.html' if os.path.exists(path + 'index.html') else 'README.md'
        if not os.path.exists(path) and not os.path.exists(path + '.html'):
            fail('links', f'<{tag} {attr}="{v}"> -> missing file')
for el in soup.find_all('img'):
    if not el.get('alt'):
        warn('a11y', f'<img src="{el.get("src")}"> has no alt text')
for el in soup.find_all('a', target='_blank'):
    if 'noopener' not in (el.get('rel') or []) and 'noreferrer' not in (el.get('rel') or []):
        warn('links', f'target=_blank without rel=noopener: {el.get("href")}')
# Every page needs a description and "og:" lines, which make the preview when
# someone shares a link. date-proposal is left out on purpose, because its title
# would spoil the surprise.
import glob
for page in sorted(glob.glob('*.html')):
    ps = BeautifulSoup(open(page).read(), 'html.parser')
    if not ps.find('meta', attrs={'name': 'description'}):
        warn('previews', f'{page}: no <meta name="description">')
    for prop in ('og:title', 'og:description', 'og:url'):
        if not ps.find('meta', attrs={'property': prop}):
            warn('previews', f'{page}: no {prop}')
    for a in ps.find_all('a', href=True):
        m = re.match(r'^index\.html#(.+)$', a['href'])
        if m and m.group(1) not in html_ids:
            fail('links', f'{page}: back link {a["href"]} has no target')
# Links to other websites are only counted, unless you add --external. Then each
# one is tried, which is slow.
ext = sorted({el['href'] for el in soup.find_all('a', href=True) if el['href'].startswith('http')})
print(f'{len(ext)} external links (not fetched; check manually or with --external)')
if '--external' in sys.argv:
    import urllib.request
    for u in ext:
        try:
            req = urllib.request.Request(u, method='HEAD', headers={'User-Agent': 'Mozilla/5.0'})
            code = urllib.request.urlopen(req, timeout=15).status
        except Exception as e:
            code = getattr(e, 'code', str(e)[:60])
        if code not in (200, 301, 302):
            warn('external', f'{u} -> {code}')

# ─── 8. The README ───
# Is every project and case study on the page also in README.md? The titles aren't
# always word for word the same, so we compare the words they share.
heading('8. README vs Projects tab')
STOP = {'a', 'an', 'the', 'of', 'for', 'and', 'to', 'in', 'on', 'with', 'into', 'that', 'by'}


# Splits a title into its words, leaving out small ones like "the".
def words(s):
    return {w for w in re.findall(r'[a-z0-9]+', s.lower()) if w not in STOP}


# Two titles count as the same if they share at least three quarters of the words
# in the shorter one.
def same(a, b):
    wa, wb = words(a), words(b)
    return bool(wa and wb) and len(wa & wb) / min(len(wa), len(wb)) >= 0.75


readme_rows = [t.strip() for t in
               re.findall(r'^\| \[?([^\]|]+?)\]?(?:\([^)]*\))? \|', readme, re.M)
               if t.strip() not in ('Project', 'Case Study', '---')]
page_titles = [t for _, t, _, _ in proj_rows] + \
              [h.get_text(' ', strip=True) for h in soup.select('#case-studies .project h3')]
for pid, title, date, cats in proj_rows:
    base = re.sub(r'\s*(In Progress|Live|Complete|Research.*|Sample|Internal Tool)$', '', title).strip()
    if 'consulting' in cats:
        continue  # README summarises consulting in prose
    if not any(same(base, r) for r in readme_rows):
        fail('readme', f'Projects tab item "{base}" ({pid}) is not in README')
for t in readme_rows:
    if not any(same(t, p) for p in page_titles):
        warn('readme', f'README row "{t}" matches nothing on the page')
cs_titles = [h.get_text(' ', strip=True) for h in soup.select('#case-studies .project h3')]
for t in cs_titles:
    t = re.sub(r'\s*Advisory$', '', t)
    if not any(same(t, r) for r in readme_rows):
        fail('readme', f'Case study "{t}" is not in README')
# The README says how many case studies there are, in words. Check it's right.
NUM = 'one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen ' \
      'sixteen seventeen eighteen nineteen twenty'.split()
m = re.search(r'^(\w+) case studies', readme, re.M | re.I)
if m and m.group(1).lower() != (NUM[len(cs_titles) - 1] if len(cs_titles) <= 20 else str(len(cs_titles))):
    fail('readme', f'README says "{m.group(1)} case studies"; page has {len(cs_titles)}')

# ─── 9. Page size ───
# Big pages are slow on phones. We set a limit for the two biggest files, so we
# notice as they grow. Sizes are measured squashed (gzip), because that's how
# GitHub Pages sends them.
heading('9. Page weight')
import gzip
BUDGET_KB = {'index.html': 160, 'portfolio-index.json': 25}
local = [el.get('href') or el.get('src') for el in soup.select('link[rel=stylesheet], script[src]')]
local = [u for u in local if not re.match(r'^https?:', u)]
total = 0
for f in ['index.html', 'portfolio-index.json', 'lanes.json', 'front-door-config.json'] + local:
    raw = open(f, 'rb').read()
    kb = len(gzip.compress(raw, 9)) / 1024
    total += kb
    print(f'  {f:32} {len(raw) / 1024:7.1f} KB raw {kb:6.1f} KB gzip')
    if f in BUDGET_KB and kb > BUDGET_KB[f]:
        warn('weight', f'{f} is {kb:.0f} KB gzip, over its {BUDGET_KB[f]} KB budget')
print(f'  {"total (own files)":32} {"":15} {total:6.1f} KB gzip')
# The only outside service the page may load from is our visitor counter.
ALLOWED_HOSTS = {'eu.i.posthog.com', 'eu-assets.i.posthog.com'}
for el in soup.select('link[rel=stylesheet][href^=http], script[src^=http]'):
    host = re.match(r'https?://([^/]+)', el.get('href') or el.get('src')).group(1)
    if host not in ALLOWED_HOSTS:
        warn('weight', f'third-party file on index.html from {host}')
# Two scripts need the same big file. They must share one download.
for js in ('front-door.js', 'portfolio-search.js'):
    src = open(js).read()
    if re.search(r"fetch\('portfolio-index\.json'\)", src) and 'portfolioIndexRequest' not in src:
        warn('weight', f'{js} fetches portfolio-index.json without the shared request')
n_el = len(soup.find_all(True))
print(f'  {n_el} elements in index.html')
if n_el > 6000:
    warn('weight', f'index.html has {n_el} elements; over 6000 slows tab switching on phones')

# ─── 10. Dev logs ───
# Are they tidy? This borrows the checks from tools/devlogs.py, without changing
# anything. Run that script to fix whatever is flagged here.
heading('10. Dev logs')
# This loads that file by its location, so it works from anywhere.
import importlib.util
_spec = importlib.util.spec_from_file_location('devlogs', os.path.join(ROOT, 'tools', 'devlogs.py'))
devlogs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(devlogs)
n_logs = 0
for page in devlogs.PAGES:
    problems, _ = devlogs.process(page, write=False)
    n_logs += open(page).read().count('class="devlog-toggle"')
    for p in problems:
        fail('devlogs', p + '  (run python3 tools/devlogs.py)')
for md in devlogs.markdown_logs():
    problems, _ = devlogs.process_markdown(md, write=False)
    n_logs += 1
    for p in problems:
        fail('devlogs', f'{md}: {p}  (run python3 tools/devlogs.py)')
print(f'{n_logs} dev logs checked (site pages and every DEVLOG.md)')

# ─── The report ───
# Print the totals, then every fail and warning. Ending with 1 tells other
# programs that something failed.
heading(f'RESULT: {len(fails)} FAIL, {len(warns)} WARN')
for label, rows in (('FAIL', fails), ('WARN', warns)):
    for sec, msg in sorted(rows):
        print(f'{label:4} [{sec}] {msg}')
sys.exit(1 if fails else 0)
