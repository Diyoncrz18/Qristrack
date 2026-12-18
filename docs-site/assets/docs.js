/* Dokumentasi QRISTrack: membangun bilah atas, navigasi, daftar isi, pencarian.
   Halaman cukup berisi <article class="doc">; navigasi hanya diatur di NAV. */
(function () {
  'use strict';

  var REPO = 'https://github.com/Diyoncrz18/Qristrack';
  var NAV = [
    ['Memulai', [['index', 'Pengenalan'], ['instalasi', 'Instalasi'], ['konfigurasi', 'Konfigurasi']]],
    ['Panduan Pengguna', [['menghubungkan-hp', 'Menghubungkan HP'], ['qris-dan-tagihan', 'QRIS dan Tagihan']]],
    ['Panduan Developer', [['rest-api', 'REST API'], ['webhook', 'Webhook dan Events'], ['sdk-dan-mcp', 'SDK dan MCP']]],
    ['Operasional', [['backup-dan-retensi', 'Backup dan Retensi'], ['postgres-supabase', 'Postgres dan Supabase'],
      ['keamanan', 'Keamanan']]]
  ];

  var PAGES = [];
  NAV.forEach(function (g) {
    g[1].forEach(function (it) { PAGES.push({ slug: it[0], title: it[1], group: g[0] }); });
  });
  var slugNow = document.body.getAttribute('data-page') || 'index';
  var now = PAGES.filter(function (p) { return p.slug === slugNow; })[0] || PAGES[0];
  var isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);

  function url(slug) { return slug + '.html'; }
  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function slugify(s) {
    return s.toLowerCase().trim().replace(/[^a-z0-9\s-]/g, '').replace(/\s+/g, '-').replace(/-+/g, '-');
  }
  function svg(d, size) {
    size = size || 18;
    return '<svg width="' + size + '" height="' + size + '" viewBox="0 0 24 24" fill="none" stroke="currentColor"' +
      ' stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + d + '"/></svg>';
  }
  var I = {
    search: 'M11 18a7 7 0 100-14 7 7 0 000 14zM20 20l-4-4',
    sun: 'M12 16a4 4 0 100-8 4 4 0 000 8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4',
    moon: 'M21 12.8A9 9 0 1111.2 3a7 7 0 009.8 9.8z',
    menu: 'M4 7h16M4 12h16M4 17h16',
    ext: 'M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 01-1 1H5a1 1 0 01-1-1V7a1 1 0 011-1h5',
    note: 'M12 22a10 10 0 100-20 10 10 0 000 20zM12 16v-5M12 8h.01',
    tip: 'M9 18h6M10 22h4M12 2a7 7 0 00-4 12.7V16h8v-1.3A7 7 0 0012 2z',
    warn: 'M12 3l10 18H2zM12 10v5M12 18h.01',
    home: 'M3 11l9-7 9 7v9a1 1 0 01-1 1h-5v-6H9v6H4a1 1 0 01-1-1z'
  };
  var GH = '<svg width="18" height="18" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82a7.6 7.6 0 014 0c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0016 8c0-4.42-3.58-8-8-8z"/></svg>';
  var LOGO = '<svg width="26" height="26" viewBox="0 0 17 17" aria-hidden="true">' +
    '<path fill="currentColor" fill-rule="evenodd" d="M0 0h7v7h-7zM1 1v5h5v-5zM2 2h3v3h-3zM10 0h7v7h-7zM11 1v5h5v-5zM12 2h3v3h-3zM0 10h7v7h-7zM1 11v5h5v-5zM2 12h3v3h-3z"/>' +
    '<path fill="var(--accent)" fill-rule="evenodd" d="M11 11h5v5h-5zM12 12v3h3v-3zM13 13h1v1h-1z"/></svg>';

  var article = document.querySelector('article.doc');
  var main = document.querySelector('main');
  if (!article || !main) return;
  main.id = main.id || 'konten';
  document.title = now.title + ' · QRISTrack Docs';

  /* --- bilah atas --- */
  var top = document.createElement('header');
  top.className = 'topbar';
  top.innerHTML =
    '<button class="tb-btn menu-btn" type="button" aria-label="Buka navigasi" aria-expanded="false" aria-controls="sidebar">' + svg(I.menu, 20) + '</button>' +
    '<a class="brand" href="' + url('index') + '">' + LOGO + '<b>QRISTrack</b><span>Docs</span></a>' +
    '<button class="tb-btn search-btn" type="button" aria-label="Cari dokumentasi" aria-haspopup="dialog">' + svg(I.search) +
    '<span class="lbl">Cari dokumentasi</span><kbd>' + (isMac ? '⌘K' : 'Ctrl K') + '</kbd></button>' +
    '<button class="tb-btn theme-btn" type="button" aria-label="Ganti tema terang atau gelap">' +
    '<span class="sun">' + svg(I.sun) + '</span><span class="moon">' + svg(I.moon) + '</span></button>' +
    // Disajikan server QRISTrack di /panduan/: beri jalan pulang ke dasbor.
    (location.pathname.indexOf('/panduan/') === 0
      ? '<a class="tb-btn gh-btn" href="/dashboard">' + svg(I.home) + '<span class="lbl">Dasbor</span></a>' : '') +
    '<a class="tb-btn gh-btn" href="' + REPO + '" target="_blank" rel="noopener">' + GH + '<span class="lbl">GitHub</span></a>';

  var skip = document.createElement('a');
  skip.className = 'skip';
  skip.href = '#konten';
  skip.textContent = 'Lewati ke konten';

  /* --- navigasi kiri --- */
  var side = document.createElement('nav');
  side.className = 'sidebar';
  side.id = 'sidebar';
  side.setAttribute('aria-label', 'Navigasi dokumentasi');
  side.innerHTML = NAV.map(function (g) {
    return '<h2>' + esc(g[0]) + '</h2><ul>' + g[1].map(function (it) {
      var cur = it[0] === now.slug ? ' aria-current="page"' : '';
      return '<li><a href="' + url(it[0]) + '"' + cur + '>' + esc(it[1]) + '</a></li>';
    }).join('') + '</ul>';
  }).join('');
  var scrim = document.createElement('div');
  scrim.className = 'scrim';

  /* --- judul kecil di atas h1 --- */
  var h1 = article.querySelector('h1');
  if (h1 && !article.querySelector('.kicker')) {
    var k = document.createElement('p');
    k.className = 'kicker';
    k.textContent = now.group;
    h1.parentNode.insertBefore(k, h1);
  }

  /* --- callout, tabel, blok kode --- */
  [].forEach.call(article.querySelectorAll('.callout-t'), function (t) {
    var box = t.parentNode;
    var kind = box.classList.contains('warn') ? 'warn' : box.classList.contains('tip') ? 'tip' : 'note';
    t.insertAdjacentHTML('afterbegin', svg(I[kind]));
  });
  [].forEach.call(article.querySelectorAll('table'), function (t) {
    var w = document.createElement('div');
    w.className = 'table-wrap' + (t.rows[0] && t.rows[0].cells.length > 2 ? ' wide' : '');
    t.parentNode.insertBefore(w, t);
    w.appendChild(t);
  });
  [].forEach.call(article.querySelectorAll('pre'), function (pre) {
    var wrap = document.createElement('div');
    wrap.className = 'code';
    if (pre.dataset.lang) wrap.setAttribute('data-lang', pre.dataset.lang);
    pre.parentNode.insertBefore(wrap, pre);
    wrap.appendChild(pre);
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'copy';
    b.textContent = 'Salin';
    b.addEventListener('click', function () {
      var text = pre.innerText.replace(/\n$/, '');
      var done = function () {
        b.textContent = 'Tersalin';
        b.classList.add('done');
        setTimeout(function () { b.textContent = 'Salin'; b.classList.remove('done'); }, 1600);
      };
      if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(done);
      else {
        var ta = document.createElement('textarea');
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand('copy'); done(); } catch (e) { /* biarkan */ }
        ta.remove();
      }
    });
    wrap.appendChild(b);
  });

  /* --- daftar isi kanan + jangkar judul --- */
  var heads = [].slice.call(article.querySelectorAll('h2, h3'));
  heads.forEach(function (h) {
    if (!h.id) h.id = slugify(h.textContent);
    var a = document.createElement('a');
    a.className = 'anchor';
    a.href = '#' + h.id;
    a.setAttribute('aria-label', 'Tautan ke bagian ' + h.textContent);
    a.textContent = '#';
    h.insertBefore(a, h.firstChild);
  });
  var toc = document.createElement('aside');
  toc.className = 'toc';
  toc.setAttribute('aria-label', 'Di halaman ini');
  var src = url(now.slug);
  toc.innerHTML = (heads.length ? '<h2>Di halaman ini</h2><ul>' + heads.map(function (h) {
    return '<li><a class="' + (h.tagName === 'H3' ? 'l3' : 'l2') + '" href="#' + h.id + '">' +
      esc(h.textContent.replace(/^#/, '')) + '</a></li>';
  }).join('') + '</ul>' : '') +
    '<div class="toc-meta"><ul>' +
    '<li><a href="' + REPO + '/edit/main/docs-site/' + src + '" target="_blank" rel="noopener">Sunting halaman ini ' + svg(I.ext, 13) + '</a></li>' +
    '<li><a href="' + REPO + '/issues/new" target="_blank" rel="noopener">Laporkan masalah ' + svg(I.ext, 13) + '</a></li>' +
    '<li><a href="' + REPO + '" target="_blank" rel="noopener">Beri bintang di GitHub ' + svg(I.ext, 13) + '</a></li>' +
    '</ul></div>';

  /* --- sebelum/sesudah dan kaki --- */
  var idx = PAGES.indexOf(now);
  var prev = PAGES[idx - 1], next = PAGES[idx + 1];
  var pager = document.createElement('nav');
  pager.className = 'pager';
  pager.setAttribute('aria-label', 'Halaman sebelum dan sesudah');
  pager.innerHTML =
    (prev ? '<a class="prev" href="' + url(prev.slug) + '"><small>Sebelumnya</small><span>' + esc(prev.title) + '</span></a>' : '') +
    (next ? '<a class="next" href="' + url(next.slug) + '"><small>Berikutnya</small><span>' + esc(next.title) + '</span></a>' : '');
  var foot = document.createElement('footer');
  foot.className = 'docfoot';
  foot.innerHTML = 'Lisensi MIT. QRISTrack berbasis <a href="https://github.com/budimanw1/qris-listener" ' +
    'target="_blank" rel="noopener">qris-listener</a> karya Indra.';
  main.appendChild(pager);
  main.appendChild(foot);

  /* --- susun kerangka --- */
  var shell = document.createElement('div');
  shell.className = 'shell';
  main.parentNode.insertBefore(shell, main);
  shell.appendChild(side);
  shell.appendChild(main);
  shell.appendChild(toc);
  document.body.insertBefore(top, shell);
  document.body.insertBefore(skip, top);
  document.body.appendChild(scrim);

  /* --- penanda bagian aktif saat menggulir --- */
  var tocLinks = [].slice.call(toc.querySelectorAll('ul a[href^="#"]'));
  function spy() {
    var cur = heads[0];
    for (var i = 0; i < heads.length; i++) {
      if (heads[i].getBoundingClientRect().top < 120) cur = heads[i]; else break;
    }
    if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4) cur = heads[heads.length - 1];
    tocLinks.forEach(function (a) { a.classList.toggle('active', cur && a.getAttribute('href') === '#' + cur.id); });
  }
  // Id judul baru ada setelah skrip ini jalan, jadi browser belum bisa melompat ke #bagian saat memuat.
  var target = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (target) target.scrollIntoView();
  if (heads.length) {
    // Cukup murah untuk dihitung langsung: hanya beberapa belas judul per halaman.
    window.addEventListener('scroll', spy, { passive: true });
    window.addEventListener('load', spy);
    spy();
  }

  /* --- tema --- */
  top.querySelector('.theme-btn').addEventListener('click', function () {
    var next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    try { localStorage.setItem('qris-theme', next); } catch (e) { /* mode privat */ }
  });

  /* --- laci navigasi di layar sempit --- */
  var menuBtn = top.querySelector('.menu-btn');
  function setNav(open) {
    document.body.classList.toggle('nav-open', open);
    menuBtn.setAttribute('aria-expanded', String(open));
    menuBtn.setAttribute('aria-label', open ? 'Tutup navigasi' : 'Buka navigasi');
  }
  menuBtn.addEventListener('click', function () { setNav(!document.body.classList.contains('nav-open')); });
  scrim.addEventListener('click', function () { setNav(false); });
  side.addEventListener('click', function (e) { if (e.target.closest('a')) setNav(false); });

  /* --- pencarian --- */
  var dlg = document.createElement('dialog');
  dlg.className = 'search';
  dlg.setAttribute('aria-label', 'Cari dokumentasi');
  dlg.innerHTML =
    '<div class="search-f">' + svg(I.search, 20) +
    '<input type="search" placeholder="Cari: webhook, pairing, backup..." aria-label="Kata kunci" ' +
    'autocomplete="off" spellcheck="false" role="combobox" aria-expanded="true" aria-controls="search-r">' +
    '<kbd>Esc</kbd></div><ul class="search-r" id="search-r" role="listbox"></ul>' +
    '<div class="search-foot"><span><kbd>↑</kbd> <kbd>↓</kbd> pilih</span><span><kbd>Enter</kbd> buka</span></div>';
  document.body.appendChild(dlg);
  var input = dlg.querySelector('input');
  var list = dlg.querySelector('.search-r');
  var index = null, hits = [], sel = 0;

  // Isi pencarian diambil dari halaman lain saat pertama dibuka; di file:// cukup judul halaman.
  function loadIndex() {
    if (index) return Promise.resolve(index);
    return Promise.all(PAGES.map(function (p) {
      return fetch(url(p.slug)).then(function (r) { return r.text(); }).then(function (html) {
        var art = new DOMParser().parseFromString(html, 'text/html').querySelector('article');
        var out = [{ p: p, t: p.title, x: (art.querySelector('.lead') || art.querySelector('p') || {}).textContent || '', id: '' }];
        [].forEach.call(art.querySelectorAll('h2, h3'), function (h) {
          var text = '', n = h.nextElementSibling;
          while (n && !/^H[23]$/.test(n.tagName) && text.length < 400) { text += ' ' + n.textContent; n = n.nextElementSibling; }
          out.push({ p: p, t: h.textContent.trim(), x: text.replace(/\s+/g, ' ').trim(), id: h.id || slugify(h.textContent) });
        });
        return out;
      }).catch(function () { return [{ p: p, t: p.title, x: '', id: '' }]; });
    })).then(function (all) { index = [].concat.apply([], all); return index; });
  }
  function mark(text, words) {
    var out = esc(text);
    words.forEach(function (w) {
      out = out.replace(new RegExp('(' + esc(w).replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi'), '<mark>$1</mark>');
    });
    return out;
  }
  function snippet(text, w) {
    var i = text.toLowerCase().indexOf(w);
    if (i < 0) return text.slice(0, 140);
    var s = Math.max(0, i - 40);
    return (s ? '...' : '') + text.slice(s, s + 140);
  }
  function render() {
    var q = input.value.trim().toLowerCase();
    var words = q.split(/\s+/).filter(Boolean);
    if (!words.length) {
      hits = PAGES.map(function (p) { return { p: p, t: p.title, x: p.group, id: '' }; });
    } else {
      hits = (index || []).map(function (e) {
        var hay = (e.t + ' ' + e.x + ' ' + e.p.title).toLowerCase();
        if (!words.every(function (w) { return hay.indexOf(w) > -1; })) return null;
        var inTitle = words.every(function (w) { return e.t.toLowerCase().indexOf(w) > -1; });
        return { e: e, s: (inTitle ? 2 : 0) + (e.id ? 0 : 1) };
      }).filter(Boolean).sort(function (a, b) { return b.s - a.s; }).slice(0, 12).map(function (h) { return h.e; });
    }
    sel = 0;
    if (!hits.length) {
      list.innerHTML = '<li class="search-empty">Tidak ada hasil untuk "' + esc(input.value.trim()) + '".</li>';
      return;
    }
    list.innerHTML = hits.map(function (h, i) {
      var x = words.length ? snippet(h.x, words[0]) : h.x;
      return '<li><a role="option" id="r' + i + '" href="' + url(h.p.slug) + (h.id ? '#' + h.id : '') + '"' +
        (i === 0 ? ' aria-selected="true"' : '') + '><span class="r-p">' + esc(h.p.group + ' / ' + h.p.title) + '</span>' +
        '<span class="r-t">' + mark(h.t, words) + '</span>' + (x ? '<span class="r-x">' + mark(x, words) + '</span>' : '') +
        '</a></li>';
    }).join('');
    input.setAttribute('aria-activedescendant', 'r0');
  }
  function move(d) {
    var items = list.querySelectorAll('a');
    if (!items.length) return;
    items[sel].removeAttribute('aria-selected');
    sel = (sel + d + items.length) % items.length;
    items[sel].setAttribute('aria-selected', 'true');
    items[sel].scrollIntoView({ block: 'nearest' });
    input.setAttribute('aria-activedescendant', 'r' + sel);
  }
  function openSearch() {
    if (dlg.open) return;
    setNav(false);
    dlg.showModal();
    input.select();
    render();
    loadIndex().then(render);
  }
  input.addEventListener('input', render);
  input.addEventListener('keydown', function (e) {
    // Tanpa ini Escape pertama di input type=search hanya mengosongkan teks.
    if (e.key === 'Escape') { e.preventDefault(); dlg.close(); }
    else if (e.key === 'ArrowDown') { e.preventDefault(); move(1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); move(-1); }
    else if (e.key === 'Enter') {
      var a = list.querySelectorAll('a')[sel];
      if (a) { e.preventDefault(); dlg.close(); location.href = a.href; }
    }
  });
  list.addEventListener('click', function (e) { if (e.target.closest('a')) dlg.close(); });
  dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });
  top.querySelector('.search-btn').addEventListener('click', openSearch);
  document.addEventListener('keydown', function (e) {
    var typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName);
    if ((e.key === 'k' || e.key === 'K') && (e.metaKey || e.ctrlKey)) { e.preventDefault(); openSearch(); }
    else if (e.key === '/' && !typing && !dlg.open) { e.preventDefault(); openSearch(); }
    else if (e.key === 'Escape' && document.body.classList.contains('nav-open')) setNav(false);
  });
})();
