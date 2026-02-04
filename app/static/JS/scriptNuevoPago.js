// Script para el formulario de nuevo pago

document.addEventListener('DOMContentLoaded', function() {
    const monedaSelect = document.getElementById('moneda');
    const deudaMoneda = document.querySelector('[data-deuda-moneda]') ? 
                        document.querySelector('[data-deuda-moneda]').getAttribute('data-deuda-moneda') : 
                        'PEN'; // Default fallback
    const montoInput = document.getElementById('monto');
    const tipoCambioInput = document.getElementById('tipo_cambio');
    const conversionInfo = document.getElementById('conversion-info');
    const conversionText = document.getElementById('conversion-text');
    const saldoPendiente = parseFloat(document.querySelector('[data-saldo-pendiente]') ? 
                                     document.querySelector('[data-saldo-pendiente]').getAttribute('data-saldo-pendiente') : 
                                     '0');
    const esEdicion = document.querySelector('[data-es-edicion]') ? 
                     document.querySelector('[data-es-edicion]').getAttribute('data-es-edicion') === 'true' : 
                     false;

    // Descuento
    const aplicarDescuentoCheckbox = document.getElementById('aplicar_descuento');
    const descuentoFields = document.getElementById('descuento_fields');
    const descuentoMontoInput = document.getElementById('descuento_monto');
    const descuentoMotivoSelect = document.getElementById('descuento_motivo');

    function actualizarCamposDescuento() {
        if (!aplicarDescuentoCheckbox || !descuentoFields || !descuentoMontoInput || !descuentoMotivoSelect) return;
        const activo = aplicarDescuentoCheckbox.checked;
        // `descuento_fields` usa la clase `.form-row` (display:grid). Si lo mostramos como flex, se desordena el layout.
        descuentoFields.style.display = activo ? 'grid' : 'none';
        descuentoMontoInput.required = activo;
        descuentoMotivoSelect.required = activo;
        if (!activo) {
            descuentoMontoInput.value = '';
            descuentoMotivoSelect.value = '';
        }
    }
    
    function actualizarTipoCambio() {
        const monedaPago = monedaSelect.value;
        const requiereConversion = monedaPago !== deudaMoneda;
        
        if (requiereConversion) {
            tipoCambioInput.required = true;
            tipoCambioInput.parentElement.style.display = 'block';
            conversionInfo.style.display = 'block';
            
            // Mostrar ayuda según la conversión
            if (monedaPago === 'PEN' && deudaMoneda === 'USD') {
                tipoCambioInput.placeholder = 'Ej: 3.7500 (PEN por cada USD)';
            } else if (monedaPago === 'USD' && deudaMoneda === 'PEN') {
                tipoCambioInput.placeholder = 'Ej: 3.7500 (PEN por cada USD)';
            }
        } else {
            tipoCambioInput.required = false;
            tipoCambioInput.value = '';
            tipoCambioInput.parentElement.style.display = 'none';
            conversionInfo.style.display = 'none';
        }
        
        actualizarConversion();
    }
    
    function actualizarConversion() {
        const monto = parseFloat(montoInput.value);
        const tipoCambio = parseFloat(tipoCambioInput.value);
        const monedaPago = monedaSelect.value;
        
        if (monto && tipoCambio && monedaPago !== deudaMoneda) {
            let montoConvertido;
            let descripcion;
            
            if (monedaPago === 'PEN' && deudaMoneda === 'USD') {
                // Pagar deuda USD con PEN
                montoConvertido = monto / tipoCambio;
                descripcion = `${monto.toFixed(2)} PEN ÷ ${tipoCambio} = ${montoConvertido.toFixed(2)} USD`;
            } else if (monedaPago === 'USD' && deudaMoneda === 'PEN') {
                // Pagar deuda PEN con USD
                montoConvertido = monto * tipoCambio;
                descripcion = `${monto.toFixed(2)} USD × ${tipoCambio} = ${montoConvertido.toFixed(2)} PEN`;
            }
            
            conversionText.textContent = descripcion;
            
            // Validar que no exceda el saldo pendiente
            if (montoConvertido > saldoPendiente) {
                conversionText.style.background = '#fff3cd';
                conversionText.style.color = '#856404';
                conversionText.innerHTML = descripcion + '<br><small>⚠️ Excede el saldo pendiente (se registrará como sobrepago)</small>';
            } else {
                conversionText.style.background = '#e8f5e8';
                conversionText.style.color = '#2e7d2e';
            }
        }
    }
    
    // Event listeners
    monedaSelect.addEventListener('change', actualizarTipoCambio);
    montoInput.addEventListener('input', actualizarConversion);
    tipoCambioInput.addEventListener('input', actualizarConversion);

    if (aplicarDescuentoCheckbox) {
        aplicarDescuentoCheckbox.addEventListener('change', actualizarCamposDescuento);
    }
    
    // Inicializar
    actualizarTipoCambio();
    actualizarCamposDescuento();
    
    // Validar antes del envío
    document.getElementById('payment-form').addEventListener('submit', function(e) {
        const monto = parseFloat(montoInput.value);
        const monedaPago = monedaSelect.value;
        const tipoCambio = parseFloat(tipoCambioInput.value);
        const descuentoActivo = (aplicarDescuentoCheckbox && aplicarDescuentoCheckbox.checked);
        const descuentoMonto = descuentoActivo ? (parseFloat(descuentoMontoInput ? descuentoMontoInput.value : '0') || 0) : 0;
        
        if (monto <= 0) {
            e.preventDefault();
            alert('El monto debe ser mayor a 0.');
            montoInput.focus();
            return;
        }

        // Validación descuento
        if (aplicarDescuentoCheckbox && aplicarDescuentoCheckbox.checked) {
            const descMonto = parseFloat(descuentoMontoInput ? descuentoMontoInput.value : '0');
            const descMotivo = (descuentoMotivoSelect ? descuentoMotivoSelect.value : '').trim();
            if (!descMonto || descMonto <= 0) {
                e.preventDefault();
                alert('Debe ingresar un monto de descuento válido.');
                if (descuentoMontoInput) descuentoMontoInput.focus();
                return;
            }
            if (!descMotivo) {
                e.preventDefault();
                alert('Debe seleccionar un motivo de descuento.');
                if (descuentoMotivoSelect) descuentoMotivoSelect.focus();
                return;
            }
        }
        
        // Validar tipo de cambio si es necesario
        if (monedaPago !== deudaMoneda) {
            if (!tipoCambio || tipoCambio <= 0) {
                e.preventDefault();
                alert('Debe ingresar un tipo de cambio válido para la conversión.');
                tipoCambioInput.focus();
                return;
            }
            
            // Calcular y validar monto convertido
            let montoConvertido;
            if (monedaPago === 'PEN' && deudaMoneda === 'USD') {
                montoConvertido = monto / tipoCambio;
            } else if (monedaPago === 'USD' && deudaMoneda === 'PEN') {
                montoConvertido = monto * tipoCambio;
            }
            
            // Mostrar advertencia si excede saldo, pero permitir continuar (solo para nuevos pagos)
            const aplicado = montoConvertido + descuentoMonto;
            if (!esEdicion && aplicado > saldoPendiente) {
                const confirmar = confirm(`El monto aplicado (${aplicado.toFixed(2)} ${deudaMoneda}) excede el saldo pendiente (${saldoPendiente.toFixed(2)} ${deudaMoneda}). ¿Desea continuar y registrar como sobrepago?`);
                if (!confirmar) {
                    e.preventDefault();
                    montoInput.focus();
                    return;
                }
            }
        } else {
            // Mostrar advertencia si excede saldo, pero permitir continuar (solo para nuevos pagos)
            const aplicado = monto + descuentoMonto;
            if (!esEdicion && aplicado > saldoPendiente) {
                const confirmar = confirm(`El monto aplicado (${aplicado.toFixed(2)} ${deudaMoneda}) excede el saldo pendiente (${saldoPendiente.toFixed(2)} ${deudaMoneda}). ¿Desea continuar y registrar como sobrepago?`);
                if (!confirmar) {
                    e.preventDefault();
                    montoInput.focus();
                    return;
                }
            }
        }
    });
    
    // Auto-completar monto con el saldo pendiente si está vacío y no hay conversión (solo para nuevos pagos)
    if (!esEdicion) {
        montoInput.addEventListener('focus', function() {
            if (!this.value && saldoPendiente > 0 && monedaSelect.value === deudaMoneda) {
                this.value = saldoPendiente.toFixed(2);
            }
        });
    }
});