// scriptBorrarSucursal.js (Usando addEventListener)
document.addEventListener('DOMContentLoaded', function() {
    
    // 1. Elementos del modal
    const deleteModal = document.getElementById('delete-confirmation-modal');
    const cancelButton = document.getElementById('cancel-delete-button');
    const closeSpan = document.querySelector('.close-button-delete'); 
    
    // Solo procedemos si el modal existe en el DOM (en modo edición)
    if (deleteModal) {
        
        // 2. Función para cerrar el modal (definida localmente para el addEventListener)
        function closeModal() {
            deleteModal.style.display = "none";
        }

        // 3. Asignar evento de click al botón CANCELAR
        if (cancelButton) {
            cancelButton.addEventListener('click', closeModal);
        }

        // 4. Asignar evento de click a la 'X'
        if (closeSpan) {
             closeSpan.addEventListener('click', closeModal);
        }
        
        // 5. Cerrar modal al hacer clic fuera del contenido
        window.addEventListener('click', function(event) {
            if (event.target === deleteModal) {
                closeModal();
            }
        });
    }
});