// Tabs toggle
(function(){
  const tabBtns = document.querySelectorAll('.tab-btn');
  const serviciosTab = document.getElementById('tab-servicios');
  const llamadasTab = document.getElementById('tab-llamadas');
  tabBtns.forEach(btn=>{
      btn.addEventListener('click', ()=>{
          tabBtns.forEach(b=> b.classList.remove('active'));
          btn.classList.add('active');
          const tab = btn.dataset.tab;
          if(tab==='servicios'){
              serviciosTab.classList.remove('hidden');
              serviciosTab.classList.add('appear');
              llamadasTab.classList.add('hidden');
          }else{
              llamadasTab.classList.remove('hidden');
              llamadasTab.classList.add('appear');
              serviciosTab.classList.add('hidden');
          }
      });
  });

  // Dblclick row navigation for llamadas
  document.querySelectorAll('.row-link').forEach(row=>{
      row.addEventListener('dblclick', ()=>{
          const url = row.getAttribute('data-url');
          if(url){ window.location.href = url; }
      });
  });
})();
