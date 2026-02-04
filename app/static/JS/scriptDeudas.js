// Script para manejar los modales de mensajes flash
document.addEventListener('DOMContentLoaded', function() {
    const successModal = document.getElementById('success-modal');
    const errorModal = document.getElementById('error-modal');
    
    if (successModal) {
        successModal.style.display = 'block';
        
        document.getElementById('accept-button-success').addEventListener('click', function() {
            successModal.style.display = 'none';
        });
        
        document.querySelector('#success-modal .close-button').addEventListener('click', function() {
            successModal.style.display = 'none';
        });
    }
    
    if (errorModal) {
        errorModal.style.display = 'block';
        
        document.getElementById('accept-button-error').addEventListener('click', function() {
            errorModal.style.display = 'none';
        });
        
        document.querySelector('#error-modal .close-button').addEventListener('click', function() {
            errorModal.style.display = 'none';
        });
    }

    // Script para agregar/eliminar deudas dinámicamente
    const isEditMode = document.getElementById('tipo') !== null; // Check if we're in edit mode
    
    if (!isEditMode) {
        let deudaIndex = 1;
        
        document.getElementById('agregar-deuda').addEventListener('click', function() {
            const container = document.getElementById('deudas-container');
            const newDeuda = document.createElement('div');
            newDeuda.className = 'deuda-item';
            newDeuda.setAttribute('data-deuda-index', deudaIndex);
            
            newDeuda.innerHTML = `
                <div class="deuda-header">
                    <h3>Deuda ${deudaIndex + 1}</h3>
                    <button type="button" class="btn-remove-deuda" onclick="eliminarDeuda(${deudaIndex})">
                        <i class="fas fa-trash-alt"></i> Eliminar
                    </button>
                </div>
                
                <div class="form-row">
                    <div class="form-group">
                        <label for="tractor_id_${deudaIndex}">Maquinaria (opcional)</label>
                        <select name="deudas[${deudaIndex}][tractor_id]" id="tractor_id_${deudaIndex}">
                            <option value="">-- Seleccione una Maquinaria (si aplica) --</option>
                        </select>
                    </div>
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label for="tipo_${deudaIndex}">
                            Tipo de Deuda <span class="required"></span>
                        </label>
                        <select name="deudas[${deudaIndex}][tipo]" id="tipo_${deudaIndex}" required>
                            <option value="">-- Seleccione Tipo --</option>
                            <option value="Capital Inicial">Capital Inicial</option>
                            <option value="Letra Extraordinaria">Letra Extraordinaria</option>
                            <option value="Letra">Letra</option>
                            <option value="Letra Refinanciada(Intereses)">Letra Refinanciada(Intereses)</option>
                            <option value="Mora">Mora</option>
                            <option value="Penalidades">Penalidades</option>
                            <option value="Otro">Otro</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label for="estado_deuda_${deudaIndex}">
                            Estado <span class="required"></span>
                        </label>
                        <select name="deudas[${deudaIndex}][estado_deuda]" id="estado_deuda_${deudaIndex}" required>
                            <option value="Pendiente" selected>Pendiente</option>
                            <option value="Refinanciado">Refinanciado</option>
                            <option value="Cancelado">Cancelado</option>
                        </select>
                    </div>
                </div>

                <div class="form-row">
                    <div class="form-group" id="grupo_numero_${deudaIndex}" style="display:none;">
                        <label for="numero_${deudaIndex}">Número</label>
                        <input type="text" name="deudas[${deudaIndex}][numero]" id="numero_${deudaIndex}" placeholder="Ej: 1 o A-01">
                    </div>
                    <div class="form-group" id="grupo_interes_${deudaIndex}" style="display:none;">
                        <label for="interes_${deudaIndex}">Interés (Referencia)</label>
                        <input type="number" step="0.01" min="0" name="deudas[${deudaIndex}][interes]" id="interes_${deudaIndex}" placeholder="Ej: 150.00">
                    </div>

                    <div class="form-group" id="grupo_letra_refinanciar_${deudaIndex}" style="display:none;">
                        <label for="letra_a_refinanciar_${deudaIndex}">Pendientes a Refinanciar</label>
                        <div id="letra_a_refinanciar_${deudaIndex}_list" class="refinanciar-list"></div>
                    </div>
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label for="moneda_${deudaIndex}">
                            Moneda <span class="required"></span>
                        </label>
                        <select name="deudas[${deudaIndex}][moneda]" id="moneda_${deudaIndex}" required>
                            <option value="">-- Seleccione Moneda --</option>
                            <option value="PEN" selected>PEN (Soles)</option>
                            <option value="USD">USD (Dólares)</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label for="monto_${deudaIndex}">
                            Monto <span class="required"></span>
                        </label>
                        <input type="number" 
                               name="deudas[${deudaIndex}][monto]" 
                               id="monto_${deudaIndex}" 
                               step="0.01" 
                               min="0" 
                               placeholder="Ej: 5000.00"
                               required>
                    </div>
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label for="fecha_vencimiento_${deudaIndex}">
                            Fecha de Vencimiento <span class="required"></span>
                        </label>
                        <input type="date" 
                               name="deudas[${deudaIndex}][fecha_vencimiento]" 
                               id="fecha_vencimiento_${deudaIndex}"
                               required>
                    </div>
                </div>
            `;
            
            container.appendChild(newDeuda);
            // agregar listeners de cambio y actualizar visibilidad inicial
            const currentIndex = deudaIndex;
            // Clonar opciones de tractor desde el primer selector si existe
            const firstTractorSelect = document.getElementById('tractor_id_0');
            const newTractorSelect = document.getElementById('tractor_id_' + currentIndex);
            if (firstTractorSelect && newTractorSelect) {
                // Copiar todas las opciones
                newTractorSelect.innerHTML = firstTractorSelect.innerHTML;
            }
            // Al cambiar el tractor, recargar letras si aplica
            if (newTractorSelect) {
                newTractorSelect.addEventListener('change', function(){
                    // Si el grupo de letra a refinanciar está visible, recargar
                    const grp = document.getElementById('grupo_letra_refinanciar_' + currentIndex);
                    if (grp && grp.style.display !== 'none') {
                        loadLetrasForDeuda(currentIndex);
                    }
                });
            }
            const tipoSelect = document.getElementById('tipo_' + currentIndex);
            if (tipoSelect) {
                tipoSelect.addEventListener('change', function(){
                    window.updateConditionalFields(currentIndex);
                });
                window.updateConditionalFields(currentIndex);
            }
            deudaIndex++;
        });
        
        window.eliminarDeuda = function(index) {
            const deudaItem = document.querySelector(`[data-deuda-index="${index}"]`);
            if (deudaItem) {
                deudaItem.remove();
            }
        };
    }

    // Función para mostrar/ocultar campos condicionales por tipo (definida globalmente)
    window.updateConditionalFields = function(index) {
        const tipo = document.getElementById(`tipo_${index}`);
        const grpNum = document.getElementById(`grupo_numero_${index}`);
        const grpInt = document.getElementById(`grupo_interes_${index}`);
        const grpLetra = document.getElementById(`grupo_letra_refinanciar_${index}`);
        if (!tipo || !grpNum || !grpInt || !grpLetra) return;
        const val = (tipo.value || '').toLowerCase().trim();
        const requiereNumero = ['cuota extraordinaria','letra','letra refinanciada(intereses)'];
        const requiereInteres = ['letra','letra refinanciada(intereses)'];
        const requiereLetraRefinanciar = ['letra refinanciada(intereses)'];
        grpNum.style.display = requiereNumero.includes(val) ? 'block' : 'none';
        grpInt.style.display = requiereInteres.includes(val) ? 'block' : 'none';
        grpLetra.style.display = requiereLetraRefinanciar.includes(val) ? 'block' : 'none';

        // Si se oculta el grupo, limpiar/inhabilitar checkboxes para que no se envíen valores antiguos.
        if (!requiereLetraRefinanciar.includes(val)) {
            const list = document.getElementById(`letra_a_refinanciar_${index}_list`);
            if (list) {
                list.querySelectorAll('input[type="checkbox"]').forEach(cb => {
                    cb.checked = false;
                    cb.disabled = true;
                });
                list.innerHTML = '';
            }
        }
        
        // Si se muestra el campo de letra a refinanciar, cargar las letras pendientes
        if (requiereLetraRefinanciar.includes(val)) {
            loadLetrasForDeuda(index);
        }
        
        // Agregar event listener para calcular monto automáticamente
        if (requiereLetraRefinanciar.includes(val)) {
            const interesInput = document.getElementById(`interes_${index}`);
            const montoInput = document.getElementById(`monto_${index}`);
            
            if (interesInput && montoInput) {
                interesInput.addEventListener('input', function() {
                    calcularMontoRefinanciado(index);
                });
            }
        }
    };

    // Inicializar para el primer item (índice 0) si existe
    if (!isEditMode) {
        const tipo0 = document.getElementById('tipo_0');
        if (tipo0) {
            tipo0.addEventListener('change', function(){ window.updateConditionalFields(0); });
            window.updateConditionalFields(0);
            
            // Agregar event listeners para cálculo automático en índice 0
            const interes0 = document.getElementById('interes_0');
            
            if (interes0) {
                interes0.addEventListener('input', function() {
                    calcularMontoRefinanciado(0);
                });
            }
        }
    } else {
        // Edición: controlar visibilidad según selección actual
        function updateConditionalFieldsEdit() {
            const tipo = document.getElementById('tipo');
            const grpNum = document.getElementById('grupo_numero_edit');
            const grpInt = document.getElementById('grupo_interes_edit');
            const grpLetra = document.getElementById('grupo_letra_refinanciar_edit');
            if (!tipo || !grpNum || !grpInt || !grpLetra) return;
            const val = (tipo.value || '').toLowerCase().trim();
            const requiereNumero = ['cuota extraordinaria','letra','letra refinanciada(intereses)'];
            const requiereInteres = ['letra','letra refinanciada(intereses)'];
            const requiereLetraRefinanciar = ['letra refinanciada(intereses)'];
            grpNum.style.display = requiereNumero.includes(val) ? 'block' : 'none';
            grpInt.style.display = requiereInteres.includes(val) ? 'block' : 'none';
            grpLetra.style.display = requiereLetraRefinanciar.includes(val) ? 'block' : 'none';

            // Si se oculta el grupo, limpiar/inhabilitar checks
            if (!requiereLetraRefinanciar.includes(val)) {
                const list = document.getElementById('letra_a_refinanciar_edit_list');
                if (list) {
                    list.querySelectorAll('input[type="checkbox"]').forEach(cb => {
                        cb.checked = false;
                        cb.disabled = true;
                    });
                }
            }
            
            // Si se muestra el campo de letra a refinanciar, cargar las letras pendientes para edit
            if (requiereLetraRefinanciar.includes(val)) {
                loadLetrasForEdit();
                
                // Agregar event listeners para el cálculo automático en modo edición
                const interesInput = document.getElementById('interes');
                const montoInput = document.getElementById('monto');
                
                if (interesInput && montoInput) {
                    interesInput.addEventListener('input', function() {
                        calcularMontoRefinanciadoEdit();
                    });
                }
            }
        }
        const tipoEdit = document.getElementById('tipo');
        if (tipoEdit) {
            tipoEdit.addEventListener('change', updateConditionalFieldsEdit);
            updateConditionalFieldsEdit();
        }
    }
    
    // Function to load letters for a specific debt index
    function loadLetrasForDeuda(index) {
        const listEl = document.getElementById(`letra_a_refinanciar_${index}_list`);
        if (!listEl) return;

        // La refinanciación se hace contra deudas del contrato (incluye deudas sin maquinaria)
        const contratoSelect = document.getElementById('contrato_id');
        let contratoId = contratoSelect ? contratoSelect.value : '';
        if (!contratoId) {
            // fallback cuando el select esté deshabilitado pero haya hidden input
            const hiddenContrato = document.querySelector('input[name="contrato_id"]');
            contratoId = hiddenContrato ? hiddenContrato.value : '';
        }
        if (!contratoId) return;
        
        // Build URL manually to avoid template rendering issues
        const apiUrl = '/tractores/deudas/api/deudas-pendientes-por-contrato/' + contratoId;
        
        fetch(apiUrl)
            .then(response => response.json())
            .then(items => {
                const selectedValues = Array.from(listEl.querySelectorAll('input[type="checkbox"]:checked')).map(cb => cb.value);
                listEl.innerHTML = '';
                if (!items || !items.length) {
                    const empty = document.createElement('div');
                    empty.style.padding = '8px 10px';
                    empty.style.color = '#6c757d';
                    empty.textContent = 'No hay pendientes para refinanciar.';
                    listEl.appendChild(empty);
                    return;
                }

                (items || []).forEach(item => {
                    const numero = item.numero ? String(item.numero) : '';
                    const monto = Number(item.monto || 0);
                    const moneda = item.moneda ? String(item.moneda) : '';
                    const text = `#${item.id} - ${item.tipo}${numero ? ' ' + numero : ''} (${monto.toFixed(2)} ${moneda}) - ${item.estado}`;
                    const value = `DEUDA-${item.id}(${monto.toFixed(2)})`;

                    const label = document.createElement('label');
                    label.className = 'refinanciar-item';

                    const cb = document.createElement('input');
                    cb.type = 'checkbox';
                    cb.name = `deudas[${index}][letra_a_refinanciar]`;
                    cb.value = value;
                    cb.disabled = false;
                    if (selectedValues.includes(value)) cb.checked = true;
                    cb.addEventListener('change', function() {
                        calcularMontoRefinanciado(index);
                    });

                    const span = document.createElement('span');
                    span.textContent = text;

                    label.appendChild(cb);
                    label.appendChild(span);
                    listEl.appendChild(label);
                });

                calcularMontoRefinanciado(index);
            })
            .catch(error => console.error('Error loading letters:', error));
    }
    
    // Function to load letters for edit mode
    function loadLetrasForEdit() {
        const listEl = document.getElementById('letra_a_refinanciar_edit_list');
        if (!listEl) return;

        const contratoSelect = document.getElementById('contrato_id');
        let contratoId = contratoSelect ? contratoSelect.value : '';
        if (!contratoId) {
            const hiddenContrato = document.querySelector('input[name="contrato_id"]');
            contratoId = hiddenContrato ? hiddenContrato.value : '';
        }
        if (!contratoId) return;
        
        // Build URL manually to avoid template rendering issues
        const apiUrl = '/tractores/deudas/api/deudas-pendientes-por-contrato/' + contratoId;
        
        fetch(apiUrl)
            .then(response => response.json())
            .then(items => {
                const selectedValues = Array.from(listEl.querySelectorAll('input[type="checkbox"]:checked')).map(cb => cb.value);
                listEl.innerHTML = '';
                if (!items || !items.length) {
                    const empty = document.createElement('div');
                    empty.style.padding = '8px 10px';
                    empty.style.color = '#6c757d';
                    empty.textContent = 'No hay pendientes para refinanciar.';
                    listEl.appendChild(empty);
                    return;
                }

                (items || []).forEach(item => {
                    const numero = item.numero ? String(item.numero) : '';
                    const monto = Number(item.monto || 0);
                    const moneda = item.moneda ? String(item.moneda) : '';
                    const text = `#${item.id} - ${item.tipo}${numero ? ' ' + numero : ''} (${monto.toFixed(2)} ${moneda}) - ${item.estado}`;
                    const value = `DEUDA-${item.id}(${monto.toFixed(2)})`;

                    const label = document.createElement('label');
                    label.className = 'refinanciar-item';

                    const cb = document.createElement('input');
                    cb.type = 'checkbox';
                    cb.name = 'letra_a_refinanciar';
                    cb.value = value;
                    cb.disabled = false;
                    if (selectedValues.includes(value)) cb.checked = true;
                    cb.addEventListener('change', function() {
                        calcularMontoRefinanciadoEdit();
                    });

                    const span = document.createElement('span');
                    span.textContent = text;

                    label.appendChild(cb);
                    label.appendChild(span);
                    listEl.appendChild(label);
                });

                calcularMontoRefinanciadoEdit();
            })
            .catch(error => console.error('Error loading letters:', error));
    }
    
    // Function to calculate refinanced amount for new debt
    function calcularMontoRefinanciado(index) {
        const listEl = document.getElementById(`letra_a_refinanciar_${index}_list`);
        const montoInput = document.getElementById(`monto_${index}`);
        
        if (!listEl || !montoInput) return;

        const selected = Array.from(listEl.querySelectorAll('input[type="checkbox"]:checked')).map(cb => cb.value).filter(v => v);

        if (selected.length) {
            let suma = 0;
            selected.forEach(val => {
                const match = val.match(/\(([\d.]+)\)$/);
                if (match) suma += (parseFloat(match[1]) || 0);
            });
            // El interés es un dato de referencia y no se aplica a montos.
            montoInput.value = suma.toFixed(2);
        }
    }
    
    // Function to calculate refinanced amount for edit mode
    function calcularMontoRefinanciadoEdit() {
        const listEl = document.getElementById('letra_a_refinanciar_edit_list');
        const montoInput = document.getElementById('monto');
        
        if (!listEl || !montoInput) return;

        const selected = Array.from(listEl.querySelectorAll('input[type="checkbox"]:checked')).map(cb => cb.value).filter(v => v);

        if (selected.length) {
            let suma = 0;
            selected.forEach(val => {
                const match = val.match(/\(([\d.]+)\)$/);
                if (match) suma += (parseFloat(match[1]) || 0);
            });
            // El interés es un dato de referencia y no se aplica a montos.
            montoInput.value = suma.toFixed(2);
        }
    }
    
    // Add event listener for tractor changes
    // Agregar listener para el tractor del primer item
    const firstTractorSelect = document.getElementById('tractor_id_0');
    if (firstTractorSelect) {
        firstTractorSelect.addEventListener('change', function(){
            const grp = document.getElementById('grupo_letra_refinanciar_0');
            if (grp && grp.style.display !== 'none') {
                loadLetrasForDeuda(0);
            }
        });
    }

    // ------------------------------------------------------------
    // Cargar tractores por contrato (Nueva Deuda)
    // ------------------------------------------------------------
    const contratoSelect = document.getElementById('contrato_id');

    function getTractorSelects() {
        // Solo modo "nuevo" tiene tractor_id_{index}
        return Array.from(document.querySelectorAll('select[id^="tractor_id_"]'));
    }

    function clearLetraSelects() {
        // Limpia listas de pendientes a refinanciar para evitar inconsistencias al cambiar contrato
        document.querySelectorAll('div[id^="letra_a_refinanciar_"][id$="_list"]').forEach(list => {
            list.innerHTML = '';
        });
    }

    async function loadTractoresByContrato(contratoId) {
        const tractorSelects = getTractorSelects();
        if (!tractorSelects.length) return;

        // Reset inmediato
        tractorSelects.forEach(sel => {
            sel.innerHTML = '<option value="">-- Seleccione una Maquinaria (si aplica) --</option>';
        });
        clearLetraSelects();

        if (!contratoId) return;

        const apiUrl = '/tractores/deudas/api/tractores-por-contrato/' + contratoId;

        try {
            const response = await fetch(apiUrl);
            if (!response.ok) {
                console.error('Error loading tractors:', response.status, response.statusText);
                return;
            }

            const tractores = await response.json();
            const optionsHtml = (tractores || []).map(t => {
                const serie = t.serie || '';
                const marca = t.marca || '';
                const modelo = t.modelo || '';
                const label = `${serie} - ${marca} ${modelo}`.trim();
                return `<option value="${t.id}">${label}</option>`;
            }).join('');

            tractorSelects.forEach(sel => {
                sel.innerHTML = '<option value="">-- Seleccione una Maquinaria (si aplica) --</option>' + optionsHtml;
            });
        } catch (error) {
            console.error('Error loading tractors:', error);
        }
    }

    if (contratoSelect && !isEditMode) {
        contratoSelect.addEventListener('change', function() {
            loadTractoresByContrato(this.value);
        });

        // Si ya viene seleccionado (ej: volver con errores), intentar cargar
        if (contratoSelect.value) {
            // Solo si el primer selector no tiene opciones reales
            const sel0 = document.getElementById('tractor_id_0');
            if (sel0 && sel0.options && sel0.options.length <= 1) {
                loadTractoresByContrato(contratoSelect.value);
            }
        }
    }
});