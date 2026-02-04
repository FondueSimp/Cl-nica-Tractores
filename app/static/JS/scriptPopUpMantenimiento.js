/**
 * Script para manejar los mensajes flash (success y danger) y mostrarlos
 * dentro de un modal personalizado (pop-up).
 * * Compatible con Font Awesome 5.x.x (se usa la clase 'fas' en lugar de 'fa-solid').
 */

document.addEventListener('DOMContentLoaded', function() {
    const modal = document.getElementById('custom-modal');
    const modalTitle = document.getElementById('modal-title');
    const modalMessage = document.getElementById('modal-message');
    const modalIcon = document.getElementById('modal-icon');
    // Buscamos el contenido del modal para aplicar el borde
    const modalContent = modal ? modal.querySelector('.modal-content') : null;
    
    // Función para mostrar el modal con contenido y diseño dinámicos
    function showModal(title, message, category) {
        if (!modal || !modalTitle || !modalMessage || !modalIcon || !modalContent) {
            console.error('Error: Faltan elementos del modal en el DOM.');
            return;
        }

        // 1. Limpiar estilos y clases previos
        // Cambiamos 'fa-solid' por 'fas' para compatibilidad con Font Awesome 5
        modalIcon.className = 'fas'; 
        modalIcon.style.color = '';
        modalTitle.style.color = '';
        modalContent.style.border = '';
        
        let iconClass = 'fa-info-circle';
        let color = '#105a4a'; // Color base (éxito)
        let defaultTitle = 'Información';

        // 2. Definir estilos y contenido según la categoría
        if (category === 'success') {
            defaultTitle = title || '¡Actualización Exitosa!';
            // CAMBIO AQUÍ: Usamos fa-check-circle (v5) y el prefijo ya está en 'fas'
            iconClass = 'fa-check-circle'; 
            color = '#105a4a'; // Verde oscuro deseado
        } else if (category === 'danger') {
            defaultTitle = title || 'Error de Proceso';
            iconClass = 'fa-times'; // Icono de error (X) en v5 es 'fa-times'
            color = '#dc3545'; // Rojo estándar para peligro/error
        } else if (category === 'warning') {
            defaultTitle = title || 'Advertencia';
            iconClass = 'fa-exclamation-triangle'; // Icono de advertencia en v5
            color = '#ffc107'; // Amarillo estándar
        }

        // 3. Asignación de Contenido y Estilos
        modalTitle.textContent = defaultTitle;
        modalMessage.textContent = message;
        
        modalIcon.classList.add(iconClass);
        modalIcon.style.color = color;
        modalTitle.style.color = color;
        modalContent.style.border = `2px solid ${color}`; // Aplica el borde con el color definido
        
        // 4. Muestra el modal (la clase .modal debe tener display: flex para centrar)
        modal.style.display = 'flex';
    }

    // Buscar todos los elementos flash ocultos
    const flashElements = document.querySelectorAll('.flash-data-message');

    flashElements.forEach(element => {
        const message = element.getAttribute('data-message');
        const category = element.getAttribute('data-category');
        
        // Dispara el modal para las categorías importantes
        if (category === 'success' || category === 'danger' || category === 'warning' || category === 'info') {
             showModal('', message, category);
             // Rompemos el ciclo después de mostrar el primer mensaje flash
             return; 
        }
    });

    // Cierra el modal si el usuario hace clic fuera de él
    window.onclick = function(event) {
        if (event.target == modal) {
            closeModal();
        }
    };
});
