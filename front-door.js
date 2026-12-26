/* =============================================================================
   front-door.js — Digital Spec: the interactive chat overlay
   =============================================================================

   WHAT THIS FILE DOES
   -------------------
   When someone visits the portfolio, this script creates a small chat window
   in the corner of the page. That chat window is "Digital Spec" — a guided
   helper that asks what the visitor is looking for and shows them the most
   relevant work from the portfolio.

   It reads three files to do its job:
     • front-door-config.json  — the conversation script: every question,
                                  every answer option, and every lane intro blurb
     • portfolio-index.json    — the full list of portfolio items (shared with
                                  the search bar so the browser only downloads it once)
     • lanes.json              — the rules for each "lane" (e.g. "people-hr"):
                                  which domains to include, which evidence to boost,
                                  and how many of each type to show

   HOW THE PIECES FIT TOGETHER
   ----------------------------
   boot()
     → buildDOM()         creates the HTML for the overlay and docked tab
     → goToNode()         shows the first question from the config
       → renderOptions()  draws the choice buttons for that question
         → handleOption() fires when the visitor clicks a button
           → goToNode()   OR
           → showLane()   runs the lane query and draws result cards
             → queryLane() the scoring engine: filters, sorts, caps

   SAFE TO REMOVE
   ---------------
   This whole script is "progressive enhancement" — it sits on top of the
   portfolio. If it fails to load, throws an error, or is deleted, the
   underlying portfolio HTML still works perfectly. Nothing in the portfolio
   depends on this file.

============================================================================= */

/* Wrapping everything in an immediately-invoked function (IIFE) keeps all our
   variables private — they don't leak into the rest of the page or clash with
   other scripts. Think of it as a room with its own walls. */
(function () {
  'use strict'; /* "Strict mode" — JavaScript's safety belt. It catches common
                   mistakes (like using a variable before declaring it) and turns
                   them into errors so they're caught early. */

  /* ── Shared data ──────────────────────────────────────────────────────────
     These three variables hold the data loaded from the three JSON files.
     They start empty (undefined) and get filled in once the files finish
     downloading. Every function below reads from these after boot() runs. */
  var config, portfolioIndex, lanesData;

  /* nodeStack keeps a history of every conversation node the visitor has
     visited, like a trail of breadcrumbs. It's used to power the "Back"
     button — when the visitor goes back, we pop the last node off the stack. */
  var nodeStack = [];

  /* currentNodeId is the node the conversation is currently sitting on.
     A "node" is one step in the conversation — one question with its answers.
     Every node has a name like "opening" or "hiring-else" in front-door-config.json. */
  var currentNodeId = null;

  /* ── Session storage key ──────────────────────────────────────────────────
     The browser's sessionStorage is a tiny notepad that lasts for one browser
     tab session. We use it to remember whether the visitor collapsed the
     overlay, so it stays collapsed if they navigate around but doesn't stay
     collapsed on a brand new visit.
     SS_STATE is just the name of the note — the value is 'open' or 'collapsed'. */
  var SS_STATE = 'fd-state';

  /* ── Data loading ─────────────────────────────────────────────────────────
     Promise.all fires all three file downloads at the same time (instead of
     waiting for each one to finish before starting the next).
     Only when ALL THREE are done does it call boot() to start the overlay.

     The portfolioIndex download is special: it's shared with portfolio-search.js.
     window.portfolioIndexRequest is a "promise" (a pending download) stored on
     the global window object. If search.js already started the download, we
     reuse that same download instead of starting a new one — the browser only
     fetches the file once per page visit. */
  Promise.all([
    fetch('front-door-config.json').then(function (r) { return r.json(); }),
    window.portfolioIndexRequest = window.portfolioIndexRequest ||
      fetch('portfolio-index.json').then(function (r) { return r.json(); }),
    fetch('lanes.json').then(function (r) { return r.json(); })
  ]).then(function (results) {
    /* results is an array of the three loaded files, in the same order
       as the fetch() calls above. */
    config         = results[0]; /* conversation script */
    portfolioIndex = results[1]; /* all portfolio items */
    lanesData      = results[2]; /* lane query rules */
    boot();
  }).catch(function (err) {
    /* If any download fails (network error, file missing, bad JSON), log a
       warning to the browser console. The overlay simply won't appear — the
       portfolio underneath is unaffected. */
    if (typeof console !== 'undefined') {
      console.warn('[front-door] failed to load:', err);
    }
  });


  /* ===========================================================================
     BOOT — called once, after all three JSON files are loaded
     Decides whether to show the overlay open or collapsed on first paint.
  =========================================================================== */
  function boot() {
    /* Always start the conversation from the very first node (usually "opening").
       We never resume mid-conversation across page reloads — each visit starts fresh. */
    var savedState = sessionStorage.getItem(SS_STATE);
    currentNodeId = config.startNode;

    /* Build the HTML elements for the overlay and the docked tab. */
    buildDOM();

    /* Work out whether the visitor arrived via a direct link to a specific item
       (e.g. index.html#proj-tarot-machine). If they did, they already know where
       they're going — dock the overlay instead of covering the content they came for.

       hashId   = everything after the # in the URL, URL-decoded.
       hashTarget = the HTML element with that id, if it exists.
       arrivedOnItem = true if that element is inside a tab pane (a portfolio card). */
    var hashId       = decodeURIComponent(location.hash.slice(1));
    var hashTarget   = hashId && document.getElementById(hashId);
    var arrivedOnItem = !!(hashTarget && (
      hashTarget.classList.contains('tab-pane') ||
      hashTarget.closest('.tab-pane')
    ));

    if (savedState === 'collapsed' || arrivedOnItem) {
      /* Visitor collapsed it last time, or arrived on a direct link — start docked. */
      collapseInstant();
    } else {
      /* First visit, or was open last time — animate the overlay in.
         The double requestAnimationFrame is a browser trick: it waits two paint
         cycles so the CSS transition has a "before" state to animate from.
         Without it, the overlay would just appear without animating. */
      requestAnimationFrame(function () {
        requestAnimationFrame(function () {
          expand();
        });
      });
    }
  }


  /* ===========================================================================
     DOM CONSTRUCTION — builds the HTML elements for the overlay and docked tab
     Called once from boot(). Everything is created in JavaScript here rather
     than being in index.html, because the overlay is an add-on — removing this
     script should leave the portfolio completely unchanged.
  =========================================================================== */
  function buildDOM() {

    /* ── The overlay panel ──────────────────────────────────────────────────
       This is the main chat window. It starts collapsed (invisible) and
       expands when the visitor hasn't dismissed it.

       role="dialog" and aria-modal="true" tell screen readers "this is a
       modal dialog — focus is trapped inside it while it's open." */
    var overlay = document.createElement('div');
    overlay.id = 'fd-overlay';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.setAttribute('aria-label', 'Digital Spec — portfolio guide');
    overlay.setAttribute('aria-hidden', 'true'); /* hidden from screen readers until expanded */
    overlay.classList.add('fd-collapsed');        /* collapsed by default — CSS hides it */

    /* The overlay's internal structure, written as HTML:
         fd-backdrop  — the semi-transparent dark area behind the panel; clicking it closes
         fd-panel     — the white/dark panel itself
           fd-header  — top bar with avatar, name, and buttons
           fd-scroll  — scrollable area for the conversation
             fd-dialogue   — where speech bubbles appear (role="log" = live region for
                             screen readers; new bubbles are announced as they appear)
             fd-interaction — where the choice buttons live; replaced on each new node */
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

    /* ── The docked tab ─────────────────────────────────────────────────────
       A small "Ask Digital Spec" button that sits in the corner while the
       overlay is collapsed. Clicking it opens the overlay again.
       tabindex="-1" means it's not reachable by keyboard while hidden. */
    var tab = document.createElement('button');
    tab.id   = 'fd-tab';
    tab.type = 'button';
    tab.setAttribute('aria-label', 'Ask Digital Spec — open chat guide');
    tab.setAttribute('aria-hidden', 'true');
    tab.setAttribute('tabindex', '-1');
    tab.innerHTML =
      '<span id="fd-tab-avatar" aria-hidden="true">dS</span>' +
      '<span id="fd-tab-label">Ask Digital Spec</span>';
    document.body.appendChild(tab);

    /* ── Event listeners ────────────────────────────────────────────────────
       Wire up all the click and keydown handlers now that the elements exist. */
    document.getElementById('fd-backdrop').addEventListener('click', collapse);  /* click outside → close */
    overlay.addEventListener('keydown', handleKeydown);                           /* Escape key + Tab trap */
    overlay.querySelector('.fd-skip-btn').addEventListener('click', collapse);    /* "Skip to everything" */
    overlay.querySelector('.fd-contact-btn').addEventListener('click', function () {
      goToNode('contact'); /* "Talk to Spec" goes to the contact node */
    });
    overlay.querySelector('.fd-minimize-btn').addEventListener('click', collapse); /* − button */
    tab.addEventListener('click', expand);                                          /* docked tab → open */
  }


  /* ===========================================================================
     COLLAPSE — hide the overlay and show the docked tab
     Called when: backdrop click, "Skip to everything", Escape key, minimise button,
     or when any deeplink / lane action sends the visitor into the portfolio.
  =========================================================================== */
  function collapse() {
    var overlay = document.getElementById('fd-overlay');
    var tab     = document.getElementById('fd-tab');

    /* Remember that the visitor collapsed it, so we don't re-open on the next
       page (within the same browser tab session). */
    sessionStorage.setItem(SS_STATE, 'collapsed');

    /* Hide the overlay panel and show the docked tab. The CSS transitions
       handle the animation; we just add/remove classes. */
    overlay.classList.add('fd-collapsed');
    overlay.setAttribute('aria-hidden', 'true');

    tab.classList.add('fd-tab-visible');
    tab.setAttribute('aria-hidden', 'false');
    tab.setAttribute('tabindex', '0');
    tab.focus(); /* move keyboard focus to the tab so the visitor doesn't get lost */
  }

  /* ── collapseInstant ──────────────────────────────────────────────────────
     Like collapse() but skips the CSS animation. Used on initial page load
     when we already know it should be collapsed — no "closing" animation needed
     because there was nothing open to close.

     fd-no-transition temporarily disables all CSS transitions on these elements.
     We remove it after two paint cycles, so future collapses/expands animate normally. */
  function collapseInstant() {
    var overlay = document.getElementById('fd-overlay');
    var tab     = document.getElementById('fd-tab');
    overlay.classList.add('fd-collapsed', 'fd-no-transition');
    overlay.setAttribute('aria-hidden', 'true');
    tab.classList.add('fd-tab-visible', 'fd-no-transition');
    tab.setAttribute('aria-hidden', 'false');
    tab.setAttribute('tabindex', '0');
    requestAnimationFrame(function () {
      requestAnimationFrame(function () {
        overlay.classList.remove('fd-no-transition');
        tab.classList.remove('fd-no-transition');
      });
    });
  }


  /* ===========================================================================
     EXPAND — show the overlay and hide the docked tab
     Called when: the docked tab is clicked, or on first page load.
  =========================================================================== */
  function expand() {
    var overlay = document.getElementById('fd-overlay');
    var tab     = document.getElementById('fd-tab');

    sessionStorage.setItem(SS_STATE, 'open');

    /* Swap visibility: show overlay, hide tab. */
    overlay.classList.remove('fd-collapsed');
    overlay.setAttribute('aria-hidden', 'false');

    tab.classList.remove('fd-tab-visible');
    tab.setAttribute('aria-hidden', 'true');
    tab.setAttribute('tabindex', '-1');

    var dialogue = document.getElementById('fd-dialogue');
    if (!dialogue.hasChildNodes()) {
      /* Dialogue is empty — this is either the very first open ever, or a
         fresh page load after clearing the conversation. Start from the beginning. */
      nodeStack = [];
      goToNode(currentNodeId || config.startNode);
    } else {
      /* The conversation bubbles are still in the DOM (the visitor just minimised
         and re-opened). Don't re-render — just restore keyboard focus to the
         first available interactive element. */
      var focusTarget =
        overlay.querySelector('#fd-interaction button:not([disabled])') ||
        overlay.querySelector('#fd-interaction [tabindex="0"]') ||
        overlay.querySelector('button:not([disabled])');
      if (focusTarget) focusTarget.focus();
    }
  }


  /* ===========================================================================
     NODE NAVIGATION — moving through the conversation tree
  =========================================================================== */

  /* goToNode — the core of the conversation engine.
     Looks up a node by its id in front-door-config.json, appends its text
     as a speech bubble from Digital Spec, then (after a short pause so the
     visitor can read it) renders the choice buttons.

     nodeId: a string like "opening", "hiring-else", "playbooks-intro" */
  function goToNode(nodeId) {
    var node = config.nodes[nodeId];
    if (!node) {
      /* The config references a node that doesn't exist — log and bail.
         This is a data error, not a user error. */
      if (typeof console !== 'undefined') console.warn('[front-door] unknown node:', nodeId);
      return;
    }
    currentNodeId = nodeId;
    nodeStack.push(nodeId); /* add to breadcrumb trail for Back button */

    var bubble = appendSpecBubble(node.text); /* show Digital Spec's question */
    scrollToElement(bubble);

    /* Wait 320ms before showing the choices — gives the visitor time to
       read the question before the buttons appear. */
    setTimeout(function () {
      renderOptions(node.options);
    }, 320);
  }

  /* appendSpecBubble — creates a speech bubble on the left side (Digital Spec speaking).
     Returns the bubble element so the caller can scroll to it. */
  function appendSpecBubble(text) {
    var bubble = document.createElement('div');
    bubble.className = 'fd-bubble fd-bubble-spec';
    bubble.textContent = text;
    document.getElementById('fd-dialogue').appendChild(bubble);
    return bubble;
  }

  /* appendUserBubble — creates a speech bubble on the right side (visitor's choice).
     The aria-label reads the full choice aloud for screen readers so the context
     is clear even when listening rather than reading. */
  function appendUserBubble(text) {
    var bubble = document.createElement('div');
    bubble.className = 'fd-bubble fd-bubble-user';
    bubble.setAttribute('aria-label', 'You chose: ' + text);
    bubble.textContent = text;
    document.getElementById('fd-dialogue').appendChild(bubble);
  }

  /* restartConversation — wipes the conversation and starts again from the
     opening node. Used by the "↺ Start over" button. */
  function restartConversation() {
    document.getElementById('fd-dialogue').innerHTML = '';
    nodeStack = [];
    goToNode(config.startNode);
  }

  /* renderOptions — draws the row of choice buttons for the current node.
     Replaces whatever was in fd-interaction before.
     Also adds a "↺ Start over" button once the visitor is past the first node. */
  function renderOptions(options) {
    var zone = document.getElementById('fd-interaction');
    zone.innerHTML = ''; /* clear previous buttons */

    /* Wrap all buttons in a group so screen readers know they're related choices. */
    var group = document.createElement('div');
    group.className = 'fd-options';
    group.setAttribute('role', 'group');
    group.setAttribute('aria-label', 'Choose a response');

    options.forEach(function (opt) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'fd-option';
      btn.textContent = opt.label;
      /* When clicked, handleOption() does the right thing based on what
         kind of option this is (target, lane, action, deeplink, etc.) */
      btn.addEventListener('click', function () { handleOption(opt, group); });
      group.appendChild(btn);
    });

    zone.appendChild(group);

    /* Only show "Start over" if the visitor has gone at least one step in.
       nodeStack.length > 1 means we're past the opening node. */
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

    /* Move keyboard focus to the first option button automatically.
       preventScroll stops the page jumping around — we handle scrolling ourselves. */
    var first = group.querySelector('button');
    if (first) first.focus({ preventScroll: true });
  }


  /* ===========================================================================
     OPTION DISPATCH — what happens when the visitor clicks a choice button

     Each option in front-door-config.json can have different "action types":
       target   → go to another conversation node (e.g. "playbooks-intro")
       lane     → run a lane query and show result cards (e.g. "people-hr")
       restart  → wipe and restart the conversation
       skip     → collapse the overlay ("Skip to everything")
       goto-about     → collapse and switch to the About tab
       contact-email  → collapse and open the visitor's email client
       contact-linkedin → collapse and open LinkedIn in a new tab
       deeplink → collapse and jump to a specific tab + card anchor
       find-project → look up an item by id and jump to it
  =========================================================================== */
  function handleOption(opt, group) {
    /* Disable all buttons in this group so the visitor can't click twice
       while the next node or lane is loading. */
    var btns = group.querySelectorAll('button');
    for (var i = 0; i < btns.length; i++) { btns[i].disabled = true; }

    /* Show the visitor's choice as a speech bubble on the right side. */
    appendUserBubble(opt.label);

    if (opt.target) {
      /* Go to another node in the conversation tree. */
      goToNode(opt.target);

    } else if (opt.lane) {
      /* Run the lane scoring engine and show matching portfolio items as cards. */
      showLane(opt.lane);

    } else if (opt.action === 'restart') {
      restartConversation();

    } else if (opt.action === 'skip') {
      /* "No time — just show me everything" — collapse and let them browse freely. */
      collapse();

    } else if (opt.action === 'goto-about') {
      /* Collapse and switch to the About tab. switchToTab() lives in the main
         portfolio script (portfolio.js / index.html). */
      collapse();
      if (typeof switchToTab === 'function') switchToTab('about-tab');

    } else if (opt.action === 'contact-email') {
      /* Open the visitor's default email client with Spec's address pre-filled. */
      collapse();
      window.location.href = 'mailto:' + config.contacts.email;

    } else if (opt.action === 'contact-linkedin') {
      /* Open LinkedIn in a new tab. noopener,noreferrer are security best practice
         for opening untrusted external pages — they prevent the new tab from
         reading or manipulating this page. */
      collapse();
      window.open(config.contacts.linkedin, '_blank', 'noopener,noreferrer');

    } else if (opt.action === 'deeplink') {
      /* Jump directly to a specific tab and/or anchor on the page.
         tab    = e.g. "playbooks-tab"
         anchor = e.g. "#doc-people-practice-playbook-vol-3" (optional) */
      collapse();
      doDeepLink(opt.tab, opt.anchor);

    } else if (opt.action === 'find-project') {
      /* Look up an item by its portfolio-index.json id rather than a hard-coded
         anchor. This is resilient: if the anchor or tab changes in the future,
         getRouting() will still find the right place as long as the id stays the same. */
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


  /* ===========================================================================
     LANE RESULTS — query a lane and render portfolio item cards
  =========================================================================== */

  /* showLane — the entry point for displaying a curated set of portfolio items.
     laneId: a string like "people-hr" or "builder-technical" (must match a key in lanes.json)

     Flow:
       1. Run queryLane() to get the scored, sorted, capped list of items.
       2. Show the lane's intro blurb from front-door-config.json.
       3. After 320ms, draw each item as a clickable card, grouped by type (Work, Case Study, etc.).
       4. Add Back and Start-over buttons at the bottom. */
  function showLane(laneId) {
    var lane = lanesData[laneId];
    if (!lane) {
      /* This lane id exists in the config but not in lanes.json — bail gracefully. */
      collapse();
      return;
    }

    var items = queryLane(laneId); /* get the matching, ranked items */

    /* Remember which node we came from so the Back button can return to it.
       nodeStack[nodeStack.length - 1] is the last node visited. */
    var fromNodeId = nodeStack[nodeStack.length - 1];

    if (items.length === 0) {
      /* The lane returned no items — show a fallback message and a "Show everything" button. */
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

    /* Show the lane's intro blurb — a short paragraph that sets the scene for
       the results about to appear. Defined per-lane in front-door-config.json under "laneIntros". */
    var intro      = config.laneIntros && config.laneIntros[laneId];
    var introBubble = appendSpecBubble(intro ? intro.blurb : 'Here\'s what\'s most relevant:');
    scrollToElement(introBubble);

    /* Wait 320ms so the visitor can read the intro blurb before the cards appear. */
    setTimeout(function () {
      var zone = document.getElementById('fd-interaction');
      zone.innerHTML = '';

      /* Cards are grouped into "buckets" by type: Work, Case Study, Project, Document.
         The bucket labels and frame text come from front-door-config.json under "buckets".
         bucketOrder defines which type appears first. */
      var bucketDefs  = config.buckets    || {};
      var bucketOrder = config.bucketOrder || ['work', 'case-study', 'project', 'document'];
      var firstCard   = null; /* track the first card so we can focus it at the end */

      bucketOrder.forEach(function (bucketType) {
        var def = bucketDefs[bucketType];
        if (!def) return; /* skip if this bucket type has no label/frame defined */

        /* Only build a section if there are items of this type in the results. */
        var bucketItems = items.filter(function (item) { return item.type === bucketType; });
        if (bucketItems.length === 0) return;

        /* Build a <div> section for this bucket with a heading and subheading. */
        var section = document.createElement('div');
        section.className = 'fd-bucket';

        var heading = document.createElement('h4');
        heading.className = 'fd-bucket-label';
        heading.textContent = def.label; /* e.g. "Where Spec's done this directly" */

        var frame = document.createElement('p');
        frame.className = 'fd-bucket-frame';
        frame.textContent = def.frame; /* e.g. "Roles where this was the day-to-day." */

        section.appendChild(heading);
        section.appendChild(frame);

        /* Build the grid of cards for this bucket. */
        var grid = document.createElement('div');
        grid.className = 'fd-cards';
        bucketItems.forEach(function (item) {
          grid.appendChild(buildCard(item, laneId));
        });
        section.appendChild(grid);
        zone.appendChild(section);

        /* Grab the first focusable card across all buckets. */
        if (!firstCard) firstCard = grid.querySelector('[tabindex="0"]');
      });

      /* Back and Start-over buttons at the bottom of the results. */
      var controls = document.createElement('div');
      controls.className = 'fd-lane-controls';

      var back = document.createElement('button');
      back.type = 'button';
      back.className = 'fd-back-btn';
      back.textContent = '← Back';
      /* Clicking Back re-renders the node the visitor came from. */
      back.addEventListener('click', function () { goBackToNode(fromNodeId); });
      controls.appendChild(back);

      var restart = document.createElement('button');
      restart.type = 'button';
      restart.className = 'fd-restart-btn';
      restart.textContent = '↺ Start over';
      restart.addEventListener('click', restartConversation);
      controls.appendChild(restart);

      zone.appendChild(controls);

      /* Focus the first card so keyboard users can tab through results immediately. */
      if (firstCard) firstCard.focus({ preventScroll: true });
    }, 320);
  }

  /* goBackToNode — re-renders a conversation node as if the visitor just arrived there.
     Used by the "← Back" button in lane results.

     Finds nodeId in the nodeStack, trims everything after it (so going back
     doesn't leave stale breadcrumbs), then calls goToNode() to re-render it. */
  function goBackToNode(nodeId) {
    document.getElementById('fd-dialogue').innerHTML = ''; /* wipe bubbles */
    var idx = nodeStack.lastIndexOf(nodeId);
    if (idx >= 0) nodeStack = nodeStack.slice(0, idx); /* trim stack up to (not including) nodeId */
    goToNode(nodeId);
  }

  /* buildCard — creates a single portfolio item card for the lane results view.
     item:   one entry from portfolio-index.json
     laneId: the current lane (used to pick any lens text specific to this audience)

     Returns a <div> element that:
       - shows the item's type badge, title, summary, and optional lens text
       - is keyboard-focusable and clickable if the item has a valid route on the page */
  function buildCard(item, laneId) {
    /* Human-readable labels for each portfolio item type. */
    var typeLabels = {
      'work':       'Work',
      'case-study': 'Case Study',
      'project':    'Project',
      'document':   'Document'
    };

    /* getRouting() figures out which tab and anchor this item lives on.
       If it can't find the item on the page, routing will be null and the
       card will be non-clickable (display only). */
    var routing = getRouting(item, laneId);

    var card = document.createElement('div');
    card.className = 'fd-card';

    /* fd-card-inner holds all the visible text content. It's a separate div
       so the CSS can style the text area without affecting the card's click region. */
    var inner = document.createElement('div');
    inner.className = 'fd-card-inner';

    /* Type badge: "Work", "Case Study", "Project", or "Document". */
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

    /* lensByAudience is an optional per-lane reframing of the item.
       E.g. for the "people-hr" lane, a case study might have a lens like
       "This one is about the EOR side specifically." It's shown in a
       smaller, lighter paragraph below the summary. */
    var lens = item.lensByAudience && item.lensByAudience[laneId];
    if (lens) {
      var lensEl = document.createElement('p');
      lensEl.className = 'fd-card-lens';
      lensEl.textContent = lens;
      inner.appendChild(lensEl);
    }

    card.appendChild(inner);

    /* If we found a valid route (tab + anchor), make the card clickable.
       Clicking or pressing Enter/Space collapses the overlay and jumps to that item. */
    if (routing) {
      card.setAttribute('tabindex', '0');
      card.setAttribute('role', 'button');
      card.setAttribute('aria-label', 'View ' + item.title);

      /* Capture the routing values now — they won't change, and capturing here
         avoids a closure-in-loop bug if the card's route changed later. */
      var routeTab    = routing.tab;
      var routeAnchor = routing.anchor;

      var go = function () {
        collapse();
        doDeepLink(routeTab, routeAnchor);
      };
      card.addEventListener('click', go);
      /* Keyboard users expect Enter and Space to activate a role="button" element. */
      card.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); }
      });
    }

    return card;
  }


  /* ===========================================================================
     LANE QUERY ENGINE — the scoring and filtering system
     This is the heart of Digital Spec's curation logic.

     Given a laneId (e.g. "people-hr"), it returns an ordered list of portfolio
     items that best match what that lane is looking for.

     The pipeline has 6 steps:
       1. Domain filter   — keep only items whose domains match the lane's include list
       2. Audience filter — drop items that explicitly opted out of this lane
       3. Score           — count how many of the item's evidence tags appear in the lane's boost list
       4. Group by type   — split into buckets: work / case-study / project / document
       5. Sort            — within each bucket: pinned first, then score desc, then newest first
       6. Cap             — limit each bucket to its cap; apply overall maxItems ceiling
  =========================================================================== */
  function queryLane(laneId) {
    var lane           = lanesData[laneId];
    var includeDomains = lane.include.domains;  /* e.g. ["people-hr", "implementation-onboarding"] */
    var boostEvidence  = lane.boost.evidence;   /* e.g. ["cross-functional-influence", "process-design"] */
    var overallCap     = lane.maxItems || null; /* safety ceiling — lane won't show more than this many items total */

    /* ── Bucket caps ──────────────────────────────────────────────────────────
       Each lane can have its own per-type caps, overriding the global defaults
       defined in lanes.json under "_bucketCaps".

       Example: the documentation lane has a document cap of 7, so more writing
       samples can show there even though the global default for documents is 2.

       We build a final bucketCaps object by starting from the global defaults
       and applying any lane-level overrides on top. */
    var BUCKET_ORDER   = ['work', 'case-study', 'project', 'document'];
    var globalDefaults = lanesData._bucketCaps || { 'work': 6, 'case-study': 4, 'project': 4, 'document': 2 };
    var bucketCaps     = {};
    BUCKET_ORDER.forEach(function (t) {
      bucketCaps[t] = (lane.bucketCaps && lane.bucketCaps[t] !== undefined)
        ? lane.bucketCaps[t]           /* lane-level override wins */
        : (globalDefaults[t] !== undefined ? globalDefaults[t] : 4); /* fall back to global default */
    });

    /* ── Step 1: Domain filter ────────────────────────────────────────────────
       Keep items whose domains list overlaps with the lane's include.domains list.
       An item with domains ["people-hr", "technical-writing"] will pass the
       people-hr lane's filter because "people-hr" is in includeDomains. */
    var matched = portfolioIndex.filter(function (item) {
      return item.domains.some(function (d) { return includeDomains.indexOf(d) >= 0; });
    });

    /* ── Step 2: audienceExclude filter ──────────────────────────────────────
       Some items have opted out of specific lanes even though their domains match.
       E.g. the People Practice Playbooks have people-hr domain but are excluded
       from the people-hr lane because they're surfaced via the Playbooks routing instead.
       audienceExclude is an array of lane ids the item should never appear in. */
    matched = matched.filter(function (item) {
      return !item.audienceExclude || item.audienceExclude.indexOf(laneId) < 0;
    });

    /* ── Step 3: Score each item ──────────────────────────────────────────────
       Score = number of the item's evidence tags that appear in the lane's boost list.
       Higher score = more relevant to this lane's hiring manager.

       Also flag "pinned" items — audiencePin is a list of lanes where this item
       should always appear at the top, regardless of score. It's reserved for
       genuine edge cases (the TAXONOMY.md documents when it's appropriate to use). */
    function dateKey(s) {
      /* Turn a dateEnd value into a sortable string.
         "present" → "9999-99" so current roles always sort newest.
         null/undefined → "0000-00" so undated items sort oldest. */
      return s === 'present' ? '9999-99' : (s || '0000-00');
    }

    matched = matched.map(function (item) {
      var score  = item.evidence.filter(function (e) { return boostEvidence.indexOf(e) >= 0; }).length;
      var pinned = !!(item.audiencePin && item.audiencePin.indexOf(laneId) >= 0);
      return { item: item, score: score, pinned: pinned };
    });

    /* ── Step 4: Group by type (bucket) ──────────────────────────────────────
       Separate items into four lists by their type field. */
    var buckets = {};
    BUCKET_ORDER.forEach(function (t) { buckets[t] = []; });
    matched.forEach(function (x) {
      var t = x.item.type;
      if (buckets[t]) buckets[t].push(x);
      else buckets[t] = [x]; /* handle any type not in BUCKET_ORDER */
    });

    /* ── Step 5: Sort within each bucket ─────────────────────────────────────
       Priority order:
         1. Pinned items always come first (audiencePin).
         2. Higher score = higher up (more evidence tags matched = more relevant).
         3. If scores are equal, newer dateEnd wins (more recent work first). */
    BUCKET_ORDER.forEach(function (t) {
      buckets[t].sort(function (a, b) {
        if (a.pinned !== b.pinned) return a.pinned ? -1 : 1; /* pinned beats unpinned */
        if (b.score  !== a.score)  return b.score - a.score;  /* higher score first */
        /* Tie-break by date — compare as strings because they're in YYYY-MM format. */
        var ka = dateKey(a.item.dateEnd), kb = dateKey(b.item.dateEnd);
        return kb < ka ? -1 : kb > ka ? 1 : 0;
      });
    });

    /* ── Step 6: Apply caps and assemble final results ────────────────────────
       For each bucket:
         - Pinned items are always included (they beat the cap).
         - Unpinned items fill the remaining slots up to the bucket cap.
         - The overall cap (maxItems) is a final ceiling across all buckets combined.

       Result order: all work items, then all case studies, then projects, then documents.
       This is the order visitors see the cards in. */
    var results    = [];
    var totalCount = 0;

    BUCKET_ORDER.forEach(function (t) {
      var cap      = bucketCaps[t];
      var bucket   = buckets[t] || [];
      var pinned   = bucket.filter(function (x) { return  x.pinned; });
      var unpinned = bucket.filter(function (x) { return !x.pinned; });
      var remain   = Math.max(0, cap - pinned.length); /* how many unpinned slots are left after pinned items */
      var kept     = pinned.concat(unpinned.slice(0, remain)); /* pinned + first N unpinned */

      kept.forEach(function (x) {
        /* Only add if we haven't hit the lane's overall maxItems ceiling. */
        if (overallCap === null || totalCount < overallCap) {
          results.push(x.item);
          totalCount++;
        }
      });
    });

    return results;
  }


  /* ===========================================================================
     ROUTING — figuring out which tab and anchor an item lives on
  =========================================================================== */

  /* getRouting — given a portfolio item, returns { tab: "...-tab", anchor: "#..." }
     so we know where to deeplink when the visitor clicks the card.

     The tab is discovered dynamically by looking at the page — this means a new
     id prefix (like "advisory-" or "doc-") works automatically without any rule here.

     Returns null if the item has no anchor, or if its element isn't found on the page. */
  function getRouting(item, laneId) {
    var anchor = item.anchor;
    if (!anchor) return null;

    /* Some items have section-level deep links — if this lane has a section preference
       for this item (sectionsByLane), drill down to the first recommended section. */
    if (laneId && item.sectionsByLane && item.sectionsByLane[laneId]) {
      var sections = item.sectionsByLane[laneId];
      if (sections.length > 0) anchor = anchor + '-s' + sections[0];
    }

    /* Normalise: if the anchor doesn't start with '#', use the pageAnchor field instead.
       (The index stores some anchors without the leading # for legacy reasons.) */
    if (anchor.charAt(0) !== '#') anchor = item.pageAnchor;
    if (!anchor) return null;

    /* Find the element in the DOM, then walk up to its containing .tab-pane,
       then find the tab button that activates that pane. */
    var el   = document.getElementById(anchor.slice(1)); /* strip the leading # */
    var pane = el && el.closest('.tab-pane');
    /* The tab nav uses <a href="#paneid"> links; querySelector finds the right one. */
    var tab  = pane && document.querySelector('#myTab a[href="#' + pane.id + '"]');

    return tab ? { tab: tab.id, anchor: anchor } : null;
  }

  /* doDeepLink — collapses the overlay, switches to the right tab, and scrolls to an anchor.
     tabId:  the id of the tab button to activate (e.g. "playbooks-tab"), or null
     anchor: a CSS selector like "#doc-people-practice-playbook-vol-3", or undefined

     The tricky part: if the tab needs to switch, we have to wait for the transition
     (~150ms) to finish before scrolling. Otherwise we scroll to the wrong position
     because the tab's content hasn't painted yet.

     switchToTab() is defined in the main portfolio script. */
  function doDeepLink(tabId, anchor) {
    var reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    function scrollToAnchor() {
      if (!anchor) return;
      history.replaceState(null, '', anchor); /* update URL bar without a page reload */
      var el = document.querySelector(anchor);
      if (el) el.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'start' });
    }

    /* If there's no tab to switch to (or switchToTab isn't available), just scroll. */
    if (!tabId || typeof switchToTab !== 'function') {
      if (anchor) setTimeout(scrollToAnchor, 80);
      return;
    }

    var tabEl    = document.getElementById(tabId);
    var isActive = tabEl && tabEl.classList.contains('active'); /* is the target tab already showing? */

    if (anchor && !isActive && tabEl) {
      /* The tab needs to switch. Listen for the 'tabshown' event that the main
         portfolio script fires when a tab finishes its transition, then scroll. */
      tabEl.addEventListener('tabshown', function onShown() {
        tabEl.removeEventListener('tabshown', onShown); /* one-time listener */
        scrollToAnchor();
      });
    }

    switchToTab(tabId); /* tell the main script to switch tabs */

    if (anchor && isActive) {
      /* Target tab is already active — no transition to wait for, just scroll after
         a short delay to let the browser settle. */
      setTimeout(scrollToAnchor, 80);
    }
  }


  /* ===========================================================================
     KEYBOARD ACCESSIBILITY — focus trap and Escape key
     When the overlay is open, keyboard users should not be able to Tab past it
     into the page behind. This is called a "focus trap" and is required for
     any modal dialog (WCAG 2.1 success criterion 2.1.2).
  =========================================================================== */
  function handleKeydown(e) {
    /* Escape closes the overlay. */
    if (e.key === 'Escape') { collapse(); return; }
    if (e.key !== 'Tab') return; /* ignore all other keys */

    /* Collect all focusable elements inside the overlay. */
    var overlay   = document.getElementById('fd-overlay');
    var focusable = overlay.querySelectorAll(
      'button:not([disabled]),[tabindex]:not([tabindex="-1"])'
    );
    var arr   = Array.prototype.slice.call(focusable); /* convert NodeList to a real array */
    if (arr.length === 0) return;

    var first = arr[0];
    var last  = arr[arr.length - 1];

    /* If Shift+Tab on the first element, loop to the last. */
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault(); last.focus();
    /* If Tab on the last element, loop to the first. */
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault(); first.focus();
    }
    /* Otherwise, let Tab work normally within the overlay. */
  }


  /* ===========================================================================
     SCROLL HELPER — smooth-scrolls the overlay's panel to bring an element
     into view. Used after appending a new speech bubble.

     el: the element to scroll to
     The overlay's scrollable container is #fd-scroll. We scroll it rather than
     the whole page, so the portfolio behind doesn't move. */
  function scrollToElement(el) {
    var scroll = document.getElementById('fd-scroll');
    if (!scroll || !el) return;
    var reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    requestAnimationFrame(function () {
      /* Calculate how far the element is from the top of the scroll container,
         then scroll that far. The -8 is a small offset for visual breathing room. */
      var elRect     = el.getBoundingClientRect();
      var scrollRect = scroll.getBoundingClientRect();
      var newTop     = scroll.scrollTop + elRect.top - scrollRect.top - 8;
      scroll.scrollTo({ top: Math.max(0, newTop), behavior: reduced ? 'auto' : 'smooth' });
    });
  }

})(); /* end of IIFE — everything above stays inside this private scope */
