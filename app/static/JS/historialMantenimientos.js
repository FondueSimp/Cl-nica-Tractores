/**
 * ============================================
 * JavaScript para Historial de Mantenimientos
 * ============================================
 */

document.addEventListener('DOMContentLoaded', function() {
    console.log('Historial de Mantenimientos - Script cargado');

    // ============================================
    // Animaciones de entrada
    // ============================================
    animateElements();

    // ============================================
    // Tooltips mejorados
    // ============================================
    initTooltips();

    // ============================================
    // Filtros y búsqueda en tabla (DESACTIVADO para tractores)
    // ============================================
    // initTableSearch();

    // ============================================
    // Resaltar filas al hacer clic
    // ============================================
    initRowHighlight();

    // ============================================
    // Contador de registros (DESACTIVADO para tractores)
    // updateRecordCount();

    // ============================================
    // Smooth scroll para navegación
    // ============================================
    initSmoothScroll();

    // ============================================
    // Copiar información al portapapeles
    // ============================================
    initCopyFeature();
});

/**
 * Anima elementos al hacer scroll
 */
function animateElements() {
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.style.opacity = '1';
                entry.target.style.transform = 'translateY(0)';
            }
        });
    }, {
        threshold: 0.1
    });

    const animatedElements = document.querySelectorAll('.tractor-info-card, .servicios-section');
    animatedElements.forEach(el => {
        el.style.opacity = '0';
        el.style.transform = 'translateY(20px)';
        el.style.transition = 'all 0.6s ease-out';
        observer.observe(el);
    });
}

/**
 * Inicializa tooltips personalizados
 */
function initTooltips() {
    const tooltipElements = document.querySelectorAll('[title]');
    
    tooltipElements.forEach(element => {
        const tooltipText = element.getAttribute('title');
        element.removeAttribute('title');
        element.setAttribute('data-tooltip', tooltipText);
        
        element.addEventListener('mouseenter', function(e) {
            showTooltip(e, tooltipText);
        });
        
        element.addEventListener('mouseleave', function() {
            hideTooltip();
        });
    });
}

function showTooltip(event, text) {
    const tooltip = document.createElement('div');
    tooltip.className = 'custom-tooltip';
    tooltip.textContent = text;
    tooltip.style.cssText = `
        position: fixed;
        background: #2c3e50;
        color: white;
        padding: 8px 12px;
        border-radius: 6px;
        font-size: 0.85em;
        z-index: 10000;
        pointer-events: none;
        box-shadow: 0 4px 8px rgba(0,0,0,0.2);
        animation: tooltipFadeIn 0.2s ease-out;
    `;
    
    document.body.appendChild(tooltip);
    
    const rect = event.target.getBoundingClientRect();
    tooltip.style.left = rect.left + (rect.width / 2) - (tooltip.offsetWidth / 2) + 'px';
    tooltip.style.top = rect.top - tooltip.offsetHeight - 10 + 'px';
}

function hideTooltip() {
    const tooltip = document.querySelector('.custom-tooltip');
    if (tooltip) {
        tooltip.remove();
    }
}

/**
 * Búsqueda en tabla
 */
function initTableSearch() {
    // Crear barra de búsqueda si no existe
    const serviciosHeader = document.querySelector('.servicios-header');
    if (serviciosHeader && !document.querySelector('.table-search')) {
        const searchContainer = document.createElement('div');
        searchContainer.className = 'table-search';
        searchContainer.style.cssText = `
            margin-left: auto;
            display: flex;
            align-items: center;
            gap: 10px;
        `;
        
        const searchInput = document.createElement('input');
        searchInput.type = 'text';
        searchInput.placeholder = 'Buscar en tabla...';
        searchInput.className = 'search-input';
        searchInput.id = 'searchInput';
        searchInput.style.cssText = `
            padding: 12px 20px;
            border: 2px solid #e9ecef;
            border-radius: 10px 0 0 10px;
            font-size: 1em;
            transition: all 0.3s ease;
            width: 350px;
            max-width: 100%;
            border-right: none;
        `;
        
        searchInput.addEventListener('focus', function() {
            this.style.borderColor = '#105a4a';
            this.style.boxShadow = '0 0 0 3px rgba(16, 90, 74, 0.1)';
        });
        
        searchInput.addEventListener('blur', function() {
            this.style.borderColor = '#e9ecef';
            this.style.boxShadow = 'none';
        });
        
        searchInput.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                filterTable(this.value);
            }
        });
        
        // Botón de búsqueda
        const searchButton = document.createElement('button');
        searchButton.innerHTML = '<i class="fas fa-search"></i> Buscar';
        searchButton.className = 'search-button';
        searchButton.style.cssText = `
            padding: 12px 20px;
            background: linear-gradient(135deg, #105a4a 0%, #0d4a3c 100%);
            color: white;
            border: 2px solid #105a4a;
            border-radius: 0 10px 10px 0;
            cursor: pointer;
            font-size: 0.95em;
            font-weight: 600;
            transition: all 0.3s ease;
            box-shadow: 0 3px 8px rgba(16, 90, 74, 0.2);
            display: flex;
            align-items: center;
            gap: 8px;
            white-space: nowrap;
        `;
        
        searchButton.addEventListener('click', function() {
            filterTable(searchInput.value);
        });
        
        searchButton.addEventListener('mouseenter', function() {
            this.style.background = 'linear-gradient(135deg, #0d4a3c 0%, #0a3a2e 100%)';
            this.style.transform = 'scale(1.05)';
        });
        
        searchButton.addEventListener('mouseleave', function() {
            this.style.background = 'linear-gradient(135deg, #105a4a 0%, #0d4a3c 100%)';
            this.style.transform = 'scale(1)';
        });
        
        // Botón de limpiar
        const clearButton = document.createElement('button');
        clearButton.innerHTML = '<i class="fas fa-times"></i> Limpiar';
        clearButton.className = 'clear-button';
        clearButton.style.cssText = `
            padding: 12px 20px;
            background: linear-gradient(135deg, #6c757d 0%, #5a6268 100%);
            color: white;
            border: none;
            border-radius: 10px;
            cursor: pointer;
            font-size: 0.95em;
            font-weight: 600;
            transition: all 0.3s ease;
            box-shadow: 0 3px 8px rgba(108, 117, 125, 0.2);
            margin-left: 5px;
            display: flex;
            align-items: center;
            gap: 8px;
            white-space: nowrap;
        `;
        
        clearButton.addEventListener('click', function() {
            searchInput.value = '';
            filterTable('');
        });
        
        clearButton.addEventListener('mouseenter', function() {
            this.style.background = 'linear-gradient(135deg, #5a6268 0%, #495057 100%)';
            this.style.transform = 'scale(1.05)';
        });
        
        clearButton.addEventListener('mouseleave', function() {
            this.style.background = 'linear-gradient(135deg, #6c757d 0%, #5a6268 100%)';
            this.style.transform = 'scale(1)';
        });
        
        searchContainer.appendChild(searchInput);
        searchContainer.appendChild(searchButton);
        searchContainer.appendChild(clearButton);
        serviciosHeader.style.display = 'flex';
        serviciosHeader.appendChild(searchContainer);
    }
}

function filterTable(searchTerm) {
    const table = document.querySelector('.historial-table tbody');
    if (!table) return;
    
    const rows = table.querySelectorAll('tr');
    const term = searchTerm.toLowerCase();
    let visibleCount = 0;
    
    rows.forEach(row => {
        const text = row.textContent.toLowerCase();
        if (text.includes(term)) {
            row.style.display = '';
            visibleCount++;
        } else {
            row.style.display = 'none';
        }
    });
    
    // Mostrar mensaje si no hay resultados
    updateNoResultsMessage(visibleCount);
}

function updateNoResultsMessage(count) {
    let noResults = document.querySelector('.no-results-message');
    
    if (count === 0) {
        if (!noResults) {
            noResults = document.createElement('tr');
            noResults.className = 'no-results-message';
            noResults.innerHTML = `
                <td colspan="8" style="text-align: center; padding: 30px; color: #6c757d; font-style: italic;">
                    <i class="fas fa-search" style="font-size: 2em; margin-bottom: 10px; display: block;"></i>
                    No se encontraron resultados para tu búsqueda
                </td>
            `;
            document.querySelector('.historial-table tbody').appendChild(noResults);
        }
    } else {
        if (noResults) {
            noResults.remove();
        }
    }
}

/**
 * Resaltar fila seleccionada
 */
function initRowHighlight() {
    const rows = document.querySelectorAll('.historial-table tbody tr');
    
    rows.forEach(row => {
        row.addEventListener('click', function() {
            // Remover clase activa de todas las filas
            rows.forEach(r => r.classList.remove('row-selected'));
            
            // Agregar clase a la fila clickeada
            this.classList.add('row-selected');
        });
    });
    
    // Agregar estilos para fila seleccionada
    const style = document.createElement('style');
    style.textContent = `
        .historial-table tbody tr.row-selected {
            background: linear-gradient(90deg, #e8f5f1 0%, #f8f9fa 100%) !important;
            border-left: 4px solid #105a4a;
            font-weight: 600;
        }
        
        @keyframes tooltipFadeIn {
            from { opacity: 0; transform: translateY(5px); }
            to { opacity: 1; transform: translateY(0); }
        }
    `;
    document.head.appendChild(style);
}

/**
 * Actualizar contador de registros
 */
function updateRecordCount() {
    const tbody = document.querySelector('.historial-table tbody');
    if (!tbody) return;
    
    const rows = tbody.querySelectorAll('tr');
    const count = rows.length;
    
    const serviciosHeader = document.querySelector('.servicios-header h3');
    if (serviciosHeader && count > 0) {
        const badge = document.createElement('span');
        badge.style.cssText = `
            background: linear-gradient(135deg, #105a4a 0%, #0d4a3c 100%);
            color: white;
            padding: 4px 12px;
            border-radius: 15px;
            font-size: 0.75em;
            margin-left: 10px;
            font-weight: 700;
            box-shadow: 0 2px 4px rgba(16, 90, 74, 0.3);
        `;
        badge.textContent = `${count} registro${count !== 1 ? 's' : ''}`;
        serviciosHeader.appendChild(badge);
    }
}

/**
 * Smooth scroll
 */
function initSmoothScroll() {
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function (e) {
            e.preventDefault();
            const target = document.querySelector(this.getAttribute('href'));
            if (target) {
                target.scrollIntoView({
                    behavior: 'smooth',
                    block: 'start'
                });
            }
        });
    });
}

/**
 * Copiar información al portapapeles
 */
function initCopyFeature() {
    const detalleItems = document.querySelectorAll('.detalle-item');
    
    detalleItems.forEach(item => {
        item.style.cursor = 'pointer';
        item.setAttribute('title', 'Click para copiar');
        
        item.addEventListener('click', function() {
            const value = this.querySelector('.value').textContent;
            const label = this.querySelector('label').textContent;
            
            // Copiar al portapapeles
            navigator.clipboard.writeText(value).then(() => {
                showCopyNotification(this, label);
            }).catch(err => {
                console.error('Error al copiar:', err);
            });
        });
    });
}

function showCopyNotification(element, label) {
    const notification = document.createElement('div');
    notification.textContent = `✓ ${label} copiado`;
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        background: linear-gradient(135deg, #28a745 0%, #218838 100%);
        color: white;
        padding: 12px 20px;
        border-radius: 8px;
        font-weight: 600;
        z-index: 10000;
        box-shadow: 0 4px 12px rgba(40, 167, 69, 0.4);
        animation: slideInRight 0.3s ease-out, slideOutRight 0.3s ease-in 2.7s;
    `;
    
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.remove();
    }, 3000);
    
    // Agregar animación
    const style = document.createElement('style');
    style.textContent = `
        @keyframes slideInRight {
            from { transform: translateX(400px); opacity: 0; }
            to { transform: translateX(0); opacity: 1; }
        }
        @keyframes slideOutRight {
            from { transform: translateX(0); opacity: 1; }
            to { transform: translateX(400px); opacity: 0; }
        }
    `;
    if (!document.querySelector('style[data-copy-animation]')) {
        style.setAttribute('data-copy-animation', 'true');
        document.head.appendChild(style);
    }
}

/**
 * Agregar indicador de carga para botones
 */
document.querySelectorAll('.btn').forEach(btn => {
    btn.addEventListener('click', function(e) {
        if (!this.classList.contains('disabled')) {
            this.style.position = 'relative';
            this.style.pointerEvents = 'none';
            
            const spinner = document.createElement('i');
            spinner.className = 'fas fa-spinner fa-spin';
            spinner.style.marginLeft = '8px';
            this.appendChild(spinner);
            
            setTimeout(() => {
                this.style.pointerEvents = 'auto';
                if (spinner.parentNode === this) {
                    this.removeChild(spinner);
                }
            }, 1000);
        }
    });
});

/**
 * Exportar tabla a CSV (función adicional)
 */
function exportTableToCSV() {
    const table = document.querySelector('.historial-table');
    if (!table) return;
    
    let csv = [];
    const rows = table.querySelectorAll('tr');
    
    rows.forEach(row => {
        const cols = row.querySelectorAll('td, th');
        const rowData = [];
        cols.forEach(col => {
            rowData.push('"' + col.textContent.trim().replace(/"/g, '""') + '"');
        });
        csv.push(rowData.join(','));
    });
    
    const csvContent = csv.join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    const url = URL.createObjectURL(blob);
    
    link.setAttribute('href', url);
    link.setAttribute('download', 'historial_mantenimientos.csv');
    link.style.visibility = 'hidden';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
}

// Hacer la función disponible globalmente
window.exportTableToCSV = exportTableToCSV;

console.log('✓ Todas las funciones de Historial de Mantenimientos inicializadas');
