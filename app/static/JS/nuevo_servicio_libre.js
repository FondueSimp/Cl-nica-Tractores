(function(){
  function onReady(fn){
    if (document.readyState !== 'loading') { fn(); } else { document.addEventListener('DOMContentLoaded', fn); }
  }

  onReady(function(){
    const form = document.getElementById('mantenimiento-form');
    if (!form) return;

    const cfg = form.dataset || {};
    const nextCodigoReqUrl = cfg.nextCodigoReqUrl || '';
    const apiTractorPorSerieUrl = cfg.apiTractorPorSerieUrl || '';
    const apiTractoresBuscarUrl = cfg.apiTractoresBuscarUrl || '';
    const provinciasBaseUrl = cfg.provinciasBaseUrl || '';
    const distritosBaseUrl = cfg.distritosBaseUrl || '';

    // =============== Exportar Gastos (PDF) ===============
    try {
      const btnGastos = document.getElementById('exportarGastosPdfBtn');
      const baseUrl = cfg.exportGastosBaseUrl || '';
      if (btnGastos) {
        btnGastos.addEventListener('click', function(){
          // Soportar dos escenarios:
          // 1) pantalla "nuevo" sin ID -> avisar
          // 2) pantalla reutilizada con hidden id_mantenimiento -> exportar
          const idInput = document.querySelector('input[name="id_mantenimiento"]');
          const id = idInput ? (idInput.value || '').trim() : '';
          if (!id) {
            alert('Debe guardar el Servicio antes de exportar los gastos a PDF.');
            return;
          }
          if (!baseUrl) {
            alert('No se encontró la ruta de exportación de gastos.');
            return;
          }
          let finalUrl = baseUrl;
          if (finalUrl.indexOf('/0/') !== -1) {
            finalUrl = finalUrl.replace('/0/', '/' + encodeURIComponent(id) + '/');
          } else if (finalUrl.indexOf('/0/exportar-gastos-pdf') !== -1) {
            finalUrl = finalUrl.replace('/0/exportar-gastos-pdf', '/' + encodeURIComponent(id) + '/exportar-gastos-pdf');
          } else {
            finalUrl = finalUrl + String(id);
          }
          window.open(finalUrl, '_blank');
        });
      }
    } catch(_) {}

    // =============== Cargar código REQ tentativo ===============
    try {
      const target = document.getElementById('codigo-req-preview');
      if (target && nextCodigoReqUrl) {
        fetch(nextCodigoReqUrl, { headers: {'X-Requested-With':'XMLHttpRequest'} })
          .then(r => r.ok ? r.json() : null)
          .then(data => { if (data && data.ok && data.codigo_req) { target.value = data.codigo_req + ' (tentativo)'; } })
          .catch(() => {});
      }
    } catch(_) {}

    // =============== Autocompletar y carga por Serie ===============
    const serieInput = document.querySelector('input[name="serie"]');
    const setVal = (selector, val) => { const el = document.querySelector(selector); if (el) el.value = val || ''; };

    async function fetchData(serie){
      if (!apiTractorPorSerieUrl) return;
      try {
        const url = apiTractorPorSerieUrl + '?serie=' + encodeURIComponent(serie);
        const resp = await fetch(url, {headers: {'X-Requested-With':'XMLHttpRequest'}});
        if (!resp.ok) return;
        const data = await resp.json();
        if (!data.ok) return;
        const t = data.tractor || {}, p = data.propietario || {};
        setVal('input[name="equipo"]', t.equipo);
        setVal('input[name="marca"]', t.marca);
        setVal('input[name="modelo"]', t.modelo);
        setVal('input[name="ano"]', t.ano);
        setVal('input[name="motor_marca"]', t.motor_marca);
        setVal('input[name="motor_serie"]', t.motor_serie);
        setVal('input[name="propietario_nombre"]', p.nombre);
        setVal('input[name="propietario_dni"]', p.dni_ruc);
      } catch(_) {}
    }

    function handler(){
      if (!serieInput) return;
      const s = (serieInput.value||'').trim();
      if(s) fetchData(s);
    }

    if (serieInput) {
      serieInput.addEventListener('change', handler);
      serieInput.addEventListener('blur', handler);

      // Autocomplete suggestions
      const dropdown = document.createElement('ul');
      dropdown.id = 'serie-suggestions';
      dropdown.style.position = 'absolute';
      dropdown.style.top = '100%';
      dropdown.style.left = '0';
      dropdown.style.right = '0';
      dropdown.style.zIndex = '10';
      dropdown.style.background = '#ffffff';
      dropdown.style.color = '#111827';
      dropdown.style.border = '1px solid #d1d5db';
      dropdown.style.borderTop = 'none';
      dropdown.style.boxShadow = '0 4px 10px rgba(0,0,0,0.08)';
      dropdown.style.maxHeight = '220px';
      dropdown.style.overflow = 'auto';
      dropdown.style.display = 'none';
      dropdown.style.listStyle = 'none';
      dropdown.style.margin = '4px 0 0 0';
      dropdown.style.padding = '0';
      const wrapper = document.createElement('div');
      wrapper.style.position = 'relative';
      wrapper.style.width = '100%';
      serieInput.parentElement.insertBefore(wrapper, serieInput);
      wrapper.appendChild(serieInput);
      wrapper.appendChild(dropdown);

      let debounceId = null;
      function hideList(){ dropdown.style.display = 'none'; dropdown.innerHTML = ''; }
      function showList(){ dropdown.style.display = 'block'; }
      function render(items){
        dropdown.innerHTML = '';
        if(!items || !items.length){ hideList(); return; }
        items.forEach(item => {
          const li = document.createElement('li');
          li.textContent = `${item.serie} - ${item.estado || 'sin estado'}`;
          li.style.padding = '8px 10px';
          li.style.cursor = 'pointer';
          li.style.color = '#111827';
          li.addEventListener('mouseenter', ()=>{ li.style.background = '#f3f4f6'; });
          li.addEventListener('mouseleave', ()=>{ li.style.background = 'transparent'; });
          li.addEventListener('click', ()=>{
            serieInput.value = item.serie;
            hideList();
            handler();
          });
          dropdown.appendChild(li);
        });
        showList();
      }

      async function search(q){
        if(!q || q.length < 2){ hideList(); return; }
        if (!apiTractoresBuscarUrl) { hideList(); return; }
        try{
          const url = `${apiTractoresBuscarUrl}?q=${encodeURIComponent(q)}&limit=10`;
          const res = await fetch(url, { headers: {'X-Requested-With':'XMLHttpRequest'} });
          if(!res.ok){ hideList(); return; }
          const data = await res.json();
          render(Array.isArray(data) ? data : []);
        }catch(e){ hideList(); }
      }

      serieInput.addEventListener('input', ()=>{
        const q = serieInput.value.trim();
        clearTimeout(debounceId);
        debounceId = setTimeout(()=> search(q), 200);
      });
      serieInput.addEventListener('focus', ()=>{
        const q = serieInput.value.trim();
        if(q.length >= 2){ search(q); }
      });
      document.addEventListener('click', (ev)=>{
        if(!dropdown.contains(ev.target) && ev.target !== serieInput){ hideList(); }
      });
    }

    // =============== Ubigeo (Departamento/Provincia/Distrito) ===============
    const depSelect = document.getElementById('id_departamento_servicio');
    const provSelect = document.getElementById('id_provincia_servicio');
    const distSelect = document.getElementById('id_distrito_servicio');
    const initialProvId = document.getElementById('initial_provincia_id')?.value || '';
    const initialDistId = document.getElementById('initial_distrito_id')?.value || '';

    async function loadOptions(parentId, targetSelect, type, initialValue=null){
      if (!parentId || isNaN(parseInt(parentId))){
        targetSelect.innerHTML = type==='provincia' ? '<option value="">-- Seleccionar Provincia --</option>' : '<option value="">-- Seleccionar Distrito --</option>';
        targetSelect.disabled = true; return;
      }
      targetSelect.innerHTML = '<option value="">Cargando...</option>';
      targetSelect.disabled = true;
      try{
        const baseUrl = type==='provincia' ? provinciasBaseUrl : distritosBaseUrl;
        if (!baseUrl) throw new Error('Base URL missing');
        const url = `${baseUrl}${parentId}`;
        const resp = await fetch(url, { headers: {'X-Requested-With':'XMLHttpRequest'} });
        if (!resp.ok) throw new Error('HTTP '+resp.status);
        const data = await resp.json();
        targetSelect.innerHTML = type==='provincia' ? '<option value="">-- Seleccionar Provincia --</option>' : '<option value="">-- Seleccionar Distrito --</option>';
        data.forEach(item=>{
          const idKey = type==='provincia' ? 'idProvincia' : 'idDistrito';
          const nameKey = type==='provincia' ? 'provincia' : 'distrito';
          const opt = document.createElement('option');
          opt.value = item[idKey];
          opt.textContent = item[nameKey];
          if (initialValue && String(item[idKey])===String(initialValue)) opt.selected = true;
          targetSelect.appendChild(opt);
        });
        targetSelect.disabled = false;
      }catch(err){
        console.error('Ubigeo load error', err);
        targetSelect.innerHTML = '<option value="">Error al cargar</option>';
      }
    }

    depSelect?.addEventListener('change', function(){
      const idDep = this.value;
      if (!provSelect || !distSelect) return;
      provSelect.innerHTML = '<option value="">-- Seleccionar Provincia --</option>';
      distSelect.innerHTML = '<option value="">-- Seleccionar Distrito --</option>';
      distSelect.disabled = true;
      if (idDep) loadOptions(idDep, provSelect, 'provincia'); else provSelect.disabled = true;
    });

    provSelect?.addEventListener('change', function(){
      const idProv = this.value;
      if (!distSelect) return;
      distSelect.innerHTML = '<option value="">-- Seleccionar Distrito --</option>';
      if (idProv) loadOptions(idProv, distSelect, 'distrito'); else distSelect.disabled = true;
    });

    // If initial values exist (from server), pre-load dependent selects
    if (depSelect && provSelect && distSelect) {
      const depVal = depSelect.value;
      if (depVal) {
        loadOptions(depVal, provSelect, 'provincia', initialProvId).then(()=>{
          const provVal = provSelect.value || initialProvId;
          if (provVal) loadOptions(provVal, distSelect, 'distrito', initialDistId);
        });
      }
    }
  });
})();
