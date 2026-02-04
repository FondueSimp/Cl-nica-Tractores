(() => {
  function setCollapsed(sectionEl, collapsed) {
    sectionEl.classList.toggle('is-collapsed', collapsed);

    const header = sectionEl.querySelector('.card-header');
    if (header) {
      header.setAttribute('aria-expanded', String(!collapsed));
    }

    const icon = sectionEl.querySelector('.card-toggle-icon');
    if (icon) {
      icon.classList.toggle('is-collapsed', collapsed);
    }
  }

  function ensureToggleIcon(headerEl) {
    if (headerEl.querySelector('.card-toggle-icon')) return;

    const icon = document.createElement('i');
    icon.className = 'fas fa-chevron-down card-toggle-icon';
    icon.setAttribute('aria-hidden', 'true');

    headerEl.appendChild(icon);
  }

  function initCollapsibleCards() {
    const sections = document.querySelectorAll('.card-section');
    if (!sections.length) return;

    sections.forEach((section) => {
      const header = section.querySelector('.card-header');
      const body = section.querySelector('.card-body');
      if (!header || !body) return;

      header.classList.add('is-collapsible');
      header.setAttribute('role', 'button');
      header.setAttribute('tabindex', '0');

      ensureToggleIcon(header);

      // Default: expanded
      if (!header.hasAttribute('aria-expanded')) {
        header.setAttribute('aria-expanded', 'true');
      }

      const toggle = () => {
        const collapsed = section.classList.contains('is-collapsed');
        setCollapsed(section, !collapsed);
      };

      header.addEventListener('click', (e) => {
        // If in the future header contains links/buttons, don't break them.
        const target = e.target;
        if (target instanceof HTMLElement) {
          if (target.closest('a, button, input, select, textarea, label')) return;
        }
        toggle();
      });

      header.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          toggle();
        }
      });
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initCollapsibleCards);
  } else {
    initCollapsibleCards();
  }
})();
