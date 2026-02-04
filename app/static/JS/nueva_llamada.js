(function(){
  const API_BASE = window.location.origin;
  const configEl = document.getElementById('llamadas-config');
  const mecanicosUrl = configEl?.dataset?.mecanicosUrl || `${API_BASE}/llamadas/api/mecanicos`;
  const depSel = document.getElementById('departamento');
  const provSel = document.getElementById('provincia');
  const distSel = document.getElementById('distrito');

  function setName(type, selectEl){
    const inp = document.getElementById(type + '_name');
    if(!inp || !selectEl) return; 
    const opt = selectEl.options[selectEl.selectedIndex];
    inp.value = opt && !opt.textContent.startsWith('--') ? opt.textContent.trim() : '';
  }

  function loadProvincias(deptoId){
    provSel.innerHTML = '<option value="" disabled selected>-- Seleccione Provincia --</option>';
    distSel.innerHTML = '<option value="" disabled selected>-- Seleccione Distrito --</option>';
    document.getElementById('provincia_name').value = '';
    document.getElementById('distrito_name').value = '';
    setName('departamento', depSel);
    if(!deptoId) return;
    fetch(`${API_BASE}/api/provincias/${deptoId}`).then(r=>r.json()).then(list=>{
      list.forEach(p=>{ const o=document.createElement('option'); o.value=p.idProvincia; o.textContent=p.provincia; provSel.appendChild(o); });
    });
  }
  function loadDistritos(provId){
    distSel.innerHTML = '<option value="" disabled selected>-- Seleccione Distrito --</option>';
    document.getElementById('distrito_name').value = '';
    setName('provincia', provSel);
    if(!provId) return;
    fetch(`${API_BASE}/api/distritos/${provId}`).then(r=>r.json()).then(list=>{
      list.forEach(d=>{ const o=document.createElement('option'); o.value=d.idDistrito; o.textContent=d.distrito; distSel.appendChild(o); });
    });
  }
  depSel?.addEventListener('change', e=> loadProvincias(e.target.value));
  provSel?.addEventListener('change', e=> loadDistritos(e.target.value));
  distSel?.addEventListener('change', e=> setName('distrito', distSel));

  // Autocompletar por DNI/RUC
  const dniInput = document.getElementById('dni_ruc');
  let tm;
  dniInput?.addEventListener('keyup', ()=>{ clearTimeout(tm); tm=setTimeout(fetchProp, 500); });
  dniInput?.addEventListener('blur', fetchProp);
  function fetchProp(){
    const v = dniInput.value.trim(); if(!v) return;
    fetch(`${API_BASE}/api/propietario/${encodeURIComponent(v)}`).then(async res=>{
      if(!res.ok) return;
      const d = await res.json();
      if(d && (d.nombre || d.departamento_nombre)){
        document.getElementById('nombre').value = d.nombre || '';
        document.getElementById('contacto').value = d.nombre_contacto || '';
        document.getElementById('telefono').value = d.contacto || '';
        document.getElementById('email').value = d.email || '';
        document.getElementById('direccion').value = d.direccion || '';
        const depOpt = Array.from(depSel.options).find(o=>o.textContent.trim()=== (d.departamento_nombre||''));
        if(depOpt){ depSel.value = depOpt.value; setName('departamento', depSel); loadProvincias(depOpt.value); }
        setTimeout(()=>{
          const provOpt = Array.from(provSel.options).find(o=>o.textContent.trim()=== (d.provincia_nombre||''));
          if(provOpt){ provSel.value = provOpt.value; setName('provincia', provSel); loadDistritos(provOpt.value); }
          setTimeout(()=>{
            const distOpt = Array.from(distSel.options).find(o=>o.textContent.trim()=== (d.distrito_nombre||''));
            if(distOpt){ distSel.value = distOpt.value; setName('distrito', distSel); }
          }, 400);
        }, 400);
      }
    }).catch(()=>{});
  }

  // Autocompletar series
  const serieInput = document.getElementById('serie_equipo');
  const modeloInput = document.getElementById('modelo_equipo');
  const dropdown = document.getElementById('series_dropdown');
  // Inline feedback for serie lookups
  let serieFeedback = document.getElementById('serie_feedback');
  if(!serieFeedback){
    serieFeedback = document.createElement('small');
    serieFeedback.id = 'serie_feedback';
    serieFeedback.style.display = 'block';
    serieFeedback.style.marginTop = '4px';
    serieFeedback.style.color = '#b00020';
    dropdown?.parentElement?.appendChild(serieFeedback);
  }
  function setSerieMessage(msg){ if(serieFeedback){ serieFeedback.textContent = msg || ''; } }
  let seriesTimer; let seriesCache = {}; let activeIndex = -1;

  function hideDropdown(){ dropdown.classList.add('hidden'); dropdown.innerHTML=''; activeIndex=-1; }
  function showDropdown(){ dropdown.classList.remove('hidden'); }
  function renderSeries(list){
    dropdown.innerHTML = '';
    list.forEach((item)=>{
      const div = document.createElement('div');
      div.className = 'autocomplete-item';
      div.textContent = item.serie;
      div.dataset.serie = item.serie;
      div.addEventListener('mousedown', (e)=>{ e.preventDefault(); selectSerie(item.serie, item.modelo || ''); });
      dropdown.appendChild(div);
      seriesCache[item.serie] = item.modelo || '';
    });
    if(list.length){ showDropdown(); } else { hideDropdown(); }
  }
  function fetchSeries(term){
    if(!term || term.length < 1){ hideDropdown(); return; }
    fetch(`${API_BASE}/api/series?q=${encodeURIComponent(term)}`)
      .then(r=> {
        if(!r.ok){ setSerieMessage('No se pudo buscar series (auth/permiso).'); return []; }
        return r.json();
      })
      .then(renderSeries)
      .catch((e)=>{ console.error('Error buscando series', e); hideDropdown(); setSerieMessage('Error buscando series.'); });
  }
  function selectSerie(serie, modelo){
    serieInput.value = serie;
    modeloInput.value = modelo || '';
    hideDropdown();
    setSerieMessage('');
    // Cargar datos del propietario por serie válida (vendido/alquilado)
    fetch(`${API_BASE}/api/tractor_por_serie/${encodeURIComponent(serie)}`)
      .then(async r=>{
        if(!r.ok){
          try{
            const err = await r.json();
            setSerieMessage(err && err.message ? err.message : 'No se pudo cargar datos de propietario.');
          }catch{ setSerieMessage('No se pudo cargar datos de propietario.'); }
          return null;
        }
        return r.json();
      })
      .then(d=>{
        if(!d || !d.propietario) return;
        setSerieMessage('');
        document.getElementById('dni_ruc').value = d.propietario.dni_ruc || '';
        document.getElementById('nombre').value = d.propietario.nombre || '';
        document.getElementById('contacto').value = d.propietario.nombre_contacto || '';
        document.getElementById('telefono').value = d.propietario.contacto || '';
        document.getElementById('email').value = d.propietario.email || '';
        document.getElementById('direccion').value = d.propietario.direccion || '';
        // Seleccionar Ubigeo por nombre
        const depName = d.propietario.departamento_nombre || '';
        const provName = d.propietario.provincia_nombre || '';
        const distName = d.propietario.distrito_nombre || '';
        const depOpt = Array.from(depSel.options).find(o=> o.textContent.trim()===depName);
        if(depOpt){ depSel.value = depOpt.value; setName('departamento', depSel); loadProvincias(depOpt.value); }
        setTimeout(()=>{
          const provOpt = Array.from(provSel.options).find(o=> o.textContent.trim()===provName);
          if(provOpt){ provSel.value = provOpt.value; setName('provincia', provSel); loadDistritos(provOpt.value); }
          setTimeout(()=>{
            const distOpt = Array.from(distSel.options).find(o=> o.textContent.trim()===distName);
            if(distOpt){ distSel.value = distOpt.value; setName('distrito', distSel); }
          }, 400);
        }, 400);
      })
      .catch((e)=>{ console.error('Error cargando propietario por serie', e); setSerieMessage('Error al cargar propietario.'); });
  }
  function fillModeloFromCacheOrFetch(){
    const s = (serieInput.value || '').trim();
    if(!s){ modeloInput.value=''; hideDropdown(); return; }
    if(seriesCache[s] !== undefined){ modeloInput.value = seriesCache[s] || ''; return; }
    fetch(`${API_BASE}/api/tractor_por_serie/${encodeURIComponent(s)}`)
      .then(async r=>{
        if(!r.ok){
          try{
            const err = await r.json();
            setSerieMessage(err && err.message ? err.message : 'No se pudo cargar datos de propietario.');
          }catch{ setSerieMessage('No se pudo cargar datos de propietario.'); }
          return null;
        }
        return r.json();
      })
      .then(d=>{
        modeloInput.value = (d && d.modelo) ? d.modelo : '';
        if(!d || !d.propietario) return;
        setSerieMessage('');
        document.getElementById('dni_ruc').value = d.propietario.dni_ruc || '';
        document.getElementById('nombre').value = d.propietario.nombre || '';
        document.getElementById('contacto').value = d.propietario.nombre_contacto || '';
        document.getElementById('telefono').value = d.propietario.contacto || '';
        document.getElementById('email').value = d.propietario.email || '';
        document.getElementById('direccion').value = d.propietario.direccion || '';
        const depName = d.propietario.departamento_nombre || '';
        const provName = d.propietario.provincia_nombre || '';
        const distName = d.propietario.distrito_nombre || '';
        const depOpt = Array.from(depSel.options).find(o=> o.textContent.trim()===depName);
        if(depOpt){ depSel.value = depOpt.value; setName('departamento', depSel); loadProvincias(depOpt.value); }
        setTimeout(()=>{
          const provOpt = Array.from(provSel.options).find(o=> o.textContent.trim()===provName);
          if(provOpt){ provSel.value = provOpt.value; setName('provincia', provSel); loadDistritos(provOpt.value); }
          setTimeout(()=>{
            const distOpt = Array.from(distSel.options).find(o=> o.textContent.trim()===distName);
            if(distOpt){ distSel.value = distOpt.value; setName('distrito', distSel); }
          }, 400);
        }, 400);
      })
        .catch((e)=>{ console.error('Error cargando propietario por serie (blur)', e); modeloInput.value=''; setSerieMessage('Error al cargar propietario.'); });
  }
  function moveActive(delta){
    const items = Array.from(dropdown.querySelectorAll('.autocomplete-item'));
    if(!items.length) return;
    activeIndex = (activeIndex + delta + items.length) % items.length;
    items.forEach((el,i)=> el.classList.toggle('active', i===activeIndex));
  }
  function selectActive(){
    const items = Array.from(dropdown.querySelectorAll('.autocomplete-item'));
    if(!items.length || activeIndex<0) return;
    const el = items[activeIndex];
    selectSerie(el.dataset.serie, seriesCache[el.dataset.serie] || '');
  }
  serieInput?.addEventListener('input', ()=>{ clearTimeout(seriesTimer); seriesTimer=setTimeout(()=> fetchSeries(serieInput.value.trim()), 250); });
  serieInput?.addEventListener('keydown', (e)=>{
    if(dropdown.classList.contains('hidden')) return;
    if(e.key==='ArrowDown'){ e.preventDefault(); moveActive(1); }
    else if(e.key==='ArrowUp'){ e.preventDefault(); moveActive(-1); }
    else if(e.key==='Enter'){ e.preventDefault(); selectActive(); }
    else if(e.key==='Escape'){ hideDropdown(); }
  });
  serieInput?.addEventListener('blur', ()=> setTimeout(()=>{ hideDropdown(); fillModeloFromCacheOrFetch(); }, 100));

  // --------------------------------------------------
  // Asignar a (mecánicos) - combo con búsqueda
  // --------------------------------------------------
  const asignadoSearch = document.getElementById('asignado_search');
  const asignadoHidden = document.getElementById('asignado');
  const mecanicosDropdown = document.getElementById('mecanicos_dropdown');
  let mecanicosTimer;
  let mecanicoActiveIndex = -1;

  function hideMecanicos(){
    if(!mecanicosDropdown) return;
    mecanicosDropdown.classList.add('hidden');
    mecanicosDropdown.innerHTML='';
    mecanicoActiveIndex = -1;
  }
  function showMecanicos(){ mecanicosDropdown?.classList.remove('hidden'); }
  function setAsignado(user){
    if(!asignadoSearch || !asignadoHidden) return;
    asignadoSearch.value = user?.label || '';
    asignadoHidden.value = user?.id ? String(user.id) : '';
    hideMecanicos();
  }
  function renderMecanicos(list){
    if(!mecanicosDropdown) return;
    mecanicosDropdown.innerHTML='';
    (list || []).forEach((u)=>{
      const div = document.createElement('div');
      div.className = 'autocomplete-item';
      div.textContent = u.label || `${u.nombre_persona || ''} (${u.nombre_usuario || ''})`;
      div.addEventListener('mousedown', (e)=>{ e.preventDefault(); setAsignado(u); });
      mecanicosDropdown.appendChild(div);
    });
    if(list && list.length){ showMecanicos(); } else { hideMecanicos(); }
  }
  function fetchMecanicos(term){
    if(!term || term.length < 1){ hideMecanicos(); return; }
    fetch(`${mecanicosUrl}?q=${encodeURIComponent(term)}`)
      .then(r=> r.ok ? r.json() : [])
      .then(renderMecanicos)
      .catch(()=> hideMecanicos());
  }
  function moveMecanico(delta){
    const items = Array.from(mecanicosDropdown?.querySelectorAll('.autocomplete-item') || []);
    if(!items.length) return;
    mecanicoActiveIndex = (mecanicoActiveIndex + delta + items.length) % items.length;
    items.forEach((el,i)=> el.classList.toggle('active', i===mecanicoActiveIndex));
  }
  function selectMecanicoActive(){
    const items = Array.from(mecanicosDropdown?.querySelectorAll('.autocomplete-item') || []);
    if(!items.length || mecanicoActiveIndex < 0) return;
    const el = items[mecanicoActiveIndex];
    // No tenemos dataset con el id aquí; forzamos selección vía click simulando
    el.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
  }

  asignadoSearch?.addEventListener('input', ()=>{
    // Si el usuario escribe, se invalida selección anterior
    if(asignadoHidden) asignadoHidden.value = '';
    clearTimeout(mecanicosTimer);
    mecanicosTimer = setTimeout(()=> fetchMecanicos(asignadoSearch.value.trim()), 250);
  });
  asignadoSearch?.addEventListener('keydown', (e)=>{
    if(mecanicosDropdown?.classList.contains('hidden')) return;
    if(e.key==='ArrowDown'){ e.preventDefault(); moveMecanico(1); }
    else if(e.key==='ArrowUp'){ e.preventDefault(); moveMecanico(-1); }
    else if(e.key==='Enter'){ e.preventDefault(); selectMecanicoActive(); }
    else if(e.key==='Escape'){ hideMecanicos(); }
  });
  asignadoSearch?.addEventListener('blur', ()=> setTimeout(()=>{ hideMecanicos(); }, 150));
})();
