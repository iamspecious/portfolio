// smoke-test.js: tries out the main page the way a visitor would.
//
// What it does: opens the page in a real browser with no window, clicks through
// it, and reports anything that doesn't work. "Smoke test" means a quick check
// that nothing is on fire.
//
// Why it exists: tools/audit.py reads the files. This actually uses the page, so
// it catches things that look right but don't work.
//
// To run it, from the main folder, in two terminals (or add & to the first):
//
//     python3 -m http.server 8765
//     node tools/smoke-test.js
//
// The first line serves the page on your own computer. It needs Node and
// Playwright, a free tool that controls a browser. It takes over five minutes,
// because it opens a fresh page for nearly every check.
//
// What it checks: the page loads without errors, every Digital Spec answer leads
// to cards that work, the search finds every item, the filters and sorting work,
// shared links land in the right place, and it all fits on a phone.
//
// What it connects to: index.html and everything it loads, plus
// portfolio-index.json and front-door-config.json, to know what to expect.
//
// A known problem: it fails on a few consulting cards near the bottom of the
// Projects tab. The page works for visitors. HOUSE_RULE_PROGRESS.md, bug 8, has
// the details.

const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

// The address to test. You can give a different one when you run it.
const BASE = process.argv[2] || 'http://localhost:8765/';
const ROOT = path.join(__dirname, '..');
const index = JSON.parse(fs.readFileSync(path.join(ROOT, 'portfolio-index.json')));
const fd = JSON.parse(fs.readFileSync(path.join(ROOT, 'front-door-config.json')));

// Keep a list of what failed, and print each result as it happens.
const failures = [];
const fail = (m) => { failures.push(m); console.log('FAIL ' + m); };
const ok = (m) => console.log('ok   ' + m);

// Works out every way to reach a lane (a lane is one kind of visitor, with its own
// set of cards). It follows each button from the first message, noting the labels
// to press. "seen" stops it going round in circles.
function lanePaths() {
  const out = [];
  const walk = (nodeId, trail, seen) => {
    if (seen.has(nodeId)) return;
    seen = new Set(seen).add(nodeId);
    for (const o of fd.nodes[nodeId].options) {
      if (o.lane) out.push({ labels: [...trail, o.label], lane: o.lane });
      if (o.target) walk(o.target, [...trail, o.label], seen);
    }
  };
  walk(fd.startNode, [], new Set());
  return out;
}

// Opens the page as a brand new visitor and notes anything that goes wrong: errors
// in our scripts, and files of ours that are missing. "async" and "await" are used
// all through this file. They mean "wait for this to finish before going on".
async function freshPage(browser, opts = {}) {
  const ctx = await browser.newContext(opts);
  const page = await ctx.newPage();
  page.errors = [];
  page.on('pageerror', (e) => page.errors.push('pageerror: ' + e.message));
  // A missing file also shows up here, in the browser's own log. We skip those,
  // because the two checks below catch them and say which file it was.
  page.on('console', (m) => {
    if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) page.errors.push('console: ' + m.text());
  });
  page.on('requestfailed', (r) => {
    if (r.url().startsWith(BASE)) page.errors.push('requestfailed: ' + r.url());
  });
  page.on('response', (r) => {
    if (r.url().startsWith(BASE) && r.status() >= 400) page.errors.push(`HTTP ${r.status()}: ${r.url()}`);
  });
  // Block the visitor counter, so tests don't count as visits.
  await page.route(/posthog\.com/, (route) => route.abort());
  await page.goto(BASE, { waitUntil: 'networkidle' });
  return page;
}

// Checks that we landed on the right spot: it exists, its tab is open, and it's in
// the top part of the screen. If the page can't scroll any further down, lower on
// the screen is fine too. "evaluate" runs the code inside the page itself.
async function targetInView(page, sel) {
  return page.evaluate((s) => {
    const el = document.querySelector(s);
    if (!el) return 'missing';
    const pane = el.closest('.tab-pane');
    if (pane && !pane.classList.contains('active')) return 'tab not active';
    const r = el.getBoundingClientRect();
    if (r.height === 0 && r.width === 0) return 'hidden (zero size)';
    const atBottom = window.scrollY >= document.documentElement.scrollHeight - window.innerHeight - 2;
    if (r.top < -5 || (r.top > window.innerHeight * 0.6 && !atBottom)) return `not scrolled to (top=${Math.round(r.top)})`;
    return 'ok';
  }, sel);
}

// The tests start here.
(async () => {
  const browser = await chromium.launch();

  // ── 1. The page loads ──
  // Digital Spec opens by itself on a first visit, and the search bar appears.
  let page = await freshPage(browser);
  await page.waitForSelector('#fd-overlay:not(.fd-collapsed)', { timeout: 5000 })
    .then(() => ok('Digital Spec opens on first visit'))
    .catch(() => fail('Digital Spec overlay did not open'));
  await page.waitForSelector('.pfs-input', { timeout: 5000 })
    .then(() => ok('search bar rendered'))
    .catch(() => fail('search bar did not render'));

  // ── 2. Digital Spec ──
  // Press the buttons that lead to each lane and count its cards. Then open
  // every card, each on a fresh page, and check it lands in the right place. If
  // two routes lead to the same lane, its cards are only checked once. The short
  // waits let the panel finish moving.
  const laneSeen = new Set();
  for (const p of lanePaths()) {
    const key = p.labels.join(' > ');
    page = await freshPage(browser);
    await page.waitForSelector('.fd-option');
    for (const label of p.labels) {
      await page.locator('.fd-option:not([disabled])', { hasText: label }).first().click();
      await page.waitForTimeout(450);
    }
    await page.waitForTimeout(500);
    const cards = await page.$$eval('.fd-card', (cs) => cs.map((c) => ({
      title: c.querySelector('.fd-card-title').textContent,
      clickable: c.getAttribute('role') === 'button',
    })));
    if (!cards.length) { fail(`lane ${p.lane} via "${key}" shows no cards`); continue; }
    ok(`lane ${p.lane} via "${key}": ${cards.length} cards`);
    cards.filter((c) => !c.clickable).forEach((c) => fail(`lane ${p.lane}: card "${c.title}" not clickable`));
    if (laneSeen.has(p.lane)) continue;
    laneSeen.add(p.lane);
    for (let i = 0; i < cards.length; i++) {
      const pg = await freshPage(browser);
      await pg.waitForSelector('.fd-option');
      for (const label of p.labels) {
        await pg.locator('.fd-option:not([disabled])', { hasText: label }).first().click();
        await pg.waitForTimeout(450);
      }
      await pg.waitForTimeout(500);
      const item = index.find((x) => x.title === cards[i].title);
      await pg.locator('.fd-card').nth(i).click();
      await pg.waitForTimeout(1300);
      // Work out where the card should land. Some long items have a part chosen
      // for this lane.
      let sel = item.anchor.startsWith('#') ? item.anchor : item.pageAnchor;
      const secs = item.sectionsByLane && item.sectionsByLane[p.lane];
      if (secs && secs.length && item.anchor.startsWith('#')) sel = `${item.anchor}-s${secs[0]}`;
      const res = await targetInView(pg, sel);
      if (res !== 'ok') fail(`lane ${p.lane}: card "${cards[i].title}" -> ${sel}: ${res}`);
      pg.errors.forEach((e) => fail(`lane ${p.lane}: ${e}`));
      await pg.context().close();
    }
  }

  // ── 3. Search ──
  // Search for every item by its exact title. It should be in the first three
  // results, and picking it should land on it. "fd-state" set to "collapsed"
  // keeps Digital Spec closed so it isn't in the way.
  for (const item of index) {
    const pg = await freshPage(browser, { storageState: undefined });
    await pg.evaluate(() => sessionStorage.setItem('fd-state', 'collapsed'));
    await pg.reload({ waitUntil: 'networkidle' });
    await pg.fill('.pfs-input', item.title);
    await pg.waitForTimeout(250);
    const titles = await pg.$$eval('.pfs-result-title', (els) => els.map((e) => e.textContent));
    const pos = titles.indexOf(item.title);
    if (pos === -1) { fail(`search "${item.title}" does not list the item`); await pg.context().close(); continue; }
    if (pos > 2) fail(`search by exact title ranks "${item.title}" #${pos + 1}`);
    if (item.anchor.startsWith('#')) {
      await pg.locator('.pfs-result').nth(pos).click();
      await pg.waitForTimeout(1300);
      const res = await targetInView(pg, item.anchor);
      if (res !== 'ok') fail(`search -> ${item.id} (${item.anchor}): ${res}`);
    } else {
      // Some items are separate pages. Check that the page loads.
      const [resp] = await Promise.all([
        pg.waitForNavigation({ timeout: 5000 }).catch(() => null),
        pg.locator('.pfs-result').nth(pos).click(),
      ]);
      if (!resp || resp.status() >= 400) fail(`search -> ${item.id}: standalone ${item.anchor} did not load`);
    }
    pg.errors.forEach((e) => fail(`search ${item.id}: ${e}`));
    await pg.context().close();
  }
  ok(`search checked for ${index.length} items`);

  // ── 4. Filters and sorting ──
  // Each filter must show at least one project. Each sort button must put the
  // dates in the right order.
  page = await freshPage(browser);
  await page.evaluate(() => { sessionStorage.setItem('fd-state', 'collapsed'); });
  await page.reload({ waitUntil: 'networkidle' });
  await page.click('#projects-tab');
  await page.waitForTimeout(300);
  const filters = await page.$$eval('#projects .project-filters .filter-btn', (bs) => bs.map((b) => b.dataset.filter));
  for (const f of filters) {
    await page.click(`#projects .project-filters .filter-btn[data-filter="${f}"]`);
    const n = await page.$$eval('#projects .project-block', (bs) => bs.filter((b) => b.style.display !== 'none').length);
    if (!n) fail(`filter ${f} shows 0 blocks`); else ok(`filter ${f}: ${n} blocks`);
  }
  for (const [tab, block] of [['projects', 'project-block'], ['case-studies', 'case-study-block']]) {
    await page.click(`#${tab}-tab`);
    await page.waitForTimeout(200);
    for (const order of ['oldest', 'newest']) {
      await page.click(`#${tab} .project-sort .filter-btn[data-sort="${order}"]`);
      const dates = await page.$$eval(`#${tab} .section > .${block}`, (bs) => bs.map((b) => b.dataset.date || '9999'));
      const sorted = [...dates].sort();
      if (order === 'newest') sorted.reverse();
      if (dates.join() !== sorted.join()) fail(`${tab} sort ${order} out of order`); else ok(`${tab} sort ${order}`);
    }
  }
  page.errors.forEach((e) => fail('page: ' + e));

  // ── 5. Shared links ──
  // A link to one exact thing should open its tab, scroll to it, and not be
  // covered by Digital Spec. This tries one of each kind.
  const shareTargets = ['projects', 'proj-tarot-machine', 'proj-hr-webhook-integration-layer',
    'doc-voice-adaptation-showcase', 'work-phandroid-tech-writer', 'cs-denim-brand-turnaround-s5',
    'advisory-cross-border-eor'];
  for (const id of shareTargets) {
    const ctx = await browser.newContext();
    const pg = await ctx.newPage();
    await pg.route(/posthog\.com/, (r) => r.abort());
    await pg.goto(BASE + '#' + id, { waitUntil: 'networkidle' });
    await pg.waitForTimeout(1000);
    const covered = await pg.evaluate(() => {
      const o = document.getElementById('fd-overlay');
      return o && !o.classList.contains('fd-collapsed');
    });
    if (covered) fail(`shared link #${id}: Digital Spec covers the page`);
    const res = id === 'projects'
      ? await pg.evaluate(() => document.getElementById('projects').classList.contains('active') ? 'ok' : 'tab not active')
      : await targetInView(pg, '#' + id);
    if (res !== 'ok') fail(`shared link #${id}: ${res}`); else ok(`shared link #${id}`);
    await ctx.close();
  }

  // Picking a search result should change the address bar, so it can be shared.
  {
    const pg = await freshPage(browser);
    await pg.evaluate(() => sessionStorage.setItem('fd-state', 'collapsed'));
    await pg.reload({ waitUntil: 'networkidle' });
    await pg.fill('.pfs-input', 'tarot');
    await pg.waitForTimeout(250);
    await pg.locator('.pfs-result').first().click();
    await pg.waitForTimeout(1300);
    const hash = await pg.evaluate(() => location.hash);
    if (hash !== '#proj-tarot-machine') fail(`search result left address bar at "${hash}"`); else ok('search result updates the address bar');
    await pg.context().close();
  }

  // The arrow keys should move between the tabs, for people who don't use a mouse.
  {
    const pg = await freshPage(browser);
    await pg.evaluate(() => sessionStorage.setItem('fd-state', 'collapsed'));
    await pg.reload({ waitUntil: 'networkidle' });
    await pg.focus('#about-tab');
    await pg.keyboard.press('ArrowRight');
    await pg.waitForTimeout(200);
    const st = await pg.evaluate(() => ({
      focused: document.activeElement.id,
      selected: document.getElementById('work-tab').getAttribute('aria-selected'),
      pane: document.getElementById('work').classList.contains('active'),
    }));
    if (st.focused !== 'work-tab' || st.selected !== 'true' || !st.pane) fail('tab keyboard navigation: ' + JSON.stringify(st));
    else ok('tab keyboard navigation');
    await pg.context().close();
  }

  // ── 6. Phones ──
  // On a narrow screen, nothing should make the page scroll sideways.
  const phone = await freshPage(browser, { viewport: { width: 375, height: 740 } });
  await phone.waitForTimeout(800);
  const overflow = await phone.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  if (overflow > 1) fail(`phone width: page scrolls sideways by ${overflow}px`); else ok('phone width: no sideways scroll');
  // Save a picture of the phone view, to look at by eye.
  await phone.screenshot({ path: process.env.SHOT || '/tmp/phone.png' });

  await browser.close();
  // Ending with 1 tells other programs that something failed.
  console.log(`\n${failures.length} failure(s)`);
  process.exit(failures.length ? 1 : 0);
})();
