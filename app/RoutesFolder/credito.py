
from flask import Blueprint, render_template, request, send_file, url_for
from flask_login import login_required
from app.models import Tractor, Deudas, Propietario, Contrato
from sqlalchemy import or_
from sqlalchemy.orm import joinedload
from app import db
import pandas as pd
from io import BytesIO
from datetime import datetime
from app.security import role_required, ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA

credito_bp = Blueprint('credito', __name__)

@credito_bp.route('/tractores/credito')
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def tractores_credito():
    page = request.args.get('page', 1, type=int)
    per_page = 10  # Número de items por página
    search_query = request.args.get('q', '')

    # Query base para tractores en crédito con joins y precargas
    query = db.session.query(Tractor).outerjoin(Propietario).options(
        joinedload(Tractor.propietario)
    ).filter(Tractor.estadoP == 'Crédito')

    # Aplicar búsqueda si existe
    if search_query:
        query = query.filter(
            or_(
                Tractor.serie.ilike(f'%{search_query}%'),
                Tractor.modelo.ilike(f'%{search_query}%'),
                Tractor.marca.ilike(f'%{search_query}%'),
                Tractor.situacion.ilike(f'%{search_query}%'),
                Tractor.equipo.ilike(f'%{search_query}%'),
                Propietario.nombre.ilike(f'%{search_query}%')
            )
        )

    # Paginar resultados
    tractores = query.paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('insides/tractores_credito.html', 
                         title='Tractores en Crédito',
                         tractores=tractores)

@credito_bp.route('/tractores/credito/exportar_excel')
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def exportar_credito_excel():
    search_query = request.args.get('q', '')
    
    # Query base para tractores en crédito
    query = Tractor.query.filter_by(estadoP='Crédito')
    
    # Aplicar búsqueda si existe
    if search_query:
        query = query.filter(
            or_(
                Tractor.serie.ilike(f'%{search_query}%'),
                Tractor.modelo.ilike(f'%{search_query}%'),
                Tractor.marca.ilike(f'%{search_query}%'),
                Tractor.situacion.ilike(f'%{search_query}%'),
                Tractor.equipo.ilike(f'%{search_query}%')
            )
        )
    
    tractores = query.all()
    
    # Crear DataFrame
    data = []
    for tractor in tractores:
        data.append({
            'Serie': tractor.serie,
            'Modelo': tractor.modelo,
            'Situación': tractor.situacion,
            'Estado': tractor.estado,
            'Estado Pago': tractor.estadoP,
            'Equipos': tractor.equipo,
            'Marca': tractor.marca,
            'Sucursal': tractor.sucursal.ubicacion if tractor.sucursal else 'N/A',
            'Ubicación': tractor.ubicacionA if tractor.ubicacionA else 'N/A',
            'Año': tractor.ano,
            'Motor Marca': tractor.motor_marca,
            'Motor Modelo': tractor.motor_modelo,
            'Motor Serie': tractor.motor_serie
        })
    
    df = pd.DataFrame(data)
    
    # Crear el archivo Excel en memoria
    output = BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False, sheet_name='Tractores en Crédito')
        
        # Ajustar el ancho de las columnas
        worksheet = writer.sheets['Tractores en Crédito']
        for idx, col in enumerate(df.columns):
            max_length = max(df[col].astype(str).apply(len).max(), len(col)) + 2
            worksheet.set_column(idx, idx, max_length)
    
    output.seek(0)
    
    # Generar nombre del archivo con fecha
    fecha_actual = datetime.now().strftime('%Y%m%d')
    filename = f'tractores_credito_{fecha_actual}.xlsx'
    
    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=filename
    )

@credito_bp.route('/tractores/credito/<int:tractor_id>/deudas')
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def ver_deudas_tractor(tractor_id):
    """Ver todas las deudas de un tractor específico"""
    tractor = Tractor.query.get_or_404(tractor_id)
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    # Obtener deudas del tractor con paginación
    deudas = Deudas.query.filter_by(tractor_id=tractor_id).order_by(
        Deudas.fecha_vencimiento.asc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    # Calcular totales pendientes por moneda, excluyendo deudas refinanciadas
    total_saldo_pen = sum(
        deuda.saldo_pendiente
        for deuda in deudas.items
        if deuda.saldo_pendiente > 0 and deuda.moneda == 'PEN' and deuda.estado_deuda != 'Refinanciado'
    )
    total_saldo_usd = sum(
        deuda.saldo_pendiente
        for deuda in deudas.items
        if deuda.saldo_pendiente > 0 and deuda.moneda == 'USD' and deuda.estado_deuda != 'Refinanciado'
    )

    return render_template('insides/deudas_tractor_detalle.html',
                         title=f'Deudas del Tractor {tractor.serie}',
                         tractor=tractor,
                         propietario=tractor.propietario,
                         deudas=deudas,
                         now=datetime.now(),
                         total_saldo_pen=total_saldo_pen,
                         total_saldo_usd=total_saldo_usd,
                         back_url=request.args.get('next') or request.referrer or url_for('credito.tractores_credito'))


@credito_bp.route('/contratos/<int:contrato_id>/deudas')
@login_required
def ver_deudas_contrato(contrato_id):
    """Ver todas las deudas asociadas a un contrato específico"""
    contrato = Contrato.query.get_or_404(contrato_id)
    page = request.args.get('page', 1, type=int)
    per_page = 10

    # Deudas del contrato (excluye refinanciadas en totales como en tractor)
    query = Deudas.query.filter_by(contrato_id=contrato_id).order_by(Deudas.fecha_vencimiento.asc())
    deudas = query.paginate(page=page, per_page=per_page, error_out=False)

    total_saldo_pen = sum(
        deuda.saldo_pendiente
        for deuda in deudas.items
        if deuda.saldo_pendiente > 0 and deuda.moneda == 'PEN' and deuda.estado_deuda != 'Refinanciado'
    )
    total_saldo_usd = sum(
        deuda.saldo_pendiente
        for deuda in deudas.items
        if deuda.saldo_pendiente > 0 and deuda.moneda == 'USD' and deuda.estado_deuda != 'Refinanciado'
    )

    return render_template(
        'insides/deudas_contrato_detalle.html',
        title=f'Deudas del Contrato #{contrato.id}',
        contrato=contrato,
        deudas=deudas,
        now=datetime.now(),
        total_saldo_pen=total_saldo_pen,
        total_saldo_usd=total_saldo_usd,
        back_url=request.args.get('next') or request.referrer or url_for('contratos.lista_contratos')
    )
