// roadmap.js: draws the roadmap boards.
//
// What it does: a board is a row of columns, such as "Now building" and
// "Up next", with a list of items in each. This file draws two of them on
// index.html: one on the About tab and one on the Playbooks tab.
//
// Why it exists: so a board can be updated by editing one small list, without
// touching the page itself.
//
// What it connects to:
// - index.html has an empty box for each board. The box has the class
//   "roadmap-board", and its data-src label names the file to read.
// - roadmap.json holds the About tab's items. playbooks-roadmap.json holds the
//   Playbooks tab's items. JSON is a plain text way of writing lists that code
//   can read.
// - portfolio.css sets the colours and spacing. Its names start with "rm-",
//   short for roadmap.
//
// The order things happen in: find the boxes, fetch each box's list, draw the
// columns, then show the box. The last line of code starts it all off.
//
// Everything sits inside one wrapper function that runs straight away. That
// keeps the names used here from clashing with names in the site's other
// scripts.
(function () {

  // Makes one piece of the page, called an element. A heading, a link and a
  // list are all elements.
  // tag is the kind of element. cls is its style name. text is its words.
  // The last two can be left out.
  // Why: we make lots of elements below, and this saves repeating three steps.
  // textContent puts the words in as plain text. If a title ever contained
  // code, it would show as words and never run.
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text) node.textContent = text;
    return node;
  }

  // Turns a computer-style date, like 2026-12-21, into "21 Dec 2026".
  // Why "T00:00:00" is added: it means midnight where the visitor is. Without
  // it, the browser would use midnight in London's winter time (UTC), and
  // visitors in the Americas would see the day before.
  // If the date can't be understood, we show it exactly as it was typed.
  // "en-GB" gives the British order: day, month, year.
  function formatDate(iso) {
    var d = new Date(iso + 'T00:00:00');
    if (isNaN(d)) return iso;
    return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
  }

  // Draws one item in a column: its title, then any extras it has.
  // Only the title is required. An item with no note or date just skips them.
  function renderItem(item) {
    var li = el('li', 'rm-item');
    var title;
    // The title is a link if there is somewhere to go. Work marked notPublic
    // isn't on the site yet, so it gets plain text even if a link was typed in.
    if (item.link && !item.notPublic) {
      title = el('a', 'rm-title', item.title);
      title.href = item.link;
      // Links that start with http: or https: go to another website, so they
      // open in a new browser tab. "noopener" stops that other site from being
      // able to control our page.
      if (/^https?:/.test(item.link)) { title.target = '_blank'; title.rel = 'noopener'; }
    } else {
      title = el('span', 'rm-title', item.title);
    }
    li.appendChild(title);
    // The optional extras: a "Not public yet" tag, a note, and a date.
    // The date is stored twice. Visitors see the friendly version, and
    // dateTime keeps the computer-style one for software that reads the page.
    if (item.notPublic) li.appendChild(el('span', 'rm-tag', 'Not public yet'));
    if (item.note) li.appendChild(el('p', 'rm-note', item.note));
    if (item.date) {
      var time = el('time', 'rm-date', formatDate(item.date));
      time.dateTime = item.date;
      li.appendChild(time);
    }
    return li;
  }

  // Draws one whole board. "section" is the board's empty box on the page.
  // The code inside isn't indented (pushed to the right) like the others. It was
  // written for one board, then wrapped in this function when the Playbooks tab
  // got a board too, and the spacing was never updated. It runs the same.
  function renderBoard(section) {
  var root = section.querySelector('.rm-columns');
  // Fetching means asking the website for a file. It takes a moment, so each
  // "then" below is a step that waits for the one before it.
  // First step: if the file didn't arrive properly, stop with an error.
  // Otherwise, read the JSON list out of it.
  fetch(section.dataset.src)
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (data) {
      // Second step: draw the columns, in the order the file lists them.
      // Each column gets a heading with a count of its items. Under that goes
      // the list, or a short message if the column is empty.
      data.columns.forEach(function (col) {
        var column = el('div', 'rm-column rm-' + col.id);
        var head = el('h3', 'rm-column-head', col.label);
        head.appendChild(el('span', 'rm-count', String(col.items.length)));
        column.appendChild(head);
        if (col.items.length) {
          var list = el('ul', 'rm-list');
          col.items.forEach(function (item) { list.appendChild(renderItem(item)); });
          column.appendChild(list);
        } else {
          column.appendChild(el('p', 'rm-empty', col.empty || 'Nothing here right now.'));
        }
        root.appendChild(column);
      });

      // The line under the board: when it was last updated, and a "suggest
      // something" link. Each part only shows if the file includes it.
      var foot = el('p', 'rm-foot');
      if (data.updated) foot.appendChild(document.createTextNode('Updated ' + formatDate(data.updated) + '. '));
      if (data.suggest && data.suggest.link) {
        var a = el('a', null, data.suggest.label + ' →');
        a.href = data.suggest.link;
        a.target = '_blank';
        a.rel = 'noopener';
        foot.appendChild(a);
      }
      root.after(foot);
      // The box starts out hidden in index.html. We only show it now, when
      // the board is completely drawn.
      section.hidden = false;
    })
    // If any step above failed, we end up here and do nothing on purpose.
    // The box is still hidden, so visitors never see an empty frame.
    .catch(function () { /* leave the board hidden */ });
  }

  // Start here: find every board box that names a file, and draw each one.
  // This is why a new board needs no new code. Add a box to the page and a JSON
  // file, and this line picks it up.
  document.querySelectorAll('.roadmap-board[data-src]').forEach(renderBoard);
})();
