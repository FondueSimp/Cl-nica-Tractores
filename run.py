from app import app
from datetime import timedelta
from app.RoutesFolder.sucursales import sucursales_bp
from app.RoutesFolder.propietarios import propietarios_bp
from app.RoutesFolder.mantenimientos import mantenimientos_bp
from app.RoutesFolder.usuarios import usuarios_bp
from app.RoutesFolder.oservicios import oservicios_bp
from app.RoutesFolder.exportarTractores import tractor_export_bp
from app.RoutesFolder.exportarMantenimientos import mantenimientos_export_bp
from app.RoutesFolder.credito import credito_bp
from app.RoutesFolder.deuda import deuda_bp
from app.RoutesFolder.pagos import pagos_bp
from app.RoutesFolder.mantenimiento_estados import mantenimiento_bp
from app.RoutesFolder.llamadas import llamadas_bp
from app.navigation_utils import get_template_back_url

app.register_blueprint(sucursales_bp, url_prefix='/tractores/sucursales')
app.register_blueprint(propietarios_bp, url_prefix='/tractores/propietarios') 
app.register_blueprint(mantenimientos_bp, url_prefix='/tractores/mantenimientos')
app.register_blueprint(usuarios_bp, url_prefix='/administracion/usuarios') 
app.register_blueprint(oservicios_bp, url_prefix='/servicios/otros')
app.register_blueprint(tractor_export_bp)
app.register_blueprint(mantenimientos_export_bp)
app.register_blueprint(credito_bp)
app.register_blueprint(deuda_bp, url_prefix='/tractores/deudas')
app.register_blueprint(pagos_bp, url_prefix='/tractores/pagos')
app.register_blueprint(mantenimiento_bp, url_prefix='/administracion/mantenimiento')
app.register_blueprint(llamadas_bp, url_prefix='/crm/llamadas')

# Context processor para funciones de navegación
@app.context_processor
def inject_navigation_utils():
    return {
        'get_back_url': get_template_back_url
    }

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=False,   # ← en LAN/HTTP
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=2)
)

if __name__ == '__main__':
    app.run(host="127.0.0.1", port=5000, debug=True)