// portfolio-search.js: the search bar near the top of the page.
//
// What it does: as you type, it lists the matching work under the bar. Pick a
// result and it takes you to that spot on the page.
//
// Why it exists: there's too much here to scroll through, and many visitors
// already know the word they're looking for.
//
// How it finds things: it's plain word matching. A word you type matches if some
// word in an item's title, tags or summary starts with it. There's no AI, and it
// doesn't guess at spelling mistakes. It all happens in the visitor's browser,
// so nothing they type is sent anywhere.
//
// What it connects to:
// - portfolio-index.json is the list of all the work, with tags on each item.
//   Digital Spec (front-door.js) uses the same list.
// - index.html has an empty box called pfs-root, where the bar goes.
// - portfolio-search.css sets how it looks.
// - TAXONOMY.md explains the tags.
// - tools/audit.py reads the TAG_SYNONYMS list below, straight from this file.
//
// If this file breaks or is removed, the rest of the page still works. There's
// just no search bar.
//
// "pfs" at the start of a name is short for portfolio search.
//
// Everything sits inside one wrapper function that runs straight away. It keeps
// the names used here from clashing with names in the site's other scripts.
(function () {
    // Asks the browser to be strict, so some common mistakes stop with an error
    // instead of being quietly ignored.
    'use strict';

    // The friendly name for each type of work, and the usual order of the groups
    // in the results.
    var TYPE_LABELS = {
        work: 'Work',
        'case-study': 'Case Study',
        project: 'Project',
        document: 'Document'
    };
    var GROUP_ORDER = ['project', 'document', 'case-study', 'work'];
    // How long to wait after the last key press before searching, in
    // thousandths of a second. Without a wait, we'd search on every letter.
    var DEBOUNCE_MS = 120;

    // Other words people use for our tags. Someone may type a short form that
    // never appears in our titles or summaries, so each line here says which tags
    // that word should also match. The normal word matching still runs as well.
    // Keep examples out of this comment: tools/audit.py reads this part as text
    // and could mistake them for real entries.
    var TAG_SYNONYMS = {
        'doc': ['technical-writing'],
        'docs': ['technical-writing'],
        'documentation': ['technical-writing'],
        'ai': ['ai-engineering'],
        'hr': ['people-hr'],
        'frontend': ['frontend-dev'],
        'dev': ['frontend-dev', 'ai-engineering'],
        'pm': ['project-management'],
        'cs': ['customer-support'],
        'csm': ['customer-support', 'support-ops'],
        'mod': ['community'],
        'mods': ['community'],
        'moderator': ['community'],
        'moderators': ['community'],
        'postgres': ['sql'],
        'postgresql': ['sql'],
        'database': ['sql'],
        'databases': ['sql'],
        'db': ['sql']
    };

    // What the file needs to remember while it runs: the prepared items, the
    // parts of the search bar, the results on show, which one is picked out with
    // the arrow keys (-1 means none), whether the list is open, what was last
    // searched for, and the waiting timer.
    var searchableItems = [];
    var wrapper, input, panel;
    var resultEls = [];
    var activeIndex = -1;
    var panelOpen = false;
    var lastQuery = '';
    var debounceTimer = null;

    // Ask for the list of work. Digital Spec needs the same file. Whichever
    // script runs first asks for it and leaves the request where the other can
    // find it, so it only downloads once per visit.
    window.portfolioIndexRequest = window.portfolioIndexRequest ||
        fetch('portfolio-index.json').then(function (r) { return r.json(); });

    // When it arrives, prepare every item and build the bar. If it doesn't, leave
    // a note in the browser's console (a log for developers) and show no bar.
    window.portfolioIndexRequest
        .then(function (data) {
            searchableItems = data.map(buildSearchable);
            boot();
        })
        .catch(function (err) {
            if (typeof console !== 'undefined') {
                console.warn('[portfolio-search] failed to load index:', err);
            }
        });

    // ─── Prepare the items ─────────────────────────────────────────────────────
    // Gets one item ready for searching. It joins all its tags into one line of
    // text, and makes everything lower case so capitals don't matter.
    // "keywords" are extra search words, such as tools named on the card. They
    // count like tags here, but Digital Spec doesn't use them to choose cards.
    // TAXONOMY.md section 13 has more.
    function buildSearchable(item) {
        var tags = []
            .concat(item.domains || [])
            .concat(item.evidence || [])
            .concat(item.tools || [])
            .concat(item.keywords || [])
            .concat([item.type])
            .concat(item.context ? [item.context.stage, item.context.level, item.context.engagement] : [])
            .join(' ')
            .toLowerCase();

        var titleLc = (item.title || '').toLowerCase();
        var summaryLc = (item.summary || '').toLowerCase();

        return {
            item: item,
            titleLc: titleLc,
            summaryLc: summaryLc,
            tagsLc: tags
        };
    }

    // ─── Build the search bar ───────────────────────────
    // Builds the search bar and says what happens when it's used. If the page has
    // no box for it, stop.
    function boot() {
        var root = document.getElementById('pfs-root');
        if (!root) return;

        wrapper = document.createElement('div');
        wrapper.className = 'pfs-search';
        wrapper.setAttribute('role', 'search');

        var inputWrap = document.createElement('div');
        inputWrap.className = 'pfs-input-wrap';

        // The box you type in. The "aria" labels and "role" are for screen
        // readers, which read pages aloud. They say this is a search box with a
        // list of choices, and whether that list is open.
        input = document.createElement('input');
        input.type = 'search';
        input.id = 'pfs-input';
        input.className = 'pfs-input';
        input.placeholder = 'Search the portfolio — try “PostHog” or “writing”';
        input.autocomplete = 'off';
        input.setAttribute('aria-label', 'Search the portfolio');
        input.setAttribute('role', 'combobox');
        input.setAttribute('aria-autocomplete', 'list');
        input.setAttribute('aria-expanded', 'false');
        input.setAttribute('aria-controls', 'pfs-panel');

        // The small "/" at the end of the box. It hints at the shortcut below.
        var kbd = document.createElement('kbd');
        kbd.className = 'pfs-kbd';
        kbd.textContent = '/';

        inputWrap.appendChild(input);
        inputWrap.appendChild(kbd);

        // The list of results. Hidden until there's something to show.
        panel = document.createElement('div');
        panel.id = 'pfs-panel';
        panel.className = 'pfs-panel';
        panel.setAttribute('role', 'listbox');
        panel.setAttribute('aria-label', 'Search results');
        panel.hidden = true;

        wrapper.appendChild(inputWrap);
        wrapper.appendChild(panel);
        root.appendChild(wrapper);

        // Search shortly after the typing stops. Each key press cancels the last
        // timer and starts a new one. This trick is called debouncing.
        input.addEventListener('input', function () {
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(function () { runSearch(input.value); }, DEBOUNCE_MS);
        });

        input.addEventListener('keydown', onInputKeydown);
        // Coming back to the box shows the last results again.
        input.addEventListener('focus', function () {
            if (lastQuery) runSearch(input.value);
        });

        // Clicking anywhere else closes the list.
        document.addEventListener('click', function (e) {
            if (!wrapper.contains(e.target)) closePanel();
        });

        // Pressing "/" jumps to the search box from anywhere on the page. The
        // exception is when you're already typing somewhere, where "/" should
        // just be a "/".
        document.addEventListener('keydown', function (e) {
            if (e.key !== '/') return;
            var active = document.activeElement;
            var tag = active && active.tagName;
            if (tag === 'INPUT' || tag === 'TEXTAREA' || (active && active.isContentEditable)) return;
            e.preventDefault();
            input.focus();
        });
    }

    // Makes the pattern that checks if a word in some text starts with w. So
    // "post" finds PostHog, but "eor" doesn't find "theory".
    // A pattern like this is called a regular expression. The long replace makes
    // symbols such as "?" count as plain characters, because in a pattern they
    // have special meanings.
    function wordStart(w) {
        return new RegExp('(^|[^a-z0-9])' + w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
    }

    // Finds the matching items and puts the best first.
    // Every word you type must match somewhere. If no item manages that, we show
    // items that match some of the words, so one typo or extra word doesn't leave
    // you with nothing.
    function search(query) {
        var words = query.toLowerCase().trim().split(/\s+/).filter(Boolean);
        if (!words.length) return [];
        var patterns = words.map(wordStart);

        var full = [];
        var partial = [];
        searchableItems.forEach(function (entry) {
            var score = 0;
            var matched = 0;

            // Score the item. Where a word matches decides the points: the title
            // is worth most (10), then a tag (6), then one of the other words for
            // a tag (5), then the summary (4). The more a match tells you what the
            // item is about, the more it's worth.
            words.forEach(function (w, i) {
                var re = patterns[i];
                var found = false;
                if (re.test(entry.titleLc)) { score += 10; found = true; }
                if (re.test(entry.tagsLc)) { score += 6; found = true; }
                var synonyms = TAG_SYNONYMS[w];
                if (synonyms && synonyms.some(function (t) { return entry.tagsLc.indexOf(t) !== -1; })) {
                    score += 5; found = true;
                }
                if (re.test(entry.summaryLc)) { score += 4; found = true; }
                if (found) matched++;
            });

            // No match at all, so leave it out. Otherwise put it in the "every
            // word matched" list or the "some words matched" list.
            if (!matched) return;
            var hit = { item: entry.item, score: score, matched: matched };
            (matched === words.length ? full : partial).push(hit);
        });

        // Best score first. If two tie, the one that matched more words, then
        // A to Z by title.
        var scored = full.length ? full : partial;
        scored.sort(function (a, b) {
            if (b.score !== a.score) return b.score - a.score;
            if (b.matched !== a.matched) return b.matched - a.matched;
            return a.item.title.localeCompare(b.item.title);
        });

        // We don't limit the number of results. A broad word can fairly match a
        // dozen items or more. An earlier version cut the list short, which sent
        // people back to the filter buttons to find the rest.
        return scored;
    }

    // Runs a search and shows the results. An empty box just closes the list.
    function runSearch(rawQuery) {
        lastQuery = rawQuery.trim();
        if (!lastQuery) {
            closePanel();
            return;
        }
        var words = lastQuery.toLowerCase().split(/\s+/).filter(Boolean);
        renderResults(search(lastQuery), words);
    }

    // ─── Draw the results ──────────────────────────────────────────────────────
    // Draws the list of results, replacing whatever was there.
    function renderResults(results, words) {
        panel.innerHTML = '';
        resultEls = [];
        activeIndex = -1;

        // Nothing found. Say so, and suggest what to try.
        if (!results.length) {
            var empty = document.createElement('div');
            empty.className = 'pfs-empty';
            empty.textContent = 'No matches for “' + lastQuery + '”. Try a tool (PostHog, Zendesk), a discipline (writing, HR, ops), or a project name.';
            panel.appendChild(empty);
            openPanel();
            return;
        }

        // Sort the results into groups by type, such as Work and Project.
        var byType = {};
        results.forEach(function (r) {
            (byType[r.item.type] = byType[r.item.type] || []).push(r);
        });

        // A line at the top saying how many there are.
        var count = document.createElement('div');
        count.className = 'pfs-count';
        count.textContent = results.length + (results.length === 1 ? ' result' : ' results') + ' for “' + lastQuery + '”';
        panel.appendChild(count);

        // The group with the best match goes first. So if you search for a job
        // title, Work comes before projects that happen to share a word. If
        // groups tie, they keep the usual order from GROUP_ORDER.
        var groupOrder = GROUP_ORDER.slice().sort(function (a, b) {
            var sa = byType[a] ? byType[a][0].score : -1;
            var sb = byType[b] ? byType[b][0].score : -1;
            return sb - sa;
        });

        // Draw each group: its name, how many are in it, and its results. We
        // keep a list of the result rows for the arrow keys to move through.
        groupOrder.forEach(function (type) {
            var group = byType[type];
            if (!group || !group.length) return;

            var label = document.createElement('div');
            label.className = 'pfs-group-label';
            label.textContent = (TYPE_LABELS[type] || type) + ' (' + group.length + ')';
            panel.appendChild(label);

            group.forEach(function (r) {
                var row = buildResultRow(r.item, words);
                panel.appendChild(row);
                resultEls.push(row);
            });
        });

        openPanel();
    }

    // Makes one row in the list: the type, the title and a short summary, with
    // the words you typed picked out.
    function buildResultRow(item, words) {
        var row = document.createElement('button');
        row.type = 'button';
        row.className = 'pfs-result';
        row.setAttribute('role', 'option');

        var badge = document.createElement('span');
        badge.className = 'pfs-type-badge pfs-type-' + item.type;
        badge.textContent = TYPE_LABELS[item.type] || item.type;

        var body = document.createElement('span');
        body.className = 'pfs-result-body';

        var title = document.createElement('span');
        title.className = 'pfs-result-title';
        title.innerHTML = highlight(item.title, words);

        var summary = document.createElement('span');
        summary.className = 'pfs-result-summary';
        summary.innerHTML = highlight(truncate(item.summary, 130), words);

        body.appendChild(title);
        body.appendChild(summary);
        row.appendChild(badge);
        row.appendChild(body);

        row.addEventListener('click', function () { navigate(item); });
        return row;
    }

    // Cuts long text to about n characters and adds "…". The pattern removes any
    // half word left at the end.
    function truncate(s, n) {
        if (!s) return '';
        return s.length > n ? s.slice(0, n).replace(/\s+\S*$/, '') + '…' : s;
    }

    // Makes text safe to put into a page. Characters such as < and & have special
    // meanings in HTML, the language pages are written in. This swaps them for
    // codes that just show the character.
    function escapeHtml(s) {
        return String(s).replace(/[&<>"']/g, function (c) {
            return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', '\'': '&#39;' }[c];
        });
    }

    // Marks the words you typed inside a piece of text.
    // What tripped us up: if you make the text safe first and then look for
    // matches, a search for "&" matches inside the code "&amp;" and breaks it. So
    // we find the matches in the original text, and make each piece safe as we
    // put it back together.
    function highlight(text, words) {
        text = text || '';
        if (!words.length) return escapeHtml(text);
        // Longest words first, so "posthog" is marked whole even if you also
        // typed "post". The "|" between them means "or".
        var pattern = words
            .slice()
            .sort(function (a, b) { return b.length - a.length; })
            .map(function (w) { return w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); })
            .join('|');
        if (!pattern) return escapeHtml(text);
        var re = new RegExp('(' + pattern + ')', 'ig');
        // Go through the text one match at a time. Add the plain part before it,
        // then the match inside a <mark> tag. "last" is where we've got up to.
        var out = '';
        var last = 0;
        var m;
        while ((m = re.exec(text)) !== null) {
            if (!m[0].length) { re.lastIndex++; continue; }
            out += escapeHtml(text.slice(last, m.index)) +
                '<mark class="pfs-mark">' + escapeHtml(m[0]) + '</mark>';
            last = m.index + m[0].length;
        }
        return out + escapeHtml(text.slice(last));
    }

    // ─── Open, close and keyboard control ─────────────────────────────────────────
    // Shows the list, and tells screen readers it's open.
    function openPanel() {
        panel.hidden = false;
        panelOpen = true;
        input.setAttribute('aria-expanded', 'true');
    }

    // Hides the list, and forgets which row was picked out.
    function closePanel() {
        panel.hidden = true;
        panelOpen = false;
        activeIndex = -1;
        input.setAttribute('aria-expanded', 'false');
    }

    // Picks out one row, for the arrow keys. The sum with % makes it loop: going
    // down from the last row lands on the first, and up from the first on the last.
    function setActive(i) {
        if (!resultEls.length) return;
        activeIndex = (i + resultEls.length) % resultEls.length;
        resultEls.forEach(function (el, idx) {
            el.classList.toggle('pfs-active', idx === activeIndex);
        });
        resultEls[activeIndex].scrollIntoView({ block: 'nearest' });
    }

    // Keyboard control. Escape closes the list, and pressing it again leaves the
    // search box. The arrow keys move through the results. Enter opens the one
    // that's picked out, or the first if none is.
    function onInputKeydown(e) {
        if (e.key === 'Escape') {
            if (panelOpen) {
                closePanel();
                e.stopPropagation();
            } else {
                input.blur();
            }
            return;
        }
        if (!panelOpen || !resultEls.length) return;

        if (e.key === 'ArrowDown') {
            e.preventDefault();
            setActive(activeIndex + 1);
        } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            setActive(activeIndex - 1);
        } else if (e.key === 'Enter') {
            e.preventDefault();
            var el = resultEls[activeIndex >= 0 ? activeIndex : 0];
            if (el) el.click();
        }
    }

    // ─── Go to a result ─────────────────────────────────────────────────────
    // Takes you to the item you picked. An address starting with # is a spot on
    // this page. Anything else is a separate page, so we just go to it.
    function navigate(item) {
        closePanel();
        var anchor = item.anchor || '';

        if (anchor.charAt(0) !== '#') {
            if (anchor) window.location.href = anchor;
            return;
        }

        // Find the spot on the page. If the address is badly written, the browser
        // raises an error, and we treat that as "not found".
        var target;
        try {
            target = document.querySelector(anchor);
        } catch (err) {
            target = null;
        }
        if (!target) {
            if (typeof console !== 'undefined') {
                console.warn('[portfolio-search] anchor not found in page:', anchor);
            }
            return;
        }

        // The spot may be in a tab that isn't showing. If so, open that tab by
        // clicking its button for you.
        var pane = target.closest('.tab-pane');
        var needsTabSwitch = pane && !pane.classList.contains('active');

        if (needsTabSwitch) {
            var trigger = document.querySelector('#myTab a[href="#' + pane.id + '"]');
            if (trigger) trigger.click();
        }

        // Scroll there and flash it, so your eye finds it. If we just changed tabs,
        // wait a moment (80 thousandths of a second) for the new tab to show.
        setTimeout(function () {
            // Put the spot in the address bar, so the link can be copied. The flash
            // style goes on before we scroll, because it also adds a little space
            // above the item. If it went on after, the heading would end up tight
            // against the top of the screen.
            history.replaceState(null, '', anchor);
            target.classList.add('pfs-highlight');
            target.scrollIntoView({ behavior: 'smooth', block: 'start' });
            setTimeout(function () { target.classList.remove('pfs-highlight'); }, 2200);
        }, needsTabSwitch ? 80 : 0);

        input.blur();
    }
})();
