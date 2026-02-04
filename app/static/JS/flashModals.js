// Robust JS to handle any flash modals present (supports multiple)
(function () {
  function hide(el) {
    if (!el) return;
    el.classList.remove('show');
    el.style.display = 'none';
  }

  // Some pages still render their own flash modals while base.html also
  // includes the global flash modal. This can lead to duplicate popups.
  // We defensively keep a single flash modal visible.
  function dedupeFlashModals() {
    // Only consider "flash" modals (success/error) by id or data attributes.
    var candidates = Array.from(document.querySelectorAll('.modal'))
      .filter(function (m) {
        if (!m) return false;
        if (m.id === 'success-modal' || m.id === 'error-modal') return true;
        if (m.hasAttribute('data-success-message') || m.hasAttribute('data-error-message')) return true;
        return false;
      });

    // If more than one candidate is currently shown, keep only the last one.
    var shown = candidates.filter(function (m) { return m.classList.contains('show'); });
    if (shown.length > 1) {
      // Keep the last shown in DOM order.
      var keep = shown[shown.length - 1];
      shown.forEach(function (m) {
        if (m !== keep) hide(m);
      });
    }

    // Also guard against duplicate IDs (invalid HTML, but happens).
    ['success-modal', 'error-modal'].forEach(function (id) {
      var nodes = document.querySelectorAll('#' + id);
      if (nodes.length > 1) {
        for (var i = 0; i < nodes.length - 1; i++) {
          hide(nodes[i]);
        }
      }
    });
  }

  function wireSingleModal(modal) {
    if (!modal) return;
    var closeBtn = modal.querySelector('.close-button');
    var acceptBtn = modal.querySelector('#accept-button-success, #accept-button-error, .modal-button');
    if (closeBtn) closeBtn.addEventListener('click', function () { hide(modal); });
    if (acceptBtn) acceptBtn.addEventListener('click', function () { hide(modal); });
    // Click outside to close (per modal)
    modal.addEventListener('click', function (ev) {
      if (ev.target === modal) hide(modal);
    });
  }

  function wireAllModals() {
    dedupeFlashModals();
    var modals = document.querySelectorAll('.modal.show');
    modals.forEach(function (m) { wireSingleModal(m); });
  }

  // Allow Escape key to close the topmost visible modal
  function wireEscapeClose() {
    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape') {
        var modals = Array.from(document.querySelectorAll('.modal.show'));
        if (modals.length > 0) {
          // Assume last in DOM is topmost
          hide(modals[modals.length - 1]);
        }
      }
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    wireAllModals();
    wireEscapeClose();
  });
})();