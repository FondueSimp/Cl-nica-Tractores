from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, make_response
from app import db 
from app.models import Deudas, Tractor, Contrato, Propietario
from app.security import role_required, ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA
from flask_login import login_required
from sqlalchemy import or_, cast, String
from sqlalchemy.orm import joinedload
import pandas as pd
import io
from datetime import datetime, timedelta
import re

# -------------------------------------------------------------------------
# 1. CREACIÓN DEL BLUEPRINT
# -------------------------------------------------------------------------
deuda_bp = Blueprint('deuda', __name__)


def _extract_refinanciada_deuda_id(ref_str: str | None) -> int | None:
    if not ref_str:
        return None
    ref_str = (ref_str or '').strip()
    m = re.match(r'^DEUDA-(\d+)\([\d.]+\)$', ref_str)
    if m:
        try:
            return int(m.group(1))
        except Exception:
            return None
    return None


def _split_refinanciadas(ref_str: str | None) -> list[str]:
    """Soporta 1 o N referencias almacenadas como string (separadas por '|')."""
    if not ref_str:
        return []
    raw = (ref_str or '').strip()
    if not raw:
        return []
    parts = [p.strip() for p in raw.split('|') if p and p.strip()]
    return parts


def _extract_refinanciada_deuda_ids(ref_str: str | None) -> list[int]:
    ids: list[int] = []
    for part in _split_refinanciadas(ref_str):
        deuda_id = _extract_refinanciada_deuda_id(part)
        if deuda_id and deuda_id not in ids:
            ids.append(deuda_id)
    return ids


def _serialize_refinanciadas(values: list[str] | None) -> str | None:
    if not values:
        return None
    clean: list[str] = []
    for v in values:
        v = (v or '').strip()
        if not v:
            continue
        if v not in clean:
            clean.append(v)
    return '|'.join(clean) if clean else None


def _normalize_ref_values_for_select(ref_str: str | None, contrato_id: int | None) -> list[str]:
    """Normaliza una o múltiples referencias (legacy o nuevo formato) para preselección."""
    normalized: list[str] = []
    for part in _split_refinanciadas(ref_str):
        n = _normalize_ref_value_for_select(part, contrato_id)
        if n and n not in normalized:
            normalized.append(n)
    return normalized


def _normalize_ref_value_for_select(ref_str: str | None, contrato_id: int | None) -> str | None:
    if not ref_str:
        return None
    ref_str = (ref_str or '').strip()

    # Nuevo formato: DEUDA-<id>(<monto>)
    if re.match(r'^DEUDA-\d+\([\d.]+\)$', ref_str):
        return ref_str

    # Formato legacy: <numero>(<monto>) (solo Letras)
    if contrato_id:
        m = re.match(r'^(.+)\([\d.]+\)$', ref_str)
        if m:
            numero = (m.group(1) or '').strip()
            if numero:
                deuda_ref = (
                    Deudas.query.filter_by(
                        contrato_id=int(contrato_id),
                        tipo='Letra',
                        numero=numero,
                    )
                    .order_by(Deudas.id.desc())
                    .first()
                )
                if deuda_ref and deuda_ref.monto is not None:
                    return f"DEUDA-{deuda_ref.id}({float(deuda_ref.monto):.2f})"

    # Si no se pudo normalizar, devolver tal cual
    return ref_str


# -------------------------------------------------------------------------
# 2. RUTA DE LISTADO, BÚSQUEDA Y PAGINACIÓN
# -------------------------------------------------------------------------
@deuda_bp.route('/', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def lista_deudas():
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '', type=str)
    filtrar_pendientes = request.args.get('pendientes', default=0, type=int)
    filtrar_vencidos = request.args.get('vencidos', default=0, type=int)
    contrato_id_param = request.args.get('contrato_id', type=int)
    
    # Base query centrada en contrato, con cargas para mostrar tractor/propietario en la tabla
    query = (
        db.session.query(Deudas)
        .options(
            joinedload(Deudas.tractor),
            joinedload(Deudas.contrato).joinedload(Contrato.propietario)
        )
    )

    # Mostrar solo deudas asociadas a un contrato
    query = query.filter(Deudas.contrato_id.isnot(None))

    # Filtrar por contrato específico si se envía
    if contrato_id_param:
        query = query.filter(Deudas.contrato_id == contrato_id_param)

    # Filtros por checkboxes
    hoy = datetime.now().date()
    dentro_30 = hoy + timedelta(days=30)

    vencidos_cond = (
        Deudas.fecha_vencimiento.isnot(None),
        Deudas.fecha_vencimiento < hoy,
        Deudas.estado_deuda != 'Cancelado'
    )
    proximos_30_cond = (
        Deudas.fecha_vencimiento.isnot(None),
        Deudas.fecha_vencimiento >= hoy,
        Deudas.fecha_vencimiento <= dentro_30,
        Deudas.estado_deuda != 'Cancelado'
    )

    if filtrar_pendientes and filtrar_vencidos:
        query = query.filter(
            or_(
                db.and_(*vencidos_cond),
                db.and_(*proximos_30_cond)
            )
        )
    elif filtrar_pendientes:
        query = query.filter(*proximos_30_cond)
    elif filtrar_vencidos:
        query = query.filter(*vencidos_cond)
    else:
        # Si no se marcó ningún filtro, mostrar Pendiente, En Progreso y Vencido
        query = query.filter(Deudas.estado_deuda.in_(['Pendiente', 'En Progreso', 'Vencido']))

    if search_query:
        search_like = f'%{search_query}%'
        # Unir a contrato y propietario para búsqueda centrada en contrato
        query = query.join(Contrato, Deudas.contrato)
        query = query.join(Propietario, Contrato.propietario)
        condiciones = [
            Deudas.tipo.ilike(search_like),
            Deudas.moneda.ilike(search_like),
            Propietario.nombre.ilike(search_like),
            Propietario.dni_ruc.ilike(search_like)
        ]
        # Si es numérico, permitir búsqueda por ID de contrato
        if search_query.isdigit():
            condiciones.append(Contrato.id == int(search_query))
        query = query.filter(or_(*condiciones))

    # Ordenar por fecha de vencimiento: primero las que vencen más pronto
    # En MySQL, usamos ISNULL() para manejar los valores NULL al final
    query = query.order_by(
        db.func.isnull(Deudas.fecha_vencimiento),  # NULL values van al final (1 = NULL, 0 = NOT NULL)
        Deudas.fecha_vencimiento.asc(),
        Deudas.fecha_creacion.desc()
    )
    deudas = query.paginate(page=page, per_page=10, error_out=False)

    # Recalcular estado (incluye vencimiento) para lo que se muestra
    hubo_cambios = False
    for d in deudas.items:
        if d.actualizar_estado_por_pagos():
            hubo_cambios = True

    if hubo_cambios:
        db.session.commit()

    return render_template(
        'insides/deuda_contrato.html',
        deudas=deudas,
        search_query=search_query,
        pendientes=filtrar_pendientes,
        vencidos=filtrar_vencidos,
        contrato_id=contrato_id_param,
        now=datetime.now()
    )


# -------------------------------------------------------------------------
# 3. RUTA PARA AGREGAR UNA NUEVA DEUDA O MÚLTIPLES DEUDAS
# -------------------------------------------------------------------------
@deuda_bp.route('/nueva', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def nueva_deuda():
    # Obtener IDs desde query params si existen
    tractor_id_param = request.args.get('tractor_id', type=int)
    contrato_id_param = request.args.get('contrato_id', type=int)
    # Obtener la URL de retorno
    next_url = request.args.get('next') or request.referrer or url_for('deuda.lista_deudas')
    
    if request.method == 'POST':
        try:
            tractor_id = request.form.get('tractor_id', '').strip()
            contrato_id = request.form.get('contrato_id', '').strip() or (str(contrato_id_param) if contrato_id_param else '')

            # Validar contrato_id (nuevo enfoque centrado en contrato)
            if not contrato_id:
                flash('Debe seleccionar un contrato.', 'danger')
                return redirect(url_for('deuda.nueva_deuda', contrato_id=contrato_id_param or 0))

            contrato = Contrato.query.get(int(contrato_id))
            if not contrato:
                flash('El contrato seleccionado no existe.', 'danger')
                return redirect(url_for('deuda.nueva_deuda', contrato_id=contrato_id_param or 0))

            # Validar tractor global si fue provisto (compatibilidad, no obligatorio)
            tractor = None
            if tractor_id:
                tractor = Tractor.query.get(int(tractor_id))
                if not tractor:
                    flash('El tractor seleccionado no existe.', 'danger')
                    return redirect(url_for('deuda.nueva_deuda', contrato_id=contrato_id_param or 0))
            
            # Procesar múltiples deudas
            deudas_agregadas = 0
            errores = []
            
            # Obtener todos los índices de deudas del formulario
            indices_deudas = set()
            for key in request.form.keys():
                if key.startswith('deudas[') and '][' in key:
                    # Extraer el índice: deudas[0][tipo] -> 0
                    index = key.split('[')[1].split(']')[0]
                    indices_deudas.add(index)
            
            if not indices_deudas:
                flash('Debe agregar al menos una deuda.', 'danger')
                return redirect(url_for('deuda.nueva_deuda', tractor_id=tractor_id_param))
            
            from datetime import datetime, timezone, timedelta
            
            # Procesar cada deuda
            for index in sorted(indices_deudas):
                try:
                    tipo = request.form.get(f'deudas[{index}][tipo]', '').strip()
                    monto = request.form.get(f'deudas[{index}][monto]', '').strip()
                    moneda = request.form.get(f'deudas[{index}][moneda]', '').strip()
                    fecha_vencimiento = request.form.get(f'deudas[{index}][fecha_vencimiento]', '').strip()
                    estado_deuda = request.form.get(f'deudas[{index}][estado_deuda]', 'Pendiente').strip()
                    numero_str = request.form.get(f'deudas[{index}][numero]', '').strip()
                    interes_str = request.form.get(f'deudas[{index}][interes]', '').strip()
                    # Multi-select: puede llegar 1 o N valores con el mismo name
                    letra_a_refinanciar_vals = [v.strip() for v in request.form.getlist(f'deudas[{index}][letra_a_refinanciar]') if v and v.strip()]
                    if not letra_a_refinanciar_vals:
                        # Fallback por compatibilidad
                        single_val = request.form.get(f'deudas[{index}][letra_a_refinanciar]', '').strip()
                        letra_a_refinanciar_vals = [single_val] if single_val else []
                    # Solo guardar referencias si el tipo realmente es refinanciada
                    if tipo != 'Letra Refinanciada(Intereses)':
                        letra_a_refinanciar_vals = []
                    letra_a_refinanciar_str = _serialize_refinanciadas(letra_a_refinanciar_vals)
                    tractor_id_item = request.form.get(f'deudas[{index}][tractor_id]', '').strip()
                    
                    # Validaciones
                    if not all([tipo, monto, moneda, fecha_vencimiento]):
                        errores.append(f'Deuda {int(index) + 1}: Todos los campos son obligatorios.')
                        continue
                    
                    # Crear la nueva deuda
                    nueva_deuda = Deudas(
                        tractor_id=int(tractor_id_item) if tractor_id_item else (int(tractor_id) if tractor_id else None),
                        contrato_id=int(contrato_id),
                        fecha_creacion=datetime.now(timezone(timedelta(hours=-5))),
                        tipo=tipo,
                        monto=float(monto),
                        moneda=moneda,
                        fecha_vencimiento=datetime.strptime(fecha_vencimiento, '%Y-%m-%d').date(),
                        estado_deuda=estado_deuda,
                        numero=numero_str if numero_str else None,
                        interes=float(interes_str) if interes_str else None,
                        letra_a_refinanciar=letra_a_refinanciar_str if letra_a_refinanciar_str else None
                    )
                    
                    db.session.add(nueva_deuda)
                    deudas_agregadas += 1
                    
                    # Si es una letra refinanciada y se seleccionó una letra a refinanciar
                    if tipo == 'Letra Refinanciada(Intereses)' and letra_a_refinanciar_vals:
                        # Marcar todas las seleccionadas como refinanciadas (si no están canceladas)
                        for ref_val in letra_a_refinanciar_vals:
                            deuda_ref_id = _extract_refinanciada_deuda_id(ref_val)
                            if deuda_ref_id:
                                deuda_original = Deudas.query.filter_by(
                                    id=deuda_ref_id,
                                    contrato_id=int(contrato_id)
                                ).first()
                                if deuda_original and deuda_original.estado_deuda != 'Cancelado':
                                    deuda_original.estado_deuda = 'Refinanciado'
                                continue

                            # Compatibilidad legacy: numero(monto) para Letras
                            match = re.match(r'^(.+)\([\d.]+\)$', ref_val)
                            if match:
                                numero_letra_original = match.group(1)
                                letra_original = Deudas.query.filter_by(
                                    contrato_id=int(contrato_id),
                                    tipo='Letra',
                                    numero=numero_letra_original,
                                ).order_by(Deudas.id.desc()).first()
                                if letra_original and letra_original.estado_deuda != 'Cancelado':
                                    letra_original.estado_deuda = 'Refinanciado'
                    
                except ValueError as ve:
                    errores.append(f'Deuda {int(index) + 1}: Error en el formato de los datos - {str(ve)}')
                except Exception as e:
                    errores.append(f'Deuda {int(index) + 1}: {str(e)}')
            
            # Confirmar transacción si hay deudas agregadas
            if deudas_agregadas > 0:
                db.session.commit()
                mensaje = f'{deudas_agregadas} deuda(s) registrada(s) exitosamente para el contrato #{contrato.id}.'
                if errores:
                    mensaje += f' Sin embargo, hubo {len(errores)} error(es): ' + '; '.join(errores)
                    flash(mensaje, 'warning')
                else:
                    flash(mensaje, 'success')
                
                # Redirigir al historial de deudas del contrato
                return redirect(url_for('credito.ver_deudas_contrato', contrato_id=int(contrato_id)))
            else:
                db.session.rollback()
                flash('No se pudo registrar ninguna deuda. Errores: ' + '; '.join(errores), 'danger')
                return redirect(url_for('deuda.nueva_deuda', contrato_id=contrato_id_param or 0))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error al registrar las deudas: {str(e)}', 'danger')
            return redirect(url_for('deuda.nueva_deuda', contrato_id=contrato_id_param or 0))
    
    # GET: Datos para el formulario
    contratos = Contrato.query.order_by(Contrato.id.desc()).all()
    contrato_seleccionado = None
    tractores = []
    tractor_seleccionado = None
    letras_pendientes = []
    
    # Si viene contrato_id por parámetro, pre-seleccionar ese contrato y sus recursos asociados
    if contrato_id_param:
        contrato_seleccionado = Contrato.query.get(contrato_id_param)
        if contrato_seleccionado:
            # Tractores del contrato (para referencia opcional)
            tractores = [d.tractor for d in contrato_seleccionado.detalles]
            # Deudas pendientes dentro del contrato (incluye Letras y no Letras)
            letras_pendientes = (
                Deudas.query.filter_by(contrato_id=contrato_id_param)
                .filter(Deudas.estado_deuda.in_(['Pendiente', 'Refinanciado']))
                .filter(Deudas.tipo != 'Letra Refinanciada(Intereses)')
                .order_by(
                    db.func.isnull(Deudas.fecha_vencimiento),
                    Deudas.fecha_vencimiento.asc(),
                    Deudas.id.desc(),
                )
                .all()
            )
    
    return render_template('buttons/nueva_deuda.html', 
                         contratos=contratos,
                         contrato_seleccionado=contrato_seleccionado,
                         tractores=tractores,
                         tractor_seleccionado=tractor_seleccionado,
                         letras_pendientes=letras_pendientes,
                         next_url=next_url)


# -------------------------------------------------------------------------
# 4. RUTA PARA EDITAR UNA DEUDA
# -------------------------------------------------------------------------
@deuda_bp.route('/editar/<int:id>', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def editar_deuda(id):
    deuda = Deudas.query.get_or_404(id)
    # Obtener la URL de retorno
    next_url = request.args.get('next') or request.referrer or url_for('deuda.lista_deudas')
    
    if request.method == 'POST':
        try:
            tractor_id_val = request.form.get('tractor_id', deuda.tractor_id)
            if tractor_id_val is None or str(tractor_id_val).strip() == '':
                deuda.tractor_id = None
            else:
                deuda.tractor_id = int(tractor_id_val)
            deuda.tipo = request.form.get('tipo', '').strip()
            monto_val = request.form.get('monto', deuda.monto)
            if monto_val is None or str(monto_val).strip() == '':
                deuda.monto = 0.0
            else:
                deuda.monto = float(monto_val)
            deuda.moneda = request.form.get('moneda', '').strip()
            deuda.estado_deuda = request.form.get('estado_deuda', 'Pendiente').strip()
            # Nuevos campos opcionales
            numero_str = request.form.get('numero', '').strip()
            interes_str = request.form.get('interes', '').strip()
            # Multi-select: puede llegar 1 o N valores con el mismo name
            letra_a_refinanciar_vals = [v.strip() for v in request.form.getlist('letra_a_refinanciar') if v and v.strip()]
            if not letra_a_refinanciar_vals:
                single_val = request.form.get('letra_a_refinanciar', '').strip()
                letra_a_refinanciar_vals = [single_val] if single_val else []
            # Solo guardar referencias si el tipo realmente es refinanciada
            if deuda.tipo != 'Letra Refinanciada(Intereses)':
                letra_a_refinanciar_vals = []
            letra_a_refinanciar_str = _serialize_refinanciadas(letra_a_refinanciar_vals)
            
            # Guardar la letra anterior para comparación
            letra_anterior = deuda.letra_a_refinanciar
            
            deuda.numero = numero_str if numero_str else None
            deuda.interes = float(interes_str) if interes_str else None
            deuda.letra_a_refinanciar = letra_a_refinanciar_str if letra_a_refinanciar_str else None
            
            # Si es una letra refinanciada, manejar el cambio de estado de la letra original
            if deuda.tipo == 'Letra Refinanciada(Intereses)':
                old_ids = set(_extract_refinanciada_deuda_ids(letra_anterior))
                new_ids = set(_extract_refinanciada_deuda_ids(letra_a_refinanciar_str))

                # Revertir los que se quitaron (solo si nadie más los referencia)
                for removed_id in (old_ids - new_ids):
                    still_referenced = (
                        Deudas.query
                        .filter(Deudas.id != deuda.id)
                        .filter(Deudas.contrato_id == deuda.contrato_id)
                        .filter(Deudas.letra_a_refinanciar.like(f'%DEUDA-{removed_id}(%'))
                        .count()
                    )
                    if still_referenced:
                        continue
                    deuda_old = Deudas.query.filter_by(
                        id=removed_id,
                        contrato_id=deuda.contrato_id,
                        estado_deuda='Refinanciado'
                    ).first()
                    if deuda_old:
                        deuda_old.estado_deuda = 'Pendiente'

                # Marcar los nuevos seleccionados
                for added_id in (new_ids - old_ids):
                    deuda_original = Deudas.query.filter_by(
                        id=added_id,
                        contrato_id=deuda.contrato_id,
                    ).first()
                    if deuda_original and deuda_original.estado_deuda != 'Cancelado':
                        deuda_original.estado_deuda = 'Refinanciado'
            
            fecha_vencimiento_str = request.form.get('fecha_vencimiento', '').strip()
            if fecha_vencimiento_str:
                from datetime import datetime
                deuda.fecha_vencimiento = datetime.strptime(fecha_vencimiento_str, '%Y-%m-%d').date()
            
            db.session.commit()
            flash(f'Deuda actualizada exitosamente.', 'success')
            
            # Redirigir a la URL de retorno si existe
            if next_url and next_url != url_for('deuda.editar_deuda', id=id, _external=True):
                return redirect(next_url)
            return redirect(url_for('deuda.lista_deudas'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error al actualizar la deuda: {str(e)}', 'danger')
            return redirect(url_for('deuda.editar_deuda', id=id))
    
    # GET: Contrato asociado y recursos del contrato
    contrato_seleccionado = Contrato.query.get(deuda.contrato_id) if deuda.contrato_id else None
    contratos = [contrato_seleccionado] if contrato_seleccionado else Contrato.query.order_by(Contrato.id.desc()).all()

    # Maquinarias asociadas al contrato (no todo el parque)
    tractores = []
    if contrato_seleccionado:
        seen_ids = set()
        for detalle in (getattr(contrato_seleccionado, 'detalles', None) or []):
            tractor = getattr(detalle, 'tractor', None)
            if not tractor:
                continue
            if tractor.id in seen_ids:
                continue
            seen_ids.add(tractor.id)
            tractores.append(tractor)
        try:
            tractores.sort(key=lambda t: (t.serie or '').lower())
        except Exception:
            pass
    # Obtener letras pendientes para el tractor de la deuda actual
    letras_pendientes = (
        Deudas.query.filter_by(contrato_id=deuda.contrato_id)
        .filter(Deudas.estado_deuda.in_(['Pendiente', 'Refinanciado']))
        .filter(Deudas.tipo != 'Letra Refinanciada(Intereses)')
        .order_by(
            db.func.isnull(Deudas.fecha_vencimiento),
            Deudas.fecha_vencimiento.asc(),
            Deudas.id.desc(),
        )
        .all()
    )

    letra_a_refinanciar_normalizada = _normalize_ref_values_for_select(deuda.letra_a_refinanciar, deuda.contrato_id)
    
    return render_template('buttons/nueva_deuda.html', 
                         deuda=deuda, 
                         contratos=contratos,
                         contrato_seleccionado=contrato_seleccionado,
                         tractores=tractores,
                         letras_pendientes=letras_pendientes,
                         letra_a_refinanciar_normalizada=letra_a_refinanciar_normalizada,
                         next_url=next_url)


# -------------------------------------------------------------------------
# 5. RUTA PARA ELIMINAR UNA DEUDA
# -------------------------------------------------------------------------
@deuda_bp.route('/eliminar/<int:id>', methods=['POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_COBRANZA)
def eliminar_deuda(id):
    deuda = Deudas.query.get_or_404(id)
    contrato_id = deuda.contrato_id  # Guardar el contrato_id antes de eliminar
    
    try:
        # Si es una letra refinanciada, revertir el estado de todas las deudas refinanciadas
        if deuda.tipo == 'Letra Refinanciada(Intereses)' and deuda.letra_a_refinanciar:
            for deuda_ref_id in _extract_refinanciada_deuda_ids(deuda.letra_a_refinanciar):
                still_referenced = (
                    Deudas.query
                    .filter(Deudas.id != deuda.id)
                    .filter(Deudas.contrato_id == deuda.contrato_id)
                    .filter(Deudas.letra_a_refinanciar.like(f'%DEUDA-{deuda_ref_id}(%'))
                    .count()
                )
                if still_referenced:
                    continue
                deuda_original = Deudas.query.filter_by(
                    id=deuda_ref_id,
                    contrato_id=deuda.contrato_id,
                    estado_deuda='Refinanciado'
                ).first()
                if deuda_original:
                    deuda_original.estado_deuda = 'Pendiente'
        
        db.session.delete(deuda)
        db.session.commit()
        flash(f'Deuda eliminada correctamente.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al eliminar la deuda: {str(e)}', 'danger')
    
    # Redirigir al referrer si existe, sino al listado de deudas del contrato si posible
    next_url = request.referrer
    if next_url and 'deudas' in next_url:
        return redirect(next_url)
    if contrato_id:
        return redirect(url_for('credito.ver_deudas_contrato', contrato_id=contrato_id))
    return redirect(url_for('deuda.lista_deudas'))


# -------------------------------------------------------------------------
# 6. RUTA PARA EXPORTAR DATOS DE DEUDAS A EXCEL
# -------------------------------------------------------------------------
@deuda_bp.route('/exportar_excel', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def exportar_deudas_excel():
    search_query = request.args.get('q', '', type=str)
    filtrar_pendientes = request.args.get('pendientes', default=0, type=int)
    filtrar_vencidos = request.args.get('vencidos', default=0, type=int)
    contrato_id_param = request.args.get('contrato_id', type=int)
    
    query = (
        db.session.query(Deudas)
        .options(
            joinedload(Deudas.tractor),
            joinedload(Deudas.contrato).joinedload(Contrato.propietario)
        )
    )

    # Solo deudas con contrato
    query = query.filter(Deudas.contrato_id.isnot(None))

    if contrato_id_param:
        query = query.filter(Deudas.contrato_id == contrato_id_param)

    # Aplicar filtros de pendientes/vencidos igual que en la vista
    hoy = datetime.now().date()
    dentro_30 = hoy + timedelta(days=30)
    vencidos_cond = (
        Deudas.fecha_vencimiento.isnot(None),
        Deudas.fecha_vencimiento < hoy,
        Deudas.estado_deuda != 'Cancelado'
    )
    proximos_30_cond = (
        Deudas.fecha_vencimiento.isnot(None),
        Deudas.fecha_vencimiento >= hoy,
        Deudas.fecha_vencimiento <= dentro_30,
        Deudas.estado_deuda != 'Cancelado'
    )
    if filtrar_pendientes and filtrar_vencidos:
        query = query.filter(
            or_(
                db.and_(*vencidos_cond),
                db.and_(*proximos_30_cond)
            )
        )
    elif filtrar_pendientes:
        query = query.filter(*proximos_30_cond)
    elif filtrar_vencidos:
        query = query.filter(*vencidos_cond)
    else:
        query = query.filter(Deudas.estado_deuda.in_(['Pendiente', 'En Progreso', 'Vencido']))

    if search_query:
        search_like = f'%{search_query}%'
        query = query.join(Contrato, Deudas.contrato).join(Propietario, Contrato.propietario)
        condiciones = [
            Deudas.tipo.ilike(search_like),
            Deudas.moneda.ilike(search_like),
            Propietario.nombre.ilike(search_like),
            Propietario.dni_ruc.ilike(search_like)
        ]
        if search_query.isdigit():
            condiciones.append(Contrato.id == int(search_query))
        query = query.filter(or_(*condiciones))
    
    deudas_data = query.order_by(Deudas.fecha_creacion.desc()).all()

    # Recalcular estado (incluye vencimiento) para lo que se exporta
    hubo_cambios = False
    for d in deudas_data:
        if d.actualizar_estado_por_pagos():
            hubo_cambios = True
    if hubo_cambios:
        db.session.commit()
    
    # Preparar los datos para Pandas
    data = []
    for d in deudas_data:
        data.append({
            'ID': d.id,
            'Contrato ID': d.contrato.id if d.contrato else '',
            'Propietario': d.contrato.propietario.nombre if d.contrato and d.contrato.propietario else '',
            'Tractor Serie': d.tractor.serie if d.tractor else '',
            'Tractor Marca': d.tractor.marca if d.tractor else '',
            'Tractor Modelo': d.tractor.modelo if d.tractor else '',
            'Tipo de Deuda': d.tipo,
            'Monto': float(d.monto) if d.monto else 0,
            'Moneda': d.moneda,
            'Fecha Creación': d.fecha_creacion.strftime('%Y-%m-%d %H:%M:%S') if d.fecha_creacion else '',
            'Fecha Vencimiento': d.fecha_vencimiento.strftime('%Y-%m-%d') if d.fecha_vencimiento else ''
        })

    df = pd.DataFrame(data)
    output = io.BytesIO()
    writer = pd.ExcelWriter(output, engine='openpyxl')
    df.to_excel(writer, sheet_name='Deudas', index=False)
    writer.close()
    output.seek(0)

    response = make_response(output.getvalue())
    filename = 'deudas_export.xlsx'
    
    if search_query:
        filename = f'deudas_filtradas_{search_query.replace(" ", "_")}.xlsx'
        
    response.headers['Content-Disposition'] = f'attachment; filename={filename}'
    response.headers['Content-type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    
    return response


# -------------------------------------------------------------------------
# 7. API RUTA PARA OBTENER DEUDAS DE UN TRACTOR
# -------------------------------------------------------------------------
@deuda_bp.route('/api/tractor/<int:tractor_id>', methods=['GET'])
@login_required
def api_deudas_tractor(tractor_id):
    deudas = Deudas.query.filter_by(tractor_id=tractor_id).all()
    deudas_list = []
    
    for d in deudas:
        deudas_list.append({
            'id': d.id,
            'tipo': d.tipo,
            'monto': float(d.monto) if d.monto else 0,
            'moneda': d.moneda,
            'fecha_creacion': d.fecha_creacion.strftime('%Y-%m-%d %H:%M:%S') if d.fecha_creacion else '',
            'fecha_vencimiento': d.fecha_vencimiento.strftime('%Y-%m-%d') if d.fecha_vencimiento else ''
        })
    
    return jsonify(deudas_list)


# -------------------------------------------------------------------------
# 8. API RUTA PARA OBTENER LETRAS PENDIENTES DE UN TRACTOR
# -------------------------------------------------------------------------
@deuda_bp.route('/api/letras-pendientes/<int:tractor_id>', methods=['GET'])
@login_required
def api_letras_pendientes_tractor(tractor_id):
    letras = Deudas.query.filter_by(
        tractor_id=tractor_id,
        tipo='Letra'
    ).filter(
        Deudas.estado_deuda.in_(['Pendiente', 'Refinanciado'])
    ).all()
    
    letras_list = []
    for letra in letras:
        letras_list.append({
            'id': letra.id,
            'numero': letra.numero or 'S/N',
            'monto': float(letra.monto) if letra.monto else 0,
            'estado': letra.estado_deuda
        })
    
    return jsonify(letras_list)


# -------------------------------------------------------------------------
# 8b. API: OBTENER DEUDAS PENDIENTES POR CONTRATO (para refinanciación)
# -------------------------------------------------------------------------
@deuda_bp.route('/api/deudas-pendientes-por-contrato/<int:contrato_id>', methods=['GET'])
@login_required
def api_deudas_pendientes_por_contrato(contrato_id):
    deudas = (
        Deudas.query.filter_by(contrato_id=contrato_id)
        .filter(Deudas.estado_deuda.in_(['Pendiente', 'Refinanciado']))
        .filter(Deudas.tipo != 'Letra Refinanciada(Intereses)')
        .order_by(
            db.func.isnull(Deudas.fecha_vencimiento),
            Deudas.fecha_vencimiento.asc(),
            Deudas.id.desc(),
        )
        .all()
    )

    items = []
    for d in deudas:
        items.append({
            'id': d.id,
            'tipo': d.tipo,
            'numero': d.numero or None,
            'monto': float(d.monto) if d.monto is not None else 0,
            'moneda': d.moneda,
            'estado': d.estado_deuda,
        })

    return jsonify(items)


# -------------------------------------------------------------------------
# 9. API RUTA PARA OBTENER TRACTORES DE UN CONTRATO
# -------------------------------------------------------------------------
@deuda_bp.route('/api/tractores-por-contrato/<int:contrato_id>', methods=['GET'])
@login_required
def api_tractores_por_contrato(contrato_id):
    contrato = Contrato.query.get(contrato_id)
    if not contrato:
        return jsonify([])

    seen_ids = set()
    tractores_list = []
    for detalle in (getattr(contrato, 'detalles', None) or []):
        tractor = getattr(detalle, 'tractor', None)
        if not tractor:
            continue
        if tractor.id in seen_ids:
            continue
        seen_ids.add(tractor.id)
        tractores_list.append({
            'id': tractor.id,
            'serie': tractor.serie,
            'marca': tractor.marca,
            'modelo': tractor.modelo
        })

    tractores_list.sort(key=lambda t: (t.get('serie') or '').lower())
    return jsonify(tractores_list)
