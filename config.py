import os
from dotenv import load_dotenv

# Carga las variables de entorno desde el archivo .env
load_dotenv()

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY')
    from datetime import timedelta    
    # Obtén las credenciales de la base de datos de las variables de entorno
    MYSQL_USER = os.getenv('MYSQL_USER')
    MYSQL_PASSWORD = os.getenv('MYSQL_PASSWORD')
    MYSQL_HOST = os.getenv('MYSQL_HOST')
    MYSQL_DB = os.getenv('MYSQL_DB')
    
    # Construye la URI de conexión de la base de datos
    # Fuerza UTF-8 completo para tildes/ñ/emojis en toda la app
    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}/{MYSQL_DB}?charset=utf8mb4"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Estabilidad de conexión MySQL tras inactividad
    # Evita "MySQL server has gone away" y reconecta si la conexión está rota
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 1800,  # 30 min
        # Asegura negociación de conexión en utf8mb4 y unicode en PyMySQL
        "connect_args": {"charset": "utf8mb4", "use_unicode": True},
    }

    # Sesiones y cookies (por defecto para toda la app)
    SESSION_PERMANENT = True
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)
    SESSION_REFRESH_EACH_REQUEST = True

    # Flask-Login "remember me"
    REMEMBER_COOKIE_DURATION = timedelta(hours=2)
    REMEMBER_COOKIE_REFRESH_EACH_REQUEST = True
    REMEMBER_COOKIE_SECURE = False  # HTTP en LAN
    REMEMBER_COOKIE_SAMESITE = "Lax"

    # CSRF (formularios) — ampliar ventana para evitar expiración rápida
    WTF_CSRF_TIME_LIMIT = 60 * 60 * 8  # 8 horas