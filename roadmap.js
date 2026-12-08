// "Now & next" board on the About tab. Reads roadmap.json and fills
// #roadmap-root. If the file can't be loaded, the whole section stays hidden
// rather than showing an empty frame.
(function () {
  var root = document.getElementById('roadmap-root');
  if (!root) return;
  var section = root.closest('.roadmap-board');

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text) node.textContent = text;
    return node;
  }

  function formatDate(iso) {
    var d = new Date(iso + 'T00:00:00');
    if (isNaN(d)) return iso;
    return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
  }

  function renderItem(item) {
    var li = el('li', 'rm-item');
    var title;
    if (item.link && !item.notPublic) {
      title = el('a', 'rm-title', item.title);
      title.href = item.link;
      if (/^https?:/.test(item.link)) { title.target = '_blank'; title.rel = 'noopener'; }
    } else {
      title = el('span', 'rm-title', item.title);
    }
    li.appendChild(title);
    if (item.notPublic) li.appendChild(el('span', 'rm-tag', 'Not public yet'));
    if (item.note) li.appendChild(el('p', 'rm-note', item.note));
    if (item.date) {
      var time = el('time', 'rm-date', formatDate(item.date));
      time.dateTime = item.date;
      li.appendChild(time);
    }
    return li;
  }

  fetch('roadmap.json')
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (data) {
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
      if (section) section.hidden = false;
    })
    .catch(function () { /* leave the section hidden */ });
})();
