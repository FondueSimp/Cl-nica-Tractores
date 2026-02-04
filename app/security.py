# app/security.py

from functools import wraps
from flask import abort, redirect, url_for
from flask_login import current_user

# --- Constantes de roles ---
ROLE_ADMIN = "admin"
ROLE_GERENTE = "gerente"
ROLE_ASESOR = "asesor"
ROLE_MECANICO = "mecanico"
# Nuevo rol de cobranza
ROLE_COBRANZA = "cobranza"


# --- Decoradores ---
def role_required(*allowed_roles):
    """
    Verifica que el usuario actual tenga uno de los roles permitidos.
    Uso: @role_required('admin', 'gerente')
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # 1. Verificar si el usuario está autenticado
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            
            # 2. Verificar si el usuario tiene un rol asignado
            if not current_user.rol:
                # Si el usuario no tiene rol, prohíbe el acceso
                return abort(403) # 403 Forbidden
            
            # 3. Verificar si el rol del usuario está en la lista de roles permitidos
            user_role = (current_user.rol.nombre or '').strip().lower()
            normalized_allowed = {(role or '').strip().lower() for role in allowed_roles}
            if user_role not in normalized_allowed:
                # Si el rol no coincide, prohíbe el acceso
                return abort(403) # 403 Forbidden
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator