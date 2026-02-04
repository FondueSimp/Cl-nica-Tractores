from flask import request, url_for, session
from urllib.parse import urlparse
from flask_login import current_user

def get_back_url(default_route='dashboard', source_param=None):
    """
    Función universal para generar URL de retorno inteligente
    
    Args:
        default_route (str): Ruta por defecto si no se encuentra otra
        source_param (str): Parámetro source específico a usar
        
    Returns:
        str: URL de retorno apropiada
    """
    
    # Prioridad 1: Parámetro 'next' en la URL
    next_url = request.args.get('next')
    if next_url:
        # Validar que sea una URL segura del mismo dominio
        try:
            parsed = urlparse(next_url)
            if not parsed.netloc or parsed.netloc == request.host:
                return next_url
        except:
            pass
    
    # Prioridad 2: Parámetro 'source' específico o de la URL
    source = source_param or request.args.get('source')
    if source:
        # Normaliza alias comunes y mapea a endpoints
        source_url_map = {
            # Tractores (endpoints directos)
            'tractores': 'tractores',
            'tractores_stock': 'tractores_stock',
            'tractores_vendidos': 'tractores_vendidos',
            'tractores_alquilados': 'tractores_alquilados',
            'tractores_transito': 'tractores_transito',
            'tractores_credito': 'credito.tractores_credito',
            # Alias cortos usados como 'source'
            'stock': 'tractores_stock',
            'vendidos': 'tractores_vendidos',
            'alquilados': 'tractores_alquilados',
            'transito': 'tractores_transito',
            'credito': 'credito.tractores_credito',
            # Mantenimientos
            'mantenimientos': 'mantenimientos.lista_mantenimientos',
            'mantenimientos.lista_mantenimientos': 'mantenimientos.lista_mantenimientos',
            'mantenimientos.lista_pendientes': 'mantenimientos.lista_pendientes',
            'mantenimientos.lista_curso': 'mantenimientos.lista_curso',
            'mantenimientos.lista_completados': 'mantenimientos.lista_completados',
            'mantenimientos.lista_cancelados': 'mantenimientos.lista_cancelados',
            'mantenimientos.lista_asignados': 'mantenimientos.lista_asignados',
            # Otros listados
            'deudas': 'deuda.lista_deudas',
            'propietarios': 'propietarios.lista_propietarios',
            'usuarios': 'usuarios.lista_usuarios',
            'sucursales': 'sucursales.lista_sucursales',
            'oservicios': 'oservicios.lista_servicios'
        }
        
        if source in source_url_map:
            try:
                return url_for(source_url_map[source])
            except:
                # Si hay error al generar la URL, continúa con las siguientes prioridades
                pass
    
    # Prioridad 3: Session last_visited_page
    last_page = session.get('last_visited_page')
    if last_page and last_page != request.url:
        return last_page
    
    # Prioridad 4: Referrer seguro
    if request.referrer:
        try:
            parsed = urlparse(request.referrer)
            if not parsed.netloc or parsed.netloc == request.host:
                # No volver a la misma página
                if request.referrer != request.url:
                    return request.referrer
        except:
            pass
    
    # Prioridad 5: Default route
    try:
        if default_route == 'dashboard':
            if (
                getattr(current_user, 'is_authenticated', False)
                and getattr(current_user, 'rol', None)
                and current_user.rol.nombre == 'cobranza'
            ):
                return url_for('deuda.lista_deudas')
            return url_for('dashboard')
        else:
            return url_for(default_route)
    except:
        # Si falla al generar la URL por defecto, usar dashboard como último recurso
        try:
            if (
                getattr(current_user, 'is_authenticated', False)
                and getattr(current_user, 'rol', None)
                and current_user.rol.nombre == 'cobranza'
            ):
                return url_for('deuda.lista_deudas')
            return url_for('dashboard')
        except:
            # Si todo falla, devolver URL relativa
            if (
                getattr(current_user, 'is_authenticated', False)
                and getattr(current_user, 'rol', None)
                and current_user.rol.nombre == 'cobranza'
            ):
                return '/tractores/deudas/'
            return '/dashboard'

def set_navigation_context():
    """
    Guarda la página actual en sesión para navegación posterior
    Debe llamarse en las rutas de listado principales
    """
    # Solo guardar páginas de listado, no formularios o acciones
    if request.method == 'GET' and not any(x in request.path for x in ['/nueva', '/editar', '/eliminar']):
        session['last_visited_page'] = request.url

def add_navigation_params(url, next_url=None):
    """
    Añade parámetros de navegación a una URL
    
    Args:
        url (str): URL base
        next_url (str): URL de retorno específica
        
    Returns:
        str: URL con parámetros de navegación
    """
    if next_url is None:
        next_url = request.url
    
    separator = '&' if '?' in url else '?'
    return f"{url}{separator}next={next_url}"

# Función para usar en templates
def get_template_back_url(default='dashboard', source=None):
    """
    Versión simplificada para usar en templates
    """
    try:
        return get_back_url(default, source)
    except Exception as e:
        # En caso de error, usar URL relativa como fallback
        print(f"Error en get_template_back_url: {e}")
        if default == 'dashboard':
            return '/dashboard'
        else:
            # Mapeo de fallback para casos comunes
            fallback_map = {
                'mantenimientos.lista_mantenimientos': '/tractores/mantenimientos',
                'propietarios.lista_propietarios': '/tractores/propietarios',
                'usuarios.lista_usuarios': '/administracion/usuarios',
                'sucursales.lista_sucursales': '/tractores/sucursales',
                'oservicios.lista_servicios': '/servicios/otros',
                'credito.tractores_credito': '/tractores/credito',
                'deuda.lista_deudas': '/tractores/deudas',
                'tractores': '/tractores',
                'tractores_stock': '/tractores/stock',
                'tractores_vendidos': '/tractores/vendidos',
                'tractores_alquilados': '/tractores/alquilados',
                'tractores_transito': '/tractores/transito'
            }
            return fallback_map.get(default, '/dashboard')