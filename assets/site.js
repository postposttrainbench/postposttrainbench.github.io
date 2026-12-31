'use strict';

const menu = document.querySelector('.contribute');
document.addEventListener('click', event => {
  if (!menu.contains(event.target) || event.target.closest('.menu a')) menu.open = false;
});
document.addEventListener('focusin', event => {
  if (!menu.contains(event.target)) menu.open = false;
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && menu.open) {
    menu.open = false;
    menu.querySelector('summary').focus();
  }
});

const categories = document.querySelectorAll('.categories a');
if (categories.length) {
  // The Checkers tabs used to live at the root. Preserve shared bookmarks.
  const legacy = ['#leaderboard','#specification','#solutions','#research','#results','#retention'];
  if (legacy.includes(location.hash) && !document.getElementById(location.hash.slice(1))) {
    location.replace('./tasks/games/checkers/' + location.search + location.hash);
  }
  const updateCategory = () => {
    const current = Array.from(categories).find(a => a.hash === location.hash) || categories[0];
    for (const a of categories) {
      if (a === current) a.setAttribute('aria-current','location');
      else a.removeAttribute('aria-current');
    }
    for (const section of document.querySelectorAll('.tasklist')) {
      section.hidden = '#' + section.id !== current.hash;
    }
  };
  window.addEventListener('hashchange', updateCategory);
  updateCategory();
}

// Keep deep links, browser history and keyboard navigation on one task page.
const results = document.querySelector('#results');
if (results) {
  const tabs = Array.from(results.querySelectorAll('.tabs a'));
  const panels = Array.from(results.querySelectorAll('.panel'));
  function activate(current) {
    const active = panels.find(p => '#' + p.id === current) || panels[0];
    for (const panel of panels) panel.hidden = panel !== active;
    for (const tab of tabs) {
      if (tab.hash === '#' + active.id) tab.setAttribute('aria-current', 'location');
      else tab.removeAttribute('aria-current');
    }
  }
  for (const tab of tabs) {
    tab.addEventListener('click', event => {
      if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      if (location.hash !== tab.hash) history.pushState(null, '', tab.hash);
      activate(tab.hash);
      const offset = results.getBoundingClientRect().top;
      if (offset > innerHeight * 0.53 || offset < 0) results.scrollIntoView({block:'start'});
    });
  }
  window.addEventListener('hashchange', () => {
    if (panels.some(panel => location.hash === '#' + panel.id) || !location.hash) activate(location.hash);
  });
  activate(location.hash);
}
for (const figure of document.querySelectorAll('.comparison')) {
  const buttons = figure.querySelectorAll('button');
  function select(button) {
    for (const b of buttons) {
      const current = b === button;
      b.setAttribute('aria-pressed', String(current));
      document.getElementById(b.getAttribute('aria-controls')).hidden = !current;
    }
  }
  for (const b of buttons) b.addEventListener('click', () => select(b));
  figure.classList.add('interactive');
  select(buttons[0]);
}
