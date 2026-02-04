        document.addEventListener('DOMContentLoaded', function() {
            // Selecciona todos los toasts en la página
            const toasts = document.querySelectorAll('.toast-notification');

            toasts.forEach(toast => {
                // 1. Mostrar el toast con animación
                setTimeout(() => {
                    toast.style.opacity = '1';
                    toast.style.transform = 'translateX(0)';
                }, 100); // Pequeño retraso para asegurar que CSS se haya cargado

                // 2. Obtener la duración de auto-cierre (por defecto 5000ms)
                const duration = parseInt(toast.getAttribute('data-duration')) || 5000;

                // 3. Ocultar el toast después de la duración especificada
                setTimeout(() => {
                    toast.style.opacity = '0';
                    toast.style.transform = 'translateX(100%)';
                    
                    // Eliminar el elemento del DOM después de que la transición termine
                    setTimeout(() => {
                        toast.remove();
                    }, 300); // 300ms es la duración de la transición CSS
                }, duration);
            });
        });
