document.addEventListener('DOMContentLoaded', function() {
    // Buscamos la tabla tractor con cualquier ID válido
    const table = document.getElementById('tractor-table') || 
                  document.getElementById('tractor-transito-table') ||
                  document.querySelector('.tractor-table');

    if (table) {
        // Obtenemos todas las filas del cuerpo de la tabla
        const rows = table.querySelectorAll('tbody tr');

        rows.forEach(row => {
            // Agregar estilo visual para indicar que es clickeable (doble click para ver deudas)
            row.style.cursor = 'pointer';
            row.title = 'Doble click para ver historial de deudas';
            
            row.addEventListener('dblclick', function() {
                // Obtenemos el tractor_id del atributo 'data-tractor-id' de la fila
                const tractorId = this.getAttribute('data-tractor-id');
                if (tractorId) {
                    // Construimos la URL del historial de deudas
                    const url = '/tractores/credito/' + tractorId + '/deudas';
                    // Redirigimos a la nueva URL
                    window.location.href = url;
                }
            });
            
            // Efecto hover para indicar interactividad
            row.addEventListener('mouseenter', function() {
                this.style.backgroundColor = '#fff3cd';
                this.style.transform = 'scale(1.01)';
                this.style.transition = 'all 0.2s ease';
            });
            
            row.addEventListener('mouseleave', function() {
                this.style.backgroundColor = '';
                this.style.transform = 'scale(1)';
            });
        });
    }

    //Searching bar
    const searchInput = document.getElementById('search-input');
    const searchForm = document.getElementById('search-form');
    
    // Si la página se carga sin el input o el formulario de búsqueda, salimos.
    if (!searchInput || !searchForm) {
        return;
    }

    // 1. Manejar el envío del formulario (al presionar Enter o botón "Buscar")
    searchForm.addEventListener('submit', function(e) {
        const searchTerm = searchInput.value.trim();
        
        // Si el término de búsqueda está vacío, evitamos enviar el formulario con 'q=' vacío
        // y redirigimos a la ruta base para limpiar los filtros de la URL.
        if (searchTerm === '') {
            // e.preventDefault();
            // window.location.href = window.location.pathname; 
            
            // Alternativa simple: permitimos que se envíe el formulario vacío, 
            // y Flask manejará el 'q=' vacío devolviendo todos los resultados.
            // Si prefieres limpiar la URL, descomenta las dos líneas anteriores.
        }

        // Si hay contenido, el formulario se envía por defecto (método GET),
        // y el navegador construye la URL como /tractores?q=TERMINO, que Flask procesará.
    });

    // 2. IMPORTANTE: El código de búsqueda instantánea (keyup) se ha eliminado.
    // Ahora, solo el evento 'submit' (Enter/Click) activa la búsqueda.
});