(function(){
  // Expose closeModal globally for inline onclick references
  window.closeModal = function(){
    var modal = document.getElementById('custom-modal');
    if (modal) modal.style.display = 'none';
  };

  function initExport(){
    var cfg = document.getElementById('oservicio-config');
    if (!cfg) return;
    var baseUrl = cfg.getAttribute('data-export-base-url') || '';
    var id = cfg.getAttribute('data-oservicio-id') || '';
    var btnStd = document.getElementById('exportarPDFBtn');
    var btnLovol = document.getElementById('exportarPDFLovolBtn');
    if (!btnStd && !btnLovol) return;
    function openExport(variant){
      if (!id) return; // Only available after save
      var finalUrl = baseUrl;
      // baseUrl is expected like: /oservicios/0/exportar-ot
      // Replace only the path segment '/0/' with '/<id>/'
      if (finalUrl.indexOf('/0/') !== -1) {
        finalUrl = finalUrl.replace('/0/', '/' + encodeURIComponent(id) + '/');
      } else if (finalUrl.indexOf('/0/exportar-ot') !== -1) {
        finalUrl = finalUrl.replace('/0/exportar-ot', '/' + encodeURIComponent(id) + '/exportar-ot');
      } else {
        // Fallback: old behavior (kept for safety)
        finalUrl = finalUrl + String(id);
      }
      if (variant) finalUrl += '?variant=' + encodeURIComponent(variant);
      window.open(finalUrl, '_blank');
    }
    if (btnStd) btnStd.addEventListener('click', function(){ openExport(null); });
    if (btnLovol) btnLovol.addEventListener('click', function(){ openExport('lovol'); });
  }

  function initUbigeo(){
    var cfg = document.getElementById('oservicio-config');
    if (!cfg) return;
    var provinciasBaseUrl = cfg.getAttribute('data-provincias-base-url') || '';
    var distritosBaseUrl = cfg.getAttribute('data-distritos-base-url') || '';

    function onReady(){
      var depSelect = document.getElementById('id_departamento_servicio');
      var provSelect = document.getElementById('id_provincia_servicio');
      var distSelect = document.getElementById('id_distrito_servicio');
      if (!depSelect || !provSelect || !distSelect) return;

      var initialDepId = depSelect.value;
      var initialProvIdEl = document.getElementById('initial_provincia_id');
      var initialDistIdEl = document.getElementById('initial_distrito_id');
      var initialProvId = initialProvIdEl ? initialProvIdEl.value : '';
      var initialDistId = initialDistIdEl ? initialDistIdEl.value : '';

      async function loadOptions(parentId, targetSelect, type, initialValue){
        if (!parentId || isNaN(parseInt(parentId))) {
          targetSelect.innerHTML = type === 'provincia' ? '<option value="">-- Seleccionar Provincia --</option>' : '<option value="">-- Seleccionar Distrito --</option>';
          targetSelect.disabled = true;
          return;
        }
        targetSelect.innerHTML = '<option value="">Cargando...</option>';
        targetSelect.disabled = true;
        try {
          var baseUrl = type === 'provincia' ? provinciasBaseUrl : distritosBaseUrl;
          var url = baseUrl + parentId;
          var response = await fetch(url);
          if (!response.ok) {
            var errorText = await response.text();
            console.error('API Response Error (' + response.status + '):', errorText);
            throw new Error('Error al cargar ' + type + '. Estado: ' + response.status);
          }
          var data = await response.json();
          targetSelect.innerHTML = '';
          targetSelect.innerHTML += type === 'provincia' ? '<option value="">-- Seleccionar Provincia --</option>' : '<option value="">-- Seleccionar Distrito --</option>';
          data.forEach(function(item){
            var idKey = type === 'provincia' ? 'idProvincia' : 'idDistrito';
            var nameKey = type === 'provincia' ? 'provincia' : 'distrito';
            var option = document.createElement('option');
            option.value = item[idKey];
            option.textContent = item[nameKey];
            if (initialValue && String(item[idKey]) === String(initialValue)) option.selected = true;
            targetSelect.appendChild(option);
          });
          targetSelect.disabled = false;
        } catch(err) {
          console.error('Error al cargar datos de Ubigeo:', err);
          targetSelect.innerHTML = '<option value="">Error al cargar ' + type + '</option>';
        }
      }

      depSelect.addEventListener('change', function(){
        var selectedDepId = this.value;
        provSelect.innerHTML = '<option value="">-- Seleccionar Provincia --</option>';
        distSelect.innerHTML = '<option value="">-- Seleccionar Distrito --</option>';
        distSelect.disabled = true;
        if (selectedDepId) {
          loadOptions(selectedDepId, provSelect, 'provincia');
        } else {
          provSelect.disabled = true;
        }
      });

      provSelect.addEventListener('change', function(){
        var selectedProvId = this.value;
        distSelect.innerHTML = '<option value="">-- Seleccionar Distrito --</option>';
        if (selectedProvId) {
          loadOptions(selectedProvId, distSelect, 'distrito');
        } else {
          distSelect.disabled = true;
        }
      });

      if (initialDepId && initialProvId) {
        loadOptions(initialDepId, provSelect, 'provincia', initialProvId).then(function(){
          if (initialDistId) loadOptions(initialProvId, distSelect, 'distrito', initialDistId);
        }).catch(function(e){ console.error('Fallo la carga inicial de Ubigeo:', e);});
      } else {
        provSelect.disabled = true;
        distSelect.disabled = true;
      }
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', onReady);
    else onReady();
  }

  function init(){
    initExport();
    initUbigeo();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
