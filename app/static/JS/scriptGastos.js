if (!window.gastosScriptLoaded) {
  window.gastosScriptLoaded = true;
  document.addEventListener('DOMContentLoaded', function() {
    const container = document.getElementById('gastos-container');
    const addButton = document.getElementById('add-gasto');
    if (!container || !addButton) return;

    const totalGastosInput = document.getElementById('total_gastos');

    function parseNumber(val) {
      if (val === null || val === undefined) return 0;
      const s = String(val).replace(/,/g, '.').trim();
      const n = parseFloat(s);
      return isNaN(n) ? 0 : n;
    }

    function getCostoInputs() {
      return container.querySelectorAll('input[name$="[costo_total]"]');
    }

    function recomputeTotalGastos() {
      if (!totalGastosInput) return;
      let total = 0;
      getCostoInputs().forEach(inp => {
        total += parseNumber(inp.value);
      });
      totalGastosInput.value = total ? total.toFixed(2) : '';
    }

    function createGastoItem(index) {
      const div = document.createElement('div');
      div.className = 'repuesto-item'; // Reusar estilos existentes
      const today = new Date();
      const yyyyMmDd = new Date(today.getTime() - today.getTimezoneOffset() * 60000)
        .toISOString()
        .slice(0, 10);
      div.innerHTML = `
        <div class="repuesto-grid">
          <div class="form-group">
            <label>Fecha Registro:</label>
            <input type="date" name="gastos[${index}][fecha_registro]" value="${yyyyMmDd}">
          </div>
          <div class="form-group">
            <label>N° Documento:</label>
            <input type="text" name="gastos[${index}][nmr_documento]">
          </div>
          <div class="form-group">
            <label>Concepto:</label>
            <input type="text" name="gastos[${index}][concepto_gasto]">
          </div>
          <div class="form-group">
            <label>Tipo:</label>
            <input type="text" name="gastos[${index}][tipo]">
          </div>
          <div class="form-group">
            <label>Cantidad:</label>
            <input type="number" name="gastos[${index}][cantidad]" min="0">
          </div>
          <div class="form-group">
            <label>Costo Total:</label>
            <input type="number" name="gastos[${index}][costo_total]" step="0.01" min="0">
          </div>
          
          <div class="form-group action-group">
            <button type="button" class="btn-remove-gasto btn-remove-repuesto" title="Eliminar gasto">
              <i class="fas fa-trash-alt"></i>
            </button>
          </div>
        </div>
      `;
      return div;
    }

    addButton.addEventListener('click', function() {
      addButton.disabled = true;
      setTimeout(() => { addButton.disabled = false; }, 400);
      const index = container.children.length;
      const item = createGastoItem(index);
      container.appendChild(item);
      const firstInput = item.querySelector('input');
      if (firstInput) firstInput.focus();
      // Attach change handler for the new costo field and recompute
      const costoField = item.querySelector('input[name$="[costo_total]"]');
      if (costoField) {
        costoField.addEventListener('input', recomputeTotalGastos);
      }
      recomputeTotalGastos();
    });

    container.addEventListener('click', function(e) {
      if (e.target.classList.contains('btn-remove-gasto') || e.target.closest('.btn-remove-gasto')) {
        const item = e.target.closest('.repuesto-item');
        const idInput = item.querySelector('input[name$="[id]"]');
        const gid = idInput ? idInput.value : null;
        item.style.transition = 'all 0.3s ease';
        item.style.opacity = '0';
        item.style.transform = 'translateX(-100%)';
        setTimeout(() => {
          item.remove();
          // Reindexar los nombres preservando los IDs
          Array.from(container.children).forEach((child, idx) => {
            child.querySelectorAll('input').forEach(input => {
              const name = input.getAttribute('name');
              if (!name) return;
              if (name.endsWith('[id]')) {
                input.setAttribute('name', `gastos[${idx}][id]`);
              } else {
                input.setAttribute('name', name.replace(/\[\d+\]/, `[${idx}]`));
              }
            });
          });
          recomputeTotalGastos();
        }, 300);
      }
    });

    // Delegate input changes within gastos container to recompute totals
    container.addEventListener('input', function(e) {
      const target = e.target;
      if (target && target.matches('input[name$="[costo_total]"]')) {
        recomputeTotalGastos();
      }
    });

    // Initial compute on load (for prefilled edit forms)
    recomputeTotalGastos();
  });
}
