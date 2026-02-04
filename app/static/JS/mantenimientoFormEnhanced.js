// Script para mejorar la UX del formulario de mantenimiento
document.addEventListener('DOMContentLoaded', function() {
    
    // Función para agregar validación visual en tiempo real
    function setupLiveValidation() {
        const requiredFields = document.querySelectorAll('input[required], select[required]');
        
        requiredFields.forEach(field => {
            field.addEventListener('blur', function() {
                validateField(this);
            });
            
            field.addEventListener('input', function() {
                clearValidationMessage(this);
            });
        });
    }
    
    // Validar campo individual
    function validateField(field) {
        const formGroup = field.closest('.form-group');
        let existingMessage = formGroup.querySelector('.validation-message');
        
        // Remover mensaje existente
        if (existingMessage) {
            existingMessage.remove();
        }
        
        if (!field.value.trim() && field.hasAttribute('required')) {
            showValidationMessage(formGroup, 'Este campo es requerido', 'error');
        } else if (field.value.trim()) {
            showValidationMessage(formGroup, 'Válido', 'success');
            setTimeout(() => clearValidationMessage(field), 2000);
        }
    }
    
    // Mostrar mensaje de validación
    function showValidationMessage(formGroup, message, type) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `validation-message ${type}`;
        messageDiv.textContent = message;
        formGroup.appendChild(messageDiv);
    }
    
    // Limpiar mensaje de validación
    function clearValidationMessage(field) {
        const formGroup = field.closest('.form-group');
        const message = formGroup.querySelector('.validation-message');
        if (message) {
            message.remove();
        }
    }
    
    // Mejorar experiencia de selects dependientes (ubigeo)
    function enhanceUbigeoSelects() {
        const departamentoSelect = document.getElementById('id_departamento_servicio');
        const provinciaSelect = document.getElementById('id_provincia_servicio');
        const distritoSelect = document.getElementById('id_distrito_servicio');
        
        if (departamentoSelect) {
            departamentoSelect.addEventListener('change', function() {
                addLoadingSpinner(provinciaSelect);
                setTimeout(() => removeLoadingSpinner(provinciaSelect), 1000);
            });
        }
        
        if (provinciaSelect) {
            provinciaSelect.addEventListener('change', function() {
                addLoadingSpinner(distritoSelect);
                setTimeout(() => removeLoadingSpinner(distritoSelect), 1000);
            });
        }
    }
    
    // Agregar spinner de carga
    function addLoadingSpinner(element) {
        element.style.background = 'url("data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjAiIGhlaWdodD0iMjAiIHZpZXdCb3g9IjAgMCAyMCAyMCIgZmlsbD0ibm9uZSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj4KPGNpcmNsZSBjeD0iMTAiIGN5PSIxMCIgcj0iOCIgc3Ryb2tlPSIjY2NjIiBzdHJva2Utd2lkdGg9IjIiIGZpbGw9Im5vbmUiLz4KPHBhdGggZD0iTTEwIDJhOCA4IDAgMCAxIDggOCIgc3Ryb2tlPSIjMTA1YTRhIiBzdHJva2Utd2lkdGg9IjIiIGZpbGw9Im5vbmUiLz4KPGFuaW1hdGVUcmFuc2Zvcm0gYXR0cmlidXRlTmFtZT0idHJhbnNmb3JtIiB0eXBlPSJyb3RhdGUiIHZhbHVlcz0iMCAxMCAxMDszNjAgMTAgMTAiIGR1cj0iMXMiIHJlcGVhdENvdW50PSJpbmRlZmluaXRlIi8+Cjwvc3ZnPg==") no-repeat center right 10px';
        element.style.backgroundSize = '16px 16px';
    }
    
    // Remover spinner de carga
    function removeLoadingSpinner(element) {
        element.style.background = '';
    }
    
    // Autocompletar inteligente para campos comunes - DESACTIVADO
    function setupSmartAutocomplete() {
        // FUNCIÓN DESACTIVADA: El autocompletado automático del código OT ha sido deshabilitado
        // para evitar interferencia con la entrada manual del usuario
        
        const facturaInput = document.getElementById('factura');
        
        // CÓDIGO OT AUTOCOMPLETADO DESACTIVADO - El usuario puede escribir manualmente
        // const codigoInput = document.getElementById('ot');
        // if (codigoInput) {
        //     codigoInput.addEventListener('input', function() {
        //         // Formato automático para OT (ej: OT-2024-001)
        //         let value = this.value.replace(/[^0-9]/g, '');
        //         if (value.length >= 4) {
        //             const year = new Date().getFullYear();
        //             const formattedValue = `OT-${year}-${value.padStart(3, '0')}`;
        //             if (this.value !== formattedValue) {
        //                 this.value = formattedValue;
        //             }
        //         }
        //     });
        // }
        
        // AUTOCOMPLETADO DE FACTURAS TAMBIÉN DESACTIVADO
        // if (facturaInput) {
        //     facturaInput.addEventListener('input', function() {
        //         // Formato automático para factura (ej: F001-00001234)
        //         let value = this.value.replace(/[^0-9]/g, '');
        //         if (value.length >= 4) {
        //             const formattedValue = `F001-${value.padStart(8, '0')}`;
        //             if (this.value !== formattedValue && value.length <= 8) {
        //                 this.value = formattedValue;
        //             }
        //         }
        //     });
        // }
    }
    
    // Sincronización de fechas y horas
    function setupDateTimeSync() {
        const fechaInicio = document.getElementById('fecha_inicio');
        const fechaFin = document.getElementById('fecha_fin');
        const horaInicio = document.getElementById('hora_inicio');
        const horaFin = document.getElementById('hora_fin');
        
        if (fechaInicio && fechaFin) {
            fechaInicio.addEventListener('change', function() {
                if (!fechaFin.value && this.value) {
                    fechaFin.value = this.value;
                }
                if (fechaFin.value && this.value > fechaFin.value) {
                    showTemporaryAlert('La fecha de inicio no puede ser posterior a la fecha de fin');
                    this.style.borderColor = '#dc3545';
                    setTimeout(() => {
                        this.style.borderColor = '';
                    }, 3000);
                }
            });
            
            fechaFin.addEventListener('change', function() {
                if (fechaInicio.value && this.value < fechaInicio.value) {
                    showTemporaryAlert('La fecha de fin no puede ser anterior a la fecha de inicio');
                    this.style.borderColor = '#dc3545';
                    setTimeout(() => {
                        this.style.borderColor = '';
                    }, 3000);
                }
            });
        }
        
        if (horaInicio && horaFin) {
            horaInicio.addEventListener('change', function() {
                if (!horaFin.value && this.value) {
                    // Agregar 2 horas por defecto
                    const startTime = new Date(`2000-01-01 ${this.value}`);
                    startTime.setHours(startTime.getHours() + 2);
                    horaFin.value = startTime.toTimeString().slice(0, 5);
                }
            });
        }
    }
    
    // Mostrar alerta temporal
    function showTemporaryAlert(message) {
        const alert = document.createElement('div');
        alert.className = 'temporary-alert';
        alert.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            background: #dc3545;
            color: white;
            padding: 15px 20px;
            border-radius: 8px;
            z-index: 9999;
            box-shadow: 0 4px 20px rgba(0,0,0,0.15);
            animation: slideInRight 0.3s ease-out;
        `;
        alert.textContent = message;
        
        document.body.appendChild(alert);
        
        setTimeout(() => {
            alert.style.animation = 'slideOutRight 0.3s ease-in';
            setTimeout(() => {
                if (alert.parentNode) {
                    alert.parentNode.removeChild(alert);
                }
            }, 300);
        }, 3000);
    }
    
    // Contador de caracteres para textareas - DESHABILITADO
    function setupCharacterCounters() {
        /* FUNCIÓN COMENTADA - No necesaria
        const textareas = document.querySelectorAll('textarea');
        
        textareas.forEach(textarea => {
            const maxLength = textarea.getAttribute('maxlength') || 500;
            
            // Crear contador
            const counter = document.createElement('div');
            counter.className = 'character-counter';
            counter.style.cssText = `
                font-size: 0.8em;
                color: #6c757d;
                text-align: right;
                margin-top: 4px;
            `;
            
            // Insertar después del textarea
            textarea.parentNode.insertBefore(counter, textarea.nextSibling);
            
            // Función para actualizar contador
            function updateCounter() {
                const length = textarea.value.length;
                counter.textContent = `${length}/${maxLength} caracteres`;
                
                if (length > maxLength * 0.9) {
                    counter.style.color = '#dc3545';
                } else if (length > maxLength * 0.7) {
                    counter.style.color = '#ffc107';
                } else {
                    counter.style.color = '#6c757d';
                }
            }
            
            // Eventos
            textarea.addEventListener('input', updateCounter);
            updateCounter(); // Inicial
        });
        */
    }
    
    // CSS adicionales para animaciones
    const style = document.createElement('style');
    style.textContent = `
        @keyframes slideInRight {
            from { transform: translateX(100%); opacity: 0; }
            to { transform: translateX(0); opacity: 1; }
        }
        @keyframes slideOutRight {
            from { transform: translateX(0); opacity: 1; }
            to { transform: translateX(100%); opacity: 0; }
        }
        .character-counter {
            transition: color 0.3s ease;
        }
    `;
    document.head.appendChild(style);
    
    // Función para limpiar contadores de caracteres existentes
    function removeCharacterCounters() {
        const counters = document.querySelectorAll('.character-counter');
        counters.forEach(counter => {
            if (counter.parentNode) {
                counter.parentNode.removeChild(counter);
            }
        });
    }
    
    // Inicializar todas las funciones
    removeCharacterCounters(); // Limpiar contadores existentes
    setupLiveValidation();
    enhanceUbigeoSelects();
    setupSmartAutocomplete();
    setupDateTimeSync();
    // setupCharacterCounters(); // Comentado - no necesario
    
    console.log('✅ Formulario de mantenimiento mejorado cargado correctamente');
});