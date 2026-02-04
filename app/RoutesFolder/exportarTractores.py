# app/RoutesFolder/exportarTractores.py

import pandas as pd
import io
from flask import Blueprint, Response, request
from app.security import role_required, ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA
from flask_login import login_required
from sqlalchemy import or_
# ⚠️ AJUSTA ESTAS IMPORTACIONES. Necesitas db, Tractor, Sucursal, y Propietario.
from app import db 
from app.models import Tractor, Sucursal, Propietario 
# Importamos datetime y timedelta para manejar la fecha de creación, si es necesario,
# aunque en este contexto de exportación solo necesitamos su uso en el modelo,
# no es estrictamente necesario aquí si no la usas en la lógica del script.


# El Blueprint debe llamarse 'tractores' para que url_for('tractores.exportar_tractores_excel') funcione.
tractor_export_bp = Blueprint('tractores', __name__) 

# ----------------------------------------------------------------------
# FUNCIÓN AUXILIAR (Se mantiene tal cual, es correcta)
# ----------------------------------------------------------------------
def get_propietario_name(propietario_id):
    """Retorna el nombre del propietario dado su ID, o 'N/A' si es nulo o no existe."""
    if propietario_id:
        # Usamos db.session.get() para una búsqueda por clave primaria eficiente
        propietario = db.session.get(Propietario, propietario_id)
        # Asumiendo que el campo es 'nombre' en el modelo Propietario
        return propietario.nombre if propietario else f'ID {propietario_id} No Encontrado'
    return 'N/A' # Retorna N/A si el ID es nulo o cero

@tractor_export_bp.route('/exportar_tractores_excel', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def exportar_tractores_excel():
    """
    Exporta la lista de todos los tractores, aplicando el filtro de búsqueda (q) 
    y mapeando todas las columnas definidas en el modelo Tractor.
    """
    query = request.args.get('q', '').strip()

    # 1. 🚨 CORRECCIÓN 1: Eliminamos el outerjoin(Propietario) para que el lookup por ID sea más eficiente.
    tractores_query = db.session.query(Tractor).outerjoin(Sucursal) 
    
    # Aplicar el filtro de búsqueda opcional (q)
    if query:
        # Filtro OR para buscar en múltiples columnas clave
        search_filter = or_(
            Tractor.serie.ilike(f'%{query}%'),
            Tractor.equipo.ilike(f'%{query}%'),
            Tractor.marca.ilike(f'%{query}%'),
            Tractor.modelo.ilike(f'%{query}%'),
            Tractor.estado.ilike(f'%{query}%'),
            Sucursal.ubicacion.ilike(f'%{query}%') # Búsqueda por ubicación de Sucursal
        )
        tractores_query = tractores_query.filter(search_filter)

    tractores_data = tractores_query.order_by(Tractor.serie.asc()).all()

    # Formato de fecha estándar para el Excel
    DATE_FORMAT = '%Y-%m-%d'
    DATETIME_FORMAT = '%Y-%m-%d %H:%M:%S'

    # 4. Preparar los datos incluyendo TODAS las columnas
    data_for_excel = []
    
    for tractor in tractores_data:
        
        # 2. 🚨 CORRECCIÓN 2: Usamos la función auxiliar para obtener el nombre
        nombre_propietario = get_propietario_name(tractor.propietario_id)
        
        data_for_excel.append({
            # Identificación y Modelo
            'ID': tractor.id,
            'Equipo': tractor.equipo or '-',
            'Marca': tractor.marca or '-',
            'Modelo': tractor.modelo or '-',
            'Año': tractor.ano,
            'Serie': tractor.serie or '-',
            
            # Estado y Situación
            'Estado': tractor.estado or '-',
            'Estado Pago(estadoP)': tractor.estadoP or '-',
            'Situación': tractor.situacion or '-',
            
            # Ubicación
            'Sucursal': tractor.sucursal.ubicacion if tractor.sucursal else 'N/A',
            'Ubicación Actual del tractor': tractor.ubicacionA or '-',
            'Empresa': tractor.empresa or '-',
            'Departamento': tractor.departamento or '-',
            
            # Motor
            'Motor Marca': tractor.motor_marca or '-',
            'Motor Modelo': tractor.motor_modelo or '-',
            'Motor Serie': tractor.motor_serie or '-',
            
            # Garantía y Fechas
            'ETA (eta)': tractor.eta.strftime(DATE_FORMAT) if tractor.eta else '-',
            'Garantía Fábrica (gta_fab)': tractor.gta_fab.strftime(DATE_FORMAT) if tractor.gta_fab else '-',
            'Garantía Horas (gta_horas)': tractor.gta_horas if tractor.gta_horas is not None else '-',
            'Garantía Vcto (gta_vcto)': tractor.gta_vcto.strftime(DATE_FORMAT) if tractor.gta_vcto else '-',
            
            'Fecha Salida': tractor.fecha_salida.strftime(DATE_FORMAT) if tractor.fecha_salida else '-',
            'Fecha Llegada': tractor.fecha_llegada.strftime(DATE_FORMAT) if tractor.fecha_llegada else '-',
            'Fecha Creación': tractor.fecha_creacion.strftime(DATETIME_FORMAT) if tractor.fecha_creacion else '-',
            
            # Propietario (USAMOS LA FUNCIÓN AUXILIAR)
            'Propietario ID': tractor.propietario_id or '-',
            'Propietario Nombre': nombre_propietario,
        })

    # 5. Generar Excel y configurar la respuesta.
    df = pd.DataFrame(data_for_excel)
    output = io.BytesIO()
    
    try:
        writer = pd.ExcelWriter(output, engine='xlsxwriter')
    except ImportError:
        writer = pd.ExcelWriter(output, engine='openpyxl')
        
    df.to_excel(writer, index=False, sheet_name='Tractores')
    writer.close()
    output.seek(0)
    
    nombre_archivo = f'Tractores_Export_{pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
    
    return Response(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={"Content-Disposition": f"attachment;filename={nombre_archivo}"}
    )

@tractor_export_bp.route('/exportar_stock_excel', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def exportar_stock_excel():
    """
    Exporta solo los tractores cuyo campo 'estado' sea 'Stock', 
    aplicando el filtro de búsqueda (q) opcional.
    """
    query = request.args.get('q', '').strip()

    # Consulta con join solo para Sucursal
    tractores_query = db.session.query(Tractor).outerjoin(Sucursal) 
    
    # 🚨 FILTRO CLAVE: Solo tractores con estado = 'Stock'
    tractores_query = tractores_query.filter(Tractor.estado == 'Stock')
    
    # Aplicar el filtro de búsqueda opcional (q)
    if query:
        # Filtro OR para buscar en múltiples columnas clave
        search_filter = or_(
            Tractor.serie.ilike(f'%{query}%'),
            Tractor.equipo.ilike(f'%{query}%'),
            Tractor.marca.ilike(f'%{query}%'),
            Tractor.modelo.ilike(f'%{query}%'),
            Sucursal.ubicacion.ilike(f'%{query}%')
        )
        tractores_query = tractores_query.filter(search_filter)

    tractores_data = tractores_query.order_by(Tractor.serie.asc()).all()

    # Formato de fecha estándar
    DATE_FORMAT = '%Y-%m-%d'
    DATETIME_FORMAT = '%Y-%m-%d %H:%M:%S'

    # 4. Preparar los datos
    data_for_excel = []
    
    for tractor in tractores_data:
        nombre_propietario = get_propietario_name(tractor.propietario_id)
        
        data_for_excel.append({
            # Identificación y Modelo
            'ID': tractor.id,
            'Equipo': tractor.equipo or '-',
            'Marca': tractor.marca or '-',
            'Modelo': tractor.modelo or '-',
            'Año': tractor.ano,
            'Serie': tractor.serie or '-',
            
            # Estado y Situación
            'Estado': tractor.estado or '-',
            '(estadoP)': tractor.estadoP or '-',
            'Situación': tractor.situacion or '-',
            
            # Ubicación
            'Sucursal': tractor.sucursal.ubicacion if tractor.sucursal else 'N/A',
            '(ubicacionA)': tractor.ubicacionA or '-',
            'Empresa': tractor.empresa or '-',
            'Departamento': tractor.departamento or '-',
            
            # Motor
            'Motor Marca': tractor.motor_marca or '-',
            'Motor Modelo': tractor.motor_modelo or '-',
            'Motor Serie': tractor.motor_serie or '-',
            
            # Garantía y Fechas
            'ETA (eta)': tractor.eta.strftime(DATE_FORMAT) if tractor.eta else '-',
            'Garantía Fábrica (gta_fab)': tractor.gta_fab.strftime(DATE_FORMAT) if tractor.gta_fab else '-',
            'Garantía Horas (gta_horas)': tractor.gta_horas if tractor.gta_horas is not None else '-',
            'Garantía Vcto (gta_vcto)': tractor.gta_vcto.strftime(DATE_FORMAT) if tractor.gta_vcto else '-',
            
            'Fecha Salida': tractor.fecha_salida.strftime(DATE_FORMAT) if tractor.fecha_salida else '-',
            'Fecha Llegada': tractor.fecha_llegada.strftime(DATE_FORMAT) if tractor.fecha_llegada else '-',
            'Fecha Creación': tractor.fecha_creacion.strftime(DATETIME_FORMAT) if tractor.fecha_creacion else '-',
            
            # Propietario (USAMOS LA FUNCIÓN AUXILIAR)
            'Propietario ID': tractor.propietario_id or '-',
            'Propietario Nombre': nombre_propietario,
        })

    # 5. Generar Excel y configurar la respuesta (misma lógica que antes)
    df = pd.DataFrame(data_for_excel)
    output = io.BytesIO()
    
    try:
        writer = pd.ExcelWriter(output, engine='xlsxwriter')
    except ImportError:
        writer = pd.ExcelWriter(output, engine='openpyxl')
        
    df.to_excel(writer, index=False, sheet_name='Tractores_Stock')
    writer.close()
    output.seek(0)
    
    nombre_archivo = f'Tractores_Stock_Export_{pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
    
    return Response(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={"Content-Disposition": f"attachment;filename={nombre_archivo}"}
    )

@tractor_export_bp.route('/exportar_vendidos_excel', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def exportar_vendidos_excel():
    """
    Exporta solo los tractores cuyo campo 'estado' sea 'Vendido', 
    aplicando el filtro de búsqueda (q) opcional.
    """
    query = request.args.get('q', '').strip()

    # Consulta con join solo para Sucursal
    tractores_query = db.session.query(Tractor).outerjoin(Sucursal) 
    
    # 🚨 FILTRO CLAVE: Solo tractores con estado = 'Vendido'
    tractores_query = tractores_query.filter(Tractor.estado == 'Vendido')
    
    # Aplicar el filtro de búsqueda opcional (q)
    if query:
        # Filtro OR para buscar en múltiples columnas clave
        search_filter = or_(
            Tractor.serie.ilike(f'%{query}%'),
            Tractor.equipo.ilike(f'%{query}%'),
            Tractor.marca.ilike(f'%{query}%'),
            Tractor.modelo.ilike(f'%{query}%'),
            Sucursal.ubicacion.ilike(f'%{query}%')
        )
        tractores_query = tractores_query.filter(search_filter)

    tractores_data = tractores_query.order_by(Tractor.serie.asc()).all()

    # Formato de fecha estándar
    DATE_FORMAT = '%Y-%m-%d'
    DATETIME_FORMAT = '%Y-%m-%d %H:%M:%S'

    # 4. Preparar los datos (Mismo mapeo que el anterior)
    data_for_excel = []
    
    for tractor in tractores_data:
        nombre_propietario = get_propietario_name(tractor.propietario_id)
        
        data_for_excel.append({
            # ... (Todos los campos del tractor) ...
            'ID': tractor.id,
            'Equipo': tractor.equipo or '-',
            'Marca': tractor.marca or '-',
            'Modelo': tractor.modelo or '-',
            'Año': tractor.ano,
            'Serie': tractor.serie or '-',
            'Estado': tractor.estado or '-',
            '(estadoP)': tractor.estadoP or '-',
            'Situación': tractor.situacion or '-',
            'Sucursal': tractor.sucursal.ubicacion if tractor.sucursal else 'N/A',
            '(ubicacionA)': tractor.ubicacionA or '-',
            'Empresa': tractor.empresa or '-',
            'Departamento': tractor.departamento or '-',
            'Motor Marca': tractor.motor_marca or '-',
            'Motor Modelo': tractor.motor_modelo or '-',
            'Motor Serie': tractor.motor_serie or '-',
            'ETA (eta)': tractor.eta.strftime(DATE_FORMAT) if tractor.eta else '-',
            'Garantía Fábrica (gta_fab)': tractor.gta_fab.strftime(DATE_FORMAT) if tractor.gta_fab else '-',
            'Garantía Horas (gta_horas)': tractor.gta_horas if tractor.gta_horas is not None else '-',
            'Garantía Vcto (gta_vcto)': tractor.gta_vcto.strftime(DATE_FORMAT) if tractor.gta_vcto else '-',
            'Fecha Salida': tractor.fecha_salida.strftime(DATE_FORMAT) if tractor.fecha_salida else '-',
            'Fecha Llegada': tractor.fecha_llegada.strftime(DATE_FORMAT) if tractor.fecha_llegada else '-',
            'Fecha Creación': tractor.fecha_creacion.strftime(DATETIME_FORMAT) if tractor.fecha_creacion else '-',
            'Propietario ID': tractor.propietario_id or '-',
            'Propietario Nombre': nombre_propietario,
        })

    # 5. Generar Excel y configurar la respuesta
    df = pd.DataFrame(data_for_excel)
    output = io.BytesIO()
    
    try:
        writer = pd.ExcelWriter(output, engine='xlsxwriter')
    except ImportError:
        writer = pd.ExcelWriter(output, engine='openpyxl')
        
    df.to_excel(writer, index=False, sheet_name='Tractores_Vendidos')
    writer.close()
    output.seek(0)
    
    nombre_archivo = f'Tractores_Vendidos_Export_{pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
    
    return Response(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={"Content-Disposition": f"attachment;filename={nombre_archivo}"}
    )

@tractor_export_bp.route('/exportar_transito_excel', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def exportar_transito_excel():
    """
    Exporta solo los tractores cuyo campo 'estado' sea 'Tránsito', 
    aplicando el filtro de búsqueda (q) opcional.
    """
    query = request.args.get('q', '').strip()

    # Consulta con join solo para Sucursal
    tractores_query = db.session.query(Tractor).outerjoin(Sucursal) 
    
    # 🚨 FILTRO CLAVE: Solo tractores con estado = 'Tránsito'
    tractores_query = tractores_query.filter(Tractor.estado == 'Tránsito')
    
    # Aplicar el filtro de búsqueda opcional (q)
    if query:
        # Filtro OR para buscar en múltiples columnas clave
        search_filter = or_(
            Tractor.serie.ilike(f'%{query}%'),
            Tractor.equipo.ilike(f'%{query}%'),
            Tractor.marca.ilike(f'%{query}%'),
            Tractor.modelo.ilike(f'%{query}%'),
            Sucursal.ubicacion.ilike(f'%{query}%')
        )
        tractores_query = tractores_query.filter(search_filter)

    tractores_data = tractores_query.order_by(Tractor.serie.asc()).all()

    # Formato de fecha estándar
    DATE_FORMAT = '%Y-%m-%d'
    DATETIME_FORMAT = '%Y-%m-%d %H:%M:%S'

    # 4. Preparar los datos (Mismo mapeo que el anterior)
    data_for_excel = []
    
    for tractor in tractores_data:
        nombre_propietario = get_propietario_name(tractor.propietario_id)
        
        data_for_excel.append({
            # ... (Todos los campos del tractor, copiados de las funciones anteriores) ...
            'ID': tractor.id,
            'Equipo': tractor.equipo or '-',
            'Marca': tractor.marca or '-',
            'Modelo': tractor.modelo or '-',
            'Año': tractor.ano,
            'Serie': tractor.serie or '-',
            'Estado': tractor.estado or '-',
            '(estadoP)': tractor.estadoP or '-',
            'Situación': tractor.situacion or '-',
            'Sucursal': tractor.sucursal.ubicacion if tractor.sucursal else 'N/A',
            '(ubicacionA)': tractor.ubicacionA or '-',
            'Empresa': tractor.empresa or '-',
            'Departamento': tractor.departamento or '-',
            'Motor Marca': tractor.motor_marca or '-',
            'Motor Modelo': tractor.motor_modelo or '-',
            'Motor Serie': tractor.motor_serie or '-',
            'ETA (eta)': tractor.eta.strftime(DATE_FORMAT) if tractor.eta else '-',
            'Garantía Fábrica (gta_fab)': tractor.gta_fab.strftime(DATE_FORMAT) if tractor.gta_fab else '-',
            'Garantía Horas (gta_horas)': tractor.gta_horas if tractor.gta_horas is not None else '-',
            'Garantía Vcto (gta_vcto)': tractor.gta_vcto.strftime(DATE_FORMAT) if tractor.gta_vcto else '-',
            'Fecha Salida': tractor.fecha_salida.strftime(DATE_FORMAT) if tractor.fecha_salida else '-',
            'Fecha Llegada': tractor.fecha_llegada.strftime(DATE_FORMAT) if tractor.fecha_llegada else '-',
            'Fecha Creación': tractor.fecha_creacion.strftime(DATETIME_FORMAT) if tractor.fecha_creacion else '-',
            'Propietario ID': tractor.propietario_id or '-',
            'Propietario Nombre': nombre_propietario,
        })

    # 5. Generar Excel y configurar la respuesta
    df = pd.DataFrame(data_for_excel)
    output = io.BytesIO()
    
    try:
        writer = pd.ExcelWriter(output, engine='xlsxwriter')
    except ImportError:
        writer = pd.ExcelWriter(output, engine='openpyxl')
        
    df.to_excel(writer, index=False, sheet_name='Tractores_Transito')
    writer.close()
    output.seek(0)
    
    nombre_archivo = f'Tractores_Transito_Export_{pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
    
    return Response(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={"Content-Disposition": f"attachment;filename={nombre_archivo}"}
    )

@tractor_export_bp.route('/exportar_alquilados_excel', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def exportar_alquilados_excel():
    """
    Exporta solo los tractores cuyo campo 'estado' sea 'Alquilado', 
    aplicando el filtro de búsqueda (q) opcional.
    """
    query = request.args.get('q', '').strip()

    # Consulta con join solo para Sucursal
    tractores_query = db.session.query(Tractor).outerjoin(Sucursal) 
    
    # 🚨 FILTRO CLAVE: Solo tractores con estado = 'Alquilado'
    tractores_query = tractores_query.filter(Tractor.estado == 'Alquilado')
    
    # Aplicar el filtro de búsqueda opcional (q)
    if query:
        # Filtro OR para buscar en múltiples columnas clave
        search_filter = or_(
            Tractor.serie.ilike(f'%{query}%'),
            Tractor.equipo.ilike(f'%{query}%'),
            Tractor.marca.ilike(f'%{query}%'),
            Tractor.modelo.ilike(f'%{query}%'),
            Sucursal.ubicacion.ilike(f'%{query}%')
        )
        tractores_query = tractores_query.filter(search_filter)

    tractores_data = tractores_query.order_by(Tractor.serie.asc()).all()

    # Formato de fecha estándar
    DATE_FORMAT = '%Y-%m-%d'
    DATETIME_FORMAT = '%Y-%m-%d %H:%M:%S'

    # 4. Preparar los datos (Mismo mapeo que los anteriores)
    data_for_excel = []
    
    for tractor in tractores_data:
        nombre_propietario = get_propietario_name(tractor.propietario_id)
        
        data_for_excel.append({
            # ... (Todos los campos del tractor) ...
            'ID': tractor.id,
            'Equipo': tractor.equipo or '-',
            'Marca': tractor.marca or '-',
            'Modelo': tractor.modelo or '-',
            'Año': tractor.ano,
            'Serie': tractor.serie or '-',
            'Estado': tractor.estado or '-',
            '(estadoP)': tractor.estadoP or '-',
            'Situación': tractor.situacion or '-',
            'Sucursal': tractor.sucursal.ubicacion if tractor.sucursal else 'N/A',
            '(ubicacionA)': tractor.ubicacionA or '-',
            'Empresa': tractor.empresa or '-',
            'Departamento': tractor.departamento or '-',
            'Motor Marca': tractor.motor_marca or '-',
            'Motor Modelo': tractor.motor_modelo or '-',
            'Motor Serie': tractor.motor_serie or '-',
            'ETA (eta)': tractor.eta.strftime(DATE_FORMAT) if tractor.eta else '-',
            'Garantía Fábrica (gta_fab)': tractor.gta_fab.strftime(DATE_FORMAT) if tractor.gta_fab else '-',
            'Garantía Horas (gta_horas)': tractor.gta_horas if tractor.gta_horas is not None else '-',
            'Garantía Vcto (gta_vcto)': tractor.gta_vcto.strftime(DATE_FORMAT) if tractor.gta_vcto else '-',
            'Fecha Salida': tractor.fecha_salida.strftime(DATE_FORMAT) if tractor.fecha_salida else '-',
            'Fecha Llegada': tractor.fecha_llegada.strftime(DATE_FORMAT) if tractor.fecha_llegada else '-',
            'Fecha Creación': tractor.fecha_creacion.strftime(DATETIME_FORMAT) if tractor.fecha_creacion else '-',
            'Propietario ID': tractor.propietario_id or '-',
            'Propietario Nombre': nombre_propietario,
        })

    # 5. Generar Excel y configurar la respuesta
    df = pd.DataFrame(data_for_excel)
    output = io.BytesIO()
    
    try:
        writer = pd.ExcelWriter(output, engine='xlsxwriter')
    except ImportError:
        writer = pd.ExcelWriter(output, engine='openpyxl')
        
    df.to_excel(writer, index=False, sheet_name='Tractores_Alquilados')
    writer.close()
    output.seek(0)
    
    nombre_archivo = f'Tractores_Alquilados_Export_{pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
    
    return Response(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={"Content-Disposition": f"attachment;filename={nombre_archivo}"}
    )