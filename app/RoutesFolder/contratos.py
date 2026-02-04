from flask import Blueprint, request, render_template, flash, redirect, url_for, send_file, jsonify
from flask_login import login_required, current_user
from app.models import Contrato
from app.models import Propietario
from app.models import Tractor, ContratoDetalle, Departamento, Provincia, Distrito
from sqlalchemy.orm import joinedload
from app import db
from app.security import role_required, ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA
from sqlalchemy import or_, func
from datetime import datetime, timezone, timedelta
from uuid import uuid4

contratos_bp = Blueprint('contratos', __name__)


def _safe_return_url(return_url):
    if not return_url:
        return None
    try:
        from urllib.parse import urlparse

        parsed = urlparse(return_url)
        if not parsed.netloc:
            return return_url
        if parsed.netloc == request.host:
            return return_url
    except Exception:
        return None
    return None


def _suggest_next_codigo_lp() -> str:
    """Sugiere el próximo código LPYYNN a mostrar en UI.

    Nota: es una sugerencia; el código final se asigna al guardar.
    """
    max_id = db.session.query(func.max(Contrato.id)).scalar() or 0
    provisional_id = int(max_id) + 1
    fecha = datetime.now(timezone(timedelta(hours=-5)))
    return Contrato.generar_codigo_lp(provisional_id, fecha)

@contratos_bp.route('/contratos', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def lista_contratos():
    page = request.args.get('page', 1, type=int)
    q = request.args.get('q', '').strip()
    query = db.session.query(Contrato).options(joinedload(Contrato.propietario)).order_by(Contrato.fecha_creacion.desc())
    if q:
        query = query.join(Propietario).filter(
            (Propietario.nombre.ilike(f'%{q}%')) |
            (Propietario.dni_ruc.ilike(f'%{q}%')) |
            (Contrato.total_deuda.ilike(f'%{q}%'))
        )
    contratos = query.paginate(page=page, per_page=15)
    return render_template('insides/contratos.html', contratos=contratos)


@contratos_bp.route('/contratos/nuevo', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def nuevo_contrato():
    """Interfaz de Nuevo Contrato con selección de propietario por ubigeo."""
    next_url = request.args.get('next') or request.referrer
    q = (request.args.get('q') or '').strip()
    propietario_id = request.args.get('propietario_id', type=int)

    depto_id = request.args.get('depto_id', type=int)
    prov_id = request.args.get('prov_id', type=int)
    dist_id = request.args.get('dist_id', type=int)

    departamentos = Departamento.query.order_by(Departamento.departamento).all()
    provincias = []
    distritos = []
    depto_name = None
    prov_name = None
    dist_name = None

    if depto_id:
        depto = Departamento.query.get(depto_id)
        depto_name = getattr(depto, 'departamento', None) if depto else None
        provincias = Provincia.query.filter_by(idDepartamento=depto_id).order_by(Provincia.provincia).all()

    if prov_id:
        prov = Provincia.query.get(prov_id)
        prov_name = getattr(prov, 'provincia', None) if prov else None
        distritos = Distrito.query.filter_by(idProvincia=prov_id).order_by(Distrito.distrito).all()

    if dist_id:
        dist = Distrito.query.get(dist_id)
        dist_name = getattr(dist, 'distrito', None) if dist else None

    propietarios_query = Propietario.query
    if q:
        like = f"%{q}%"
        propietarios_query = propietarios_query.filter(
            or_(
                Propietario.dni_ruc.ilike(like),
                Propietario.nombre.ilike(like),
                Propietario.contacto.ilike(like),
                Propietario.departamento.ilike(like),
                Propietario.provincia.ilike(like),
                Propietario.distrito.ilike(like),
            )
        )

    if depto_name:
        propietarios_query = propietarios_query.filter(Propietario.departamento == depto_name)
    if prov_name:
        propietarios_query = propietarios_query.filter(Propietario.provincia == prov_name)
    if dist_name:
        propietarios_query = propietarios_query.filter(Propietario.distrito == dist_name)

    propietarios = propietarios_query.order_by(Propietario.fecha_registro.desc()).limit(200).all()

    propietario = Propietario.query.get(propietario_id) if propietario_id else None
    tractores = Tractor.query.filter_by(propietario_id=propietario.id).all() if propietario else []

    return render_template(
        'buttons/nuevo_contrato.html',
        propietario=propietario,
        tractores=tractores,
        propietarios=propietarios,
        departamentos=departamentos,
        provincias=provincias,
        distritos=distritos,
        depto_id=depto_id,
        prov_id=prov_id,
        dist_id=dist_id,
        q=q,
        return_url=next_url,
        suggested_codigo=_suggest_next_codigo_lp(),
        form_data=None,
    )


@contratos_bp.route('/contratos/api/tractores-por-propietario/<int:propietario_id>', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def api_tractores_por_propietario(propietario_id: int):
    propietario = Propietario.query.get_or_404(propietario_id)
    tractores = Tractor.query.filter_by(propietario_id=propietario.id).order_by(Tractor.serie.asc()).all()
    return jsonify({
        'propietario': {
            'id': propietario.id,
            'nombre': propietario.nombre,
            'dni_ruc': propietario.dni_ruc,
        },
        'tractores': [
            {
                'id': t.id,
                'marca': t.marca,
                'modelo': t.modelo,
                'serie': t.serie,
                'descripcion': getattr(t, 'descripcion', None),
            }
            for t in tractores
        ]
    })


@contratos_bp.route('/contratos/api/propietarios', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def api_propietarios():
    term = (request.args.get('term') or '').strip()
    query = Propietario.query
    if term:
        like = f"%{term}%"
        query = query.filter(
            or_(
                Propietario.dni_ruc.ilike(like),
                Propietario.nombre.ilike(like),
                Propietario.contacto.ilike(like),
                Propietario.departamento.ilike(like),
                Propietario.provincia.ilike(like),
                Propietario.distrito.ilike(like),
            )
        )
    propietarios = query.order_by(Propietario.fecha_registro.desc()).limit(200).all()
    return jsonify({
        'propietarios': [
            {
                'id': p.id,
                'nombre': p.nombre,
                'dni_ruc': p.dni_ruc,
            }
            for p in propietarios
        ]
    })


@contratos_bp.route('/contratos/crear', methods=['POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def crear_contrato_desde_contratos():
    propietario_id = request.form.get('propietario_id', type=int)
    propietario = Propietario.query.get(propietario_id) if propietario_id else None
    return_url = _safe_return_url(request.form.get('return_url') or request.args.get('next') or request.referrer)

    if not propietario:
        flash('Debe seleccionar un propietario.', 'danger')
        return redirect(url_for('contratos.nuevo_contrato', next=return_url or url_for('contratos.lista_contratos')))

    tractores_ids = request.form.getlist('tractores')
    # Código de contrato: ahora es automático (LPYYNN)
    _codigo_contrato_form = request.form.get('codigo_contrato', type=str)
    moneda_contrato = request.form.get('moneda_contrato', type=str) or 'PEN'
    empresa = (request.form.get('empresa') or '').strip()
    asesor_comercial = request.form.get('asesor_comercial', type=str)
    total_deuda = request.form.get('total_deuda', type=float)
    adelantado = request.form.get('adelantado', type=float)
    monto_final = request.form.get('monto_final', type=float)
    interes = request.form.get('interes', type=float)

    # Recalcular del lado del servidor para que el interés no afecte montos.
    # `interes` se mantiene como referencia, pero no se suma a totales.
    total_deuda_calc = 0.0
    for tractor_id in tractores_ids:
        monto_det = request.form.get(f'monto_{tractor_id}', type=float)
        total_deuda_calc += float(monto_det or 0)

    adelantado_calc = float(adelantado or 0)
    monto_final_calc = float(total_deuda_calc) - adelantado_calc

    empresas_validas = {'ORBES AGRICOLA SAC', 'LOVOL PERU SAC'}
    if empresa not in empresas_validas:
        flash('Debe seleccionar una empresa válida.', 'danger')
        tractores = Tractor.query.filter_by(propietario_id=propietario.id).all()
        return render_template(
            'buttons/nuevo_contrato.html',
            propietario=propietario,
            tractores=tractores,
            propietarios=None,
            departamentos=None,
            provincias=None,
            distritos=None,
            depto_id=None,
            prov_id=None,
            dist_id=None,
            q=None,
            return_url=return_url,
            suggested_codigo=_suggest_next_codigo_lp(),
            form_data=request.form,
        )

    if not tractores_ids:
        flash('Debe seleccionar al menos un tractor o maquinaria para el contrato.', 'danger')
        tractores = Tractor.query.filter_by(propietario_id=propietario.id).all()
        return render_template(
            'buttons/nuevo_contrato.html',
            propietario=propietario,
            tractores=tractores,
            propietarios=None,
            departamentos=None,
            provincias=None,
            distritos=None,
            depto_id=None,
            prov_id=None,
            dist_id=None,
            q=None,
            return_url=return_url,
            suggested_codigo=_suggest_next_codigo_lp(),
            form_data=request.form,
        )

    contrato = Contrato(
        # placeholder único: se reemplaza por LPYYNN luego del flush
        codigo=f"TMP-{uuid4().hex}",
        moneda=moneda_contrato.strip(),
        asesor_comercial=(asesor_comercial.strip() if asesor_comercial else None),
        empresa=empresa,
        propietario_id=propietario.id,
        total_deuda=total_deuda_calc,
        adelantado=adelantado_calc,
        monto_final=monto_final_calc,
        interes=(interes or 0),
        monto_total_pagar=monto_final_calc,
    )
    db.session.add(contrato)
    db.session.flush()

    # Asignar código final LPYYNN basado en id y fecha_creacion
    contrato.codigo = Contrato.generar_codigo_lp(contrato.id, contrato.fecha_creacion)

    for tractor_id in tractores_ids:
        monto = request.form.get(f'monto_{tractor_id}', type=float)
        if monto is None:
            monto = 0
        detalle = ContratoDetalle(
            contrato_id=contrato.id,
            tractor_id=tractor_id,
            monto=monto,
            moneda=moneda_contrato.strip(),
        )
        db.session.add(detalle)

    db.session.commit()
    flash('Contrato creado exitosamente.', 'success')
    if return_url:
        return redirect(return_url)
    return redirect(url_for('contratos.lista_contratos'))

@contratos_bp.route('/contratos/exportar', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def exportar_contratos():
    """Exporta contratos y sus datos relacionados (propietarios, deudas, pagos) a Excel."""
    from io import BytesIO
    from datetime import datetime
    from openpyxl import Workbook
    from openpyxl.utils import get_column_letter
    from sqlalchemy.orm import joinedload
    from app.models import Contrato, Propietario, Deudas, PagosDeudas, ContratoDetalle, Tractor

    q = request.args.get('q', '').strip()

    # Query base con relaciones para evitar N+1
    query = (
        db.session.query(Contrato)
        .options(
            joinedload(Contrato.propietario),
            joinedload(Contrato.detalles).joinedload(ContratoDetalle.tractor),
            joinedload(Contrato.deudas).joinedload(Deudas.pagos)
        )
        .order_by(Contrato.fecha_creacion.desc())
    )

    if q:
        query = query.join(Propietario).filter(
            (Propietario.nombre.ilike(f'%{q}%')) |
            (Propietario.dni_ruc.ilike(f'%{q}%'))
        )

    contratos = query.all()

    # Crear workbook y hojas
    # Unificar todo en una sola hoja
    wb = Workbook()
    ws = wb.active
    ws.title = 'Contratos_Completo'

    headers = [
        # Contrato
        'ContratoID','Código','Moneda','Asesor','Total Deuda','Adelantado','Monto Final','Interés','Total a Pagar','Fecha Creación',
        # Propietario
        'PropietarioID','Propietario','Nombre Contacto','DNI/RUC','Contacto','Celular','Departamento','Provincia','Distrito','Dirección','Email','Fecha Registro',
        # Tractor (si existe en deuda)
        'TractorID','Tractor Serie','Tractor Marca','Tractor Modelo',
        # Deuda
        'DeudaID','Tipo Deuda','Número Deuda','Monto Deuda','Interés Deuda','Monto Total Deuda','Total Pagado Deuda','Saldo Pendiente Deuda','Moneda Deuda','Estado Deuda','Fecha Creación Deuda','Fecha Vencimiento Deuda','Letra a Refinanciar',
        # Pago
        'PagoID','Fecha Pago','Monto Pago','Monto Convertido','Moneda Pago','Tipo Cambio','Banco','Nro Operación','Tipo Pago','Observaciones Pago','Fecha Registro Pago','Nro Factura','Tipo Venta','Descripción Conversión'
    ]
    ws.append(headers)

    for c in contratos:
        p = c.propietario
        # Si no hay deudas, igual generar una fila con contrato+propietario únicamente
        if not (c.deudas or []):
            ws.append([
                # Contrato
                c.id, c.codigo, c.moneda, c.asesor_comercial,
                float(c.total_deuda) if c.total_deuda is not None else 0,
                float(c.adelantado) if c.adelantado is not None else 0,
                float(c.monto_final) if c.monto_final is not None else 0,
                float(c.interes) if c.interes is not None else 0,
                float(c.monto_total_pagar) if c.monto_total_pagar is not None else 0,
                c.fecha_creacion.strftime('%Y-%m-%d %H:%M') if c.fecha_creacion else None,
                # Propietario
                p.id if p else None,
                p.nombre if p else None,
                p.nombre_contacto if p else None,
                p.dni_ruc if p else None,
                p.contacto if p else None,
                p.celular if p else None,
                p.departamento if p else None,
                p.provincia if p else None,
                p.distrito if p else None,
                p.direccion if p else None,
                p.email if p else None,
                p.fecha_registro.strftime('%Y-%m-%d %H:%M') if (p and p.fecha_registro) else None,
                # Tractor
                None, None, None, None,
                # Deuda
                None, None, None, None, None, None, None, None, None, None, None, None,
                # Pago
                None, None, None, None, None, None, None, None, None, None, None, None, None
            ])
            continue

        # Recorrer deudas y pagos para filas completas
        for d in c.deudas or []:
            tractor = d.tractor
            pagos = d.pagos or []

            if not pagos:
                # Fila sin pagos (deuda sin pagos)
                ws.append([
                    # Contrato
                    c.id, c.codigo, c.moneda, c.asesor_comercial,
                    float(c.total_deuda) if c.total_deuda is not None else 0,
                    float(c.adelantado) if c.adelantado is not None else 0,
                    float(c.monto_final) if c.monto_final is not None else 0,
                    float(c.interes) if c.interes is not None else 0,
                    float(c.monto_total_pagar) if c.monto_total_pagar is not None else 0,
                    c.fecha_creacion.strftime('%Y-%m-%d %H:%M') if c.fecha_creacion else None,
                    # Propietario
                    p.id if p else None,
                    p.nombre if p else None,
                    p.nombre_contacto if p else None,
                    p.dni_ruc if p else None,
                    p.contacto if p else None,
                    p.celular if p else None,
                    p.departamento if p else None,
                    p.provincia if p else None,
                    p.distrito if p else None,
                    p.direccion if p else None,
                    p.email if p else None,
                    p.fecha_registro.strftime('%Y-%m-%d %H:%M') if (p and p.fecha_registro) else None,
                    # Tractor
                    tractor.id if tractor else None,
                    tractor.serie if tractor else None,
                    getattr(tractor, 'marca', None) if tractor else None,
                    getattr(tractor, 'modelo', None) if tractor else None,
                    # Deuda
                    d.id, d.tipo, d.numero,
                    float(d.monto) if d.monto is not None else 0,
                    float(d.interes) if d.interes is not None else 0,
                    d.monto_total, d.total_pagado, d.saldo_pendiente,
                    d.moneda, d.estado_deuda,
                    d.fecha_creacion.strftime('%Y-%m-%d %H:%M') if d.fecha_creacion else None,
                    d.fecha_vencimiento.strftime('%Y-%m-%d') if d.fecha_vencimiento else None,
                    d.letra_a_refinanciar,
                    # Pago (vacío)
                    None, None, None, None, None, None, None, None, None, None, None, None, None
                ])
                continue

            for pago in pagos:
                ws.append([
                    # Contrato
                    c.id, c.codigo, c.moneda, c.asesor_comercial,
                    float(c.total_deuda) if c.total_deuda is not None else 0,
                    float(c.adelantado) if c.adelantado is not None else 0,
                    float(c.monto_final) if c.monto_final is not None else 0,
                    float(c.interes) if c.interes is not None else 0,
                    float(c.monto_total_pagar) if c.monto_total_pagar is not None else 0,
                    c.fecha_creacion.strftime('%Y-%m-%d %H:%M') if c.fecha_creacion else None,
                    # Propietario
                    p.id if p else None,
                    p.nombre if p else None,
                    p.nombre_contacto if p else None,
                    p.dni_ruc if p else None,
                    p.contacto if p else None,
                    p.celular if p else None,
                    p.departamento if p else None,
                    p.provincia if p else None,
                    p.distrito if p else None,
                    p.direccion if p else None,
                    p.email if p else None,
                    p.fecha_registro.strftime('%Y-%m-%d %H:%M') if (p and p.fecha_registro) else None,
                    # Tractor
                    tractor.id if tractor else None,
                    tractor.serie if tractor else None,
                    getattr(tractor, 'marca', None) if tractor else None,
                    getattr(tractor, 'modelo', None) if tractor else None,
                    # Deuda
                    d.id, d.tipo, d.numero,
                    float(d.monto) if d.monto is not None else 0,
                    float(d.interes) if d.interes is not None else 0,
                    d.monto_total, d.total_pagado, d.saldo_pendiente,
                    d.moneda, d.estado_deuda,
                    d.fecha_creacion.strftime('%Y-%m-%d %H:%M') if d.fecha_creacion else None,
                    d.fecha_vencimiento.strftime('%Y-%m-%d') if d.fecha_vencimiento else None,
                    d.letra_a_refinanciar,
                    # Pago
                    pago.id,
                    pago.fecha_pago.strftime('%Y-%m-%d') if pago.fecha_pago else None,
                    float(pago.monto) if pago.monto is not None else 0,
                    pago.monto_convertido,
                    pago.moneda,
                    float(pago.tipo_cambio) if pago.tipo_cambio is not None else None,
                    pago.banco,
                    pago.nr_operacion,
                    pago.tipo_pago,
                    pago.observaciones,
                    pago.fecha_creacion.strftime('%Y-%m-%d %H:%M') if pago.fecha_creacion else None,
                    getattr(pago, 'nro_factura', None),
                    getattr(pago, 'tipo_venta', None),
                    pago.descripcion_conversion,
                ])

    # Auto-ajuste de ancho de columnas (simple)
    # Auto-ajuste de columnas sobre la única hoja
    for col_idx, _ in enumerate(ws[1], start=1):
        max_length = 0
        for row in ws.iter_rows(min_col=col_idx, max_col=col_idx):
            val = row[0].value
            if val is None:
                continue
            length = len(str(val))
            if length > max_length:
                max_length = length
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max_length + 2, 40)

    output = BytesIO()
    wb.save(output)
    output.seek(0)

    filename = f"Contratos_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return send_file(output, as_attachment=True, download_name=filename, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@contratos_bp.route('/contratos/<int:contrato_id>', methods=['GET'])
@login_required
def ver_contrato(contrato_id):
    from app.models import Tractor, ContratoDetalle
    contrato = Contrato.query.options(
        joinedload(Contrato.propietario),
        joinedload(Contrato.detalles).joinedload(ContratoDetalle.tractor)
    ).get_or_404(contrato_id)
    # Las deudas de cada tractor ya están accesibles como tractor.deudas
    return render_template('insides/ver_contrato.html', contrato=contrato)

@contratos_bp.route('/contratos/eliminar/<int:contrato_id>', methods=['POST'])
@login_required
def eliminar_contrato(contrato_id):
    # Restricción de roles: solo admin, asesor, gerente pueden eliminar
    if not (getattr(current_user, 'rol', None) and current_user.rol.nombre in ['admin', 'asesor', 'gerente', 'cobranza']):
        flash('No tienes permisos para eliminar contratos.', 'warning')
        return redirect(url_for('contratos.lista_contratos'))

    contrato = Contrato.query.get_or_404(contrato_id)

    try:
        # Asumiendo que las FK en la DB están configuradas con ON DELETE CASCADE
        # y/o los relationships en SQLAlchemy manejan cascadas.
        db.session.delete(contrato)
        db.session.commit()
        flash('Contrato eliminado correctamente.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'No se pudo eliminar el contrato: {e}', 'danger')

    return redirect(url_for('contratos.lista_contratos'))

@contratos_bp.route('/contratos/editar/<int:contrato_id>', methods=['GET', 'POST'])
@login_required
def editar_contrato(contrato_id):
    # Permitir editar a admin, asesor, gerente y cobranza
    if not (getattr(current_user, 'rol', None) and current_user.rol.nombre in ['admin', 'asesor', 'gerente', 'cobranza']):
        flash('No tienes permisos para editar contratos.', 'warning')
        return redirect(url_for('contratos.lista_contratos'))

    contrato = (
        Contrato.query.options(
            joinedload(Contrato.propietario),
            joinedload(Contrato.detalles)
        ).get_or_404(contrato_id)
    )

    # Lista de tractores del propietario para el formulario
    tractores = Tractor.query.filter_by(propietario_id=contrato.propietario_id).all()
    detalles_por_tractor = {d.tractor_id: d for d in contrato.detalles}

    if request.method == 'POST':
        try:
            # Leer campos del formulario
            # Código es automático (LPYYNN): no se permite editar
            moneda_contrato = request.form.get('moneda_contrato', type=str) or 'PEN'
            asesor = request.form.get('asesor_comercial', type=str)
            adelantado = request.form.get('adelantado', type=float)
            interes = request.form.get('interes', type=float)
            tractores_ids = request.form.getlist('tractores')

            # Calcular total_deuda con base en montos de tractores seleccionados
            total_deuda = 0.0
            selected_ids = set(tractores_ids)

            # Mapa de detalles existentes por tractor_id
            detalles_por_tractor = {str(d.tractor_id): d for d in contrato.detalles}

            # Actualizar/crear detalles según selección
            for tid in selected_ids:
                monto = request.form.get(f'monto_{tid}', type=float)
                if monto is None:
                    monto = 0.0
                total_deuda += float(monto)
                if tid in detalles_por_tractor:
                    det = detalles_por_tractor[tid]
                    det.monto = monto
                    det.moneda = moneda_contrato.strip()
                else:
                    nuevo = ContratoDetalle(
                        contrato_id=contrato.id,
                        tractor_id=int(tid),
                        monto=monto,
                        moneda=moneda_contrato.strip()
                    )
                    db.session.add(nuevo)

            # Eliminar detalles de tractores deseleccionados
            for tid, det in list(detalles_por_tractor.items()):
                if tid not in selected_ids:
                    db.session.delete(det)

            # Recalcular totales del contrato
            contrato.moneda = moneda_contrato.strip()
            contrato.asesor_comercial = asesor.strip() if asesor else None
            contrato.total_deuda = total_deuda
            contrato.adelantado = adelantado or 0
            contrato.monto_final = (total_deuda - (adelantado or 0))
            # `interes` se guarda como referencia pero no debe modificar totales.
            contrato.interes = interes or 0
            contrato.monto_total_pagar = contrato.monto_final

            db.session.commit()
            flash('Contrato actualizado correctamente.', 'success')
            return redirect(url_for('contratos.ver_contrato', contrato_id=contrato.id))
        except Exception as e:
            db.session.rollback()
            flash(f'No se pudo actualizar el contrato: {e}', 'danger')

            # Recalcular mapping en caso de cambios temporales o GET
            detalles_por_tractor = {d.tractor_id: d for d in contrato.detalles}
            return render_template('insides/editar_contrato.html', contrato=contrato, tractores=tractores, detalles_por_tractor=detalles_por_tractor)

    # GET: Renderizar formulario de edición
    detalles_por_tractor = {d.tractor_id: d for d in contrato.detalles}
    return render_template('insides/editar_contrato.html', contrato=contrato, tractores=tractores, detalles_por_tractor=detalles_por_tractor)
