(function(){
  const API_BASE = window.location.origin;
  const configEl = document.getElementById('llamadas-config');
  const mecanicosUrl = configEl?.dataset?.mecanicosUrl || `${API_BASE}/llamadas/api/mecanicos`;
  const formEl = document.getElementById('llamadaForm');
  const depSel = document.getElementById('departamento');
  const provSel = document.getElementById('provincia');
  const distSel = document.getElementById('distrito');

  function loadProvincias(deptoId){
    if(!provSel || !distSel) return;
    provSel.innerHTML = '<option value="" disabled selected>-- Seleccione Provincia --</option>';
    distSel.innerHTML = '<option value="" disabled selected>-- Seleccione Distrito --</option>';
    if(!deptoId) return;
    fetch(`${API_BASE}/api/provincias/${deptoId}`).then(r=>r.json()).then(list=>{
      list.forEach(p=>{ const o=document.createElement('option'); o.value=p.idProvincia; o.textContent=p.provincia; provSel.appendChild(o); });
      const provName = (formEl?.dataset?.provName || '').trim();
      if(provName){
        const opt = Array.from(provSel.options).find(o=>o.textContent.trim()===provName);
        if(opt){ provSel.value = opt.value; loadDistritos(opt.value); }
      }
    }).catch(()=>{});
  }
  function loadDistritos(provId){
    if(!distSel) return;
    distSel.innerHTML = '<option value="" disabled selected>-- Seleccione Distrito --</option>';
    if(!provId) return;
    fetch(`${API_BASE}/api/distritos/${provId}`).then(r=>r.json()).then(list=>{
      list.forEach(d=>{ const o=document.createElement('option'); o.value=d.idDistrito; o.textContent=d.distrito; distSel.appendChild(o); });
      const distName = (formEl?.dataset?.distName || '').trim();
      if(distName){
        const opt = Array.from(distSel.options).find(o=>o.textContent.trim()===distName);
        if(opt){ distSel.value = opt.value; }
      }
    }).catch(()=>{});
  }

  depSel?.addEventListener('change', e=> loadProvincias(e.target.value));
  provSel?.addEventListener('change', e=> loadDistritos(e.target.value));

  // Precarga inicial basada en departamento actual por nombre
  (function initUbigeo(){
    if(!depSel) return;
    const depName = (formEl?.dataset?.depName || '').trim();
    if(depName){
      const depOpt = Array.from(depSel.options).find(o=>o.textContent.trim()===depName);
      if(depOpt){ depSel.value = depOpt.value; loadProvincias(depOpt.value); }
    }
  })();

  // --------------------------------------------------
  // Asignado a (mecánicos) - combo con búsqueda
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
    items[mecanicoActiveIndex].dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
  }

  asignadoSearch?.addEventListener('input', ()=>{
    // Si se edita el texto manualmente, se considera sin selección hasta elegir una opción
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