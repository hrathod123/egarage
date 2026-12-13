/* Accessible compact navigation, without changing existing feature scripts. */
(() => {
  'use strict';
  const shell = document.querySelector('.eg-shell');
  const menu = document.getElementById('menuToggle');
  const nav = document.getElementById('navLinks');
  if (shell && menu && nav) {
    const desktop = window.matchMedia('(min-width: 1400px)');
    const groups = Array.from(nav.querySelectorAll('details.eg-nav-group'));
    const closeGroups = () => groups.forEach(group => { group.open = false; });
    const setMenu = open => {
      shell.classList.toggle('eg-menu-open', open);
      menu.setAttribute('aria-expanded', String(open));
      if (!open) closeGroups();
    };
    shell.classList.add('eg-nav-ready');
    setMenu(false);
    // Capture the toggle before the older main.js toggle handler.
    menu.addEventListener('click', event => {
      event.preventDefault();
      event.stopImmediatePropagation();
      setMenu(!shell.classList.contains('eg-menu-open'));
    }, true);
    groups.forEach(group => group.addEventListener('toggle', () => {
      if (group.open) groups.forEach(other => { if (other !== group) other.open = false; });
    }));
    document.addEventListener('click', event => {
      if (!shell.contains(event.target)) setMenu(false);
    });
    document.addEventListener('keydown', event => {
      if (event.key !== 'Escape') return;
      const current = groups.find(group => group.open);
      if (current) {
        current.open = false;
        current.querySelector('summary')?.focus();
      } else if (shell.classList.contains('eg-menu-open')) {
        setMenu(false);
        menu.focus();
      }
    });
    desktop.addEventListener('change', () => setMenu(false));
  }
  // Provide horizontal scrolling for standalone tables, not whole pages.
  document.querySelectorAll('.main-content table').forEach(table => {
    if (table.closest('.table-responsive,.table-wrapper,.table-wrap,.table-scroll,.eg-table-scroll')) return;
    const wrapper = document.createElement('div');
    wrapper.className = 'eg-table-scroll';
    wrapper.tabIndex = 0;
    wrapper.setAttribute('role', 'region');
    wrapper.setAttribute('aria-label', 'Scrollable data table');
    table.before(wrapper);
    wrapper.append(table);
  });
})();
