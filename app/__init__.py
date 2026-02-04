# app/__init__.py
from flask import Flask
from config import Config
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

# Inicializa la instancia de la aplicación
app = Flask(__name__)
app.config.from_object(Config)

# Inicializa la instancia de la base de datos
db = SQLAlchemy(app)

# Configura Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'  # La ruta a la página de login
login_manager.login_message = 'Por favor, inicia sesión para acceder a esta página.'
login_manager.login_message_category = 'info'

# Exponer utilidades de navegación en templates
from app.navigation_utils import get_template_back_url
app.jinja_env.globals.update(get_back_url=get_template_back_url)

# Filtro personalizado para formatear números con comas
@app.template_filter('format_number')
def format_number_filter(value):
    """Formatea un número con separadores de miles usando comas"""
    try:
        # Convierte a float si es string
        if isinstance(value, str):
            value = float(value)
        # Formatea con comas como separador de miles y 2 decimales
        return "{:,.2f}".format(float(value))
    except (ValueError, TypeError):
        return value

# Moved the imports to the end to avoid circular imports
from app import models, routes
from app.models import Usuario
from app.RoutesFolder.contratos import contratos_bp

@login_manager.user_loader
def load_user(user_id):
    return Usuario.query.get(int(user_id))

# Registro de Blueprints
app.register_blueprint(contratos_bp)