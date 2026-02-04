// Función global para cerrar el modal
function closeModal() {
    document.getElementById('custom-modal').style.display = 'none';
}

// Limpiar formulario cuando la página se carga (solo para nuevo usuario)
document.addEventListener('DOMContentLoaded', function() {
    const title = document.querySelector('.page-title').textContent;
    
    // Solo limpiar si es "Nuevo Usuario"
    if (title.includes('Nuevo Usuario')) {
        // Limpiar todos los campos input del formulario
        const inputs = document.querySelectorAll('#user-form input[type="text"], #user-form input[type="password"]');
        inputs.forEach(input => {
            input.value = '';
        });
        
        // Limpiar select de rol
        const rolSelect = document.getElementById('rol_id_select');
        if (rolSelect) {
            rolSelect.selectedIndex = 0; // Seleccionar la primera opción (-- Seleccione un Rol --)
        }
    }
});
