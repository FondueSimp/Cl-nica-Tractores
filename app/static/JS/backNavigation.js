// Función universal para manejar navegación de "Volver"
function setupBackNavigation() {
    // Buscar todos los botones/enlaces que contengan "Volver" en href o title
    const backButtons = document.querySelectorAll('a[href*="Volver"], a[title*="Volver"]');
    
    // También buscar por texto del contenido en todos los elementos clickeables
    const allLinks = document.querySelectorAll('a, button, .btn-secondary');
    const backLinks = Array.from(allLinks).filter(element => {
        const text = element.textContent || element.innerText || '';
        return text.toLowerCase().includes('volver');
    });
    
    // Combinar ambas búsquedas
    const allBackElements = [...new Set([...backButtons, ...backLinks])];
    
    allBackElements.forEach(element => {
        // Solo procesamos si no tiene una URL específica ya definida
        if (!element.getAttribute('href') || element.getAttribute('href').includes('#') || element.getAttribute('href') === '') {
            setupBackButton(element);
        }
    });
}

function setupBackButton(element) {
    element.addEventListener('click', function(e) {
        e.preventDefault();
        
        // Prioridad 1: Parámetro 'next' en la URL actual
        const urlParams = new URLSearchParams(window.location.search);
        const nextUrl = urlParams.get('next');
        
        if (nextUrl) {
            window.location.href = decodeURIComponent(nextUrl);
            return;
        }
        
        // Prioridad 2: Parámetro 'source' en la URL actual
        const source = urlParams.get('source');
        if (source) {
            const sourceUrlMap = {
                'tractores': '/tractores',
                'tractores_stock': '/tractores/stock',
                'tractores_vendidos': '/tractores/vendidos',
                'tractores_alquilados': '/tractores/alquilados',
                'tractores_transito': '/tractores/transito',
                'tractores_credito': '/tractores/credito',
                'deudas': '/tractores/deudas',
                'mantenimientos': '/mantenimientos',
                'propietarios': '/propietarios',
                'usuarios': '/usuarios',
                'sucursales': '/sucursales'
            };
            
            if (sourceUrlMap[source]) {
                window.location.href = sourceUrlMap[source];
                return;
            }
        }
        
        // Prioridad 3: Referrer del navegador (de donde vino)
        if (document.referrer && document.referrer !== window.location.href) {
            // Verificar que el referrer sea de nuestro dominio
            try {
                const referrerUrl = new URL(document.referrer);
                const currentUrl = new URL(window.location.href);
                
                if (referrerUrl.origin === currentUrl.origin) {
                    window.location.href = document.referrer;
                    return;
                }
            } catch (e) {
                console.log('Error parsing referrer URL:', e);
            }
        }
        
        // Prioridad 4: Histórial del navegador
        if (window.history.length > 1) {
            window.history.back();
            return;
        }
        
        // Prioridad 5: Fallback a dashboard
        window.location.href = '/dashboard';
    });
}

// Función para agregar parámetros de navegación a los enlaces
function addNavigationParams() {
    // Agregar el parámetro 'next' o 'source' a los enlaces que lo necesiten
    const currentUrl = window.location.href;
    
    // Enlaces que deben preservar la página de origen
    const linksToUpdate = document.querySelectorAll('a[href*="/nueva"], a[href*="/editar"], a[href*="/mantenimientos/nuevo_libre"], a[href*="/mantenimientos/nuevo_mantenimiento"]');
    
    linksToUpdate.forEach(link => {
        const href = link.getAttribute('href');
        if (href && !href.includes('next=') && !href.includes('source=')) {
            const separator = href.includes('?') ? '&' : '?';
            const encodedCurrentUrl = encodeURIComponent(currentUrl);
            link.setAttribute('href', href + separator + 'next=' + encodedCurrentUrl);
        }
    });
}

// Inicializar cuando la página cargue
document.addEventListener('DOMContentLoaded', function() {
    setupBackNavigation();
    addNavigationParams();
});

// Función para que las rutas del backend puedan usar
window.getBackUrl = function() {
    const urlParams = new URLSearchParams(window.location.search);
    const nextUrl = urlParams.get('next');
    
    if (nextUrl) {
        return decodeURIComponent(nextUrl);
    }
    
    if (document.referrer && document.referrer !== window.location.href) {
        return document.referrer;
    }
    
    return '/dashboard';
};