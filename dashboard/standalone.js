// Lets dashboard/index.html run on its own, from a file or any web server.
// It supplies the small part of the "dash" helper and the colours that the page uses.
// Numbers come from data.js, which dashboard/build.py writes.
(() => {
  const data = window.DASH_DATA || {};
  const drawings = {};

  const css = `
    :root { color-scheme: light dark;
      --color-bg: light-dark(#ffffff, #0f0f0f); --color-panel: light-dark(#ffffff, #191919);
      --color-fg: light-dark(#191919, #efefef); --color-fg-muted: light-dark(#5f5f5f, #a6a6a6);
      --color-border-line: light-dark(#e0e0e0, #333333);
      --color-ok: light-dark(#006c10, #53c556); --color-warn: light-dark(#8a5a00, #fbb315); --color-bad: light-dark(#b3261e, #f28b82);
      --series-1: light-dark(#257de0, #338ced); --series-2: light-dark(#f47230, #e76624);
      --cds-radius: 12px; --cds-chart-grid: light-dark(#e7e7e7, #303030);
      --cds-surface-popover: light-dark(#ffffff, #242424); --cds-border: light-dark(#d5d5d5, #444444);
      --cds-shadow-popover: 0 4px 16px rgb(0 0 0 / 18%); }
    body { margin: 0; padding: 32px max(5vw, 16px) 64px; background: var(--color-bg);
      font-family: Inter, "Segoe UI", system-ui, sans-serif; }
    .dash-select { font: inherit; font-size: 16px; min-height: 36px; padding: 4px 8px; border-radius: 8px;
      border: 1px solid var(--color-border-line); background-color: var(--color-panel); color: var(--color-fg); }`;
  const style = document.createElement('style');
  style.textContent = css;
  const view = document.createElement('meta');
  view.name = 'viewport';
  view.content = 'width=device-width, initial-scale=1';
  document.head.append(view, style);
  document.documentElement.lang = 'en';
  document.title = 'Network KPI sampling: project status';

  window.dash = {
    colors: ['var(--series-1)', 'var(--series-2)'],
    data: (id) => (data[id] ? { status: 'ok', data: data[id] } : { status: 'error', data: [] }),
    draw(name, fn) {
      if (fn) drawings[name] = fn;
      for (const el of document.querySelectorAll(`[data-draw="${name}"]`)) drawings[name](el);
    },
  };

  let width = window.innerWidth;
  window.addEventListener('resize', () => {
    if (window.innerWidth === width) return;
    width = window.innerWidth;
    Object.keys(drawings).forEach((name) => window.dash.draw(name));
  });
})();
