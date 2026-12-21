// ============================================================================
// BDD Smell Detector — dashboard SPA (vanilla JS, no dependencies)
//
// Efficiency rules this file follows:
//  * one delegated click handler (data-action) instead of per-row listeners
//  * only the active view renders; others are marked dirty and render on entry
//  * large tables are paginated, search inputs are debounced
//  * auto-refresh polls /api/results/version (a few bytes) and downloads the
//    full results only when they changed, and never while the tab is hidden
// ============================================================================
(() => {
  'use strict';

  // --------------------------------------------------------------- helpers
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmt = (n) => Number(n || 0).toLocaleString();
  const pct = (part, whole) => (whole ? Math.round((part / whole) * 100) : 0);
  const icon = (name, cls = '') => `<svg class="${cls}"><use href="#i-${name}"/></svg>`;
  const encPath = (p) => String(p).split('/').map(encodeURIComponent).join('/');
  const debounce = (fn, ms = 160) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
  const SEVS = ['High', 'Medium', 'Low'];
  const SEV_RANK = { High: 0, Medium: 1, Low: 2 };
  const sevKey = (s) => (SEV_RANK[s] === undefined ? 'Medium' : s);

  const store = {
    get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch (_) { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (_) { /* private mode */ } },
    raw(k) { try { return localStorage.getItem(k); } catch (_) { return null; } },
  };

  function relTime(iso) {
    if (!iso) return '—';
    const d = new Date(iso); if (isNaN(d)) return '—';
    const s = Math.round((Date.now() - d.getTime()) / 1000);
    if (s < 45) return 'just now';
    if (s < 3600) return `${Math.round(s / 60)} min ago`;
    if (s < 86400) return `${Math.round(s / 3600)} h ago`;
    if (s < 86400 * 7) return `${Math.round(s / 86400)} d ago`;
    return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
  }
  const fullTime = (iso) => { const d = new Date(iso); return isNaN(d) ? '' : d.toLocaleString(); };
  function splitPath(name) {
    const i = String(name).lastIndexOf('/');
    return i < 0 ? ['', name] : [name.slice(0, i + 1), name.slice(i + 1)];
  }

  // ----------------------------------------------------------------- state
  const settings = {
    autoRefresh: store.get('set.autoRefresh', true),
    notify: store.raw('showNotifications') !== 'false' && store.get('set.notify', true),
    guide: store.get('set.guide', true),
  };
  const state = {
    token: store.raw('token') || '',
    user: store.get('user', null),
    project: null,
    results: null, version: null, derived: null,
    disk: null,                       // /api/specs listing
    trace: null, traceMode: store.get('traceMode', 'tfidf'), traceRunning: false,
    history: null, historySmells: null,
    admin: { users: null, logs: null, stats: null, tab: 'users' },
    view: 'overview', query: {}, dirty: new Set(),
    drawer: { name: null, sev: '', line: null, content: '' },
    pages: {},
    specFilter: 'all', specSort: 'findings', specQuery: '',
    smellQuery: '', smellSev: '', smellCat: '',
    traceFilter: '', traceSeg: '', traceQuery: '',
    actQuery: '', actAction: '',
  };
  const gs = store.get('gs', { opened: false, mapped: false, exported: false });
  const markGuide = (k) => { if (!gs[k]) { gs[k] = true; store.set('gs', gs); if (state.view === 'overview') renderGuide(); } };

  // ------------------------------------------------------------------- api
  async function api(url, opts = {}) {
    const headers = { Authorization: `Bearer ${state.token}`, ...(opts.headers || {}) };
    if (opts.body && !(opts.body instanceof FormData) && !headers['Content-Type']) headers['Content-Type'] = 'application/json';
    let res;
    try { res = await fetch(url, { ...opts, headers }); }
    catch (_) { throw new Error('Could not reach the dashboard server. Check that it is still running, then try again.'); }
    if (res.status === 401) { signOutLocal(); throw new Error('Your session has expired. Please sign in again.'); }
    return res;
  }
  async function apiJson(url, opts) {
    const res = await api(url, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.message || data.error || `Request failed (${res.status})`);
    return data;
  }
  function signOutLocal() {
    try { localStorage.removeItem('token'); localStorage.removeItem('user'); } catch (_) { /* ignore */ }
    window.location.href = '/login';
  }

  // ---------------------------------------------------------------- toasts
  function toast(message, type = 'info') {
    if (!settings.notify && type !== 'error') return;
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.innerHTML = icon(type === 'success' ? 'check' : type === 'error' ? 'alert' : 'info') + `<span>${esc(message)}</span>`;
    $('#toasts').appendChild(el);
    setTimeout(() => { el.classList.add('out'); setTimeout(() => el.remove(), 250); }, type === 'error' ? 6000 : 3200);
  }

  // --------------------------------------------------------------- tooltip
  const tip = $('#tooltip');
  document.addEventListener('mouseover', (e) => {
    const t = e.target.closest('[data-tip]');
    if (!t) return;
    tip.textContent = t.getAttribute('data-tip');
    tip.hidden = false;
  });
  document.addEventListener('mousemove', (e) => {
    if (tip.hidden) return;
    if (!e.target.closest('[data-tip]')) { tip.hidden = true; return; }
    const pad = 14, w = tip.offsetWidth, h = tip.offsetHeight;
    let x = e.clientX + pad, y = e.clientY + pad;
    if (x + w > innerWidth - 8) x = e.clientX - w - pad;
    if (y + h > innerHeight - 8) y = e.clientY - h - pad;
    tip.style.left = `${x}px`; tip.style.top = `${y}px`;
  });
  document.addEventListener('scroll', () => { tip.hidden = true; }, true);
  // The element under the pointer is often replaced by a click (drawer opens,
  // view re-renders) -- never leave its tooltip stranded on screen.
  document.addEventListener('click', () => { tip.hidden = true; }, true);
  window.addEventListener('hashchange', () => { tip.hidden = true; });

  // ------------------------------------------------------------ derivation
  function derive() {
    const tests = (state.results && state.results.tests) || [];
    const byName = new Map();
    const byType = new Map();
    const sevTotals = { High: 0, Medium: 0, Low: 0 };
    let withFindings = 0, clean = 0, errors = 0, findings = 0;
    // Distinct places (spec + line) with at least one finding. One long step
    // can trip several overlapping rules, so this is the number of spots to fix.
    const places = new Set();
    for (const t of tests) {
      const smells = t.smellDetails || [];
      const sev = { High: 0, Medium: 0, Low: 0 };
      const types = new Map();
      for (const s of smells) {
        const k = sevKey(s.severity);
        sev[k]++; sevTotals[k]++;
        places.add(`${t.name}\u0000${s.line || 0}`);
        types.set(s.type, (types.get(s.type) || 0) + 1);
        let g = byType.get(s.type);
        if (!g) { g = { type: s.type, severity: k, items: [], files: new Set(), source: 'detector' }; byType.set(s.type, g); }
        g.items.push({ file: t.name, line: s.line, step: s.detail, reason: s.reason, value: s.value || s.word || s.url || s.path || s.resource || s.keyword || '' });
        g.files.add(t.name);
      }
      findings += smells.length;
      const status = String(t.status || '').toUpperCase();
      if (status === 'ERROR') errors++; else if (smells.length) withFindings++; else clean++;
      byName.set(t.name, { test: t, sev, total: smells.length,
        topTypes: [...types.entries()].sort((a, b) => b[1] - a[1]) });
    }
    // Mapping-level smells become visible here once a mapping has been run.
    if (state.trace && Array.isArray(state.trace.mapping_smells)) {
      const implPath = new Map((state.trace.unmapped_impls || []).map((u) => [`${u.function}|${u.line}`, u.path]));
      for (const r of state.trace.mapping_smells) {
        let g = byType.get(r.smell);
        const severity = r.smell === 'Orphaned Step' ? 'High' : 'Medium';
        if (!g) { g = { type: r.smell, severity, items: [], files: new Set(), source: 'mapping' }; byType.set(r.smell, g); }
        const isImpl = r.smell === 'Unmapped Step Implementation';
        g.items.push({ file: r.file, line: r.line, step: r.step_text, reason: r.exact_fix, value: r.matched_text,
          implPath: isImpl ? implPath.get(`${r.matched_text}|${r.line}`) : null });
        g.files.add(r.file);
      }
    }
    state.derived = { tests, byName, byType, sevTotals, withFindings, clean, errors, findings, places: places.size };
  }

  // ------------------------------------------------------------ data loads
  async function loadResults({ auto = false } = {}) {
    try {
      const [res, ver] = await Promise.all([
        api('/api/results?t=' + Date.now() + (auto ? '&auto=1' : '')),
        apiJson('/api/results/version').catch(() => ({ version: null })),
      ]);
      if (res.status === 404) { state.results = { tests: [] }; }
      else if (!res.ok) throw new Error(`Could not load results (${res.status})`);
      else state.results = await res.json();
      state.version = ver.version;
    } catch (e) {
      if (!auto) toast(e.message, 'error');
      state.results = state.results || { tests: [] };
    }
    derive();
    refreshChrome();
    invalidate('overview', 'specs', 'smells', 'reports', 'history');
    renderActive();
    if (state.drawer.name) renderDrawer();
  }
  async function loadDisk() {
    try { state.disk = (await apiJson('/api/specs')).specs || []; } catch (_) { state.disk = state.disk || []; }
  }
  async function loadProject() {
    try {
      const p = await apiJson('/api/project');
      state.project = p;
      $('#projectCard').title = `Specs folder: ${p.specs_dir}`;
      // Offer the Deep (Sentence-BERT) mode only when the server can run it.
      const deep = (p.mapping_modes || []).includes('sbert');
      $('#modeSbert').hidden = !deep;
      if (!deep && state.traceMode === 'sbert') state.traceMode = 'tfidf';
      // Deep is the most accurate mode (Experiment 1), so it is the default
      // whenever the server can run it and the viewer has not picked a mode.
      if (deep && store.raw('traceMode') === null) state.traceMode = 'sbert';
      invalidate('traceability');
      $('#projectInfo').innerHTML = [
        ['Project', p.name], ['Type', p.kind], ['Project root', p.project_root],
        ['Specs folder', p.specs_dir], ['Results file', p.results_file],
      ].map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('');
    } catch (_) { /* informational only */ }
    await loadSource();
  }

  // Which file set is shown: the project, or one upload (analysed on its own).
  const plural = (n, word) => `${fmt(n)} ${word}${n === 1 ? '' : 's'}`;
  // One plain description of what is being analyzed, used everywhere it is shown.
  function scope() {
    const a = state.source || {};
    const files = plural(a.spec_count || 0, 'spec file');
    if (a.kind === 'upload') {
      return { upload: true, kind: 'Your upload', name: a.name, files,
        desc: `${files} you uploaded${a.created ? ` ${relTime(a.created)}` : ''}` };
    }
    if (a.builtin) {
      return { upload: false, kind: 'Example project', name: 'Example specs', files,
        desc: `${files} that come with this tool, written with smells on purpose` };
    }
    return { upload: false, kind: 'Gauge project', name: a.name, files, desc: `${files} in this Gauge project` };
  }
  async function loadSource() {
    let src;
    try { src = await apiJson('/api/source'); } catch (_) { return; }
    state.source = src.active;
    state.sources = src;
    renderScope();
    invalidate('upload');
  }
  function renderScope() {
    const s = scope();
    // Sidebar: "Working on ..."
    $('#projectKind').textContent = `Working on · ${s.kind}`;
    $('#projectName').textContent = s.name || '';
    $('#projectPath').textContent = s.files;
    $('#projectActions').innerHTML = (s.upload ? `<a href="#/upload?mode=add">${icon('plus')}Add files</a>` : '')
      + `<a href="#/upload">${icon('layers')}Switch</a>`;
    $('#projectCard').classList.toggle('real', s.upload);
    $('#projectCard').hidden = false;
    // Every page: one line that says exactly which files the results are about.
    const banner = $('#sourceBanner');
    banner.innerHTML = `${icon(s.upload ? 'upload' : 'book')}<span><strong>Analyzing: ${esc(s.name)}</strong>
      <span class="muted">— ${esc(s.desc)}. Every page shows results for these files only.</span></span>
      <span class="banner-actions">${s.upload ? '<a class="btn btn-sm" href="#/upload?mode=add">Add files</a>' : ''}
      <a class="btn btn-sm${s.upload ? '' : ' btn-primary'}" href="#/upload">${s.upload ? 'Switch' : 'Analyze your own specs'}</a></span>`;
    banner.hidden = false;
    // The Re-analyze button names the files it will scan.
    const n = (state.source && state.source.spec_count) || 0;
    const btn = $('#analyzeAllBtn');
    if (!btn.disabled) btn.querySelector('span').textContent = `Re-analyze ${plural(n, 'file')}`;
    btn.title = `Scan all ${plural(n, 'spec file')} of “${s.name}” again (only these files)`;
    $('#specAddBtn').hidden = !s.upload;
  }

  // ------------------------------------------------------- new analysis
  function renderUpload() {
    const src = state.sources || {};
    const a = src.active || {};
    const isUp = a.kind === 'upload';
    $('#uploadMode').hidden = !isUp;
    if (isUp) {
      $('#modeAddName').textContent = a.name;
      $('#modeAddHint').textContent = `The new files join the ${plural(a.spec_count || 0, 'spec file')} already there, and all of them are analyzed together again. A file with the same name replaces the old version.`;
      const want = state.uploadMode || 'new';
      $$('input[name="uploadMode"]').forEach((r) => { r.checked = r.value === want; });
    } else state.uploadMode = 'new';
    setPending(state.pending || []);
    const ups = src.uploads || [];
    const showing = (kind, id) => (kind === 'project' ? a.kind !== 'upload' : a.kind === 'upload' && a.id === id);
    const row = (o) => `<li class="${o.on ? 'on' : ''}">
        <span class="set-icon">${icon(o.icon)}</span>
        <span class="set-text"><strong>${esc(o.name)}</strong><span class="muted small">${esc(o.meta)}</span></span>
        <span class="set-actions">${o.on ? '<span class="badge badge-accent">Showing now</span>' : `<button class="btn btn-sm" data-action="${o.action}" data-key="${esc(o.id || '')}">Open</button>`}
        ${o.del ? `<button class="btn btn-sm btn-ghost" data-action="delete-upload" data-key="${esc(o.id)}" data-name="${esc(o.name)}" aria-label="Delete ${esc(o.name)}">Delete</button>` : ''}</span></li>`;
    const projectRow = row({ icon: 'book', on: showing('project'), action: 'source-project',
      name: src.project_builtin ? 'Example specs' : src.project_name,
      meta: `${plural(src.project_spec_count || 0, 'spec file')} · ${src.project_builtin ? 'come with this tool' : 'Gauge project'}` });
    const upRows = ups.map((u) => row({ icon: 'upload', on: showing('upload', u.id), action: 'source-upload', id: u.id, del: true,
      name: u.name, meta: `${plural(u.spec_count || 0, 'spec file')} · uploaded ${relTime(u.created)}${u.uploaded_by ? ` by ${u.uploaded_by}` : ''}` }));
    $('#uploadHistory').innerHTML = `<ul class="sets">${upRows.join('')}${projectRow}</ul>`;
  }
  async function switchSource(body) {
    try {
      await apiJson('/api/source', { method: 'POST', body: JSON.stringify(body) });
      await reloadForSource();
      toast(body.kind === 'project' ? 'Showing the project again' : 'Showing the uploaded files', 'success');
    } catch (e) { toast(e.message, 'error'); }
  }
  // Everything shown belongs to one source; a mapping of another source is stale.
  async function reloadForSource() {
    state.trace = null; state.drawer.content = null;
    if (state.drawer.name) closeDrawer();
    await Promise.all([loadProject(), loadDisk(), loadResults()]);
    invalidate('overview', 'specs', 'smells', 'traceability', 'history', 'reports');
    renderActive();
  }
  async function deleteUpload(id, name) {
    if (!confirm(`Delete the upload “${name}”? Its files and results are removed; the project is not touched.`)) return;
    try {
      await apiJson(`/api/uploads/${encodeURIComponent(id)}`, { method: 'DELETE' });
      toast(`Deleted upload ${name}`, 'success');
      await reloadForSource();
    } catch (e) { toast(e.message, 'error'); }
  }

  // ------------------------------------------------------- chrome / router
  const ROUTES = {
    overview: ['Overview', 'What was found in the files you are working on'],
    upload: ['New analysis', 'Upload spec files or a whole Gauge project folder'],
    specs: ['Spec files', 'Every spec file and the smells found in it'],
    smells: ['Smells', 'Findings grouped by type, with what they mean and how to fix them'],
    traceability: ['Step → code', 'Which code runs each step (traceability)'],
    history: ['History', 'How the project changes from run to run'],
    reports: ['Reports', 'Download the analysis in the format you need'],
    settings: ['Settings', 'Display preferences and project details'],
    admin: ['Admin', 'Users and activity'],
  };
  function refreshChrome() {
    const d = state.derived;
    $('#navSpecCount').textContent = d && d.tests.length ? fmt(d.tests.length) : '';
    $('#navSmellCount').textContent = d && d.findings ? fmt(d.findings) : '';
    const ts = state.results && state.results.timestamp;
    $('#lastAnalyzed').textContent = ts ? `Analyzed ${relTime(ts)}` : 'Not analyzed yet';
    $('#lastAnalyzed').title = ts ? fullTime(ts) : '';
  }
  function invalidate(...views) { views.forEach((v) => state.dirty.add(v)); }

  function parseHash() {
    const raw = location.hash.replace(/^#\/?/, '');
    const [path, qs] = raw.split('?');
    const query = Object.fromEntries(new URLSearchParams(qs || ''));
    const [name, ...rest] = (path || 'overview').split('/');
    return { name: name || 'overview', param: rest.length ? decodeURIComponent(rest.join('/')) : null, query };
  }
  function onRoute() {
    const r = parseHash();
    if (r.name === 'spec' && r.param) {
      if (!$(`.view[data-view="${state.view}"]`).offsetParent) showView(state.view, {});
      openDrawer(r.param, r.query.line ? Number(r.query.line) : null);
      return;
    }
    closeDrawerUI();
    const name = ROUTES[r.name] ? r.name : 'overview';
    if (name === 'admin' && (!state.user || state.user.role !== 'admin')) { location.hash = '#/overview'; return; }
    showView(name, r.query);
  }
  function showView(name, query) {
    state.view = name; state.query = query || {};
    $('#view').dataset.current = name;
    $$('.view').forEach((v) => { v.hidden = v.dataset.view !== name; });
    $$('.nav-link, .new-analysis').forEach((a) => {
      if (a.dataset.route === name) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
    const [title, sub] = ROUTES[name];
    $('#pageTitle').textContent = title;
    $('#pageSubtitle').textContent = sub;
    document.title = `${title} · BDD Smell Detector`;
    applyQuery(name, state.query);
    state.dirty.add(name);
    renderActive();
    $('#app').classList.remove('nav-open');
    window.scrollTo(0, 0);
  }
  function applyQuery(name, q) {
    if (name === 'specs' && q.status) { state.specFilter = q.status; state.pages.specs = 1; }
    if (name === 'smells') {
      if (q.severity !== undefined) state.smellSev = q.severity;
      if (q.q !== undefined) { state.smellQuery = q.q; $('#smellSearch').value = q.q; }
    }
    if (name === 'traceability' && q.status !== undefined) state.traceFilter = q.status;
    if (name === 'upload') state.uploadMode = q.mode === 'add' ? 'add' : 'new';
  }
  function renderActive() {
    const v = state.view;
    if (!state.dirty.has(v)) return;
    state.dirty.delete(v);
    ({ overview: renderOverview, upload: renderUpload, specs: renderSpecs, smells: renderSmells, traceability: renderTrace,
      history: renderHistory, reports: renderReports, settings: renderSettings, admin: renderAdmin }[v] || (() => {}))();
  }

  // ------------------------------------------------------------ viz pieces
  function segbar(parts, { thin = false, label = '' } = {}) {
    const total = parts.reduce((s, p) => s + p.value, 0);
    if (!total) return thin ? '<div class="segbar thin"><span class="c-neutral" style="flex:1;opacity:.3"></span></div>' : '<div class="segbar-empty"></div>';
    const spans = parts.filter((p) => p.value > 0).map((p) => {
      const share = Math.round((p.value / total) * 100);
      const text = !thin && share >= 9 ? `${share}%` : '';
      return `<span class="${p.cls}${p.darkText ? ' dark-text' : ''}" style="flex:${p.value}" data-tip="${esc(`${p.label}: ${fmt(p.value)} (${share}%)`)}">${text}</span>`;
    }).join('');
    return `<div class="segbar${thin ? ' thin' : ''}" role="img" aria-label="${esc(label || parts.map((p) => `${p.label} ${p.value}`).join(', '))}">${spans}</div>`;
  }
  function legend(parts) {
    return `<div class="legend">${parts.map((p) => `<span class="legend-item"${p.tip ? ` data-tip="${esc(p.tip)}"` : ''}><span class="swatch ${p.cls}"></span>${esc(p.label)} <b>${fmt(p.value)}</b></span>`).join('')}</div>`;
  }
  function bars(items, { action, max } = {}) {
    if (!items.length) return '<p class="muted">Nothing to show yet.</p>';
    const top = max || Math.max(...items.map((i) => i.value), 1);
    return `<div class="bars">${items.map((i) => `
      <button class="bar-row" data-action="${action}" data-key="${esc(i.key)}" data-tip="${esc(i.tip || `${i.label}: ${fmt(i.value)}`)}">
        <span class="bar-label">${esc(i.label)}</span>
        <span class="bar-track"><span class="bar-fill" style="width:${Math.max(2, (i.value / top) * 100)}%"></span><span class="bar-val">${fmt(i.value)}</span></span>
      </button>`).join('')}</div>`;
  }
  const sevParts = (s) => [
    { label: 'High', value: s.High, cls: 'c-high', tip: 'Correctness or risk problems' },
    { label: 'Medium', value: s.Medium, cls: 'c-medium', darkText: true, tip: 'Readability and maintenance' },
    { label: 'Low', value: s.Low, cls: 'c-low', tip: 'Style and housekeeping' },
  ];
  const sevBadge = (s) => `<span class="badge badge-${sevKey(s).toLowerCase()}">${icon(s === 'High' ? 'alert' : s === 'Low' ? 'info' : 'alert')}${esc(sevKey(s))}</span>`;
  function pager(key, total, page, size) {
    const pages = Math.max(1, Math.ceil(total / size));
    if (total <= size) return total ? `<span>${fmt(total)} ${total === 1 ? 'item' : 'items'}</span>` : '';
    const from = (page - 1) * size + 1, to = Math.min(total, page * size);
    return `<span>${fmt(from)}–${fmt(to)} of ${fmt(total)}</span>
      <span class="pager-btns">
        <button class="btn btn-sm" data-action="page" data-pager="${key}" data-page="${page - 1}" ${page <= 1 ? 'disabled' : ''}>Previous</button>
        <button class="btn btn-sm" data-action="page" data-pager="${key}" data-page="${page + 1}" ${page >= pages ? 'disabled' : ''}>Next</button>
      </span>`;
  }
  function pageSlice(key, items, size) {
    const pages = Math.max(1, Math.ceil(items.length / size));
    const page = Math.min(Math.max(1, state.pages[key] || 1), pages);
    state.pages[key] = page;
    return { page, rows: items.slice((page - 1) * size, page * size) };
  }

  // ============================================================ OVERVIEW
  function renderOverview() {
    const d = state.derived; if (!d) return;
    const total = d.tests.length;
    $('#tSpecs').textContent = fmt(total);
    $('#tSpecsMeta').textContent = `${fmt(d.withFindings)} with smells · read, not executed`;
    $('#tClean').textContent = fmt(d.clean);
    $('#tCleanMeta').textContent = total ? `${pct(d.clean, total)}% of spec files` : 'no smells found';
    $('#tFindings').textContent = fmt(d.findings);
    $('#tFindingsMeta').textContent = d.findings ? `on ${plural(d.places, 'line')}` : 'across all spec files';
    $('#tFindingsMeta').title = 'One long step can break several related rules, so there are fewer lines to fix than smells.';
    $('#tHigh').textContent = fmt(d.sevTotals.High);

    const sp = sevParts(d.sevTotals);
    $('#ovSeverity').innerHTML = segbar(sp, { label: 'Smells by severity' }) + legend(sp);

    const types = [...d.byType.values()].filter((g) => g.source === 'detector')
      .sort((a, b) => b.items.length - a.items.length).slice(0, 8)
      .map((g) => ({ key: g.type, label: g.type, value: g.items.length, tip: `${g.type}: ${g.items.length} in ${g.files.size} spec(s) — ${smellInfo(g.type).description}` }));
    $('#ovTopSmells').innerHTML = bars(types, { action: 'go-smell' });
    const specs = [...d.byName.values()].sort((a, b) => b.total - a.total).slice(0, 8).filter((s) => s.total)
      .map((s) => ({ key: s.test.name, label: s.test.name, value: s.total, tip: `${s.test.name}: ${s.total} findings (${s.sev.High} High)` }));
    $('#ovTopSpecs').innerHTML = bars(specs, { action: 'open-spec' });
    renderMappingSnapshot();
    renderGuide();
  }
  function renderMappingSnapshot() {
    const el = $('#ovMapping'); const t = state.trace;
    if (!t) {
      el.innerHTML = `<div class="card-head"><h3>Spec ↔ code mapping</h3></div>
        <div class="notice info">${icon('link')}<div><strong>Not run yet in this session.</strong> Traceability matches every spec step to the code that implements it and finds steps with no code behind them.
        <div style="margin-top:10px"><a class="btn btn-sm btn-primary" href="#/traceability">Open Traceability ${icon('arrow')}</a></div></div></div>`;
      return;
    }
    const s = summaryCounts(t);
    const parts = mapParts(s);
    el.innerHTML = `<div class="card-head"><h3>Spec ↔ code mapping</h3><a href="#/traceability" class="card-link">Details ${icon('arrow')}</a></div>
      <p class="muted" style="margin-bottom:6px"><strong style="color:var(--ink)">${t.coverage}%</strong> of ${fmt(s.total)} steps map to an implementation · ${fmt(t.unmapped_impls.length)} implementation(s) unused</p>
      ${segbar(parts, { label: 'Mapping status' })}${legend(parts)}`;
  }
  function renderGuide() {
    $('#gettingStarted').hidden = !settings.guide;
    $('#introExplore').textContent = scope().upload ? 'See the results below' : 'Explore the example results first';
  }

  // =============================================================== SPECS
  function specRows() {
    const d = state.derived; if (!d) return [];
    const rows = new Map();
    for (const [name, info] of d.byName) rows.set(name, { name, info, disk: null });
    for (const f of state.disk || []) {
      const r = rows.get(f.name) || { name: f.name, info: null, disk: null };
      r.disk = f; rows.set(f.name, r);
    }
    for (const r of rows.values()) {
      r.changed = !!(r.disk && r.info && r.disk.contentHash && r.info.test.contentHash && r.disk.contentHash !== r.info.test.contentHash);
    }
    return [...rows.values()];
  }
  function renderSpecs() {
    $$('#specFilter .chip').forEach((c) => c.classList.toggle('active', c.dataset.filter === state.specFilter));
    $('#specSort').value = state.specSort;
    const q = state.specQuery.toLowerCase();
    let rows = specRows();
    const counts = { all: rows.length, findings: 0, high: 0, clean: 0, changed: 0 };
    rows.forEach((r) => {
      if (r.info && r.info.total) counts.findings++;
      if (r.info && r.info.sev.High) counts.high++;
      if (r.info && !r.info.total) counts.clean++;
      if (r.changed) counts.changed++;
    });
    $$('#specFilter .chip').forEach((c) => {
      const n = counts[c.dataset.filter];
      const label = c.dataset.label || (c.dataset.label = c.textContent.trim());
      c.innerHTML = `${esc(label)} <span class="count">${fmt(n)}</span>`;
    });
    rows = rows.filter((r) => {
      const f = state.specFilter;
      if (f === 'findings' && !(r.info && r.info.total)) return false;
      if (f === 'high' && !(r.info && r.info.sev.High)) return false;
      if (f === 'clean' && !(r.info && !r.info.total)) return false;
      if (f === 'changed' && !r.changed) return false;
      if (!q) return true;
      return r.name.toLowerCase().includes(q) || (r.info && r.info.topTypes.some(([t]) => t.toLowerCase().includes(q)));
    });
    const s = state.specSort;
    rows.sort((a, b) => {
      if (s === 'name') return a.name.localeCompare(b.name);
      if (s === 'recent') return String(b.info?.test.endTime || '').localeCompare(String(a.info?.test.endTime || ''));
      if (s === 'severity') return (b.info?.sev.High || 0) - (a.info?.sev.High || 0) || (b.info?.total || 0) - (a.info?.total || 0);
      return (b.info?.total ?? -1) - (a.info?.total ?? -1) || a.name.localeCompare(b.name);
    });
    const { page, rows: pageRows } = pageSlice('specs', rows, 50);
    $('#specRows').innerHTML = pageRows.length ? pageRows.map(specRowHtml).join('')
      : `<tr><td colspan="6" class="empty">${state.derived.tests.length ? 'No spec files match these filters.' : 'No results yet — press <strong>Re-analyze</strong>, or start a <a href="#/upload">new analysis</a>.'}</td></tr>`;
    $('#specPager').innerHTML = pager('specs', rows.length, page, 50);
  }
  function specRowHtml(r) {
    const [dir, base] = splitPath(r.name);
    const info = r.info;
    let sub = '';
    if (!info) sub = '<span class="sub">Not analyzed yet — re-analyze to include it</span>';
    else if (r.changed) sub = `<span class="sub" style="color:var(--warning-text)">${icon('alert')} Changed on disk since analysis</span>`;
    else if (String(info.test.status).toUpperCase() === 'ERROR') sub = `<span class="sub">${esc(info.test.message || 'Analysis error')}</span>`;
    const total = info ? info.total : null;
    const sev = info ? info.sev : { High: 0, Medium: 0, Low: 0 };
    const sevText = info ? (total ? SEVS.filter((k) => sev[k]).map((k) => `${sev[k]} ${k}`).join(' · ') : '<span class="badge badge-good">' + icon('check') + 'No findings</span>') : '—';
    const top = info ? info.topTypes.slice(0, 2).map(([t, n]) => `<span class="tag" data-tip="${esc(smellInfo(t).description)}">${esc(t)} · ${n}</span>`).join(' ') : '';
    return `<tr class="clickable" data-action="open-spec" data-key="${esc(r.name)}">
      <td><span class="spec-name"><span class="spec-dir">${esc(dir)}</span>${esc(base)}</span>${sub}</td>
      <td class="num"><strong>${total === null ? '—' : fmt(total)}</strong></td>
      <td style="min-width:150px">${info && total ? segbar(sevParts(sev), { thin: true }) + `<span class="sub">${sevText}</span>` : sevText}</td>
      <td>${top}</td>
      <td title="${esc(info ? fullTime(info.test.endTime) : '')}">${info ? relTime(info.test.endTime || info.test.startTime) : '—'}</td>
      <td class="actions-col"><span class="cell-actions">
        <button class="icon-btn sm" data-action="reanalyze" data-key="${esc(r.name)}" data-tip="Re-analyze only this file" aria-label="Re-analyze ${esc(r.name)}">${icon('refresh')}</button>
        ${scope().upload ? `<button class="icon-btn sm danger" data-action="remove-file" data-key="${esc(r.name)}" data-tip="Remove this file from the analysis" aria-label="Remove ${esc(r.name)} from the analysis">${icon('x')}</button>` : ''}
        <button class="icon-btn sm" data-action="open-spec" data-key="${esc(r.name)}" data-tip="Open findings and source" aria-label="Open ${esc(r.name)}">${icon('chevron')}</button>
      </span></td></tr>`;
  }

  // ============================================================== SMELLS
  function renderSmells() {
    const d = state.derived; if (!d) return;
    const catSel = $('#smellCat');
    if (catSel.options.length === 1) {
      catSel.insertAdjacentHTML('beforeend', Object.entries(SMELL_CATEGORIES).map(([k, c]) => `<option value="${k}">${esc(c.label)}</option>`).join(''));
    }
    catSel.value = state.smellCat;
    $$('#smellSev .chip').forEach((c) => c.classList.toggle('active', c.dataset.sev === state.smellSev));
    const q = state.smellQuery.toLowerCase();
    let groups = [...d.byType.values()].filter((g) => {
      const info = smellInfo(g.type);
      if (state.smellSev && g.severity !== state.smellSev) return false;
      if (state.smellCat && info.category !== state.smellCat) return false;
      if (!q) return true;
      return g.type.toLowerCase().includes(q) || info.description.toLowerCase().includes(q)
        || g.items.some((i) => String(i.file).toLowerCase().includes(q) || String(i.step || '').toLowerCase().includes(q));
    });
    groups.sort((a, b) => SEV_RANK[a.severity] - SEV_RANK[b.severity] || b.items.length - a.items.length);
    const openTypes = new Set($$('#smellList details[open]').map((x) => x.dataset.type));
    $('#smellList').innerHTML = groups.length ? groups.map((g) => smellGroupHtml(g, openTypes.has(g.type) || groups.length === 1)).join('')
      : `<div class="card empty-state">${icon('search')}<h3>No smells match</h3><p class="muted">${d.findings ? 'Try clearing the filters.' : 'Analyze your specs to see findings here.'}</p></div>`;
    renderCatalog();
  }
  function smellGroupHtml(g, open) {
    const info = smellInfo(g.type);
    // Fix texts are often occurrence-specific ('Parameterize "Jann18"…'). Only
    // present one as general advice when every occurrence shares it; otherwise
    // label it an example and show each row's own fix.
    const reasons = new Set(g.items.map((i) => i.reason).filter(Boolean));
    const fix = (g.items.find((i) => i.reason) || {}).reason || '';
    const sharedFix = reasons.size === 1;
    const shown = g.items.slice(0, 200);
    const sevCls = g.severity.toLowerCase();
    return `<details class="smell-item" data-type="${esc(g.type)}"${open ? ' open' : ''}>
      <summary>
        <span class="smell-stripe c-${sevCls}"></span>
        <div>
          <div class="smell-title"><strong>${esc(g.type)}</strong>${sevBadge(g.severity)}<span class="tag">${esc(info.categoryLabel)}</span>${g.source === 'mapping' ? '<span class="badge badge-accent">from mapping</span>' : ''}</div>
          <p class="smell-desc">${esc(info.description)}</p>
        </div>
        <div class="smell-stats">
          <span class="smell-count">${fmt(g.items.length)}<small>in ${fmt(g.files.size)} file${g.files.size === 1 ? '' : 's'}</small></span>
          ${icon('chevron', 'chev')}
        </div>
      </summary>
      ${fix ? `<div class="fix">${icon('check')}<span><strong>${sharedFix ? 'How to fix' : 'Example fix'}:</strong> ${esc(fix)}${sharedFix ? '' : ' <span class="muted">— each occurrence below has its own suggestion.</span>'}</span></div>` : ''}
      <div class="occurrences"><table class="table"><thead><tr><th>File</th><th class="num">Line</th><th>Step / detail</th></tr></thead><tbody>
        ${shown.map((i) => {
          const act = i.implPath ? `data-action="open-impl" data-path="${esc(i.implPath)}" data-line="${Number(i.line) || 0}"`
            : `data-action="open-spec" data-key="${esc(i.file)}" data-line="${Number(i.line) || 0}"`;
          return `<tr class="clickable" ${act}><td><span class="spec-name">${esc(i.file)}</span></td><td class="num">${i.line || '—'}</td>
            <td><span class="step-text">${esc(i.step || i.value || '')}</span>${i.value && i.step && i.value !== i.step ? `<span class="sub">${esc(i.value)}</span>` : ''}${!sharedFix && i.reason ? `<span class="row-fix">${esc(i.reason)}</span>` : ''}</td></tr>`;
        }).join('')}
        ${g.items.length > shown.length ? `<tr><td colspan="3" class="empty">…and ${fmt(g.items.length - shown.length)} more. Narrow the search to see them.</td></tr>` : ''}
      </tbody></table></div>
    </details>`;
  }
  function renderCatalog() {
    const body = $('#catalogBody'); if (body.dataset.done && body.dataset.n === String(state.derived.byType.size)) return;
    const found = state.derived.byType;
    const byCat = {};
    for (const [type, [cat, desc]] of Object.entries(SMELL_CATALOG)) (byCat[cat] = byCat[cat] || []).push([type, desc]);
    body.innerHTML = `<div class="catalog-grid">${Object.entries(SMELL_CATEGORIES).map(([cat, c]) => `
      <div class="catalog-cat"><h4 data-tip="${esc(c.hint)}">${esc(c.label)}</h4></div>
      ${(byCat[cat] || []).map(([type, desc]) => {
        const g = found.get(type);
        return `<div class="catalog-entry${g ? '' : ' absent'}"><strong>${g ? `<span class="sev-dot sev-${g.severity.toLowerCase()}"></span>` : ''}${esc(type)}${g ? ` <span class="badge badge-neutral">${fmt(g.items.length)}</span>` : ''}</strong><span class="muted">${esc(desc)}</span></div>`;
      }).join('')}`).join('')}</div>`;
    body.dataset.done = '1'; body.dataset.n = String(found.size);
  }

  // ======================================================== TRACEABILITY
  function summaryCounts(t) {
    const w = Number(t.weak_threshold) || 0.65;
    let mapped = 0, weak = 0, orphan = 0;
    for (const l of t.links) {
      if (l.status !== 'MAPPED') orphan++; else if (Number(l.similarity) < w) weak++; else mapped++;
    }
    return { total: t.links.length, mapped, weak, orphan, w };
  }
  const mapParts = (s) => [
    { label: 'Mapped', value: s.mapped, cls: 'c-good', tip: `Similarity ≥ ${s.w}` },
    { label: 'Weak', value: s.weak, cls: 'c-warning', darkText: true, tip: `Mapped, but similarity below ${s.w}` },
    { label: 'Orphaned', value: s.orphan, cls: 'c-critical', tip: 'No implementation similar enough' },
  ];
  const linkStatus = (l, w) => (l.status !== 'MAPPED' ? 'orphan' : Number(l.similarity) < w ? 'weak' : 'mapped');
  const STATUS_BADGE = {
    mapped: `<span class="badge badge-good">${icon('check')}Mapped</span>`,
    weak: `<span class="badge badge-warn" data-tip="Maps, but the wording has drifted from the implementation">${icon('alert')}Weak</span>`,
    orphan: `<span class="badge badge-bad" data-tip="No implementation is similar enough — the step may have no code">${icon('x')}Orphaned</span>`,
  };
  const SEGMENTS = [
    ['User Action', 'c-s1', 'A person does something (click, enter, open…)'],
    ['System Action', 'c-s2', 'The system acts, or a precondition is set up'],
    ['System Response', 'c-s3', 'An outcome is checked or verified'],
    ['Not Identified', 'c-neutral', 'The step’s role could not be determined'],
  ];

  const MODE_INFO = {
    tfidf: { label: 'Fast', doing: 'by word overlap (fast)', time: 'usually a few seconds' },
    combined: { label: 'Semantic', doing: 'with word meaning (semantic)', time: 'usually ~30 s the first time' },
    sbert: { label: 'Deep', doing: 'with whole-sentence meaning (Sentence-BERT)', time: 'usually ~20 s the first time' },
  };
  async function runMapping() {
    if (state.traceRunning) return;
    state.traceRunning = true;
    const btn = $('#runMappingBtn'); btn.disabled = true; btn.classList.add('busy');
    const started = Date.now();
    const mode = state.traceMode;
    const how = MODE_INFO[mode] || MODE_INFO.tfidf;
    $('#traceBody').innerHTML = `<div class="card loading-card"><strong>Mapping ${how.doing}…</strong>
      <div class="progress"></div><span class="muted" id="traceElapsed">0 s · ${how.time}; later runs are cached.</span></div>`;
    const timer = setInterval(() => { const el = $('#traceElapsed'); if (el) el.firstChild.textContent = `${Math.round((Date.now() - started) / 1000)} s · `; }, 500);
    const elapsedNode = $('#traceElapsed'); elapsedNode.innerHTML = `<span>0 s · </span>${elapsedNode.textContent.replace(/^0 s · /, '')}`;
    try {
      state.trace = await apiJson('/api/traceability?representation=' + encodeURIComponent(mode));
      state.pages.trace = 1;
      markGuide('mapped');
      derive();
      invalidate('overview', 'smells', 'reports', 'history');
      toast(`Mapped ${state.trace.summary.mapped} of ${state.trace.summary.total_steps} steps${state.trace.from_cache ? ' (cached)' : ''}`, 'success');
    } catch (e) {
      toast(`Mapping failed: ${e.message}`, 'error');
    } finally {
      clearInterval(timer);
      state.traceRunning = false;
      btn.disabled = false; btn.classList.remove('busy');
      state.dirty.add('traceability');
      if (state.view === 'traceability') renderActive();
      if (state.drawer.name) renderDrawer();
    }
  }
  function renderTrace() {
    $$('#traceMode button').forEach((b) => { const on = b.dataset.mode === state.traceMode; b.classList.toggle('active', on); b.setAttribute('aria-checked', String(on)); });
    const t = state.trace;
    if (state.traceRunning) return;
    if (!t) return;
    const notice = $('#traceNotice');
    notice.hidden = !(t.mapping_applicable === false && t.mapping_notice);
    notice.innerHTML = notice.hidden ? '' : `${icon('info')}<span>${esc(t.mapping_notice)}</span>`;
    $('#traceMeta').textContent = `${(MODE_INFO[t.representation] || MODE_INFO.tfidf).label} · threshold ${Number(t.threshold ?? 0.5).toFixed(2)} · ${fmt(t.links.length)} steps · ${t.from_cache ? 'from cache' : `computed in ${Number(t.duration_seconds).toFixed(1)} s`}`;
    const s = summaryCounts(t);
    const parts = mapParts(s);
    const segs = SEGMENTS.map(([label, cls, tipText]) => ({ label, cls, value: (t.segment_counts || {})[label] || 0, tip: tipText }));
    const segOptions = ['<option value="">All segments</option>'].concat(SEGMENTS.map(([l]) => `<option ${state.traceSeg === l ? 'selected' : ''}>${esc(l)}</option>`)).join('');
    $('#traceBody').innerHTML = `
      <div class="tiles tiles-6">
        ${tile('Steps', fmt(s.total), 'specification steps compared')}
        ${tile('Mapped', fmt(s.mapped), `similarity ≥ ${s.w}`, 'mapped')}
        ${tile('Weak', fmt(s.weak), 'mapped, wording drifted', 'weak')}
        ${tile('Orphaned', fmt(s.orphan), 'no matching code', 'orphan')}
        ${tile('Coverage', `${t.coverage}%`, 'steps with a mapping')}
        ${tile('Unused code', fmt(t.unmapped_impls.length), 'implementations no spec uses')}
      </div>
      <div class="grid-2" style="margin-top:18px">
        <div class="card"><div class="card-head"><h3>Mapping status</h3><span class="hint" data-tip="Mapped ≥ ${s.w}; Weak: mapped but below ${s.w}; Orphaned: below ${Number(t.threshold ?? 0.5).toFixed(2)}">How is this decided?</span></div>${segbar(parts, { label: 'Mapping status' })}${legend(parts)}</div>
        <div class="card"><div class="card-head"><h3>What steps do</h3><span class="hint" data-tip="Each step is labelled by its role: who acts, or whether it checks an outcome">Segments</span></div>${segbar(segs, { label: 'Step segments' })}${legend(segs)}</div>
      </div>
      <div class="toolbar" style="margin-top:18px">
        <label class="search"><svg><use href="#i-search"/></svg><input type="search" id="traceSearch" placeholder="Search steps, specs or implementations…  ( / )" value="${esc(state.traceQuery)}" autocomplete="off"></label>
        <div class="chips" id="traceFilter">
          ${[['', 'All', s.total], ['mapped', 'Mapped', s.mapped], ['weak', 'Weak', s.weak], ['orphan', 'Orphaned', s.orphan]].map(([k, l, n]) =>
            `<button class="chip${state.traceFilter === k ? ' active' : ''}" data-action="trace-filter" data-key="${k}">${l} <span class="count">${fmt(n)}</span></button>`).join('')}
        </div>
        <select class="select" id="traceSeg" aria-label="Filter by segment">${segOptions}</select>
      </div>
      <div class="table-card" style="margin-top:10px"><div class="table-scroll"><table class="table">
        <thead><tr><th>Status</th><th>Spec step</th><th>Implementation</th><th>Similarity</th><th><span class="hint" data-tip="How clearly the best match beats the runner-up">Confidence</span></th><th>Segment</th></tr></thead>
        <tbody id="traceRows"></tbody></table></div><div class="pager" id="tracePager"></div></div>
      <div class="card" style="margin-top:18px">
        <div class="card-head"><h3>Unused implementations</h3><span class="hint" data-tip="Step code or concepts that no specification step uses — possibly dead code">${fmt(t.unmapped_impls.length)} found</span></div>
        ${t.unmapped_impls.length ? `<div class="bars">${t.unmapped_impls.map((u) => `
          <button class="bar-row" data-action="open-impl" data-path="${esc(u.path || '')}" data-line="${Number(u.line) || 0}" ${u.path ? '' : 'disabled'}>
            <span class="bar-label"><span class="step-text">${esc(u.step_text)}</span></span>
            <span class="code-link">${esc(u.kind === 'concept' ? 'concept' : u.function + '()')} · ${esc(u.file)}:${Number(u.line) || ''} ${u.path ? icon('external') : ''}</span>
          </button>`).join('')}</div>` : '<p class="muted">None — every implementation is used by at least one spec step.</p>'}
      </div>`;
    const search = $('#traceSearch');
    search.addEventListener('input', debounce(() => { state.traceQuery = search.value; state.pages.trace = 1; renderTraceRows(); }));
    $('#traceSeg').addEventListener('change', (e) => { state.traceSeg = e.target.value; state.pages.trace = 1; renderTraceRows(); });
    renderTraceRows();
  }
  function tile(label, value, meta, status) {
    const dot = status ? `<span class="swatch ${status === 'mapped' ? 'c-good' : status === 'weak' ? 'c-warning' : 'c-critical'}"></span>` : '';
    return `<div class="tile"><span class="tile-label">${dot}${esc(label)}</span><span class="tile-value">${value}</span><span class="tile-meta">${esc(meta)}</span></div>`;
  }
  function filteredLinks() {
    const t = state.trace; const w = Number(t.weak_threshold) || 0.65;
    const q = state.traceQuery.toLowerCase();
    return t.links.filter((l) => {
      if (state.traceFilter && linkStatus(l, w) !== state.traceFilter) return false;
      if (state.traceSeg && l.segment !== state.traceSeg) return false;
      if (!q) return true;
      return [l.step_text, l.spec_file, l.impl_function, l.mapped_implementation, l.scenario].some((x) => String(x || '').toLowerCase().includes(q));
    });
  }
  function renderTraceRows() {
    $$('#traceFilter .chip').forEach((c) => c.classList.toggle('active', c.dataset.key === state.traceFilter));
    const t = state.trace; const w = Number(t.weak_threshold) || 0.65;
    const links = filteredLinks();
    const { page, rows } = pageSlice('trace', links, 50);
    const segCls = Object.fromEntries(SEGMENTS.map(([l, c]) => [l, c]));
    $('#traceRows').innerHTML = rows.length ? rows.map((l) => {
      const st = linkStatus(l, w);
      const sim = Number(l.similarity) || 0;
      const conf = Number(l.confidence) || 0;
      const confLabel = st === 'orphan' ? '—' : conf < 0.4 ? 'Low' : conf < 0.75 ? 'Medium' : 'High';
      const impl = st === 'orphan'
        ? `<span class="muted">No match</span><span class="sub">closest: ${esc(l.impl_function || '—')}</span>`
        : `<a href="#" class="code-link" data-action="open-impl" data-path="${esc(l.impl_path)}" data-line="${Number(l.impl_line) || 0}" data-tip="Open ${esc(l.impl_path)} at line ${Number(l.impl_line) || 0}">${esc(l.impl_function === '(concept)' ? 'concept' : `${l.impl_function}()`)} ${icon('external')}</a>
           <span class="sub step-text">${esc(l.mapped_implementation)}</span>`;
      return `<tr class="status-row-${st}">
        <td>${STATUS_BADGE[st]}</td>
        <td><span class="step-text">${esc(l.step_text)}</span>
            <span class="sub"><a href="#/spec/${encodeURIComponent(l.spec_file)}?line=${Number(l.step_line) || 0}" data-tip="Open the spec at this step">${esc(l.spec_file)}:${Number(l.step_line) || ''}</a> · ${esc(l.scenario)}</span></td>
        <td>${impl}</td>
        <td><span class="mini-bar"><span><i style="width:${Math.round(sim * 100)}%"></i></span><span class="num">${sim.toFixed(2)}</span></span></td>
        <td>${confLabel === '—' ? '—' : `<span class="badge badge-${confLabel === 'High' ? 'good' : confLabel === 'Medium' ? 'neutral' : 'warn'}" data-tip="Margin over the next-best implementation: ${conf.toFixed(2)}">${confLabel}</span>`}</td>
        <td><span class="legend-item"><span class="swatch ${segCls[l.segment] || 'c-neutral'}"></span>${esc(l.segment || '—')}</span></td>
      </tr>`;
    }).join('') : '<tr><td colspan="6" class="empty">No steps match these filters.</td></tr>';
    $('#tracePager').innerHTML = pager('trace', links.length, page, 50);
  }

  // ============================================================= HISTORY
  async function renderHistory() {
    const sel = $('#historySmell');
    const smell = sel.value;
    $('#historyRows').innerHTML = '<tr><td colspan="9" class="empty">Loading…</td></tr>';
    try {
      const [data, trend] = await Promise.all([
        apiJson('/api/history' + (smell ? '?smell=' + encodeURIComponent(smell) : '')),
        apiJson('/api/history/trend').catch(() => null),
      ]);
      const sessions = data.sessions || [];
      if (!smell) {
        const types = new Set(); sessions.forEach((s) => Object.keys(s.smells_by_type || {}).forEach((k) => types.add(k)));
        sel.innerHTML = '<option value="">All sessions</option>' + [...types].sort().map((k) => `<option>${esc(k)}</option>`).join('');
      }
      state.history = sessions;
      const tr = $('#historyTrend');
      if (trend && trend.direction) {
        const cls = trend.direction === 'increased' ? 'trend-up' : trend.direction === 'decreased' ? 'trend-down' : 'trend-flat';
        const word = trend.direction === 'decreased' ? 'fewer' : trend.direction === 'increased' ? 'more' : 'no change in';
        const what = trend.kind === 'Mapping' ? 'mapping run' : 'analysis';
        tr.innerHTML = `<span class="trend ${cls}" data-tip="Latest ${what} vs the one before, for the files shown">${trend.direction === 'decreased' ? '↓' : trend.direction === 'increased' ? '↑' : '→'} ${trend.delta ? `${Math.abs(trend.delta)} ${word} smells` : 'No change in smells'} than the previous ${what} (${trend.previous_smells} → ${trend.latest_smells})</span>`;
      } else tr.innerHTML = '<span class="muted small">A trend appears after two runs of the same kind on the files shown.</span>';
      renderHistoryChart(sessions);
      renderHistoryRows();
    } catch (e) {
      $('#historyRows').innerHTML = `<tr><td colspan="9" class="empty">${esc(e.message)}</td></tr>`;
    }
  }
  function renderHistoryChart(sessions) {
    const box = $('#historyChart');
    const pts = sessions.slice(0, 40).reverse();
    if (pts.length < 2) { box.hidden = true; return; }
    const max = Math.max(...pts.map((s) => s.total_smells || 0), 1);
    box.hidden = false;
    box.innerHTML = `<div class="card-head"><h3>Total smells per session</h3><span class="muted small">oldest → newest · latest ${pts.length}</span></div>
      <div class="cols">${pts.map((s) => `<span class="col" style="height:${Math.max(2, ((s.total_smells || 0) / max) * 100)}%" data-tip="${esc(`${fullTime(s.timestamp)} — ${s.kind || 'Mapping'}: ${s.total_smells} smells${(s.kind || 'Mapping') === 'Mapping' ? `, ${s.mapping_accuracy}% coverage` : ''} (${s.analyst_id})`)}"></span>`).join('')}</div>
      <div class="cols-axis"><span>${esc(relTime(pts[0].timestamp))}</span><span>max ${fmt(max)}</span><span>${esc(relTime(pts[pts.length - 1].timestamp))}</span></div>`;
  }
  function renderHistoryRows() {
    const sessions = state.history || [];
    const { page, rows } = pageSlice('history', sessions, 25);
    $('#historyRows').innerHTML = rows.length ? rows.map((s) => {
      const kind = s.kind || 'Mapping';
      const isMap = kind === 'Mapping';
      const src = s.source || (s.project_path ? `Project: ${String(s.project_path).split(/[\\/]/).filter(Boolean).pop()}` : '—');
      return `<tr>
      <td title="${esc(fullTime(s.timestamp))}">${esc(relTime(s.timestamp))}<span class="sub">${esc(fullTime(s.timestamp))}</span></td>
      <td><span class="badge ${isMap ? 'badge-accent' : kind === 'Upload' ? 'badge-warn' : 'badge-neutral'}">${esc(kind)}</span></td>
      <td><span title="${esc(s.project_path || '')}">${esc(src)}</span><span class="sub"><code>${esc(s.session_id || '')}</code></span></td>
      <td>${esc(s.analyst_id || '—')}</td>
      <td class="num">${s.total_specs ? fmt(s.total_specs) : '—'}</td>
      <td class="num">${fmt(s.total_steps)}</td>
      <td class="num" title="${isMap ? 'Mapping smells (orphaned steps, weak mappings, unused code)' : 'Specification smells found'}">${fmt(s.total_smells)}</td>
      <td>${isMap ? `<span class="mini-bar"><span><i style="width:${Math.min(100, Number(s.mapping_accuracy) || 0)}%"></i></span><span class="num">${Number(s.mapping_accuracy || 0).toFixed(1)}%</span></span>` : '<span class="muted">—</span>'}</td>
      <td class="num">${s.duration_seconds != null ? `${Number(s.duration_seconds).toFixed(1)} s` : '—'}</td></tr>`;
    }).join('')
      : '<tr><td colspan="9" class="empty">No sessions yet. Every analysis, upload and mapping run is recorded here.</td></tr>';
    $('#historyPager').innerHTML = pager('history', sessions.length, page, 25);
  }

  // ============================================================= REPORTS
  function renderReports() {
    $('#traceExportHint').textContent = state.trace
      ? `Step → implementation, similarity, status — ${fmt(state.trace.links.length)} rows from the latest mapping.`
      : 'Step → implementation, similarity, status. Run a mapping first.';
  }
  const EXPORTS = {
    pdf: ['/api/export-pdf', 'smell-report.pdf', 'PDF'], excel: ['/api/export-excel', 'smell-report.xlsx', 'Excel'],
    csv: ['/api/export-csv', 'smell-report.csv', 'CSV'], markdown: ['/api/export-markdown', 'smell-report.md', 'Markdown'],
    html: ['/api/export-html', 'smell-report.html', 'HTML'],
  };
  async function exportReport(format, card) {
    const [url, fallback, label] = EXPORTS[format];
    card && card.classList.add('busy');
    try {
      const res = await api(url);
      const type = (res.headers.get('Content-Type') || '').toLowerCase();
      if (!res.ok || type.includes('application/json')) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.details || err.message || err.error || `Export failed (${res.status})`);
      }
      const blob = await res.blob();
      if (blob.size < 16) throw new Error('The export was empty');
      const m = /filename="?([^"]+)"?/i.exec(res.headers.get('Content-Disposition') || '');
      saveBlob(blob, m ? m[1] : fallback);
      markGuide('exported');
      toast(`${label} downloaded (${Math.max(1, Math.round(blob.size / 1024))} KB)`, 'success');
    } catch (e) {
      toast(`${label} export failed: ${e.message}`, 'error');
    } finally { card && card.classList.remove('busy'); }
  }
  function exportTrace() {
    if (!state.trace) { toast('Run a mapping on the Traceability page first.', 'info'); location.hash = '#/traceability'; return; }
    const w = Number(state.trace.weak_threshold) || 0.65;
    const cols = ['spec_file', 'scenario', 'step_line', 'step_text', 'segment', 'status', 'impl_function', 'mapped_implementation', 'impl_path', 'impl_line', 'similarity', 'confidence'];
    const cell = (v) => { let s = String(v ?? ''); if (/^[=+\-@\t\r]/.test(s)) s = "'" + s; return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
    const lines = [cols.join(',')].concat(state.trace.links.map((l) => cols.map((c) => cell(c === 'status' ? linkStatus(l, w).toUpperCase() : l[c])).join(',')));
    saveBlob(new Blob(['﻿' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' }), 'traceability.csv');
    markGuide('exported');
    toast(`Traceability matrix downloaded (${fmt(state.trace.links.length)} rows)`, 'success');
  }
  function saveBlob(blob, name) {
    const url = URL.createObjectURL(blob);
    const a = Object.assign(document.createElement('a'), { href: url, download: name });
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  // ============================================================ SETTINGS
  function currentTheme() { return store.raw('theme') || 'system'; }
  function applyTheme(choice) {
    try { localStorage.setItem('theme', choice); } catch (_) { /* ignore */ }
    if (choice === 'light' || choice === 'dark') document.documentElement.setAttribute('data-theme', choice);
    else document.documentElement.removeAttribute('data-theme');
    $$('#themeSeg button').forEach((b) => { const on = b.dataset.themeChoice === choice; b.classList.toggle('active', on); b.setAttribute('aria-checked', String(on)); });
  }
  function renderSettings() {
    applyTheme(currentTheme());
    $('#setAutoRefresh').checked = settings.autoRefresh;
    $('#setNotify').checked = settings.notify;
    $('#setGuide').checked = settings.guide;
  }

  // =============================================================== ADMIN
  async function renderAdmin() {
    $$('.tab').forEach((t) => { const on = t.dataset.tab === state.admin.tab; t.classList.toggle('active', on); t.setAttribute('aria-selected', String(on)); });
    $$('[data-tabpanel]').forEach((p) => { p.hidden = p.dataset.tabpanel !== state.admin.tab; });
    try {
      const [stats, users, logs] = await Promise.all([
        apiJson('/api/admin/statistics'), apiJson('/api/admin/users'), apiJson('/api/admin/activity-logs'),
      ]);
      state.admin.stats = stats; state.admin.users = users.users || []; state.admin.logs = logs.logs || [];
      $('#adminTiles').innerHTML = tile('Users', fmt(stats.total_users), `${stats.admin_users} admin · ${stats.regular_users} analyst`)
        + tile('Active users', fmt(stats.active_users), 'can sign in')
        + tile('Activity entries', fmt(stats.total_activities), 'most recent 1,000 kept')
        + tile('Failed sign-ins', fmt(stats.failed_logins), `${fmt(stats.login_count)} successful`);
      renderUsers();
      const actions = [...new Set(state.admin.logs.map((l) => l.action))].sort();
      $('#activityAction').innerHTML = '<option value="">All actions</option>' + actions.map((a) => `<option ${a === state.actAction ? 'selected' : ''}>${esc(a)}</option>`).join('');
      renderActivity();
    } catch (e) { toast(e.message, 'error'); }
  }
  function renderUsers() {
    const me = state.user && state.user.username;
    $('#userRows').innerHTML = (state.admin.users || []).map((u) => `<tr>
      <td><span class="spec-name">${esc(u.username)}</span><span class="sub">${esc(u.email || '')}</span></td>
      <td><span class="badge ${u.role === 'admin' ? 'badge-accent' : 'badge-neutral'}">${esc(u.role)}</span></td>
      <td>${u.created_at ? esc(new Date(u.created_at).toLocaleDateString()) : '—'}</td>
      <td title="${esc(fullTime(u.last_login))}">${u.last_login ? esc(relTime(u.last_login)) : 'Never'}</td>
      <td>${u.active === false ? '<span class="badge badge-neutral">Inactive</span>' : `<span class="badge badge-good">${icon('check')}Active</span>`}</td>
      <td class="actions-col">${u.active !== false && u.username !== me ? `<button class="btn btn-sm btn-danger" data-action="deactivate-user" data-key="${esc(u.id)}" data-name="${esc(u.username)}">Deactivate</button>` : ''}</td>
    </tr>`).join('') || '<tr><td colspan="6" class="empty">No users.</td></tr>';
  }
  function renderActivity() {
    const q = state.actQuery.toLowerCase();
    const logs = (state.admin.logs || []).filter((l) => (!state.actAction || l.action === state.actAction)
      && (!q || [l.username, l.action, l.details].some((x) => String(x || '').toLowerCase().includes(q))))
      .sort((a, b) => String(b.timestamp).localeCompare(String(a.timestamp)));
    const { page, rows } = pageSlice('activity', logs, 50);
    $('#activityRows').innerHTML = rows.map((l) => `<tr>
      <td title="${esc(fullTime(l.timestamp))}">${esc(relTime(l.timestamp))}</td><td>${esc(l.username)}</td>
      <td><span class="badge ${/FAIL/.test(l.action) ? 'badge-bad' : 'badge-neutral'}">${esc(l.action)}</span></td>
      <td>${esc(l.details)}</td><td class="muted">${esc(l.ip_address || '')}</td></tr>`).join('') || '<tr><td colspan="5" class="empty">No activity matches.</td></tr>';
    $('#activityPager').innerHTML = pager('activity', logs.length, page, 50);
  }
  function openUserForm() {
    openModal('Add user', `<form class="form" id="userForm" autocomplete="off">
      <label class="field"><span>Username</span><input name="username" required maxlength="64"></label>
      <label class="field"><span>Email</span><input name="email" type="email" required></label>
      <label class="field"><span>Password</span><input name="password" type="password" required minlength="6" autocomplete="new-password"></label>
      <label class="field"><span>Role</span><select name="role"><option value="user">Analyst — view and analyze</option><option value="admin">Admin — also manages users</option></select></label>
      <p class="form-error" id="userFormError" hidden></p>
      <div class="form-actions"><button type="button" class="btn" data-action="close-modal">Cancel</button><button class="btn btn-primary" type="submit">Create user</button></div>
    </form>`, true);
    const form = $('#userForm');
    form.username.focus();
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = form.querySelector('[type=submit]'); btn.disabled = true;
      try {
        await apiJson('/api/admin/users', { method: 'POST', body: JSON.stringify(Object.fromEntries(new FormData(form))) });
        closeModal(); toast('User created', 'success'); state.dirty.add('admin'); renderActive();
      } catch (err) { const el = $('#userFormError'); el.textContent = err.message; el.hidden = false; btn.disabled = false; }
    });
  }

  // ======================================================= SPEC DRAWER
  async function openDrawer(name, line) {
    const sameSpec = state.drawer.name === name;
    state.drawer.name = name; state.drawer.line = line || null;
    if (!sameSpec) { state.drawer.sev = ''; state.drawer.content = null; state.drawer.liveHash = null; }
    const dr = $('#drawer');
    dr.classList.add('open'); dr.setAttribute('aria-hidden', 'false');
    markGuide('opened');
    if (!sameSpec || state.drawer.content === null) {
      $('#drawerTitle').textContent = name;
      $('#drawerBody').innerHTML = '<div class="findings-pane"><div class="findings-tools"><div class="progress"></div></div></div><div class="source-pane"></div>';
      try {
        const live = await apiJson(`/api/specs/${encPath(name)}/content?t=${Date.now()}`);
        state.drawer.content = live.content; state.drawer.liveHash = live.contentHash;
      } catch (_) {
        const info = state.derived && state.derived.byName.get(name);
        state.drawer.content = info ? info.test.specContent || '' : '';
      }
      if (state.drawer.name !== name) return;  // user moved on
    }
    renderDrawer();
  }
  function renderDrawer() {
    const name = state.drawer.name; if (!name || state.drawer.content === null) return;
    const info = state.derived && state.derived.byName.get(name);
    const smells = info ? info.test.smellDetails || [] : [];
    $('#drawerTitle').textContent = name;
    const changed = info && state.drawer.liveHash && info.test.contentHash && info.test.contentHash !== state.drawer.liveHash;
    const sev = info ? info.sev : { High: 0, Medium: 0, Low: 0 };
    $('#drawerMeta').innerHTML = !info ? '<span class="badge badge-neutral">Not analyzed yet</span>'
      : (smells.length ? SEVS.filter((k) => sev[k]).map((k) => `<span class="badge badge-${k.toLowerCase()}">${sev[k]} ${k}</span>`).join('') : `<span class="badge badge-good">${icon('check')}No findings</span>`)
        + `<span class="muted small">${fmt(smells.length)} finding${smells.length === 1 ? '' : 's'} · analyzed ${esc(relTime(info.test.endTime))}</span>`;

    // findings pane
    const lineFilter = state.drawer.lineFilter || null;
    const visible = smells.filter((s) => (!state.drawer.sev || sevKey(s.severity) === state.drawer.sev) && (!lineFilter || s.line === lineFilter));
    const groups = new Map();
    for (const s of visible) { if (!groups.has(s.type)) groups.set(s.type, []); groups.get(s.type).push(s); }
    const ordered = [...groups.entries()].sort((a, b) => SEV_RANK[sevKey(a[1][0].severity)] - SEV_RANK[sevKey(b[1][0].severity)] || b[1].length - a[1].length);
    const chip = (k, label, n) => `<button class="chip${state.drawer.sev === k ? ' active' : ''}" data-action="drawer-sev" data-key="${k}">${k ? `<span class="sev-dot sev-${k.toLowerCase()}"></span>` : ''}${label} <span class="count">${n}</span></button>`;
    const findingsHtml = !smells.length
      ? `<div class="empty-state">${icon('check')}<h3>No smells detected</h3><p class="muted">The analyzer found nothing to flag in this spec.</p></div>`
      : `<div class="findings-tools">
           <div class="chips">${chip('', 'All', smells.length)}${SEVS.filter((k) => sev[k]).map((k) => chip(k, k, sev[k])).join('')}</div>
           ${lineFilter ? `<span class="small">Showing line ${lineFilter} only · <a href="#" data-action="clear-line">show all</a></span>` : '<span class="muted small">Click a finding to jump to its line. Click a marked line to filter.</span>'}
         </div>
         ${ordered.map(([type, items]) => `<div class="finding-group">
           <h4><span data-tip="${esc(smellInfo(type).description)}">${esc(type)} ${icon('info')}</span><span>${items.length}</span></h4>
           ${items.map((s) => `<button class="finding${state.drawer.line === s.line ? ' active' : ''}" data-action="goto-line" data-line="${Number(s.line) || 0}">
             <span class="finding-top">${sevBadge(s.severity)}<span class="finding-line">${s.line ? `line ${s.line}` : 'whole file'}</span></span>
             ${extraValue(s) ? `<div class="finding-detail">Found: <code>${esc(extraValue(s))}</code></div>` : ''}
             ${s.reason ? `<div class="finding-fix">${esc(s.reason)}</div>` : ''}
           </button>`).join('')}</div>`).join('') || '<p class="muted" style="padding:14px">No findings match this filter.</p>'}`;

    // source pane
    const marks = new Map();
    for (const s of smells) { const k = Number(s.line); if (!k) continue; const cur = marks.get(k); if (!cur || SEV_RANK[sevKey(s.severity)] < SEV_RANK[cur]) marks.set(k, sevKey(s.severity)); }
    const mapByLine = new Map();
    if (state.trace) {
      const w = Number(state.trace.weak_threshold) || 0.65;
      for (const l of state.trace.links) if (l.spec_file === name) mapByLine.set(Number(l.step_line), { l, st: linkStatus(l, w) });
    }
    const src = sourceHtml(state.drawer.content || '', marks, mapByLine);
    $('#drawerBody').innerHTML = `<div class="findings-pane">${findingsHtml}</div>
      <div class="source-pane">${changed ? `<div class="notice">${icon('alert')}<span>This file changed after it was analyzed — line numbers may not match. <a href="#" data-action="reanalyze-open">Re-analyze it</a>.</span></div>` : ''}
      <div class="notice info">${icon('link')}<span><strong>${navigator.platform.includes('Mac') ? '⌘' : 'Ctrl'}+click a step</strong> to open the code that implements it.${state.trace ? '' : ' Run a <a href="#/traceability">mapping</a> to also see each step’s code link right here.'}</span></div>
      ${src}</div>`;
    if (state.drawer.line) scrollToLine(state.drawer.line, false);
  }
  function extraValue(s) { return s.value || s.word || s.url || s.path || s.resource || s.keyword || ''; }
  function highlight(line) {
    if (/^\s*#/.test(line)) return `<span class="tok-head">${esc(line)}</span>`;
    if (/^\s*tags\s*:/i.test(line)) return `<span class="tok-tags">${esc(line)}</span>`;
    if (/^\s*\|/.test(line)) return `<span class="tok-table">${esc(line)}</span>`;
    // Only "* " lines are Gauge steps; a "- " list item is a comment.
    if (/^\s*\*\s+/.test(line)) {
      return '<span class="tok-step">' + line.split(/(<[^<>]+>|"[^"]*")/).map((part) => {
        if (/^<[^<>]+>$/.test(part)) return `<span class="tok-param">${esc(part)}</span>`;
        if (/^"[^"]*"$/.test(part)) return `<span class="tok-str">${esc(part)}</span>`;
        return esc(part);
      }).join('') + '</span>';
    }
    return `<span class="tok-comment">${esc(line)}</span>`;
  }
  function sourceHtml(text, marks, mapByLine) {
    const lines = text.replace(/\r\n?/g, '\n').split('\n');
    // Setext headings: a text line underlined with "=" (spec) or "-" (scenario),
    // any length -- the underline is heading markup, shown with its title.
    const headingAt = new Set();
    const isMarkup = (t) => !t.trim() || /^\s*(#|\||\*\s|tags\s*:)/i.test(t) || /^\s*(=+|-+)\s*$/.test(t);
    lines.forEach((l, i) => { if (i > 0 && /^\s*(=+|-+)\s*$/.test(l) && !isMarkup(lines[i - 1])) { headingAt.add(i - 1); headingAt.add(i); } });
    const mod = navigator.platform.includes('Mac') ? '⌘' : 'Ctrl';
    return `<div class="code goto-on">${lines.map((l, i) => {
      const n = i + 1; const m = marks.get(n); const mp = mapByLine.get(n);
      const chip = mp ? (mp.st === 'orphan'
        ? '<span class="map-chip orphan" data-tip="No implementation matches this step">no code found</span>'
        : `<button class="map-chip ${mp.st === 'weak' ? 'weak' : ''}" data-action="open-impl" data-path="${esc(mp.l.impl_path)}" data-line="${Number(mp.l.impl_line) || 0}" data-tip="${esc(`Maps to ${mp.l.mapped_implementation} (similarity ${Number(mp.l.similarity).toFixed(2)})`)}">→ ${esc(mp.l.impl_function === '(concept)' ? 'concept' : mp.l.impl_function + '()')}</button>`) : '';
      const body = headingAt.has(i) ? `<span class="tok-head">${esc(l)}</span>` : highlight(l);
      const step = !headingAt.has(i) && /^\s*\*\s+\S/.test(l);
      const tip = m ? `${m} severity finding(s) on line ${n} — click to show only these${step ? `; ${mod}+click to open the implementation` : ''}`
        : (step ? `${mod}+click to open the implementation` : '');
      return `<div class="code-line${m ? ' has-finding' + (m === 'High' ? ' has-high' : '') : ''}${step ? ' is-step' : ''}" data-line="${n}"${m ? ' data-action="filter-line"' : ''}${tip ? ` data-tip="${esc(tip)}"` : ''}>
        <span class="mk">${m ? `<i class="sev-${m.toLowerCase()}"></i>` : ''}</span><span class="ln">${n}</span><span class="tx">${body || ' '}${chip}</span></div>`;
    }).join('')}</div>`;
  }
  function scrollToLine(line, flash = true) {
    const el = $(`#drawerBody .code-line[data-line="${line}"]`);
    if (!el) return;
    $$('#drawerBody .code-line.target').forEach((x) => x.classList.remove('target'));
    el.classList.add('target');
    if (flash) { el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash'); }
    el.scrollIntoView({ block: 'center', behavior: flash ? 'smooth' : 'auto' });
  }
  function closeDrawerUI() {
    const dr = $('#drawer');
    if (!dr.classList.contains('open')) return;
    dr.classList.remove('open'); dr.setAttribute('aria-hidden', 'true');
    state.drawer.name = null; state.drawer.lineFilter = null;
  }
  function closeDrawer() { closeDrawerUI(); location.hash = `#/${state.view}`; }

  // ================================================================ MODAL
  function openModal(title, html, narrow = false) {
    $('#modalTitle').textContent = title;
    $('#modalBody').innerHTML = html;
    $('.modal-box').classList.toggle('narrow', narrow);
    $('#modal').hidden = false;
  }
  function closeModal() { $('#modal').hidden = true; $('#modalBody').innerHTML = ''; }
  async function openImpl(path, line, panelHtml = '') {
    if (!path) return;
    openModal(path, '<div style="padding:18px"><div class="progress"></div></div>');
    try {
      const src = await apiJson('/api/project-file/content?' + new URLSearchParams({ path, line: String(line || 0) }));
      const lines = String(src.content || '').replace(/\r\n?/g, '\n').split('\n');
      const isCpt = path.endsWith('.cpt');
      $('#modalTitle').textContent = `${src.path}${line ? ` · line ${line}` : ''}`;
      $('#modalBody').innerHTML = `${panelHtml}${isCpt ? `<p class="muted small" style="margin:10px 18px 0">${esc(navigator.platform.includes('Mac') ? '⌘' : 'Ctrl')}+click a step to open its implementation.</p>` : ''}<div class="code${isCpt ? ' goto-on' : ''}">${lines.map((l, i) => {
        const step = isCpt && /^\s*\*\s+\S/.test(l);
        return `<div class="code-line${i + 1 === line ? ' target' : ''}${step ? ' is-step' : ''}" id="${i + 1 === line ? 'implTarget' : ''}"${step ? ` data-step-text="${esc(l.replace(/^\s*\*\s+/, '').trim())}"` : ''}><span class="mk"></span><span class="ln">${i + 1}</span><span class="tx">${isCpt ? highlight(l) : esc(l) || ' '}</span></div>`;
      }).join('')}</div>`;
      const t = $('#implTarget'); if (t) t.scrollIntoView({ block: 'center' });
    } catch (e) {
      $('#modalBody').innerHTML = `<div class="notice" style="margin:18px">${icon('alert')}<span>Could not open the implementation: ${esc(e.message)}</span></div>`;
    }
  }

  // ============================================================== ACTIONS
  async function analyzeAll(btn) {
    const b = btn && btn.closest('.btn') || $('#analyzeAllBtn');
    if (b.disabled) return;
    const all = $$('[data-action="analyze-all"]');
    all.forEach((x) => { x.disabled = true; x.classList.add('busy'); });
    const label = $('#analyzeAllBtn span'); label.textContent = 'Analyzing…';
    try {
      const data = await apiJson('/api/run-tests', { method: 'POST' });
      toast(data.message || 'Analysis complete', 'success');
      await Promise.all([loadResults(), loadDisk()]);
      state.dirty.add('specs'); renderActive();
    } catch (e) { toast(`Analysis failed: ${e.message}`, 'error'); }
    finally { all.forEach((x) => { x.disabled = false; x.classList.remove('busy'); }); await loadSource(); }
  }
  async function reanalyze(name) {
    toast(`Re-analyzing ${name}…`, 'info');
    try {
      const data = await apiJson(`/api/analyze-file/${encPath(name)}`, { method: 'POST' });
      toast(data.message || `${name} re-analyzed`, 'success');
      if (state.drawer.name === name) state.drawer.content = null;
      await Promise.all([loadResults(), loadDisk()]);
      state.dirty.add('specs'); renderActive();
      if (state.drawer.name === name) openDrawer(name, state.drawer.line);
    } catch (e) { toast(`Re-analyze failed: ${e.message}`, 'error'); }
  }
  // Files chosen for upload: [{file, path}] -- path keeps the folder structure
  // of a folder upload ("my-project/specs/login.spec").
  const UPLOAD_EXT = /\.(spec|csv|cpt|py|java)$|(^|\/)manifest\.json$/i;
  // Installed packages and tool folders are never part of a test project's own
  // code. A project's virtual environment alone can hold 20,000+ .py files,
  // which pushed a small project over the upload limit.
  const SKIP_DIR = /^(\..+|venv.*|node_modules|site-packages|__pycache__)$/i;
  // The chosen folder itself (first part) is always kept, whatever its name.
  const inSkippedDir = (path) => path.split('/').slice(1, -1).some((d) => SKIP_DIR.test(d));
  const UPLOAD_MAX_MB = 50;   // same as MAX_CONTENT_LENGTH in app.py
  state.pending = [];
  state.uploadMode = 'new';
  const addingToUpload = () => !!(state.source && state.source.kind === 'upload' && state.uploadMode === 'add');
  function setPending(items) {
    state.pending = items.filter((it) => UPLOAD_EXT.test(it.path) && !inSkippedDir(it.path));
    const specs = state.pending.filter((it) => /\.(spec|csv)$/i.test(it.path)).length;
    const bytes = state.pending.reduce((n, it) => n + it.file.size, 0);
    const kb = Math.max(1, Math.round(bytes / 1024));
    const tooBig = bytes > UPLOAD_MAX_MB * 1024 * 1024;
    const ignored = items.length - state.pending.length;
    const adding = addingToUpload();
    // A new analysis needs at least one spec; adding step code alone to an
    // existing analysis is fine (it is used for mapping).
    const enough = adding ? state.pending.length > 0 : specs > 0;
    const ok = enough && !tooBig;
    $('#uploadName').textContent = state.pending.length
      ? `Chosen: ${plural(specs, 'spec file')}${state.pending.length > specs ? ` and ${plural(state.pending.length - specs, 'other file')}` : ''} (${fmt(kb)} KB)${ignored ? ` · ${plural(ignored, 'other file')} will be skipped` : ''}`
      : (items.length ? 'None of those files can be analyzed (see the list below).' : 'Nothing chosen yet.');
    if (state.pending.length && !enough) $('#uploadName').textContent += ' — choose at least one .spec or .csv file.';
    else if (tooBig) $('#uploadName').textContent += ` — too large: the limit is ${UPLOAD_MAX_MB} MB. Choose a smaller folder, such as the one holding your specs.`;
    const btn = $('#uploadBtn');
    btn.disabled = !ok;
    btn.querySelector('span').textContent = adding ? `Add to “${state.source.name}” and re-analyze` : 'Analyze';
  }
  async function uploadFiles() {
    const items = state.pending || [];
    if (!items.length) return;
    const adding = addingToUpload();
    const btn = $('#uploadBtn'); const label = btn.querySelector('span');
    btn.disabled = true; btn.classList.add('busy'); label.textContent = adding ? 'Adding & analyzing…' : 'Uploading & analyzing…';
    try {
      const fd = new FormData();
      for (const it of items) { fd.append('files', it.file, it.file.name); fd.append('paths', it.path); }
      const url = adding ? `/api/uploads/${encodeURIComponent(state.source.id)}/files` : '/api/upload-spec';
      const data = await apiJson(url, { method: 'POST', body: fd });
      toast(data.message || 'Uploaded and analyzed', 'success');
      $('#uploadInput').value = ''; $('#uploadFolder').value = '';
      state.pending = [];
      state.uploadMode = 'new';
      await reloadForSource();
      if (!adding && data.file_name) location.hash = `#/spec/${encodeURIComponent(data.file_name)}`;
      else location.hash = '#/specs';
    } catch (e) { toast(`${adding ? 'Adding files' : 'Upload'} failed: ${e.message}`, 'error'); }
    finally { btn.classList.remove('busy'); setPending(state.pending || []); }
  }
  async function removeFile(name) {
    const s = scope();
    if (!confirm(`Remove “${name}” from “${s.name}”? The other files are analyzed together again. Your original file is not touched.`)) return;
    try {
      const data = await apiJson(`/api/uploads/${encodeURIComponent(state.source.id)}/files`, { method: 'DELETE', body: JSON.stringify({ name }) });
      toast(data.message || `Removed ${name}`, 'success');
      await reloadForSource();
    } catch (e) { toast(`Could not remove the file: ${e.message}`, 'error'); }
  }
  // A dropped folder arrives as a directory entry: read it recursively.
  async function entriesToItems(entries) {
    const out = [];
    const readAll = (reader) => new Promise((res) => {
      const acc = []; const next = () => reader.readEntries((batch) => { if (!batch.length) res(acc); else { acc.push(...batch); next(); } }, () => res(acc));
      next();
    });
    async function walk(entry, prefix) {
      if (entry.isFile) {
        const file = await new Promise((res) => entry.file(res, () => res(null)));
        if (file) out.push({ file, path: prefix + file.name });
      } else if (entry.isDirectory) {
        if ((prefix || entries.length > 1) && SKIP_DIR.test(entry.name)) return;
        for (const child of await readAll(entry.createReader())) await walk(child, `${prefix}${entry.name}/`);
      }
    }
    for (const e of entries) if (e) await walk(e, '');
    return out;
  }
  // ------------------------------------------------- go to definition
  // Ctrl/Cmd + click on a step opens the code that implements it, resolved
  // with Gauge's own step-matching rule (like Ctrl+click in VS Code). A step
  // implemented by a concept opens the concept and lists the code each of its
  // steps runs.
  async function gotoDefinition(params) {
    let d;
    try { d = await apiJson('/api/step-definition?' + new URLSearchParams(params)); }
    catch (e) { toast(e.message, 'error'); return; }
    const defs = d.definitions || [];
    if (!defs.length) {
      if (d.suggested) {
        toast(`Gauge finds no exact implementation; opening the closest match from the mapping (${d.suggested.function}).`, 'info');
        openImpl(d.suggested.path, Number(d.suggested.line) || 0);
      } else {
        toast(`No implementation found for “${d.step}”. Run a mapping on the Traceability page for suggestions.`, 'info');
      }
      return;
    }
    const code = defs.filter((x) => x.kind !== 'concept');
    const concept = defs.find((x) => x.kind === 'concept');
    if (code.length && !concept) { openImpl(code[0].path, code[0].line); if (code.length > 1) toast(`${code.length} implementations match this step (Gauge will report a duplicate).`, 'info'); return; }
    const steps = (concept.steps || []).map((s) => {
      const t = (s.definitions || [])[0];
      return `<li><span class="step-text">${esc(s.text)}</span>${t
        ? `<a href="#" class="code-link" data-action="open-impl" data-path="${esc(t.path)}" data-line="${Number(t.line) || 0}">${esc(t.kind === 'concept' ? 'concept' : `${t.function}()`)} · ${esc(t.file)}:${Number(t.line) || ''} ${icon('external')}</a>`
        : '<span class="muted small"> — no implementation</span>'}</li>`;
    }).join('');
    const panel = `<div class="def-panel"><p><strong>“${esc(d.step)}”</strong> is implemented by a Gauge <strong>concept</strong>, which runs these steps:</p><ol>${steps}</ol></div>`;
    openImpl(concept.path, concept.line, panel);
  }
  async function deactivateUser(id, name) {
    if (!confirm(`Deactivate ${name}? They will no longer be able to sign in.`)) return;
    try { await apiJson(`/api/admin/users/${encodeURIComponent(id)}/deactivate`, { method: 'POST' }); toast(`${name} deactivated`, 'success'); state.dirty.add('admin'); renderActive(); }
    catch (e) { toast(e.message, 'error'); }
  }
  async function logout() {
    try { await fetch('/api/logout', { method: 'POST', headers: { Authorization: `Bearer ${state.token}` } }); } catch (_) { /* still sign out */ }
    signOutLocal();
  }
  function openHelp() { const h = $('#help'); h.classList.add('open'); h.setAttribute('aria-hidden', 'false'); }
  function closeHelp() { const h = $('#help'); h.classList.remove('open'); h.setAttribute('aria-hidden', 'true'); }

  const ACTIONS = {
    'analyze-all': (el) => analyzeAll(el),
    'open-spec': (el) => { location.hash = `#/spec/${encodeURIComponent(el.dataset.key)}${el.dataset.line && el.dataset.line !== '0' ? `?line=${el.dataset.line}` : ''}`; },
    'go-smell': (el) => { location.hash = `#/smells?q=${encodeURIComponent(el.dataset.key)}`; },
    reanalyze: (el) => reanalyze(el.dataset.key),
    'reanalyze-open': () => state.drawer.name && reanalyze(state.drawer.name),
    'close-drawer': () => closeDrawer(),
    'drawer-sev': (el) => { state.drawer.sev = el.dataset.key; renderDrawer(); },
    'goto-line': (el) => { const n = Number(el.dataset.line); if (!n) return; state.drawer.line = n; $$('#drawerBody .finding').forEach((f) => f.classList.toggle('active', f === el)); scrollToLine(n); },
    'filter-line': (el) => { state.drawer.lineFilter = Number(el.dataset.line); state.drawer.line = state.drawer.lineFilter; renderDrawer(); },
    'clear-line': () => { state.drawer.lineFilter = null; renderDrawer(); },
    'open-impl': (el) => openImpl(el.dataset.path, Number(el.dataset.line) || 0),
    'close-modal': () => closeModal(),
    'run-mapping': () => runMapping(),
    'trace-filter': (el) => { state.traceFilter = el.dataset.key; state.pages.trace = 1; renderTraceRows(); },
    'load-history': () => renderHistory(),
    'source-project': () => switchSource({ kind: 'project' }),
    'source-upload': (el) => switchSource({ kind: 'upload', id: el.dataset.key }),
    'delete-upload': (el) => deleteUpload(el.dataset.key, el.dataset.name),
    'remove-file': (el) => removeFile(el.dataset.key),
    page: (el) => {
      const key = el.dataset.pager; state.pages[key] = Number(el.dataset.page);
      ({ specs: renderSpecs, trace: renderTraceRows, history: renderHistoryRows, activity: renderActivity }[key] || (() => {}))();
      (el.closest('.table-card') || document.body).scrollIntoView({ block: 'start', behavior: 'smooth' });
    },
    export: (el) => exportReport(el.dataset.format, el),
    'export-trace': () => exportTrace(),
    'new-user': () => openUserForm(),
    'deactivate-user': (el) => deactivateUser(el.dataset.key, el.dataset.name),
    'toggle-theme': () => {
      const dark = document.documentElement.getAttribute('data-theme') === 'dark'
        || (!document.documentElement.getAttribute('data-theme') && matchMedia('(prefers-color-scheme: dark)').matches);
      applyTheme(dark ? 'light' : 'dark');
    },
    'toggle-user-menu': (el) => { const p = $('#userPop'); p.hidden = !p.hidden; el.setAttribute('aria-expanded', String(!p.hidden)); },
    logout: () => logout(),
    'open-help': () => openHelp(),
    'close-help': () => closeHelp(),
    'toggle-sidebar': () => $('#app').classList.toggle('nav-open'),
    'close-sidebar': () => $('#app').classList.remove('nav-open'),
    'dismiss-guide': () => { settings.guide = false; store.set('set.guide', false); renderGuide(); },
  };

  document.addEventListener('click', (e) => {
    // Ctrl/Cmd + click on a step: go to its implementation (spec view or concept).
    if (e.ctrlKey || e.metaKey) {
      const stepLine = e.target.closest('.code-line.is-step');
      if (stepLine) {
        e.preventDefault();
        if (stepLine.dataset.stepText) gotoDefinition({ text: stepLine.dataset.stepText });
        else if (state.drawer.name) gotoDefinition({ spec: state.drawer.name, line: stepLine.dataset.line });
        return;
      }
    }
    const el = e.target.closest('[data-action]');
    if (!$('#userPop').hidden && !e.target.closest('.user-menu')) $('#userPop').hidden = true;
    if (!el || el.disabled) return;
    const fn = ACTIONS[el.dataset.action];
    if (!fn) return;
    if (el.tagName === 'A' || el.tagName === 'BUTTON' || el.tagName === 'TR' || el.classList.contains('code-line')) e.preventDefault();
    fn(el, e);
  });
  $('#modal').addEventListener('click', (e) => { if (e.target.id === 'modal') closeModal(); });

  // ---------------------------------------------------------- view inputs
  $('#specSearch').addEventListener('input', debounce((e) => { state.specQuery = e.target.value.trim(); state.pages.specs = 1; renderSpecs(); }));
  $('#specFilter').addEventListener('click', (e) => { const c = e.target.closest('.chip'); if (!c) return; state.specFilter = c.dataset.filter; state.pages.specs = 1; renderSpecs(); });
  $('#specSort').addEventListener('change', (e) => { state.specSort = e.target.value; renderSpecs(); });
  $('#smellSearch').addEventListener('input', debounce((e) => { state.smellQuery = e.target.value.trim(); renderSmells(); }));
  $('#smellSev').addEventListener('click', (e) => { const c = e.target.closest('.chip'); if (!c) return; state.smellSev = c.dataset.sev; renderSmells(); });
  $('#smellCat').addEventListener('change', (e) => { state.smellCat = e.target.value; renderSmells(); });
  $('#traceMode').addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b) return; state.traceMode = b.dataset.mode; store.set('traceMode', state.traceMode); $$('#traceMode button').forEach((x) => { const on = x === b; x.classList.toggle('active', on); x.setAttribute('aria-checked', String(on)); }); });
  $('#historySmell').addEventListener('change', () => { state.pages.history = 1; renderHistory(); });
  $('#activitySearch').addEventListener('input', debounce((e) => { state.actQuery = e.target.value.trim(); state.pages.activity = 1; renderActivity(); }));
  $('#activityAction').addEventListener('change', (e) => { state.actAction = e.target.value; state.pages.activity = 1; renderActivity(); });
  $$('.tab').forEach((t) => t.addEventListener('click', () => { state.admin.tab = t.dataset.tab; $$('.tab').forEach((x) => { const on = x === t; x.classList.toggle('active', on); x.setAttribute('aria-selected', String(on)); }); $$('[data-tabpanel]').forEach((p) => { p.hidden = p.dataset.tabpanel !== state.admin.tab; }); }));
  $('#themeSeg').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) applyTheme(b.dataset.themeChoice); });
  $('#setAutoRefresh').addEventListener('change', (e) => { settings.autoRefresh = e.target.checked; store.set('set.autoRefresh', settings.autoRefresh); });
  $('#setNotify').addEventListener('change', (e) => { settings.notify = e.target.checked; store.set('set.notify', settings.notify); try { localStorage.setItem('showNotifications', String(settings.notify)); } catch (_) { /* ignore */ } });
  $('#setGuide').addEventListener('change', (e) => { settings.guide = e.target.checked; store.set('set.guide', settings.guide); invalidate('overview'); });

  // upload: several files, a whole folder, or drag & drop of either
  const uploadInput = $('#uploadInput'); const uploadFolder = $('#uploadFolder'); const dz = $('#dropzone');
  uploadInput.addEventListener('change', () => setPending([...uploadInput.files].map((f) => ({ file: f, path: f.name }))));
  uploadFolder.addEventListener('change', () => setPending([...uploadFolder.files].map((f) => ({ file: f, path: f.webkitRelativePath || f.name }))));
  // The browser lists every file of a chosen folder before it reports back, which
  // can take a while for a big project: say so instead of "Nothing chosen yet".
  // Clearing the value lets the same files be chosen again after an edit.
  [uploadInput, uploadFolder].forEach((inp) => {
    inp.addEventListener('click', () => {
      inp.value = '';
      if (inp === uploadFolder) { $('#uploadBtn').disabled = true; $('#uploadName').textContent = 'Waiting for the folder… a large one can take up to a minute to read.'; }
    });
    inp.addEventListener('cancel', () => setPending(state.pending || []));
  });
  // The whole page accepts the drop: beside the box, the browser would open the file.
  const dropArea = $('.view[data-view="upload"]');
  ['dragenter', 'dragover'].forEach((ev) => dropArea.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add('over'); }));
  ['dragleave', 'drop'].forEach((ev) => dropArea.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.remove('over'); }));
  dropArea.addEventListener('drop', async (e) => {
    $('#uploadName').textContent = 'Reading the files…';
    const its = [...(e.dataTransfer.items || [])];
    const entries = its.map((it) => (it.webkitGetAsEntry ? it.webkitGetAsEntry() : null)).filter(Boolean);
    if (entries.length) setPending(await entriesToItems(entries));
    else setPending([...e.dataTransfer.files].map((f) => ({ file: f, path: f.name })));
  });
  $('#uploadForm').addEventListener('submit', (e) => { e.preventDefault(); uploadFiles(); });
  $('#uploadMode').addEventListener('change', (e) => { if (e.target.name === 'uploadMode') { state.uploadMode = e.target.value; setPending(state.pending || []); } });

  // ------------------------------------------------------------ keyboard
  let gPending = 0;
  const GO = { o: 'overview', u: 'upload', s: 'specs', m: 'smells', t: 'traceability', h: 'history', r: 'reports' };
  document.addEventListener('keydown', (e) => {
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable;
    if (e.key === 'Escape') {
      if (!$('#modal').hidden) closeModal();
      else if ($('#help').classList.contains('open')) closeHelp();
      else if ($('#drawer').classList.contains('open')) closeDrawer();
      else if (!$('#userPop').hidden) $('#userPop').hidden = true;
      else if (typing) e.target.blur();
      return;
    }
    if (typing || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === '/') {
      const box = $(`.view[data-view="${state.view}"] input[type="search"]`);
      if (box) { e.preventDefault(); box.focus(); box.select(); }
    } else if (e.key === '?') { e.preventDefault(); openHelp(); }
    else if (e.key === 'g') { gPending = Date.now(); }
    else if (gPending && Date.now() - gPending < 1200 && GO[e.key]) { location.hash = `#/${GO[e.key]}`; gPending = 0; }
  });

  // ---------------------------------------------------------- polling
  async function poll() {
    if (!settings.autoRefresh || document.hidden) return;
    try {
      const { version } = await apiJson('/api/results/version');
      if (version && version !== state.version) await loadResults({ auto: true });
      else refreshChrome();   // keep "Analyzed N min ago" current
    } catch (_) { /* transient */ }
  }

  // ------------------------------------------------------------- start
  async function init() {
    if (!state.token) { window.location.href = '/login'; return; }
    try {
      const r = await fetch('/api/verify-token', { headers: { Authorization: `Bearer ${state.token}` } });
      if (!r.ok) { signOutLocal(); return; }
      const v = await r.json();
      state.user = { ...(state.user || {}), ...v.user };
    } catch (_) { toast('Cannot reach the server.', 'error'); return; }
    const u = state.user || {};
    $('#userName').textContent = u.username || 'User';
    $('#userRole').textContent = u.role === 'admin' ? 'Administrator' : 'Analyst';
    $('#userAvatar').textContent = (u.username || '?').slice(0, 1);
    $('#navAdmin').hidden = u.role !== 'admin';
    $('#glossary').innerHTML = GLOSSARY.map(([t, d]) => `<dt>${esc(t)}</dt><dd>${esc(d)}</dd>`).join('');
    applyTheme(currentTheme());
    await Promise.all([loadProject(), loadDisk(), loadResults()]);
    window.addEventListener('hashchange', onRoute);
    onRoute();
    setInterval(poll, 10000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(); });
  }
  init();
})();
