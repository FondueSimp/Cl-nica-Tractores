from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, session, Response
from app import db
from datetime import datetime
# Importaciones de Modelos y Seguridad (AJUSTA LAS RUTAS SI ES NECESARIO)
from app.models import Tractor, Propietario, Mantenimiento, Usuario, Rol 
from flask_login import login_required, current_user
from sqlalchemy.orm import joinedload, aliased # 👈 Agregamos aliased
from sqlalchemy.exc import IntegrityError, SQLAlchemyError 
from werkzeug.exceptions import NotFound
from sqlalchemy import or_, cast, String, and_, extract
import pandas as pd
import io
from datetime import timedelta, timezone 

# ⭐ IMPORTA ESTO DESDE TU ARCHIVO DE SEGURIDAD (Descomentar si lo necesitas)
# from app.security import role_required, ROLE_ADMIN, ROLE_GERENTE, ROLE_MECANICO, ROLE_ASESOR 

# =================================================================
# DEFINICIÓN DEL BLUEPRINT 
# =================================================================
mantenimientos_export_bp = Blueprint('export_mantenimientos', __name__) 

# --- La función auxiliar para exportar excel---
def get_user_name(user_id):
    """Busca el nombre de un usuario por su ID."""
    if user_id:
        # Usamos db.session.get para buscar por PK
        user = db.session.get(Usuario, user_id)
        return user.nombre_persona if user else 'ID No Encontrado'
    return '-'
# -----------------------------------------------------


# =================================================================
# FUNCIÓN AUXILIAR: Obtener Usuarios por Rol (No usada en exportación, pero mantenida)
# =================================================================
def get_mecanicos():
    """Busca todos los usuarios que tienen el rol 'Mecánico'."""
    try:
        mecanico_role = Rol.query.filter_by(nombre='Mecánico').first()
        if mecanico_role:
            return Usuario.query.filter_by(rol_id=mecanico_role.id).all()
    except SQLAlchemyError as e:
        print(f"Error al obtener mecánicos: {e}")
    return []

# =================================================================
# FUNCIÓN AUXILIAR: Convertir Fecha de String a Date (No usada en exportación, pero mantenida)
# =================================================================
def parse_date(date_str):
    """Convierte una cadena de fecha 'YYYY-MM-DD' a un objeto date o None."""
    return datetime.strptime(date_str, '%Y-%m-%d').date() if date_str else None

# =================================================================
# FUNCIÓN AUXILIAR: Mapear datos a formato Excel
# Se utiliza en todas las rutas de exportación para evitar repetición de código.
# =================================================================
def map_mantenimiento_to_dict(mant):
    """Mapea un objeto Mantenimiento a un diccionario con todos los campos para Excel."""
    
    # Obtener nombres de Usuario (Técnicos/Ayudantes) y Propietario
    nombre_tecnico = get_user_name(mant.tecnico_principal_id)
    nombre_ayudante_1 = get_user_name(mant.ayudante_1_id)
    nombre_ayudante_2 = get_user_name(mant.ayudante_2_id)
    nombre_propietario = mant.propietario.nombre if mant.propietario else 'N/A'
    
    # Obtener datos del tractor (si existe)
    serie_tractor = mant.tractor.serie if mant.tractor else 'N/A'
    equipo_tractor = mant.tractor.equipo if mant.tractor else 'N/A'
    marca_tractor = mant.tractor.marca if mant.tractor else 'N/A'
    # Intenta obtener 'modelo' o 'modelo_tractor'
    modelo_tractor = (getattr(mant.tractor, 'modelo', None) or
                      getattr(mant.tractor, 'modelo_tractor', None) or
                      'N/A') if mant.tractor else 'N/A'
    
    return {
        # Datos del Mantenimiento
        'ID Mantenimiento': mant.id,
        'Serie Tractor': serie_tractor,
        'Equipo': equipo_tractor,
        'Marca': marca_tractor,
        'Modelo Tractor': modelo_tractor,
        'Requerimiento': mant.requerimiento or '-',
        'Código Requerimiento': mant.codigo_requerimiento or '-', # NUEVO CAMPO
        'Horometro': mant.horometro if mant.horometro is not None else '-',
        'OT': mant.OT or '-',
        'Estado': mant.estado or '-',
        
        # Personal
        'Técnico Principal': nombre_tecnico,
        'Ayudante 1': nombre_ayudante_1,
        'Ayudante 2': nombre_ayudante_2,
        'Propietario': nombre_propietario,
        
        # Fechas y Horas
        'Fecha Creación': mant.fecha_creacion.strftime('%Y-%m-%d %H:%M:%S') if mant.fecha_creacion else '-',
        'Fecha Inicio': mant.fecha_inicio.strftime('%Y-%m-%d') if mant.fecha_inicio else '-',
        'Hora Inicio': mant.hora_inicio or '-', # NUEVO CAMPO
        'Fecha Fin': mant.fecha_fin.strftime('%Y-%m-%d') if mant.fecha_fin else '-',
        'Hora Fin': mant.hora_fin or '-', # NUEVO CAMPO
        
        # Ubicación del Servicio (NUEVOS CAMPOS)
        'Departamento Servicio': mant.departamento_servicio or '-',
        'Provincia Servicio': mant.provincia_servicio or '-',
        'Distrito Servicio': mant.distrito_servicio or '-',
        'Dirección Servicio': mant.direccion_servicio or '-',
        
        # Observaciones
        'Observación Postventa': mant.observacion_postventa or '-',
        'Observación Mecánico': mant.observacion_mecanico or '-',
        'Recomendaciones': mant.recomendaciones or '-', # NUEVO CAMPO
        
        # Gastos y Facturación
        'Total Gastos': mant.total_gastos if mant.total_gastos is not None else 0.00,
        'Total Viáticos': mant.total_viaticos if mant.total_viaticos is not None else 0.00,
        '(total_gastosD)': mant.total_gastosD if mant.total_gastosD is not None else 0.00,
        'Factura': mant.factura or '-',
        'Moneda Factura': mant.moneda_factura or '-',
        'Monto Factura': mant.monto_factura if mant.monto_factura is not None else 0.00,
    }

# =================================================================
# FUNCIÓN AUXILIAR: Generar y Devolver Respuesta Excel
# =================================================================
def generate_excel_response(data, sheet_name, filename_prefix):
    """Crea el DataFrame, genera el archivo Excel en memoria y devuelve la respuesta de Flask."""
    df = pd.DataFrame(data)
    output = io.BytesIO()
    
    # Generar el archivo Excel
    try:
        # Intenta usar xlsxwriter
        writer = pd.ExcelWriter(output, engine='xlsxwriter')
    except ImportError:
        # Si no está, usa openpyxl
        writer = pd.ExcelWriter(output, engine='openpyxl')
        
    df.to_excel(writer, index=False, sheet_name=sheet_name)
    writer.close()
    output.seek(0)
    
    nombre_archivo = f'{filename_prefix}_{pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
    
    return Response(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={"Content-Disposition": f"attachment;filename={nombre_archivo}"}
    )

# =================================================================
# FUNCIÓN CENTRAL DE BÚSQUEDA (Refactorizada para evitar repetición)
# =================================================================
def get_mantenimientos_query_with_search(query, estado=None):
    """
    Crea la consulta base y aplica el filtro de búsqueda.
    Usa un alias para buscar por el nombre del técnico principal correctamente.
    """
    # 1. Crear Alias para el Técnico Principal
    TecnicoPrincipal = aliased(Usuario, name='TecnicoPrincipal')
    
    # 2. Base Query y Joins
    mantenimientos_query = db.session.query(Mantenimiento).outerjoin(Tractor)
    # Join con el alias del Técnico Principal usando la relación
    mantenimientos_query = mantenimientos_query.outerjoin(TecnicoPrincipal, Mantenimiento.tecnico_principal)

    # 3. Filtro de Estado (si se proporciona)
    if estado:
        mantenimientos_query = mantenimientos_query.filter(Mantenimiento.estado == estado)

    # 4. Filtro de Búsqueda General
    if query:
        search_filter = (
            Mantenimiento.requerimiento.ilike(f'%{query}%') |
            Mantenimiento.estado.ilike(f'%{query}%') |
            # 💡 SOLUCIÓN: Usar el alias del Usuario y la columna de nombre
            TecnicoPrincipal.nombre_persona.ilike(f'%{query}%') |
            Tractor.serie.ilike(f'%{query}%') 
        )
        mantenimientos_query = mantenimientos_query.filter(search_filter)
        
    return mantenimientos_query.order_by(Mantenimiento.id.asc())

# =================================================================
# RUTAS DE EXPORTACIÓN (Usando la nueva función auxiliar)
# =================================================================

# ⚙️ Ruta 1: EXPORTAR TODOS
@mantenimientos_export_bp.route('/exportar_excel', methods=['GET'])
def exportar_mantenimientos_excel():
    query = request.args.get('q', '').strip()
    mantenimientos_query = get_mantenimientos_query_with_search(query)
    
    mantenimientos_data = mantenimientos_query.all()
    data_for_excel = [map_mantenimiento_to_dict(mant) for mant in mantenimientos_data]

    return generate_excel_response(data_for_excel, 'Todos_Mantenimientos', 'Mantenimientos_Export')


# ❌ Ruta 2: EXPORTAR CANCELADOS
@mantenimientos_export_bp.route('/exportar_cancelados_excel', methods=['GET'])
def exportar_cancelados_excel():
    query = request.args.get('q', '').strip()
    mantenimientos_query = get_mantenimientos_query_with_search(query, estado='Cancelado')

    mantenimientos_data = mantenimientos_query.all()
    data_for_excel = [map_mantenimiento_to_dict(mant) for mant in mantenimientos_data]
    
    return generate_excel_response(data_for_excel, 'Cancelados', 'Mantenimientos_Cancelados_Export')


# ✅ Ruta 3: EXPORTAR COMPLETADOS
@mantenimientos_export_bp.route('/exportar_completados_excel', methods=['GET'])
def exportar_completados_excel():
    query = request.args.get('q', '').strip()
    mantenimientos_query = get_mantenimientos_query_with_search(query, estado='Completado')
    
    mantenimientos_data = mantenimientos_query.all()
    data_for_excel = [map_mantenimiento_to_dict(mant) for mant in mantenimientos_data]

    return generate_excel_response(data_for_excel, 'Completados', 'Mantenimientos_Completados_Export')


# 🧑‍🔧 Ruta 4: EXPORTAR ASIGNADOS
@mantenimientos_export_bp.route('/exportar_asignados_excel', methods=['GET'])
def exportar_asignados_excel():
    query = request.args.get('q', '').strip()
    mantenimientos_query = get_mantenimientos_query_with_search(query, estado='Asignado')
    
    mantenimientos_data = mantenimientos_query.all()
    data_for_excel = [map_mantenimiento_to_dict(mant) for mant in mantenimientos_data]

    return generate_excel_response(data_for_excel, 'Asignados', 'Mantenimientos_Asignados_Export')


# 🕒 Ruta 5: EXPORTAR PENDIENTES
@mantenimientos_export_bp.route('/exportar_pendientes_excel', methods=['GET'])
def exportar_pendientes_excel():
    query = request.args.get('q', '').strip()
    mantenimientos_query = get_mantenimientos_query_with_search(query, estado='Pendiente')
    
    mantenimientos_data = mantenimientos_query.all()
    data_for_excel = [map_mantenimiento_to_dict(mant) for mant in mantenimientos_data]

    return generate_excel_response(data_for_excel, 'Pendientes', 'Mantenimientos_Pendientes_Export')


# ⏳ Ruta 6: EXPORTAR EN CURSO
@mantenimientos_export_bp.route('/exportar_curso_excel', methods=['GET'])
def exportar_curso_excel():
    query = request.args.get('q', '').strip()
    mantenimientos_query = get_mantenimientos_query_with_search(query, estado='En Curso')
    
    mantenimientos_data = mantenimientos_query.all()
    data_for_excel = [map_mantenimiento_to_dict(mant) for mant in mantenimientos_data]

    return generate_excel_response(data_for_excel, 'EnCurso', 'Mantenimientos_En_Curso_Export')


# 🆕 Ruta 7: EXPORTAR NO ASIGNADOS (NUEVA RUTA)
@mantenimientos_export_bp.route('/exportar_no_asignados_excel', methods=['GET'])
def exportar_no_asignados_excel():
    query = request.args.get('q', '').strip()
    mantenimientos_query = get_mantenimientos_query_with_search(query, estado='No Asignado')
    
    mantenimientos_data = mantenimientos_query.all()
    data_for_excel = [map_mantenimiento_to_dict(mant) for mant in mantenimientos_data]

    return generate_excel_response(data_for_excel, 'NoAsignados', 'Mantenimientos_No_Asignados_Export')


# 🏁 Ruta 8: EXPORTAR FINALIZADOS (NUEVA RUTA)
@mantenimientos_export_bp.route('/exportar_finalizados_excel', methods=['GET'])
def exportar_finalizados_excel():
    query = request.args.get('q', '').strip()
    mantenimientos_query = get_mantenimientos_query_with_search(query, estado='Finalizado')

    mantenimientos_data = mantenimientos_query.all()
    data_for_excel = [map_mantenimiento_to_dict(mant) for mant in mantenimientos_data]

    return generate_excel_response(data_for_excel, 'Finalizados', 'Mantenimientos_Finalizados_Export')