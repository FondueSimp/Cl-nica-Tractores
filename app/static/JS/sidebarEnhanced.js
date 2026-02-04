// Script para mejorar la funcionalidad del sidebar
document.addEventListener('DOMContentLoaded', function() {
    // Mapeo de iconos (Bootstrap Icons) por palabra clave en ruta
    const iconMap = [
        { key: 'dashboard', icon: 'bi-house-door' }, // casa para dashboard
        { key: 'propietarios', icon: 'bi-person-vcard' }, // vcard para propietarios (antes que tractores)
        { key: 'tractores', icon: 'bi-truck' },
        { key: 'credito', icon: 'bi-credit-card' },
        { key: 'deuda', icon: 'bi-cash-coin' },
        { key: 'contratos', icon: 'bi-receipt' },
        { key: 'llamadas', icon: 'bi-telephone-fill' },
        { key: 'mantenimientos', icon: 'bi-wrench' },
        { key: 'oservicios', icon: 'bi-gear' },
        { key: 'sucursales', icon: 'bi-building' },
        { key: 'usuarios', icon: 'bi-person' },
        { key: 'logout', icon: 'bi-box-arrow-right' }
    ];

    // Clasificar items (principal / sub-item) y limpiar textos '⎣'
    function detectAndClassifyItems() {
        const links = Array.from(document.querySelectorAll('.sidebar-links a'));
        let currentMainIndex = -1;

        links.forEach((a, idx) => {
            // Guardar índice absoluto
            a.dataset.index = String(idx);
            const rawText = a.textContent || '';
            const hasIndent = rawText.includes('⎣');

            // Limpiar espacios duros y símbolo visual
            const cleaned = rawText.replace(/\u00A0/g, ' ').replace(/[\s\u00A0]*⎣\s*/g, '').trim();
            a.textContent = cleaned;

            if (hasIndent) {
                a.classList.add('sub-item');
                if (currentMainIndex >= 0) a.dataset.parent = String(currentMainIndex);
            } else {
                a.classList.add('main-item');
                currentMainIndex = idx;
            }
        });

        // Marcar los que tienen hijos
        links.forEach((a, idx) => {
            if (!a.classList.contains('main-item')) return;
            const hasChild = links.some(b => b.classList.contains('sub-item') && b.dataset.parent === String(idx));
            if (hasChild) {
                a.classList.add('has-children');
                // Insertar caret al final
                const caretBtn = document.createElement('span');
                caretBtn.className = 'caret-btn';
                caretBtn.setAttribute('tabindex', '0');
                caretBtn.setAttribute('role', 'button');

                const caret = document.createElement('i');
                caret.className = 'bi bi-chevron-down caret';
                caret.setAttribute('aria-label', 'Mostrar/Ocultar');
                caretBtn.appendChild(caret);
                a.appendChild(caretBtn);

                const toggle = (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    toggleGroup(parseInt(a.dataset.index || String(idx), 10));
                };
                caretBtn.addEventListener('click', toggle);
                caretBtn.addEventListener('keydown', (e) => {
                    if (e.key === 'Enter' || e.key === ' ') toggle(e);
                });

                // Guardia extra: si el click cae en el área del caret, no navegar
                a.addEventListener('click', (e) => {
                    if (e.target && e.target.closest && e.target.closest('.caret-btn')) {
                        e.preventDefault();
                        e.stopPropagation();
                    }
                });
            }
        });
    }

    // Insertar iconos según ruta
    function injectIcons() {
        const links = document.querySelectorAll('.sidebar-links a');
        links.forEach(a => {
            // Evitar duplicar iconos si ya existe
            if (a.querySelector('.icon')) return;
            const path = (() => { try { return new URL(a.href).pathname; } catch { return a.getAttribute('href') || ''; } })();
            let cls = 'bi-dot';
            for (const m of iconMap) {
                if (path && path.includes(m.key)) { cls = m.icon; break; }
            }
            // Sub-items usan un chevron-right pequeño por defecto
            if (a.classList.contains('sub-item')) {
                cls = 'bi-chevron-right';
            }
            const i = document.createElement('i');
            i.className = `bi ${cls} icon`;
            a.prepend(i);
        });
    }

    // Colapsar/expandir grupo de sub-items de un índice principal
    function toggleGroup(mainIndex, force) {
        const links = Array.from(document.querySelectorAll('.sidebar-links a'));
        const main = links[mainIndex];
        if (!main) return;

        const shouldExpand = typeof force === 'boolean' ? force : !main.classList.contains('expanded');
        main.classList.toggle('expanded', shouldExpand);
        main.setAttribute('aria-expanded', shouldExpand ? 'true' : 'false');

        links.forEach(l => {
            if (l.classList.contains('sub-item') && l.dataset.parent === String(mainIndex)) {
                l.classList.toggle('is-collapsed', !shouldExpand);
            }
        });
    }
    
    // Función para crear el botón toggle en móvil
    function createToggleButton() {
        if (window.innerWidth <= 768) {
            let toggleBtn = document.getElementById('sidebar-toggle');
            if (!toggleBtn) {
                toggleBtn = document.createElement('button');
                toggleBtn.id = 'sidebar-toggle';
                toggleBtn.className = 'sidebar-toggle';
                toggleBtn.innerHTML = '☰';
                toggleBtn.setAttribute('aria-label', 'Abrir menú');
                document.body.appendChild(toggleBtn);
                
                // Event listener para abrir/cerrar sidebar
                toggleBtn.addEventListener('click', toggleSidebar);
            }
        } else {
            // Remover botón en desktop
            const toggleBtn = document.getElementById('sidebar-toggle');
            if (toggleBtn) {
                toggleBtn.remove();
            }
        }
    }
    
    // Función para toggle del sidebar
    function toggleSidebar() {
        const sidebar = document.querySelector('.sidebar');
        const overlay = document.querySelector('.sidebar-overlay') || createOverlay();
        
        if (sidebar) {
            sidebar.classList.toggle('open');
            
            if (sidebar.classList.contains('open')) {
                overlay.style.display = 'block';
                document.body.style.overflow = 'hidden'; // Prevenir scroll en móvil
            } else {
                overlay.style.display = 'none';
                document.body.style.overflow = '';
            }
        }
    }
    
    // Crear overlay para móvil
    function createOverlay() {
        let overlay = document.querySelector('.sidebar-overlay');
        if (!overlay) {
            overlay = document.createElement('div');
            overlay.className = 'sidebar-overlay';
            document.body.appendChild(overlay);
            
            // Cerrar sidebar al hacer click en overlay
            overlay.addEventListener('click', function() {
                toggleSidebar();
            });
        }
        return overlay;
    }
    
    // Detectar página activa y marcar link correspondiente
    function setActiveLink() {
        const currentPath = window.location.pathname;
        const sidebarLinks = document.querySelectorAll('.sidebar-links a');
        
        // Primero remover todas las clases activas
        sidebarLinks.forEach(link => {
            link.classList.remove('active');
        });
        
        // Buscar el link que mejor coincida con la ruta actual
        let bestMatch = null;
        let bestMatchLength = 0;
        
        sidebarLinks.forEach(link => {
            try {
                const linkPath = new URL(link.href).pathname;
                
                // Coincidencia exacta tiene prioridad máxima
                if (linkPath === currentPath) {
                    bestMatch = link;
                    bestMatchLength = linkPath.length;
                }
                // Para rutas más específicas (con más segmentos), buscar coincidencia parcial
                else if (currentPath.startsWith(linkPath) && linkPath !== '/' && linkPath.length > bestMatchLength) {
                    // Verificación adicional para evitar falsos positivos
                    // Solo considerar match si el siguiente carácter es '/' o es el final de la cadena
                    const nextChar = currentPath.charAt(linkPath.length);
                    if (nextChar === '/' || nextChar === '' || nextChar === '?' || nextChar === '#') {
                        bestMatch = link;
                        bestMatchLength = linkPath.length;
                    }
                }
            } catch (e) {
                // Ignorar errores de URL inválidas
                console.warn('URL inválida en sidebar:', link.href);
            }
        });
        
        // Aplicar la clase activa solo al mejor match
        if (bestMatch) {
            bestMatch.classList.add('active');
            // Si es sub-item, asegurar que su padre esté expandido
            if (bestMatch.classList.contains('sub-item') && bestMatch.dataset.parent) {
                toggleGroup(parseInt(bestMatch.dataset.parent, 10), true);
            }
        }
        
        console.log('Ruta actual:', currentPath, 'Link activo:', bestMatch?.textContent.trim());
    }
    
    // Mejorar accesibilidad con navegación por teclado
    function enhanceKeyboardNavigation() {
        const sidebarLinks = document.querySelectorAll('.sidebar-links a');
        
        sidebarLinks.forEach((link, index) => {
            link.addEventListener('keydown', function(e) {
                let nextIndex;
                
                switch(e.key) {
                    case 'ArrowDown':
                        e.preventDefault();
                        nextIndex = (index + 1) % sidebarLinks.length;
                        sidebarLinks[nextIndex].focus();
                        break;
                        
                    case 'ArrowUp':
                        e.preventDefault();
                        nextIndex = index === 0 ? sidebarLinks.length - 1 : index - 1;
                        sidebarLinks[nextIndex].focus();
                        break;
                        
                    case 'Home':
                        e.preventDefault();
                        sidebarLinks[0].focus();
                        break;
                        
                    case 'End':
                        e.preventDefault();
                        sidebarLinks[sidebarLinks.length - 1].focus();
                        break;
                        
                    case 'Escape':
                        if (window.innerWidth <= 768) {
                            toggleSidebar();
                        }
                        break;
                }
            });
        });
    }
    
    // Smooth scroll para navegación interna
    function enableSmoothScroll() {
        const links = document.querySelectorAll('.sidebar-links a[href^="#"]');
        
        links.forEach(link => {
            link.addEventListener('click', function(e) {
                const targetId = this.getAttribute('href').substring(1);
                const targetElement = document.getElementById(targetId);
                
                if (targetElement) {
                    e.preventDefault();
                    targetElement.scrollIntoView({
                        behavior: 'smooth',
                        block: 'start'
                    });
                    
                    // Cerrar sidebar en móvil después de navegación
                    if (window.innerWidth <= 768) {
                        setTimeout(toggleSidebar, 300);
                    }
                }
            });
        });
    }
    
    // Agregar tooltips para items truncados
    function addTooltips() {
        const sidebarLinks = document.querySelectorAll('.sidebar-links a');
        
        sidebarLinks.forEach(link => {
            const linkText = link.textContent.trim();
            if (linkText.length > 25) { // Si el texto es largo
                link.setAttribute('title', linkText);
            }
        });
    }
    
    // Animación de carga progresiva
    function animateLinks() {
        const sidebarLinks = document.querySelectorAll('.sidebar-links li');
        
        sidebarLinks.forEach((item, index) => {
            item.style.animationDelay = `${index * 0.1}s`;
        });
    }
    
    // Manejo del resize de ventana
    function handleResize() {
        createToggleButton();
        
        // Cerrar sidebar en móvil si se redimensiona a desktop
        if (window.innerWidth > 768) {
            const sidebar = document.querySelector('.sidebar');
            const overlay = document.querySelector('.sidebar-overlay');
            
            if (sidebar) {
                sidebar.classList.remove('open');
            }
            if (overlay) {
                overlay.style.display = 'none';
            }
            document.body.style.overflow = '';
        }
        
        // Forzar recálculo del layout
        const content = document.querySelector('.content');
        const header = document.querySelector('header');
        
        if (content && window.innerWidth > 768) {
            content.style.marginLeft = '280px';
            content.style.width = 'calc(100vw - 280px)';
        }
        
        // NO aplicar estilos al header en resize
        if (header) {
            header.style.marginLeft = '';
            header.style.width = '';
        }
    }
    
    // Función adicional para forzar el layout correcto
    function fixLayout() {
        const sidebar = document.querySelector('.sidebar');
        const content = document.querySelector('.content');
        const header = document.querySelector('header');
        
        if (sidebar && content && window.innerWidth > 768) {
            // Asegurar que el sidebar esté en la posición correcta
            sidebar.style.left = '0px';
            sidebar.style.width = '280px';
            sidebar.style.zIndex = '1000';
            
            // Asegurar que el content tenga el margen correcto
            content.style.marginLeft = '280px';
            content.style.width = 'calc(100vw - 280px)';
            
            // NO aplicar margin al header, solo z-index
            if (header) {
                header.style.zIndex = '998';
                // Limpiar cualquier margin o width que pueda haber sido aplicado
                header.style.marginLeft = '';
                header.style.width = '';
            }
        } else if (window.innerWidth <= 768) {
            // En móvil, resetear estilos
            if (content) {
                content.style.marginLeft = '0';
                content.style.width = '100%';
            }
            if (header) {
                header.style.marginLeft = '';
                header.style.width = '';
            }
        }
    }
    
    // Inicializar todas las funciones
    detectAndClassifyItems();
    injectIcons();
    createToggleButton();
    setActiveLink();
    enhanceKeyboardNavigation();
    enableSmoothScroll();
    addTooltips();
    animateLinks();
    fixLayout(); // Nueva función para corregir el layout
    
    // Event listeners
    window.addEventListener('resize', handleResize);
    window.addEventListener('load', fixLayout); // Ejecutar al cargar completamente
    
    // Ejecutar fixLayout después de un pequeño delay para asegurar que todo esté cargado
    setTimeout(fixLayout, 100);
    
    // Cerrar sidebar con Escape en móvil
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape' && window.innerWidth <= 768) {
            const sidebar = document.querySelector('.sidebar');
            if (sidebar && sidebar.classList.contains('open')) {
                toggleSidebar();
            }
        }
    });
    
    // Inicialmente, en móvil colapsar grupos; en desktop expandir
    const isMobile = window.innerWidth <= 768;
    const mains = Array.from(document.querySelectorAll('.sidebar-links a.has-children'));
    mains.forEach((el) => {
        const absoluteIndex = parseInt(el.dataset.index || '-1', 10);
        if (absoluteIndex >= 0) toggleGroup(absoluteIndex, !isMobile);
    });

    console.log('✅ Sidebar mejorado cargado correctamente');
});