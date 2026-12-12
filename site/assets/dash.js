/* A small stand-in for the Claude Data dashboard runtime, so the pages run as plain static HTML.
   Each page sets window.DASH_SOURCES = {datasetId: 'data/file.csv', ...} before this script. */
(function () {
  const sources = window.DASH_SOURCES || {};
  const store = {};      // id -> {status, data}
  const calcs = {};      // id -> {inputs, fn}
  const calcCache = {};  // id -> {status, data}
  const draws = {};      // name -> fn
  let ready = false;

  function clean(rows) {
    // Match the artifact runtime: CSV cells stay text, empty cells become null.
    return rows.map(r => {
      const o = {};
      for (const k of Object.keys(r)) o[k] = r[k] === '' ? null : r[k];
      return o;
    });
  }

  function data(id) {
    if (store[id]) return store[id];
    if (calcs[id]) {
      if (calcCache[id]) return calcCache[id];
      const ins = calcs[id].inputs.map(data);
      const bad = ins.find(d => d.status !== 'ok');
      if (bad) return { status: bad.status, data: null };
      try {
        calcCache[id] = { status: 'ok', data: calcs[id].fn(...ins.map(d => d.data)) };
      } catch (e) {
        console.error('calc ' + id, e);
        calcCache[id] = { status: 'error', data: null, message: String(e) };
      }
      return calcCache[id];
    }
    if (sources[id]) return { status: 'loading', data: [] };
    return { status: 'missing', data: [] };
  }

  function render(name) {
    const fn = draws[name];
    if (!fn) return;
    document.querySelectorAll('[data-draw="' + name + '"]').forEach(el => {
      try { fn(el); fit(el); } catch (e) { console.error('draw ' + name, e); }
    });
  }

  // On narrow screens a label can run past the chart's edge. Shrink that chart just enough to fit.
  function fit(el) {
    el.querySelectorAll('svg[width]').forEach(svg => {
      if (svg.closest('svg') !== svg || svg.hasAttribute('viewBox')) return;
      const W = +svg.getAttribute('width'), H = +svg.getAttribute('height');
      if (!W || !H) return;
      let bb;
      try { bb = svg.getBBox(); } catch (e) { return; }
      const x0 = Math.min(0, bb.x), x1 = Math.max(W, bb.x + bb.width);
      if (x0 > -1 && x1 < W + 1) return;
      const k = W / (x1 - x0);
      svg.setAttribute('viewBox', x0 + ' 0 ' + (x1 - x0) + ' ' + H);
      svg.setAttribute('height', Math.round(H * k));
    });
  }

  function notice() {
    if (document.getElementById('dash-notice')) return;
    const n = document.createElement('p');
    n.id = 'dash-notice';
    n.setAttribute('role', 'status');
    n.textContent = "The charts and numbers didn't load. Check your connection and refresh the page.";
    n.style.cssText = 'margin:0;padding:12px 20px;background:#B4321F;color:#fff;font:600 15px/1.4 system-ui,sans-serif;text-align:center';
    document.body.insertBefore(n, document.body.firstChild);
  }

  function renderAll() { Object.keys(draws).forEach(render); }

  const dash = {
    colors: ['#24476F', '#C9962E', '#5E8C61', '#C2543F', '#7FA7C7', '#9C7FB8', '#D98FA8', '#8C6E54'],
    data,
    calc(id, spec) { calcs[id] = spec; },
    draw(name, fn) {
      if (fn) { draws[name] = fn; }
      render(name);
    },
    onData(fn) { fn(); document.addEventListener('dash:data', fn); },
    params() { return {}; },
    setParams() {}, resetParams() {}, refresh() {}, setLink() {}, loader() {}
  };
  window.dash = dash;

  function load() {
    const ids = Object.keys(sources);
    if (typeof d3 === 'undefined') {
      console.error('d3 did not load');
      ids.forEach(id => { store[id] = { status: 'error', data: [], message: 'd3 did not load' }; });
      ready = true; renderAll(); notice();
      return;
    }
    ids.forEach(id => { store[id] = { status: 'loading', data: [] }; });
    Promise.all(ids.map(id =>
      d3.csv(sources[id]).then(rows => {
        store[id] = { status: 'ok', data: clean(rows), columns: rows.columns };
      }).catch(err => {
        console.error('load ' + id, err);
        store[id] = { status: 'error', data: [], message: String(err) };
      })
    )).then(() => {
      ready = true;
      if (ids.some(id => store[id].status === 'error')) notice();
      for (const k in calcCache) delete calcCache[k];
      renderAll();
      document.dispatchEvent(new Event('dash:data'));
    });
  }

  let w = window.innerWidth, t = null;
  window.addEventListener('resize', () => {
    if (!ready || Math.abs(window.innerWidth - w) < 8) return;
    w = window.innerWidth;
    clearTimeout(t);
    t = setTimeout(renderAll, 150);
  });

  // Page scripts register their drawings first; start loading once the page is parsed.
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', load);
  else setTimeout(load, 0);
})();
