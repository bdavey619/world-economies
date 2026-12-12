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
      try { fn(el); } catch (e) { console.error('draw ' + name, e); }
    });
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
