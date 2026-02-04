// Variable global para obtener la URL base de tu aplicación Flask
const API_BASE_URL = window.location.origin;

// -----------------------------------------------------------
// 🚨 Variable y Función para Debounce (Control de Tasa de Llamadas) 🚨
// -----------------------------------------------------------
let autocompleteTimeout; // Variable para almacenar el temporizador
let propietarioNombreTimeout;
let propietarioNombreSuggestions = [];

function handleDniRucInput() {
    const dniRucInput = document.getElementById('dni-ruc');
    const dniRuc = dniRucInput.value.trim();
    
    // Opcional: Condición para solo buscar si tiene longitud mínima (ej: DNI=8)
    if (dniRuc.length > 0 && dniRuc.length < 8) { 
        return; // Esperar a que el usuario escriba más
    }

    clearTimeout(autocompleteTimeout); // Limpia el temporizador anterior
    
    // Establece un nuevo temporizador. La búsqueda se hará 500ms después 
    // de que el usuario deje de teclear.
    autocompleteTimeout = setTimeout(() => {
        autocompletarPropietario();
    }, 500); // 500 milisegundos de retardo (ajustable)
}


// -----------------------------------------------------------
// Función auxiliar para buscar el ID de un <option> por su texto (nombre) 
// -----------------------------------------------------------
function findSelectOptionValueByName(selectElement, name) {
    if (!selectElement || !name) return null;
    const cleanName = name.trim().toLowerCase();
    
    for (let i = 0; i < selectElement.options.length; i++) {
        const option = selectElement.options[i];
        if (option.textContent.trim().toLowerCase() === cleanName) {
            return option.value;
        }
    }
    return null;
}

// -----------------------------------------------------------
// Función de validación y visualización
// -----------------------------------------------------------
function togglePropietarioForm() {
        // NUEVO: Mostrar/ocultar Nro. Factura y Tipo de Venta si estado = vendido
        const nroFacturaGroup = document.getElementById('nro-factura-group');
        const tipoVentaGroup = document.getElementById('tipo-venta-group');
    const fechaVentaGroup = document.getElementById('fecha-venta-group');
    const fechaVentaField = document.getElementById('fecha-venta');

    const estadoSelect = document.getElementById('estado');
    const propietarioSection = document.getElementById('propietario-section');
    
    // Grupos de Ubicación/Sucursal
    const sucursalGroup = document.getElementById('sucursal-group');
    const ubicacionGroup = document.getElementById('ubicacionA-group');
    const ubicacionGroupB = document.getElementById('ubicacionB-group');
    const sucursalField = document.getElementById('sucursal_id');
    const ubicacionField = document.getElementById('ubicacionA');

    // Grupo Estado de Pago
    const estadoP = document.getElementById('estadoP-fields-group');
    const estadoPField = document.getElementById('estadoP');

    // Grupos GTA
    const gtaGroup = document.getElementById('gta-fields-group');
    const gtaHorasField = document.getElementById('gta-horas');
    const gtaVctoField = document.getElementById('gta-vcto');
    
    // Elementos de Fecha de Salida
    const fechaSalidaGroup = document.getElementById('fecha-salida-group');
    const fechaSalidaField = document.getElementById('fecha-salida');

    // Elementos de Fecha de llegada
    const fechallegadaGroup = document.getElementById('fecha-llegada-group');
    const fechallegadaField = document.getElementById('fecha-llegada');

    if (estadoSelect) {
        const estado = estadoSelect.value;
        const isVendido = (estado === 'Vendido');
        const isAlquilado = (estado === 'Alquilado');
        const isTransito = (estado === 'Tránsito');
        const isVendidoAlquilado = (isVendido || isAlquilado);
        const isStock = (estado === 'Stock');

        // Mostrar/ocultar Nro. Factura y Tipo de Venta si estado = vendido
        if (nroFacturaGroup && tipoVentaGroup) {
            if (isVendido) {
                nroFacturaGroup.style.display = 'block';
                tipoVentaGroup.style.display = 'block';
            } else {
                nroFacturaGroup.style.display = 'none';
                tipoVentaGroup.style.display = 'none';
            }
        }

        // Mostrar/ocultar Fecha de Venta si estado = vendido o alquilado
        if (fechaVentaGroup && fechaVentaField) {
            if (isVendidoAlquilado) {
                fechaVentaGroup.style.display = 'block';
            } else {
                fechaVentaGroup.style.display = 'none';
                if (fechaVentaField.value && !isVendidoAlquilado) {
                    fechaVentaField.value = '';
                }
            }
        }
        
        // -----------------------------------------------------
        // 🚨 CAMBIO CLAVE AQUÍ: LÓGICA DE FECHA DE SALIDA 🚨
        // -----------------------------------------------------
        if (fechaSalidaGroup && fechaSalidaField && fechallegadaGroup && fechallegadaField) {
            if (isTransito) {
                fechaSalidaGroup.style.display = 'block';
                fechallegadaGroup.style.display = 'block';
                // Puedes decidir si este campo es 'required' o no
                // fechaSalidaField.setAttribute('required', 'required'); 
            } else {
                fechaSalidaGroup.style.display = 'none';
                fechaSalidaField.removeAttribute('required');
                fechallegadaGroup.style.display = 'none';
                fechallegadaField.removeAttribute('required');
                // SOLO BORRAR EL VALOR SI ES UNA LLAMADA QUE NO VIENE DE UN CAMBIO DE ESTADO
                // Para evitar borrar datos existentes en carga/error POST, usamos un flag o 
                // simplemente borramos si *no es* Tránsito. Si ya tenía valor (por edición/error), 
                // el servidor lo inyectó en el HTML y se mostrará hasta el próximo cambio de estado.
                // Lo borramos solo si el estado es OTRO.
                if (fechaSalidaField.value && fechallegadaField.value &&!isTransito) {
                    fechaSalidaField.value = ''; 
                    fechallegadaField.value = '';
                }
            }
        }


        // -----------------------------------------------------

        // 1. Lógica de Visibilidad y Requisito (GTA Fields - Solo Vendido)
        // ------------------------------------------------------------------
        if (gtaGroup && gtaHorasField && gtaVctoField && estadoP) {
            if (isVendido) {
                gtaGroup.style.display = 'block';
                estadoP.style.display = 'block';
                estadoPField.setAttribute('required', 'required');
                gtaHorasField.setAttribute('required', 'required');
                gtaVctoField.setAttribute('required', 'required');
            } else {
                gtaGroup.style.display = 'none';
                estadoP.style.display = 'none';
                estadoPField.removeAttribute('required');
                gtaHorasField.removeAttribute('required');
                gtaVctoField.removeAttribute('required');
                estadoPField.value = '';
                gtaHorasField.value = '';
                gtaVctoField.value = '';
            }
        }
    


        // 2. Lógica de Visibilidad y Requisito (Sucursal y UbicaciónA)
        // ----------------------------------------------------------

        if (isStock) {
            // STOCK -> SÓLO Sucursal
            sucursalGroup.style.display = 'block';
            sucursalField.setAttribute('required', 'required');

            // Ocultar UbicaciónA
            ubicacionGroup.style.display = 'none';
            ubicacionGroupB.style.display = 'none';
            ubicacionField.removeAttribute('required');
            ubicacionField.value = ''; 

        } else if (isVendidoAlquilado) {
            // VENDIDO / ALQUILADO -> SÓLO UbicaciónA
            ubicacionGroup.style.display = 'block';
            ubicacionGroupB.style.display = 'block';
            ubicacionField.setAttribute('required', 'required');
            
            // Ocultar Sucursal
            sucursalGroup.style.display = 'none';
            sucursalField.removeAttribute('required');
            sucursalField.value = ''; 
            
        } else if (isTransito) {
            // TRÁNSITO -> SOLO FECHA SALIDA (OCULTAMOS SUCURSAL Y UBICACION)
            
            // Ocultar Sucursal
            sucursalGroup.style.display = 'none';
            sucursalField.removeAttribute('required');
            sucursalField.value = ''; // Limpiar valor
            
            // Ocultar UbicaciónA
            ubicacionGroup.style.display = 'none';
            ubicacionGroupB.style.display = 'none';
            ubicacionField.removeAttribute('required');
            ubicacionField.value = ''; // Limpiar valor
            
        } else {
            // NO SELECCIONADO / Otro estado -> Ocultar todos
            sucursalGroup.style.display = 'none';
            sucursalField.removeAttribute('required');
            sucursalField.value = '';
            
            ubicacionGroup.style.display = 'none';
            ubicacionGroupB.style.display = 'none';
            ubicacionField.removeAttribute('required');
            ubicacionField.value = '';
        }

        // 3. Lógica de Visibilidad y Requisito (Sección Propietario - MANTENIDA POR REQUERIMIENTO)
        // ----------------------------------------------------------------------------------------
        
        // Bloque de Propietario mantenido exactamente como lo solicitaste:
        if (propietarioSection) {
            const requiredFields = propietarioSection.querySelectorAll('input, select');
            if (isVendidoAlquilado) {
                propietarioSection.style.visibility = 'visible';
                propietarioSection.style.display = 'block';
                requiredFields.forEach(field => {
                    const id = field.id || '';
                    // No exigir correo ni dirección del propietario
                    if (id !== 'email' && id !== 'direccion') {
                        field.setAttribute('required', 'required');
                    } else {
                        field.removeAttribute('required');
                    }
                });
                // Llama a la función de autocompletado solo si hay DNI/RUC presente
                const dniRucInput = document.getElementById('dni-ruc');
                const dniRucValue = dniRucInput ? (dniRucInput.value || '').trim() : '';
                if (dniRucInput && dniRucValue && dniRucValue.toLowerCase() !== 'none') {
                    autocompletarPropietario();
                }
            } else {
                // Ocultar sin reservar espacio (los botones suben);
                // cuando se muestre nuevamente, el flujo empuja los botones hacia abajo.
                propietarioSection.style.visibility = 'hidden';
                propietarioSection.style.display = 'none';
                requiredFields.forEach(field => { field.removeAttribute('required'); });
            }
        }
    }
}

// -----------------------------------------------------------
// Funciones para Autocompletado (Mantiene la función base)
// -----------------------------------------------------------

// Función auxiliar para limpiar los campos del propietario, manteniendo el RUC/DNI
function limpiarCamposPropietario(dniRucInput) {
    // 🚨 CORRECCIÓN GTA: Se eliminan 'gta-horas' y 'gta-vcto' de la limpieza.
    // Solo limpiar campos que pertenecen al Propietario.
    const fieldsToClear = ['nombre-propietario', 'nombre-contacto', 'contacto', 'direccion'];
    fieldsToClear.forEach(id => {
        const element = document.getElementById(id);
        if (element && element.id !== 'dni-ruc') element.value = '';
    });
    
    // Limpiar Ubigeo (solo los selects)
    const deptoSelect = document.getElementById('departamento');
    const provSelect = document.getElementById('provincia');
    const distSelect = document.getElementById('distrito');
    
    if (deptoSelect) deptoSelect.value = ''; 
    if (provSelect) provSelect.innerHTML = '<option value="" disabled selected hidden>-- Seleccionar Provincia --</option>';
    if (distSelect) distSelect.innerHTML = '<option value="" disabled selected hidden>-- Seleccionar Distrito --</option>';

    // Limpiar los inputs ocultos de nombres de Ubigeo
    document.getElementById('departamento_name').value = '';
    document.getElementById('provincia_name').value = '';
    document.getElementById('distrito_name').value = '';
}


async function autocompletarPropietario() {
    const dniRucInput = document.getElementById('dni-ruc');
    const estadoSelect = document.getElementById('estado'); 
    
    if (!dniRucInput || !estadoSelect) return;

    let dniRuc = (dniRucInput.value || '').trim();
    if (dniRuc.toLowerCase() === 'none') {
        dniRuc = '';
    }
    const estado = estadoSelect.value.toLowerCase();
    const esEstadoConPropietario = ['vendido', 'alquilado'].includes(estado);

    // Si el estado no requiere propietario, limpiar.
    if (!esEstadoConPropietario) {
        limpiarCamposPropietario(dniRucInput);
        return;
    }

    // Si el estado sí requiere pero no hay DNI/RUC, mantener los datos existentes.
    if (dniRuc === '') {
        return;
    }

    limpiarCamposPropietario(dniRucInput); // Limpiamos campos antes de la búsqueda
    
    try {
        const response = await fetch(`${API_BASE_URL}/api/propietario/${dniRuc}`);
        
        if (response.ok) {
            const data = await response.json();
            
            // 1. Llenar campos de texto y fecha
            document.getElementById('nombre-propietario').value = data.nombre || '';
            document.getElementById('nombre-contacto').value = data.nombre_contacto || '';
            document.getElementById('contacto').value = data.contacto || '';
            document.getElementById('direccion').value = data.direccion || '';
            
            // 🚨 CORRECCIÓN GTA: Se eliminan las siguientes líneas. GTA Horas y Vcto ya no están en la respuesta
            // del Propietario. Ahora se cargan directamente desde los datos del Tractor en la edición.
            // document.getElementById('gta-horas').value = data.gta_horas || '';
            // document.getElementById('gta-vcto').value = data.gta_vcto || ''; // Fecha ya en formato 'YYYY-MM-DD'

            // 2. Llenar Ubigeo (usando nombres para buscar IDs)
            const deptoSelect = document.getElementById('departamento');
            
            if (deptoSelect) {
                // A. Buscar ID de Departamento por Nombre
                const deptoId = findSelectOptionValueByName(deptoSelect, data.departamento_nombre);
                
                if (deptoId) {
                    deptoSelect.value = deptoId; // Seleccionar el Departamento
                    
                    // Actualizar el input oculto de departamento_name
                    document.getElementById('departamento_name').value = data.departamento_nombre || '';

                    // B. Almacenamos los nombres como atributos de datos para que cargarProvincias los use
                    document.getElementById('provincia').setAttribute('data-autocomplete-name', data.provincia_nombre || '');
                    document.getElementById('distrito').setAttribute('data-autocomplete-name', data.distrito_nombre || '');
                    
                    // C. Disparamos la carga de provincias, que luego disparará distritos
                    cargarProvincias(deptoId); 
                }
            }
            
        } else if (response.status === 404) {
            console.log("Propietario nuevo. Llenado manual.");
        }
    } catch (error) {
        console.error("Error al buscar el propietario:", error);
    }
}


function actualizarDatalistPropietarios(lista) {
    const datalist = document.getElementById('propietario-suggestions');
    if (!datalist) return;
    datalist.innerHTML = '';
    (lista || []).forEach(item => {
        if (!item || !item.nombre) return;
        const option = document.createElement('option');
        option.value = item.nombre;
        datalist.appendChild(option);
    });
}


async function buscarPropietariosPorNombre(term, url) {
    if (!url) return;
    try {
        const response = await fetch(`${url}?q=${encodeURIComponent(term)}`);
        if (!response.ok) {
            throw new Error('Error al buscar propietarios');
        }
        const data = await response.json();
        propietarioNombreSuggestions = Array.isArray(data) ? data : [];
        actualizarDatalistPropietarios(propietarioNombreSuggestions);
    } catch (error) {
        console.error('No se pudo obtener propietarios por nombre:', error);
        propietarioNombreSuggestions = [];
        actualizarDatalistPropietarios([]);
    }
}


function rellenarPropietarioDesdeNombre(nombre) {
    if (!nombre) return;
    const match = propietarioNombreSuggestions.find(item => item.nombre && item.nombre.toLowerCase() === nombre.toLowerCase());
    if (!match) return;

    const dniInput = document.getElementById('dni-ruc');
    if (match.dni_ruc && dniInput) {
        dniInput.value = match.dni_ruc;
        autocompletarPropietario();
        return;
    }

    const nombreInput = document.getElementById('nombre-propietario');
    if (nombreInput) nombreInput.value = match.nombre || '';
    const contactoInput = document.getElementById('contacto');
    if (contactoInput) contactoInput.value = match.contacto || '';
    const nombreContactoInput = document.getElementById('nombre-contacto');
    if (nombreContactoInput) nombreContactoInput.value = match.nombre_contacto || '';
    const emailInput = document.getElementById('email');
    if (emailInput) emailInput.value = match.email || '';
    const direccionInput = document.getElementById('direccion');
    if (direccionInput) direccionInput.value = match.direccion || '';
}


function inicializarAutocompleteNombrePropietario() {
    const nombreInput = document.getElementById('nombre-propietario');
    const datalist = document.getElementById('propietario-suggestions');
    if (!nombreInput || !datalist) return;
    const suggestUrl = nombreInput.dataset.suggestUrl;
    if (!suggestUrl) return;

    nombreInput.addEventListener('input', function() {
        const term = nombreInput.value.trim();
        if (propietarioNombreTimeout) {
            clearTimeout(propietarioNombreTimeout);
        }
        if (term.length < 2) {
            propietarioNombreSuggestions = [];
            actualizarDatalistPropietarios([]);
            return;
        }
        propietarioNombreTimeout = setTimeout(() => {
            buscarPropietariosPorNombre(term, suggestUrl);
        }, 300);
    });

    nombreInput.addEventListener('change', function() {
        rellenarPropietarioDesdeNombre(nombreInput.value.trim());
    });

    nombreInput.addEventListener('blur', function() {
        rellenarPropietarioDesdeNombre(nombreInput.value.trim());
    });
}


// -----------------------------------------------------------
// 1. Funciones de Carga Dinámica de Ubigeo (MODIFICADAS)
// -----------------------------------------------------------

function cargarProvincias(departamentoId) {
    const provinciaSelect = document.getElementById('provincia'); 
    const distritoSelect = document.getElementById('distrito'); 
    const deptoNameInput = document.getElementById('departamento_name');
    const deptoSelect = document.getElementById('departamento'); 
    
    if (!provinciaSelect || !distritoSelect || !deptoSelect) return;

    // 1. Limpiar Provincia y Distrito y restablecer nombres ocultos
    if (!provinciaSelect.getAttribute('data-autocomplete-name')) {
        provinciaSelect.innerHTML = '<option value="" disabled selected hidden>-- Seleccionar Provincia --</option>';
        distritoSelect.innerHTML = '<option value="" disabled selected hidden>-- Seleccionar Distrito --</option>';
        document.getElementById('provincia_name').value = '';
        document.getElementById('distrito_name').value = '';
        deptoNameInput.value = deptoSelect.options[deptoSelect.selectedIndex].textContent.startsWith('--') ? '' : deptoSelect.options[deptoSelect.selectedIndex].textContent;
    }

    if (!departamentoId) return;

    // 2. Llamada AJAX/Fetch
    fetch(`${API_BASE_URL}/api/provincias/${departamentoId}`)
        .then(response => {
            if (!response.ok) {
                throw new Error(`HTTP error! Estado: ${response.status}. Revisa el terminal de Flask.`);
            }
            return response.json();
        })
        .then(provincias => {
            if (!provinciaSelect.getAttribute('data-autocomplete-name')) {
                provinciaSelect.innerHTML = '<option value="" disabled selected hidden>-- Seleccionar Provincia --</option>';
            }
            provincias.forEach(provincia => {
                const option = document.createElement('option');
                option.value = provincia.idProvincia;
                option.textContent = provincia.provincia;
                provinciaSelect.appendChild(option);
            });
            
            const initialName = provinciaSelect.getAttribute('data-autocomplete-name');
            const initialId = provinciaSelect.getAttribute('data-initial-value');

            if (initialName) {
                // 💡 LÓGICA DE AUTOCOMPLETADO POR NOMBRE
                const provIdToSelect = findSelectOptionValueByName(provinciaSelect, initialName);
                if (provIdToSelect) {
                    provinciaSelect.value = provIdToSelect;
                    cargarDistritos(provIdToSelect); 
                }
                provinciaSelect.removeAttribute('data-autocomplete-name');
                document.getElementById('provincia_name').value = initialName;
            
            } else if (initialId) {
                // 💡 LÓGICA DE EDICIÓN/ERROR POST POR ID
                provinciaSelect.value = initialId;
                cargarDistritos(provinciaSelect.value); 
                provinciaSelect.removeAttribute('data-initial-value');
                document.getElementById('provincia_name').value = provinciaSelect.options[provinciaSelect.selectedIndex].textContent;
            }
        })
        .catch(error => {
            console.error('Error al cargar provincias:', error);
        });
}

function cargarDistritos(provinciaId) {
    const distritoSelect = document.getElementById('distrito'); 
    const provinciaSelect = document.getElementById('provincia'); 
    
    if (!distritoSelect || !provinciaSelect) return;
    
    // 1. Limpiar Distrito y restablecer nombre oculto
    if (!distritoSelect.getAttribute('data-autocomplete-name')) {
        distritoSelect.innerHTML = '<option value="" disabled selected hidden>-- Seleccionar Distrito --</option>';
        document.getElementById('distrito_name').value = '';
    }

    // 2. Actualizar input oculto de provincia (si no es autocompletado)
    if (!provinciaSelect.getAttribute('data-autocomplete-name')) {
        document.getElementById('provincia_name').value = provinciaSelect.options[provinciaSelect.selectedIndex].textContent.startsWith('--') ? '' : provinciaSelect.options[provinciaSelect.selectedIndex].textContent;
    }

    if (!provinciaId) return;

    // 3. Llamada AJAX/Fetch
    fetch(`${API_BASE_URL}/api/distritos/${provinciaId}`)
        .then(response => {
            if (!response.ok) {
                throw new Error(`HTTP error! Estado: ${response.status}. Revisa el terminal de Flask.`);
            }
            return response.json();
        })
        .then(distritos => {
            // Re-llenar el select
            if (!distritoSelect.getAttribute('data-autocomplete-name')) {
                distritoSelect.innerHTML = '<option value="" disabled selected hidden>-- Seleccionar Distrito --</option>';
            }
            distritos.forEach(distrito => {
                const option = document.createElement('option');
                option.value = distrito.idDistrito;
                option.textContent = distrito.distrito;
                distritoSelect.appendChild(option);
            });

            const initialName = distritoSelect.getAttribute('data-autocomplete-name');
            const initialId = distritoSelect.getAttribute('data-initial-value');
            
            if (initialName) {
                // 💡 LÓGICA DE AUTOCOMPLETADO POR NOMBRE
                const distIdToSelect = findSelectOptionValueByName(distritoSelect, initialName);
                if (distIdToSelect) {
                    distritoSelect.value = distIdToSelect; 
                    updateDistritoName();
                }
                distritoSelect.removeAttribute('data-autocomplete-name');
            
            } else if (initialId) {
                // 💡 LÓGICA DE EDICIÓN/ERROR POST POR ID
                distritoSelect.value = initialId;
                updateDistritoName();
                distritoSelect.removeAttribute('data-initial-value');
            }
        })
        .catch(error => {
            console.error('Error al cargar distritos:', error);
        });
}

function updateDistritoName() {
    const distritoSelect = document.getElementById('distrito'); 
    const distritoNameInput = document.getElementById('distrito_name');
    
    if (!distritoSelect || !distritoNameInput) return;
    
    distritoNameInput.value = distritoSelect.options[distritoSelect.selectedIndex].textContent.startsWith('--') ? '' : distritoSelect.options[distritoSelect.selectedIndex].textContent;
}


// -----------------------------------------------------------
// Lógica de Modales e Inicialización
// -----------------------------------------------------------
window.addEventListener('load', function () {
    // NOTA:
    // Los modales flash (#success-modal/#error-modal) se muestran y se cierran
    // globalmente con app/static/JS/flashModals.js.
    // Aquí evitamos manipularlos para no generar comportamientos duplicados.

    // Anti doble-submit: evita POST duplicados (y flashes duplicados) por doble click.
    var mainForm = document.getElementById('main-form');
    if (mainForm) {
        mainForm.addEventListener('submit', function () {
            if (mainForm.dataset.submitted === '1') return;
            mainForm.dataset.submitted = '1';

            var submitButtons = mainForm.querySelectorAll('button[type="submit"], input[type="submit"]');
            submitButtons.forEach(function (btn) {
                btn.disabled = true;
                btn.setAttribute('aria-disabled', 'true');
            });
        });
    }
    
    // -----------------------------------------------------------
    // Lógica de inicialización (REFORZADA para Ubigeo y Autocompletado Dinámico)
    // -----------------------------------------------------------

    // 1. Inicializa el estado del formulario de propietario
    togglePropietarioForm();

    // 2. Agrega listeners para el evento 'change' y 'keyup'
    
    // Listener para mostrar/ocultar propietario
    var estadoSelectElement = document.getElementById('estado');
    if (estadoSelectElement) {
        estadoSelectElement.addEventListener('change', togglePropietarioForm);
    }
    
    // 🚨 CAMBIO CLAVE: Usa 'keyup' con debounce para el autocompletado dinámico
    const dniRucInput = document.getElementById('dni-ruc');
    if (dniRucInput) {
        dniRucInput.addEventListener('keyup', handleDniRucInput);
        // Opcional: mantener 'blur' como respaldo para copiar/pegar
        dniRucInput.addEventListener('blur', autocompletarPropietario);
    }
    
    // Listeners para Ubigeo
    const deptoSelect = document.getElementById('departamento');
    const provinciaSelect = document.getElementById('provincia');
    const distritoSelect = document.getElementById('distrito');

    if (deptoSelect) {
        deptoSelect.addEventListener('change', function() {
            cargarProvincias(this.value);
        });
    }
    
    if (provinciaSelect) {
        provinciaSelect.addEventListener('change', function() {
            cargarDistritos(this.value);
            document.getElementById('provincia_name').value = this.options[this.selectedIndex].textContent.startsWith('--') ? '' : this.options[this.selectedIndex].textContent;
        });
    }
    
    if (distritoSelect) {
        distritoSelect.addEventListener('change', updateDistritoName);
    }
    
    // 3. Cargar dinámicamente provincias y distritos en modo edición/error POST (CLAVE)
    const initialDeptoId = deptoSelect ? deptoSelect.value : null;

    if (initialDeptoId) {
        
        // Almacenamos los IDs seleccionados por Jinja en data-attributes (Lógica de Edición)
        const initialProvinciaOption = document.querySelector('#provincia option:checked');
        const initialDistritoOption = document.querySelector('#distrito option:checked');
        
        const initialProvinciaId = initialProvinciaOption ? initialProvinciaOption.value : null;
        const initialDistritoId = initialDistritoOption ? initialDistritoOption.value : null;

        if (initialProvinciaId) {
            provinciaSelect.setAttribute('data-initial-value', initialProvinciaId);
        }
        if (initialDistritoId) {
            distritoSelect.setAttribute('data-initial-value', initialDistritoId);
        }
        
        // FORZAMOS la carga de provincias.
        cargarProvincias(initialDeptoId);

        
        // 4. Inicializar nombres de ubigeo (Inputs ocultos)
        
        // Inicializar el nombre del departamento
        const deptoNameInput = document.getElementById('departamento_name');
        deptoNameInput.value = deptoSelect.options[deptoSelect.selectedIndex].textContent.startsWith('--') ? '' : deptoSelect.options[deptoSelect.selectedIndex].textContent;

        // Inicializar el nombre del distrito 
        if (distritoSelect.value) {
            updateDistritoName();
        }
        
        // Inicializar el nombre de la provincia
        const provinciaNameInput = document.getElementById('provincia_name');
        if (provinciaSelect && provinciaSelect.value) {
            provinciaNameInput.value = provinciaSelect.options[provinciaSelect.selectedIndex].textContent.startsWith('--') ? '' : provinciaSelect.options[provinciaSelect.selectedIndex].textContent;
        }
    }

    inicializarAutocompleteNombrePropietario();
});