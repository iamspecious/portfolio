// front-door.js: runs Digital Spec, the chat-style guide that greets visitors.
//
// What it does: it opens a panel over the page and shows a short message with a
// few buttons. Each button leads to another message, or to a set of cards that
// match what the visitor is after. It's all written in advance. There's no AI.
//
// Why it exists: the portfolio is big. This gives a new visitor a quick way to
// the parts that matter to them.
//
// What it connects to:
// - front-door-config.json holds every message and button. Each message is
//   called a node here.
// - lanes.json holds the lanes. A lane is one kind of visitor, such as someone
//   hiring for support, and the rules for which work to show them.
// - portfolio-index.json is the list of all the work, with tags on each item.
// - front-door.css sets how it looks.
// - index.html loads this file and supplies switchToTab, which changes tabs.
// - tools/audit.py copies the rules in queryLane, so change both together.
//
// If this file breaks or is removed, the rest of the page still works. The panel
// is built here from nothing, so without this file it never appears.
//
// "fd" at the start of a name is short for front door.
//
// Everything sits inside one wrapper function that runs straight away. It keeps
// the names used here from clashing with names in the site's other scripts.
(function () {
  // Asks the browser to be strict, so some common mistakes stop with an error
  // instead of being quietly ignored.
  'use strict';

  // What the whole file needs to remember. The first three hold the three files
  // once they load. nodeStack is the list of messages shown so far, in order.
  // currentNodeId is the message we're on now.
  var config, portfolioIndex, lanesData;
  var nodeStack = [];
  var currentNodeId = null;

  // The name we save the panel's state under. It's saved in sessionStorage, a
  // small store in the browser that empties when the tab is closed. We use it to
  // remember whether the visitor had the panel open or closed.
  var SS_STATE = 'fd-state';   // 'open' | 'collapsed'

  // Fetch all three files at once, then start. Fetching means asking the website
  // for a file, which takes a moment. Promise.all waits until every one has
  // arrived. If any fails, we leave a note in the browser's console (a log for
  // developers) and stop, and the visitor just sees the normal page.
  Promise.all([
    fetch('front-door-config.json').then(function (r) { return r.json(); }),
    // portfolio-search.js needs this same file. Whichever script runs first asks
    // for it and leaves the request where the other can find it. That way it
    // only downloads once per visit.
    window.portfolioIndexRequest = window.portfolioIndexRequest ||
      fetch('portfolio-index.json').then(function (r) { return r.json(); }),
    fetch('lanes.json').then(function (r) { return r.json(); })
  ]).then(function (results) {
    config        = results[0];
    portfolioIndex = results[1];
    lanesData     = results[2];
    boot();
  }).catch(function (err) {
    if (typeof console !== 'undefined') {
      console.warn('[front-door] failed to load:', err);
    }
  });

  // ─── Start ─────────────────────────────────────────────────────────────
  // Runs once, when the files are ready. It builds the panel, then decides
  // whether to open it or leave it tucked away as a small button in the corner.
  function boot() {
    var savedState = sessionStorage.getItem(SS_STATE);

    // Always begin at the first message, even if the visitor was halfway through
    // before they reloaded the page.
    currentNodeId = config.startNode;

    buildDOM();

    // Someone may arrive by a link to one exact thing, such as
    // index.html#proj-tarot-machine. The part after # names a spot on the page.
    // They already know where they're going, so we mustn't cover it. We check
    // that the spot exists and sits inside one of the page's tabs.
    var hashId = decodeURIComponent(location.hash.slice(1));
    var hashTarget = hashId && document.getElementById(hashId);
    var arrivedOnItem = !!(hashTarget && (hashTarget.classList.contains('tab-pane') || hashTarget.closest('.tab-pane')));

    if (savedState === 'collapsed' || arrivedOnItem) {
      // Stay closed, and show only the small corner button.
      collapseInstant();
    } else {
      // A first visit, or the panel was open before the page reloaded, so open it.
      // requestAnimationFrame means "wait until the browser next draws the page".
      // We wait twice so the browser draws the closed panel first. Otherwise it
      // would skip straight to open and we'd lose the opening movement.
      requestAnimationFrame(function () {
        requestAnimationFrame(function () {
          expand();
        });
      });
    }
  }

  // ─── Build the panel ─────────────────────────────────────────────────
  // Builds the panel and the corner button, and adds both to the page. The DOM is
  // the browser's name for the page as a set of parts that code can change.
  function buildDOM() {
    // The panel. It starts closed. The "aria" labels and "role" are for screen
    // readers, which read pages aloud. They say this is a dialogue box, what it's
    // called, and that it's hidden for now.
    var overlay = document.createElement('div');
    overlay.id = 'fd-overlay';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.setAttribute('aria-label', 'Digital Spec — portfolio guide');
    overlay.setAttribute('aria-hidden', 'true');
    overlay.classList.add('fd-collapsed');

    // The panel's contents. From the top: a dark backdrop, a header with three
    // buttons, then a scrolling area. The scrolling area has the chat messages
    // first (fd-dialogue) and the buttons or cards below them (fd-interaction).
    // "aria-live" makes screen readers read out new messages as they arrive.
    overlay.innerHTML =
      '<div id="fd-backdrop"></div>' +
      '<div id="fd-panel">' +
        '<div id="fd-header">' +
          '<div id="fd-brand">' +
            '<span id="fd-avatar" aria-hidden="true">dS</span>' +
            '<span id="fd-speaker-name">Digital Spec</span>' +
          '</div>' +
          '<div id="fd-persistent">' +
            '<button class="fd-persistent-btn fd-skip-btn" type="button">Skip to everything</button>' +
            '<button class="fd-persistent-btn fd-contact-btn" type="button">Talk to Spec</button>' +
            '<button class="fd-minimize-btn" type="button" aria-label="Minimise Digital Spec" title="Minimise">&#8722;</button>' +
          '</div>' +
        '</div>' +
        '<div id="fd-scroll">' +
          '<div id="fd-dialogue" role="log" aria-live="polite" aria-atomic="false"></div>' +
          '<div id="fd-interaction"></div>' +
        '</div>' +
      '</div>';

    document.body.appendChild(overlay);

    // The corner button that brings the panel back. It's hidden while the panel
    // is open. tabindex -1 means the keyboard's Tab key skips it until then.
    var tab = document.createElement('button');
    tab.id = 'fd-tab';
    tab.type = 'button';
    tab.setAttribute('aria-label', 'Ask Digital Spec — open chat guide');
    tab.setAttribute('aria-hidden', 'true');
    tab.setAttribute('tabindex', '-1');
    tab.innerHTML =
      '<span id="fd-tab-avatar" aria-hidden="true">dS</span>' +
      '<span id="fd-tab-label">Ask Digital Spec</span>';
    document.body.appendChild(tab);

    // Say what each part does when used. Clicking the backdrop, "Skip to
    // everything" or the minus sign all close the panel. "Talk to Spec" jumps
    // to the contact message.
    document.getElementById('fd-backdrop').addEventListener('click', collapse);
    overlay.addEventListener('keydown', handleKeydown);
    overlay.querySelector('.fd-skip-btn').addEventListener('click', collapse);
    overlay.querySelector('.fd-contact-btn').addEventListener('click', function () {
      goToNode('contact');
    });
    overlay.querySelector('.fd-minimize-btn').addEventListener('click', collapse);
    tab.addEventListener('click', expand);
  }

  // ─── Close and open ────────────────────────────────────────────────
  // Closes the panel and shows the corner button. The look changes by adding and
  // removing style names, and front-door.css does the movement. We also move the
  // keyboard's position to the corner button, so people who don't use a mouse
  // aren't left inside something that has just disappeared.
  function collapse() {
    var overlay = document.getElementById('fd-overlay');
    var tab     = document.getElementById('fd-tab');

    sessionStorage.setItem(SS_STATE, 'collapsed');

    overlay.classList.add('fd-collapsed');
    overlay.setAttribute('aria-hidden', 'true');

    tab.classList.add('fd-tab-visible');
    tab.setAttribute('aria-hidden', 'false');
    tab.setAttribute('tabindex', '0');
    tab.focus();
  }

  // The same as collapse, but with no movement. It's for when the page loads and
  // the panel should already be closed. Without it, visitors would see the panel
  // slide away from something they never opened.
  function collapseInstant() {
    var overlay = document.getElementById('fd-overlay');
    var tab     = document.getElementById('fd-tab');
    overlay.classList.add('fd-collapsed', 'fd-no-transition');
    overlay.setAttribute('aria-hidden', 'true');
    tab.classList.add('fd-tab-visible', 'fd-no-transition');
    tab.setAttribute('aria-hidden', 'false');
    tab.setAttribute('tabindex', '0');
    // Once the closed panel has been drawn, switch movement back on for next time.
    requestAnimationFrame(function () {
      requestAnimationFrame(function () {
        overlay.classList.remove('fd-no-transition');
        tab.classList.remove('fd-no-transition');
      });
    });
  }

  // Opens the panel and hides the corner button.
  function expand() {
    var overlay = document.getElementById('fd-overlay');
    var tab     = document.getElementById('fd-tab');

    sessionStorage.setItem(SS_STATE, 'open');

    overlay.classList.remove('fd-collapsed');
    overlay.setAttribute('aria-hidden', 'false');

    tab.classList.remove('fd-tab-visible');
    tab.setAttribute('aria-hidden', 'true');
    tab.setAttribute('tabindex', '-1');

    // If there are no messages yet, start the conversation. If there are, the
    // visitor closed the panel and came back, so keep everything as they left it
    // and move the keyboard's position to the first thing they can press.
    var dialogue = document.getElementById('fd-dialogue');
    if (!dialogue.hasChildNodes()) {
      nodeStack = [];
      goToNode(currentNodeId || config.startNode);
    } else {
      var focusTarget =
        overlay.querySelector('#fd-interaction button:not([disabled])') ||
        overlay.querySelector('#fd-interaction [tabindex="0"]') ||
        overlay.querySelector('button:not([disabled])');
      if (focusTarget) focusTarget.focus();
    }
  }

  // ─── Show messages ──────────────────────────────────────────────────
  // Shows one message and its buttons. If the name isn't in the settings file, we
  // note it in the console and do nothing, because a typing mistake there
  // shouldn't break the panel.
  function goToNode(nodeId) {
    var node = config.nodes[nodeId];
    if (!node) {
      if (typeof console !== 'undefined') console.warn('[front-door] unknown node:', nodeId);
      return;
    }
    currentNodeId = nodeId;
    nodeStack.push(nodeId);
    var bubble = appendSpecBubble(node.text);
    scrollToElement(bubble);
    // Wait about a third of a second (320 thousandths) before showing the
    // buttons, so people can take in the message first.
    setTimeout(function () {
      renderOptions(node.options);
    }, 320);
  }

  // Adds one of Digital Spec's messages to the chat. textContent puts the words
  // in as plain text, so nothing in them can run as code. It hands the message
  // back so the caller can scroll to it.
  function appendSpecBubble(text) {
    var bubble = document.createElement('div');
    bubble.className = 'fd-bubble fd-bubble-spec';
    bubble.textContent = text;
    document.getElementById('fd-dialogue').appendChild(bubble);
    return bubble;
  }

  // Adds the visitor's own choice to the chat, so it reads like a conversation.
  function appendUserBubble(text) {
    var bubble = document.createElement('div');
    bubble.className = 'fd-bubble fd-bubble-user';
    bubble.setAttribute('aria-label', 'You chose: ' + text);
    bubble.textContent = text;
    document.getElementById('fd-dialogue').appendChild(bubble);
  }

  // Clears the chat and goes back to the first message.
  function restartConversation() {
    document.getElementById('fd-dialogue').innerHTML = '';
    nodeStack = [];
    goToNode(config.startNode);
  }

  // Shows the buttons for a message, replacing any that were there before.
  function renderOptions(options) {
    var zone = document.getElementById('fd-interaction');
    zone.innerHTML = '';

    var group = document.createElement('div');
    group.className = 'fd-options';
    group.setAttribute('role', 'group');
    group.setAttribute('aria-label', 'Choose a response');

    options.forEach(function (opt) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'fd-option';
      btn.textContent = opt.label;
      btn.addEventListener('click', function () { handleOption(opt, group); });
      group.appendChild(btn);
    });

    zone.appendChild(group);

    // Offer "Start over", but not on the very first message, where there's
    // nothing to start over from.
    if (nodeStack.length > 1) {
      var restartWrap = document.createElement('div');
      restartWrap.className = 'fd-restart';
      var restartBtn = document.createElement('button');
      restartBtn.type = 'button';
      restartBtn.className = 'fd-restart-btn';
      restartBtn.textContent = '↺ Start over';
      restartBtn.addEventListener('click', restartConversation);
      restartWrap.appendChild(restartBtn);
      zone.appendChild(restartWrap);
    }

    // Put the keyboard's position on the first button. preventScroll stops the
    // browser jumping the view to it, because we do our own smoother scroll.
    var first = group.querySelector('button');
    if (first) first.focus({ preventScroll: true });
  }

  // ─── What each answer does ──────────────────────────────────────────────────
  // Runs when a visitor presses a button in the chat. First it switches off that
  // set of buttons, so a double click can't count twice. Then it shows their
  // choice in the chat and does whatever the settings file says the button is for.
  function handleOption(opt, group) {
    var btns = group.querySelectorAll('button');
    for (var i = 0; i < btns.length; i++) { btns[i].disabled = true; }

    appendUserBubble(opt.label);

    // In order: go to another message, show a lane's cards, start over, close the
    // panel, open the About tab, write an email, open LinkedIn, or jump to a set
    // spot on the page. "noopener,noreferrer" stops the new page from controlling
    // ours or being told where the visitor came from.
    if (opt.target) {
      goToNode(opt.target);
    } else if (opt.lane) {
      showLane(opt.lane);
    } else if (opt.action === 'restart') {
      restartConversation();
    } else if (opt.action === 'skip') {
      collapse();
    } else if (opt.action === 'goto-about') {
      collapse();
      if (typeof switchToTab === 'function') switchToTab('about-tab');
    } else if (opt.action === 'contact-email') {
      collapse();
      window.location.href = 'mailto:' + config.contacts.email;
    } else if (opt.action === 'contact-linkedin') {
      collapse();
      window.open(config.contacts.linkedin, '_blank', 'noopener,noreferrer');
    } else if (opt.action === 'deeplink') {
      collapse();
      doDeepLink(opt.tab, opt.anchor);
    } else if (opt.action === 'find-project') {
      // Jump to one project. The button only names the project, and we look up
      // where it lives. So if the project moves on the page, the button still
      // works.
      var found = null;
      for (var fi = 0; fi < portfolioIndex.length; fi++) {
        if (portfolioIndex[fi].id === opt.itemId) { found = portfolioIndex[fi]; break; }
      }
      if (found) {
        var routing = getRouting(found, null);
        if (routing) { collapse(); doDeepLink(routing.tab, routing.anchor); }
      }
    }
  }

  // ─── Show a lane's cards ─────────────────────────────────────────────────────
  // Shows the cards for one lane, sorted into groups such as Work and Projects.
  // fromNodeId remembers which message we came from, for the Back button.
  function showLane(laneId) {
    var lane = lanesData[laneId];
    if (!lane) { collapse(); return; }

    var items = queryLane(laneId);
    var fromNodeId = nodeStack[nodeStack.length - 1];

    // Nothing matched. Say so, and offer a way to the full page, so it isn't a
    // dead end.
    if (items.length === 0) {
      var emptyBubble = appendSpecBubble('Still being curated — but everything\'s here. Have a look around.');
      var zone = document.getElementById('fd-interaction');
      zone.innerHTML = '';
      var fb = document.createElement('button');
      fb.type = 'button';
      fb.className = 'fd-option';
      fb.textContent = 'Show me everything';
      fb.addEventListener('click', collapse);
      zone.appendChild(fb);
      fb.focus({ preventScroll: true });
      scrollToElement(emptyBubble);
      return;
    }

    // Each lane can have its own opening message. If it has none, use a plain one.
    var intro = config.laneIntros && config.laneIntros[laneId];
    var introBubble = appendSpecBubble(intro ? intro.blurb : 'Here\'s what\'s most relevant:');
    scrollToElement(introBubble);

    // Wait a moment before showing the cards, so the message is read first.
    setTimeout(function () {
      var zone = document.getElementById('fd-interaction');
      zone.innerHTML = '';

      // A bucket is one group of cards, all of the same type. The settings file
      // says what order they go in. If it doesn't, we use the order written here.
      var bucketDefs  = config.buckets    || {};
      var bucketOrder = config.bucketOrder || ['work', 'case-study', 'project', 'document'];
      var firstCard   = null;

      // Build each group: a heading, a line explaining it, and its cards. Groups
      // with no cards are left out. We remember the first card of all, to put the
      // keyboard's position there at the end.
      bucketOrder.forEach(function (bucketType) {
        var def = bucketDefs[bucketType];
        if (!def) return;

        var bucketItems = items.filter(function (item) { return item.type === bucketType; });
        if (bucketItems.length === 0) return;

        var section = document.createElement('div');
        section.className = 'fd-bucket';

        var heading = document.createElement('h4');
        heading.className = 'fd-bucket-label';
        heading.textContent = def.label;

        var frame = document.createElement('p');
        frame.className = 'fd-bucket-frame';
        frame.textContent = def.frame;

        section.appendChild(heading);
        section.appendChild(frame);

        var grid = document.createElement('div');
        grid.className = 'fd-cards';
        bucketItems.forEach(function (item) {
          grid.appendChild(buildCard(item, laneId));
        });
        section.appendChild(grid);
        zone.appendChild(section);

        if (!firstCard) firstCard = grid.querySelector('[tabindex="0"]');
      });

      // Under the cards: a Back button and a "Start over" button.
      var controls = document.createElement('div');
      controls.className = 'fd-lane-controls';

      var back = document.createElement('button');
      back.type = 'button';
      back.className = 'fd-back-btn';
      back.textContent = '← Back';
      back.addEventListener('click', function () { goBackToNode(fromNodeId); });
      controls.appendChild(back);

      var restart = document.createElement('button');
      restart.type = 'button';
      restart.className = 'fd-restart-btn';
      restart.textContent = '↺ Start over';
      restart.addEventListener('click', restartConversation);
      controls.appendChild(restart);

      zone.appendChild(controls);

      if (firstCard) firstCard.focus({ preventScroll: true });
    }, 320);
  }

  // Goes back to an earlier message. It clears the chat and forgets everything
  // after that message, so the list of messages stays correct.
  function goBackToNode(nodeId) {
    document.getElementById('fd-dialogue').innerHTML = '';
    var idx = nodeStack.lastIndexOf(nodeId);
    if (idx >= 0) nodeStack = nodeStack.slice(0, idx);
    goToNode(nodeId);
  }

  // Makes one card for one piece of work: its type, its title and a short summary.
  function buildCard(item, laneId) {
    var typeLabels = {
      'work':       'Work',
      'case-study': 'Case Study',
      'project':    'Project',
      'document':   'Document'
    };

    var routing = getRouting(item, laneId);
    var card = document.createElement('div');
    card.className = 'fd-card';

    var inner = document.createElement('div');
    inner.className = 'fd-card-inner';

    var badge = document.createElement('span');
    badge.className = 'fd-card-type';
    badge.textContent = typeLabels[item.type] || item.type;

    var title = document.createElement('h3');
    title.className = 'fd-card-title';
    title.textContent = item.title;

    var summary = document.createElement('p');
    summary.className = 'fd-card-summary';
    summary.textContent = item.summary;

    inner.appendChild(badge);
    inner.appendChild(title);
    inner.appendChild(summary);

    // Some items have an extra line that says why this kind of visitor should
    // care. It's only shown if this lane has one.
    var lens = item.lensByAudience && item.lensByAudience[laneId];
    if (lens) {
      var lensEl = document.createElement('p');
      lensEl.className = 'fd-card-lens';
      lensEl.textContent = lens;
      inner.appendChild(lensEl);
    }

    card.appendChild(inner);

    // If we know where the item lives on the page, make the card work as a
    // button. A card isn't a real button, so we have to tell screen readers it
    // acts like one, and make the Enter and Space keys work as well as a click.
    if (routing) {
      card.setAttribute('tabindex', '0');
      card.setAttribute('role', 'button');
      card.setAttribute('aria-label', 'View ' + item.title);
      var routeTab = routing.tab;
      var routeAnchor = routing.anchor;
      var go = function () {
        collapse();
        doDeepLink(routeTab, routeAnchor);
      };
      card.addEventListener('click', go);
      card.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); }
      });
    }

    return card;
  }

  // ─── Choose a lane's items ───────────────────────────────────────────────────────
  // Decides which items a lane shows, and in what order. This is the heart of the
  // guide. tools/audit.py has a copy of these rules to check the results, so if
  // you change them here, change them there.
  function queryLane(laneId) {
    var lane           = lanesData[laneId];
    var includeDomains = lane.include.domains;
    var boostEvidence  = lane.boost.evidence;
    var overallCap     = lane.maxItems || null;   // optional safety ceiling only

    // A cap is the most cards one group can show. It stops a lane turning into
    // the whole portfolio again. Each lane can set its own caps. If it doesn't,
    // we use the shared ones in lanes.json, and failing that the numbers here.
    var BUCKET_ORDER  = ['work', 'case-study', 'project', 'document'];
    var globalDefaults = lanesData._bucketCaps || { 'work': 6, 'case-study': 4, 'project': 4, 'document': 2 };
    var bucketCaps    = {};
    BUCKET_ORDER.forEach(function (t) {
      bucketCaps[t] = (lane.bucketCaps && lane.bucketCaps[t] !== undefined)
        ? lane.bucketCaps[t]
        : (globalDefaults[t] !== undefined ? globalDefaults[t] : 4);
    });

    // Step 1: keep items about the right subjects. "domains" are the subject
    // tags on an item. One match is enough.
    var matched = portfolioIndex.filter(function (item) {
      return item.domains.some(function (d) { return includeDomains.indexOf(d) >= 0; });
    });

    // Step 2: drop items that say they don't belong in this lane.
    matched = matched.filter(function (item) {
      return !item.audienceExclude || item.audienceExclude.indexOf(laneId) < 0;
    });

    // Step 3: score each item. It gets a point for each skill tag ("evidence")
    // that this lane cares about. We also note if it's pinned, which means it
    // must always be shown here.
    // dateKey helps with sorting by date later. Work that's still going counts
    // as the newest possible, and work with no date counts as the oldest.
    function dateKey(s) { return s === 'present' ? '9999-99' : (s || '0000-00'); }

    matched = matched.map(function (item) {
      var score  = item.evidence.filter(function (e) { return boostEvidence.indexOf(e) >= 0; }).length;
      var pinned = !!(item.audiencePin && item.audiencePin.indexOf(laneId) >= 0);
      return { item: item, score: score, pinned: pinned };
    });

    // Step 4: sort the items into their groups by type.
    var buckets = {};
    BUCKET_ORDER.forEach(function (t) { buckets[t] = []; });
    matched.forEach(function (x) {
      var t = x.item.type;
      if (buckets[t]) buckets[t].push(x); else buckets[t] = [x];
    });

    // Step 5: put each group in order. Pinned items come first, then the highest
    // score, then the most recent.
    BUCKET_ORDER.forEach(function (t) {
      buckets[t].sort(function (a, b) {
        if (a.pinned !== b.pinned) return a.pinned ? -1 : 1;
        if (b.score !== a.score)   return b.score - a.score;
        var ka = dateKey(a.item.dateEnd), kb = dateKey(b.item.dateEnd);
        return kb < ka ? -1 : kb > ka ? 1 : 0;
      });
    });

    // Step 6: cut each group down to its cap. Pinned items always stay. The cap
    // only limits how many others join them. A lane can also set a limit for all
    // its cards together, and we stop once that's reached.
    var results   = [];
    var totalCount = 0;
    BUCKET_ORDER.forEach(function (t) {
      var cap      = bucketCaps[t];
      var bucket   = buckets[t] || [];
      var pinned   = bucket.filter(function (x) { return x.pinned; });
      var unpinned = bucket.filter(function (x) { return !x.pinned; });
      var remain   = Math.max(0, cap - pinned.length);
      var kept     = pinned.concat(unpinned.slice(0, remain));
      kept.forEach(function (x) {
        if (overallCap === null || totalCount < overallCap) {
          results.push(x.item);
          totalCount++;
        }
      });
    });

    return results;
  }

  // ─── Find and open an item ──────────────────────────────────────────────────────────
  // Works out where an item lives on the page: which tab, and which spot in it.
  // Gives back nothing if it can't be found, and the card then can't be clicked.
  function getRouting(item, laneId) {
    var anchor = item.anchor;
    if (!anchor) return null;

    // Some long items have a part that suits this lane best. If so, go straight
    // to that part. Its name is the item's name plus "-s" and a number.
    if (laneId && item.sectionsByLane && item.sectionsByLane[laneId]) {
      var sections = item.sectionsByLane[laneId];
      if (sections.length > 0) anchor = anchor + '-s' + sections[0];
    }

    // An address without # is a separate web page. For those, we use the spot
    // on this page where its card is.
    if (anchor.charAt(0) !== '#') anchor = item.pageAnchor;
    if (!anchor) return null;

    // Look at the page itself to see which tab holds that spot. Working it out
    // this way means new kinds of item need no extra rule here.
    var el = document.getElementById(anchor.slice(1));
    var pane = el && el.closest('.tab-pane');
    var tab = pane && document.querySelector('#myTab a[href="#' + pane.id + '"]');
    return tab ? { tab: tab.id, anchor: anchor } : null;
  }

  // Opens the right tab and scrolls to the right spot. It puts the spot in the
  // address bar too, so the link can be copied. If the visitor's device is set to
  // reduce movement, it jumps there instead of gliding.
  function doDeepLink(tabId, anchor) {
    var reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    // Puts the spot in the address bar, then scrolls to it.
    function scrollToAnchor() {
      if (!anchor) return;
      history.replaceState(null, '', anchor);
      var el = document.querySelector(anchor);
      if (el) el.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'start' });
    }

    // No tab to change, so just scroll. The tiny wait lets the panel start
    // closing first.
    if (!tabId || typeof switchToTab !== 'function') {
      if (anchor) setTimeout(scrollToAnchor, 80);
      return;
    }

    var tabEl = document.getElementById(tabId);
    var isActive = tabEl && tabEl.classList.contains('active');

    if (anchor && !isActive && tabEl) {
      // Changing tabs takes about 150 thousandths of a second, and a hidden spot
      // can't be scrolled to. So we wait for the page to say the new tab is
      // showing. We listen only once, or it would scroll on every later change.
      tabEl.addEventListener('tabshown', function onShown() {
        tabEl.removeEventListener('tabshown', onShown);
        scrollToAnchor();
      });
    }

    // Change the tab. If it was already open there's no change to wait for, so
    // scroll after a tiny wait.
    switchToTab(tabId);

    if (anchor && isActive) {
      setTimeout(scrollToAnchor, 80);
    }
  }

  // ─── Keyboard control ─────────────────────────────────────────────
  // Keyboard control while the panel is open. Escape closes it. The Tab key moves
  // between buttons, and we make it loop round inside the panel: after the last
  // button it goes to the first, and Shift+Tab goes the other way. Without this,
  // the keyboard would wander off into the page hidden behind.
  function handleKeydown(e) {
    if (e.key === 'Escape') { collapse(); return; }
    if (e.key !== 'Tab') return;

    var overlay  = document.getElementById('fd-overlay');
    var focusable = overlay.querySelectorAll(
      'button:not([disabled]),[tabindex]:not([tabindex="-1"])'
    );
    var arr   = Array.prototype.slice.call(focusable);
    if (arr.length === 0) return;
    var first = arr[0];
    var last  = arr[arr.length - 1];

    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault(); last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault(); first.focus();
    }
  }

  // ─── Scroll ───────────────────────────────────────────────────────────
  // Scrolls the chat so a new message sits near the top of the panel, with a gap
  // of 8 pixels above it. We wait until the browser has drawn the message, because
  // before that it has no position to measure.
  function scrollToElement(el) {
    var scroll = document.getElementById('fd-scroll');
    if (!scroll || !el) return;
    var reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    requestAnimationFrame(function () {
      var elRect     = el.getBoundingClientRect();
      var scrollRect = scroll.getBoundingClientRect();
      var newTop     = scroll.scrollTop + elRect.top - scrollRect.top - 8;
      scroll.scrollTo({ top: Math.max(0, newTop), behavior: reduced ? 'auto' : 'smooth' });
    });
  }

})();
