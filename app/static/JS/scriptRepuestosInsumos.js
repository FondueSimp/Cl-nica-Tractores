if (!window.repuestosScriptLoaded) {
    window.repuestosScriptLoaded = true;
document.addEventListener('DOMContentLoaded', function() {
    const container = document.getElementById('repuestos-container');
    const addButton = document.getElementById('add-repuesto');

    // Función para crear un nuevo elemento de repuesto con la nueva estructura
    function createRepuestoItem(index) {
        const div = document.createElement('div');
        div.className = 'repuesto-item';
        // Nuevo HTML con la estructura de grilla
        div.innerHTML = `
            <div class="repuesto-grid">
                <div class="form-group">
                    <label>Código:</label>
                    <input type="text" name="repuestos[${index}][codigo]" class="repuesto-codigo">
                </div>
                <div class="form-group">
                    <label>Descripción:</label>
                    <input type="text" name="repuestos[${index}][descripcion]" class="repuesto-descripcion">
                </div>
                <div class="form-group">
                    <label>Unidad:</label>
                    <input type="text" name="repuestos[${index}][unidad_medida]" class="repuesto-unidad">
                </div>
                <div class="form-group">
                    <label>Cantidad:</label>
                    <input type="number" name="repuestos[${index}][cantidad]" min="1" class="repuesto-cantidad">
                </div>
                <div class="form-group action-group">
                    <button type="button" class="btn-remove-repuesto" title="Eliminar repuesto">
                        <i class="fas fa-trash-alt"></i>
                    </button>
                </div>
            </div>
        `;
        return div;
    }

    // Evento para agregar nuevo repuesto (¡ESTE es el único lugar donde debe crearse!)
    addButton.addEventListener('click', function() {
        // Prevenir múltiples clics rápidos
        addButton.disabled = true;
        setTimeout(() => {
            addButton.disabled = false;
        }, 500);

        const index = container.children.length;
        const newItem = createRepuestoItem(index);
        container.appendChild(newItem);
        
        // Enfocar el primer input del nuevo repuesto
        const firstInput = newItem.querySelector('input');
        if (firstInput) {
            firstInput.focus();
        }
    });

    // Evento para eliminar repuesto (delegación de eventos)
    container.addEventListener('click', function(e) {
        if (e.target.classList.contains('btn-remove-repuesto') || e.target.closest('.btn-remove-repuesto')) {
            const itemToRemove = e.target.closest('.repuesto-item');
            
            // Guardamos el id del repuesto si existe antes de eliminarlo
            const idInput = itemToRemove.querySelector('input[name$="[id]"]');
            const repuestoId = idInput ? idInput.value : null;
            
            // Animación de eliminación suave
            itemToRemove.style.transition = 'all 0.3s ease';
            itemToRemove.style.opacity = '0';
            itemToRemove.style.transform = 'translateX(-100%)';
            
            setTimeout(() => {
                itemToRemove.remove();
                
                // Reindexar los campos manteniendo los IDs originales
                Array.from(container.children).forEach((item, index) => {
                    item.querySelectorAll('input').forEach(input => {
                        const name = input.getAttribute('name');
                        // Si es un campo id, mantenemos el valor original
                        if (name.endsWith('[id]')) {
                            const newName = `repuestos[${index}][id]`;
                            input.setAttribute('name', newName);
                        } else {
                            const newName = name.replace(/\[\d+\]/, `[${index}]`);
                            input.setAttribute('name', newName);
                        }
                    });
                });
            }, 300);
        }
    });
    
    // Actualizar los botones existentes para usar la nueva clase
    container.addEventListener('click', function(e) {
        if (e.target.classList.contains('remove-repuesto')) {
            // Convertir botón antiguo al nuevo estilo
            e.target.className = 'btn-remove-repuesto';
            e.target.innerHTML = '<i class="fas fa-trash-alt"></i>';
            e.target.title = 'Eliminar repuesto';
        }
    });
});
}