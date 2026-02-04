// JS extraído desde la plantilla propietarios_tractoresA.html
// Redirigir a la nueva interfaz de contrato y manejar modales de flash
document.addEventListener('DOMContentLoaded', function() {
  // 1) Redirección para "Agregar Contrato"
  var btn = document.getElementById('btnAgregarContrato');
  if (btn) {
    btn.addEventListener('click', function(e) {
      e.preventDefault();
      var target = btn.getAttribute('data-redirect');
      if (target) {
        window.location.href = target;
      }
    });
  }

  // 2) Manejo de modales de éxito/error con nuevo diseño
  function wireModal(modal, acceptButtonId) {
    if (!modal) return;
    var closeBtn = modal.querySelector('.close-button');
    var acceptBtn = acceptButtonId ? document.getElementById(acceptButtonId) : modal.querySelector('.modal-button');

    function closeModal() {
      modal.classList.remove('show-modal');
    }

    if (closeBtn) {
      closeBtn.addEventListener('click', function(e) {
        e.stopPropagation();
        closeModal();
      });
    }

    if (acceptBtn) {
      acceptBtn.addEventListener('click', function(e) {
        e.preventDefault();
        closeModal();
      });
    }

    // Cerrar al hacer click fuera del contenido
    modal.addEventListener('click', function(event) {
      if (event.target === modal) {
        closeModal();
      }
    });

    // Autocierre después de 3 segundos
    setTimeout(closeModal, 3000);
  }

  var successModal = document.getElementById('success-modal');
  var errorModal = document.getElementById('error-modal');
  wireModal(successModal, 'accept-button-success');
  wireModal(errorModal, 'accept-button-error');
});
