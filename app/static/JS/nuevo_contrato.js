(function(){
  function calcularTotales() {
    var totalDeuda = 0;
    var checkboxes = document.querySelectorAll('.tractor-checkbox');
    checkboxes.forEach(function(cb){
      if (cb.checked) {
        var montoEl = cb.parentElement.querySelector('.monto-tractor');
        var monto = parseFloat(montoEl && montoEl.value) || 0;
        totalDeuda += monto;
      }
    });
    var totalDeudaEl = document.getElementById('totalDeuda');
    if (totalDeudaEl) totalDeudaEl.value = totalDeuda.toFixed(2);

    var adelantado = parseFloat((document.getElementById('adelantado')||{}).value) || 0;
    var montoFinal = totalDeuda - adelantado;
    var montoFinalEl = document.getElementById('montoFinal');
    if (montoFinalEl) montoFinalEl.value = montoFinal.toFixed(2);

    // El interés se guarda como referencia, pero no afecta el total.
    var montoTotalPagar = montoFinal;
    var mtpEl = document.getElementById('montoTotalPagar');
    if (mtpEl) mtpEl.value = montoTotalPagar.toFixed(2);
  }

  function actualizarProgreso() {
    var fill = document.querySelector('.contract-progress-fill');
    if (!fill) return;
    var pasos = 4, completados = 0;
    var codigoEl = document.querySelector('input[name="codigo_contrato"]');
    if (codigoEl && codigoEl.value.trim() !== '') completados++;
    var anyChecked = Array.prototype.slice.call(document.querySelectorAll('.tractor-checkbox')).some(function(cb){return cb.checked;});
    if (anyChecked) completados++;
    var totalDeudaVal = parseFloat((document.getElementById('totalDeuda')||{}).value) || 0;
    if (totalDeudaVal > 0) completados++;
    var mtpVal = parseFloat((document.getElementById('montoTotalPagar')||{}).value) || 0;
    if (mtpVal > 0) completados++;

    var porcentaje = (completados / pasos) * 100;
    fill.style.width = porcentaje + '%';

    var steps = document.querySelectorAll('.contract-step');
    steps.forEach(function(step, idx){
      step.classList.remove('active','completed');
      if (idx < completados) step.classList.add('completed');
      if (idx === completados - 1) step.classList.add('active');
      if (completados === 0 && idx === 0) step.classList.add('active');
    });
  }

  function aplicarMonedaUI(){
    var monedaSel = document.getElementById('monedaContrato');
    var m = monedaSel ? monedaSel.value : 'PEN';
    ['#lblMon1','#lblMon2','#lblMon3','#lblMon4','#lblMon5']
      .map(function(s){return document.querySelector(s);})
      .forEach(function(l){ if(l) l.textContent = m; });
    document.querySelectorAll('[data-chip]').forEach(function(ch){ ch.textContent = m; });
  }

  function renderTractores(tractores){
    var cont = document.getElementById('tractores-lista');
    if (!cont) return;

    cont.innerHTML = '';

    if (!tractores || !tractores.length){
      cont.innerHTML = '<div class="contract-alert warning u-mt-md" style="margin:0;">'
        + '<i class="fas fa-exclamation-triangle"></i>'
        + '<div><h4>Sin maquinarias</h4><p>Este propietario no tiene maquinarias registradas.</p></div>'
        + '</div>';
      calcularTotales();
      actualizarProgreso();
      aplicarMonedaUI();
      return;
    }

    tractores.forEach(function(t){
      var wrapper = document.createElement('div');
      wrapper.className = 'contract-field';
      wrapper.style.cssText = 'padding:10px 12px; border:1px solid #e4e9e6; border-radius:12px; background:#fff; margin-bottom:10px;';

      var desc = (t.descripcion ? ('<small class="helper" style="margin:0;">'+ String(t.descripcion) +'</small>') : '');
      wrapper.innerHTML =
        '<div style="display:flex; align-items:center; gap:12px;">'
        + '<input type="checkbox" class="tractor-checkbox" name="tractores" value="'+ t.id +'" data-serie="'+ (t.serie||'') +'">'
        + '<div style="flex:1; display:flex; flex-direction:column; gap:4px;">'
        +   '<div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">'
        +     '<strong style="color:#2c3e50;">'+ (t.marca||'') +' '+ (t.modelo||'') +'</strong>'
        +     '<span class="contract-chip">Serie: '+ (t.serie||'') +'</span>'
        +   '</div>'
        +   desc
        + '</div>'
        + '<div style="display:flex; align-items:center; gap:6px;">'
        +   '<span class="contract-chip" data-chip>—</span>'
        +   '<input type="number" class="monto-tractor" name="monto_'+ t.id +'" placeholder="Monto" min="0" step="0.01" style="max-width:140px;" disabled>'
        + '</div>'
        + '</div>';

      cont.appendChild(wrapper);
    });

    calcularTotales();
    actualizarProgreso();
    aplicarMonedaUI();
  }

  function fetchTractoresByPropietario(propietarioId){
    if (!propietarioId) {
      renderTractores([]);
      return;
    }
    fetch('/contratos/api/tractores-por-propietario/' + propietarioId)
      .then(function(r){ return r.json(); })
      .then(function(data){
        renderTractores(data.tractores || []);
      })
      .catch(function(){
        renderTractores([]);
      });
  }

  function debounce(fn, wait){
    var t;
    return function(){
      var args = arguments;
      clearTimeout(t);
      t = setTimeout(function(){ fn.apply(null, args); }, wait);
    };
  }

  function updatePropietariosDatalist(propietarios){
    var dl = document.getElementById('propietarios_datalist');
    if (!dl) return;
    dl.innerHTML = '';
    (propietarios || []).forEach(function(p){
      var opt = document.createElement('option');
      // Incluimos #id para poder mapear sin ambigüedad
      opt.value = (p.nombre || '') + ' (' + (p.dni_ruc || '') + ') #' + p.id;
      dl.appendChild(opt);
    });
  }

  function fetchPropietarios(term){
    var url = '/contratos/api/propietarios?term=' + encodeURIComponent(term || '');
    return fetch(url)
      .then(function(r){ return r.json(); })
      .then(function(data){
        updatePropietariosDatalist((data && data.propietarios) ? data.propietarios : []);
      })
      .catch(function(){
        updatePropietariosDatalist([]);
      });
  }

  function parsePropietarioIdFromCombo(text){
    if (!text) return '';
    // Espera formato: "Nombre (DNI) #123"
    var m = String(text).match(/#(\d+)\s*$/);
    return m ? m[1] : '';
  }

  function init(){
    // Delegación: funciona aunque se re-renderice la lista de tractores
    document.addEventListener('change', function(e){
      if (e.target && e.target.classList && e.target.classList.contains('tractor-checkbox')) {
        var cb = e.target;
        var monto = cb.parentElement.querySelector('.monto-tractor');
        if (monto) {
          monto.disabled = !cb.checked;
          if (!cb.checked) monto.value = '';
        }
        calcularTotales();
        actualizarProgreso();
      }
    });

    document.addEventListener('input', function(e){
      if (!e.target) return;
      if (e.target.classList && e.target.classList.contains('monto-tractor')) {
        calcularTotales();
        actualizarProgreso();
      }
      if (e.target.id === 'adelantado' || e.target.id === 'interes') {
        calcularTotales();
        actualizarProgreso();
      }
    });

    var combo = document.getElementById('propietario_combo');
    var hiddenId = document.getElementById('propietario_id');
    if (combo) {
      var run = debounce(function(){
        fetchPropietarios(combo.value || '');
        // Si el usuario está tipeando, limpia el id hasta que seleccione uno válido
        if (hiddenId) hiddenId.value = parsePropietarioIdFromCombo(combo.value || '') || '';
      }, 200);

      combo.addEventListener('input', run);
      combo.addEventListener('change', function(){
        var pid = parsePropietarioIdFromCombo(combo.value || '');
        if (hiddenId) hiddenId.value = pid;
        if (pid) {
          fetchTractoresByPropietario(pid);
          var subtitle = document.querySelector('.contract-form-header .subtitle');
          if (subtitle) subtitle.textContent = 'Creando contrato para ' + combo.value.replace(/\s*#\d+\s*$/, '');
        } else {
          renderTractores([]);
        }
      });

      // carga inicial de opciones
      fetchPropietarios('');

      // si ya viene propietario precargado, cargar tractores
      if (hiddenId && hiddenId.value) {
        fetchTractoresByPropietario(hiddenId.value);
      }
    }

    var monedaSel = document.getElementById('monedaContrato');
    if (monedaSel) monedaSel.addEventListener('change', aplicarMonedaUI);
    aplicarMonedaUI();
    actualizarProgreso();

    // Si ya hay propietario precargado pero no hay elementos (por ejemplo, primer load), no forzar.
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
