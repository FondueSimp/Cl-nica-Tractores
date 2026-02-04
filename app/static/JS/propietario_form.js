// Variable global para obtener la URL base de tu aplicación Flask
const API_BASE_URL = window.location.origin;

// Variables de debounce para el autocompletado
let autocompleteTimeout; 


// ====================================================================
// === FUNCIONES DE UBIGEO Y AUTOCOMPLETADO (Sin cambios) ===
// ====================================================================

function findSelectOptionValueByName(selectElement, name) {
    if (!selectElement || !name) return null;
    const cleanSearchName = name.trim().toUpperCase(); 

    for (let i = 0; i < selectElement.options.length; i++) {
        const option = selectElement.options[i];
        const cleanOptionText = option.textContent.trim().toUpperCase(); 

        if (cleanOptionText === cleanSearchName) {
            return option.value;
        }
    }
    return null;
}

function updateUbigeoName(type, selectElement) {
    if (!selectElement) return;
    
    const inputNameId = `${type}_name`; 
    const nameInput = document.getElementById(inputNameId);
    
    if (nameInput) {
        const selectedOption = selectElement.options[selectElement.selectedIndex];
        
        if (selectedOption && !selectedOption.textContent.startsWith('--')) {
            nameInput.value = selectedOption.textContent.trim();
        } else {
            nameInput.value = '';
        }
    }
}

function cargarProvincias(departamentoId) {
    const provinciaSelect = document.getElementById('provincia'); 
    const distritoSelect = document.getElementById('distrito'); 
    const deptoSelect = document.getElementById('departamento'); 
    
    if (!provinciaSelect || !distritoSelect || !deptoSelect || !departamentoId) return;

    const isAutocompleting = provinciaSelect.hasAttribute('data-autocomplete-name');
    
    if (!isAutocompleting) {
        provinciaSelect.innerHTML = '<option value="" disabled selected hidden>-- Seleccionar Provincia --</option>';
        distritoSelect.innerHTML = '<option value="" disabled selected hidden>-- Seleccionar Distrito --</option>';
        document.getElementById('provincia_name').value = '';
        document.getElementById('distrito_name').value = '';
        updateUbigeoName('departamento', deptoSelect);
    }
    
    fetch(`${API_BASE_URL}/api/provincias/${departamentoId}`)
        .then(response => response.json())
        .then(provincias => {
            if (!isAutocompleting) {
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
            let provIdToSelect = null;

            if (initialName) {
                provIdToSelect = findSelectOptionValueByName(provinciaSelect, initialName);
                provinciaSelect.removeAttribute('data-autocomplete-name');
            } else if (initialId) {
                provIdToSelect = initialId;
                provinciaSelect.removeAttribute('data-initial-value');
            }
            
            if (provIdToSelect) {
                provinciaSelect.value = provIdToSelect;
                cargarDistritos(provIdToSelect);
            }

            if (provinciaSelect.value) {
                updateUbigeoName('provincia', provinciaSelect);
            }
        })
        .catch(error => console.error('Error al cargar provincias:', error));
}

function cargarDistritos(provinciaId) {
    const distritoSelect = document.getElementById('distrito'); 
    const provinciaSelect = document.getElementById('provincia'); 
    
    if (!distritoSelect || !provinciaSelect || !provinciaId) return;
    
    const isAutocompleting = distritoSelect.hasAttribute('data-autocomplete-name');
    
    if (!isAutocompleting) {
        distritoSelect.innerHTML = '<option value="" disabled selected hidden>-- Seleccionar Distrito --</option>';
        document.getElementById('distrito_name').value = '';
        updateUbigeoName('provincia', provinciaSelect);
    }

    fetch(`${API_BASE_URL}/api/distritos/${provinciaId}`)
        .then(response => response.json())
        .then(distritos => {
            if (!isAutocompleting) {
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
            let distIdToSelect = null;

            if (initialName) {
                distIdToSelect = findSelectOptionValueByName(distritoSelect, initialName);
                distritoSelect.removeAttribute('data-autocomplete-name');
            } else if (initialId) {
                distIdToSelect = initialId;
                distritoSelect.removeAttribute('data-initial-value');
            }
            
            if (distIdToSelect) {
                distritoSelect.value = distIdToSelect;
            }
            
            if (distritoSelect.value) {
                updateUbigeoName('distrito', distritoSelect);
            }
        })
        .catch(error => console.error('Error al cargar distritos:', error));
}


// ====================================================================
// === LIMPIAR CAMPOS (ahora incluye nombre_contacto) ===
// ====================================================================

function limpiarCamposPropietario() {
    const fieldsToClear = ['nombre', 'nombre-contacto', 'contacto', 'direccion', 'email']; 
    fieldsToClear.forEach(id => {
        const element = document.getElementById(id);
        if (element) element.value = '';
    });
    
    const deptoSelect = document.getElementById('departamento');
    const provSelect = document.getElementById('provincia');
    const distSelect = document.getElementById('distrito');
    
    if (deptoSelect) deptoSelect.value = ''; 
    if (provSelect) provSelect.innerHTML = '<option value="" disabled selected hidden>-- Seleccionar Provincia --</option>';
    if (distSelect) distSelect.innerHTML = '<option value="" disabled selected hidden>-- Seleccionar Distrito --</option>';

    document.getElementById('departamento_name').value = '';
    document.getElementById('provincia_name').value = '';
    document.getElementById('distrito_name').value = '';
}



// ====================================================================
// === DEBOUNCE PARA DNI/RUC ===
// ====================================================================

function handleDniRucInput() {
    const dniRucInput = document.getElementById('dni-ruc');
    if (!dniRucInput) return;

    const dniRuc = dniRucInput.value.trim();
    if (dniRuc.length > 0 && dniRuc.length < 8) { 
        return; 
    }

    clearTimeout(autocompleteTimeout); 
    autocompleteTimeout = setTimeout(() => {
        autocompletarPropietario();
    }, 500);
}


// ====================================================================
// === MODALES (Sin cambios) ===
// ====================================================================

function inicializarModalesFlash() {
    const successModal = document.getElementById('success-modal');
    const errorModal = document.getElementById('error-modal');
    
    if (successModal) {
        successModal.style.display = 'flex'; 
        const acceptButton = document.getElementById('accept-button-success');
        const closeButton = successModal.querySelector('.close-button');
        const hideModal = () => successModal.style.display = 'none';
        if (acceptButton) acceptButton.addEventListener('click', hideModal);
        if (closeButton) closeButton.addEventListener('click', hideModal);
    }

    if (errorModal) {
        errorModal.style.display = 'flex'; 
        const acceptErrorBtn = document.getElementById('accept-button-error');
        const closeErrorBtn = errorModal.querySelector('.close-button');
        const hideErrorModal = () => errorModal.style.display = 'none';
        if (acceptErrorBtn) acceptErrorBtn.addEventListener('click', hideErrorModal);
        if (closeErrorBtn) closeErrorBtn.addEventListener('click', hideErrorModal);
    }
}


// ====================================================================
// === INICIALIZACIÓN PRINCIPAL (Sin cambios) ===
// ====================================================================

function inicializarPropietarioForm() {
    const deptoSelect = document.getElementById('departamento');
    const provinciaSelect = document.getElementById('provincia');
    const distritoSelect = document.getElementById('distrito');
    const dniRucInput = document.getElementById('dni-ruc');

    if (dniRucInput) {
        dniRucInput.addEventListener('keyup', handleDniRucInput);
        dniRucInput.addEventListener('blur', autocompletarPropietario);
    }

    if (deptoSelect) {
        deptoSelect.addEventListener('change', function() {
            provinciaSelect.removeAttribute('data-initial-value');
            distritoSelect.removeAttribute('data-initial-value');
            provinciaSelect.removeAttribute('data-autocomplete-name');
            distritoSelect.removeAttribute('data-autocomplete-name');
            cargarProvincias(this.value);
        });
    }
    
    if (provinciaSelect) {
        provinciaSelect.addEventListener('change', function() {
            distritoSelect.removeAttribute('data-initial-value');
            distritoSelect.removeAttribute('data-autocomplete-name');
            cargarDistritos(this.value);
        });
    }
    
    if (distritoSelect) {
        distritoSelect.addEventListener('change', function() {
            updateUbigeoName('distrito', this);
        });
    }
    
    const initialDeptoId = deptoSelect ? deptoSelect.value : null;

    if (initialDeptoId && !initialDeptoId.startsWith('--') && initialDeptoId !== '') {
        const initialProvinciaOption = document.querySelector('#provincia option:checked');
        const initialDistritoOption = document.querySelector('#distrito option:checked');
        
        if (initialProvinciaOption && initialProvinciaOption.value !== '') {
            provinciaSelect.setAttribute('data-initial-value', initialProvinciaOption.value);
        }
        if (initialDistritoOption && initialDistritoOption.value !== '') {
            distritoSelect.setAttribute('data-initial-value', initialDistritoOption.value);
        }
        
        cargarProvincias(initialDeptoId);
        updateUbigeoName('departamento', deptoSelect);
        if (initialProvinciaOption && initialProvinciaOption.value !== '') {
             updateUbigeoName('provincia', provinciaSelect);
        }
        if (initialDistritoOption && initialDistritoOption.value !== '') {
             updateUbigeoName('distrito', distritoSelect);
        }
    }
    
    inicializarModalesFlash();
}

window.onload = inicializarPropietarioForm;
