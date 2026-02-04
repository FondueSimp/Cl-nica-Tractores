from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from app import db 
from app.models import PagosDeudas, Deudas, Tractor, Contrato
from app.security import role_required, ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA
from flask_login import login_required
from datetime import datetime, date
from decimal import Decimal
from app.navigation_utils import get_back_url as _get_back_url


_MOTIVOS_DESCUENTO_PERMITIDOS = {'CONDONACION', 'EXONERACION'}


def _normalizar_tipo_pago(valor: str) -> str:
    """Normaliza el tipo de pago a los 4 valores permitidos.

    Valores permitidos (guardados): BANCOS, YAPE, EFECTIVO, CHEQUE.
    Acepta alias históricos: Transferencia, Yape, Efectivo, Cheque.
    """
    if not valor:
        return 'BANCOS'

    valor = valor.strip()
    aliases = {
        'Transferencia': 'BANCOS',
        'TRANSFERENCIA': 'BANCOS',
        'BANCOS': 'BANCOS',
        'Yape': 'YAPE',
        'YAPE': 'YAPE',
        'Efectivo': 'EFECTIVO',
        'EFECTIVO': 'EFECTIVO',
        'Cheque': 'CHEQUE',
        'CHEQUE': 'CHEQUE',
    }

    if valor in aliases:
        return aliases[valor]

    # fallback: intenta por mayúsculas exactas
    valor_upper = valor.upper()
    if valor_upper in aliases:
        return aliases[valor_upper]

    return valor


_TIPOS_PAGO_PERMITIDOS = {'BANCOS', 'YAPE', 'EFECTIVO', 'CHEQUE'}

# -------------------------------------------------------------------------
# 1. CREACIÓN DEL BLUEPRINT
# -------------------------------------------------------------------------
pagos_bp = Blueprint('pagos', __name__, url_prefix='/pagos')


# -------------------------------------------------------------------------
# 2. RUTA PARA VER TODOS LOS PAGOS DE UNA DEUDA
# -------------------------------------------------------------------------
@pagos_bp.route('/deuda/<int:deuda_id>', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def ver_pagos_deuda(deuda_id):
    """Ver todos los pagos de una deuda específica"""
    deuda = Deudas.query.get_or_404(deuda_id)
    page = request.args.get('page', 1, type=int)
    
    # Obtener pagos paginados
    pagos = PagosDeudas.query.filter_by(deuda_id=deuda_id)\
                             .order_by(PagosDeudas.fecha_pago.desc())\
                             .paginate(page=page, per_page=10, error_out=False)
    
    back_url = _get_back_url('deuda.lista_deudas')
    return render_template('insides/pagos_deuda.html', 
                         deuda=deuda, 
                         pagos=pagos,
                         now=datetime.now(),
                         back_url=back_url)


# -------------------------------------------------------------------------
# 3. RUTA PARA REGISTRAR UN NUEVO PAGO
# -------------------------------------------------------------------------
@pagos_bp.route('/nuevo/<int:deuda_id>', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def nuevo_pago(deuda_id):
    """Registrar un nuevo pago para una deuda"""
    deuda = Deudas.query.get_or_404(deuda_id)
    
    # Obtener la URL de retorno
    next_url = request.args.get('next') or request.referrer or url_for('pagos.ver_pagos_deuda', deuda_id=deuda_id)
    
    if request.method == 'POST':
        try:
            # Validar que la deuda no esté ya cancelada
            if deuda.estado_deuda == 'Cancelado':
                flash('No se puede agregar un pago a una deuda ya cancelada.', 'danger')
                return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))
            
            # Obtener datos del formulario
            fecha_pago_str = request.form.get('fecha_pago', '').strip()
            monto_str = request.form.get('monto', '').strip()
            moneda = request.form.get('moneda', 'PEN').strip()
            tipo_cambio_str = request.form.get('tipo_cambio', '').strip()
            banco = request.form.get('banco', '').strip()
            nr_operacion = request.form.get('nr_operacion', '').strip()
            tipo_pago = _normalizar_tipo_pago(request.form.get('tipo_pago', 'BANCOS'))
            observaciones = request.form.get('observaciones', '').strip()

            aplicar_descuento = (request.form.get('aplicar_descuento') or '').strip() in {'1', 'true', 'on', 'yes'}
            descuento_monto_str = request.form.get('descuento_monto', '').strip()
            descuento_motivo = request.form.get('descuento_motivo', '').strip()

            if tipo_pago not in _TIPOS_PAGO_PERMITIDOS:
                flash('Tipo de pago inválido. Debe ser: BANCOS, YAPE, EFECTIVO o CHEQUE.', 'danger')
                return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))
            
            # Validaciones
            if not fecha_pago_str:
                flash('La fecha de pago es obligatoria.', 'danger')
                return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))
            
            if not monto_str:
                flash('El monto del pago es obligatorio.', 'danger')
                return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))
            
            try:
                fecha_pago = datetime.strptime(fecha_pago_str, '%Y-%m-%d').date()
            except ValueError:
                flash('Formato de fecha inválido. Use YYYY-MM-DD.', 'danger')
                return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))
            
            try:
                monto = Decimal(monto_str)
                if monto <= 0:
                    flash('El monto debe ser mayor a 0.', 'danger')
                    return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))
            except (ValueError, TypeError):
                flash('Monto inválido.', 'danger')
                return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))

            descuento_monto = None
            if aplicar_descuento:
                if not descuento_monto_str:
                    flash('El monto del descuento es obligatorio.', 'danger')
                    return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))
                try:
                    descuento_monto = Decimal(descuento_monto_str)
                    if descuento_monto <= 0:
                        flash('El monto del descuento debe ser mayor a 0.', 'danger')
                        return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))
                except (ValueError, TypeError):
                    flash('Monto de descuento inválido.', 'danger')
                    return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))

                if not descuento_motivo or descuento_motivo not in _MOTIVOS_DESCUENTO_PERMITIDOS:
                    flash('Motivo de descuento inválido. Debe ser CONDONACION o EXONERACION.', 'danger')
                    return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))
            else:
                descuento_motivo = None
            
            # Procesar tipo de cambio si hay conversión de moneda
            tipo_cambio = None
            if moneda != deuda.moneda:
                # Se requiere conversión de moneda
                if not tipo_cambio_str:
                    flash(f'Debe especificar el tipo de cambio para convertir de {moneda} a {deuda.moneda}.', 'danger')
                    return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))
                
                try:
                    tipo_cambio = Decimal(tipo_cambio_str)
                    if tipo_cambio <= 0:
                        flash('El tipo de cambio debe ser mayor a 0.', 'danger')
                        return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))
                except (ValueError, TypeError):
                    flash('Tipo de cambio inválido.', 'danger')
                    return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))
                
                # Calcular monto convertido para información
                if moneda == 'PEN' and deuda.moneda == 'USD':
                    # Pagar deuda USD con PEN
                    monto_convertido = monto / tipo_cambio
                elif moneda == 'USD' and deuda.moneda == 'PEN':
                    # Pagar deuda PEN con USD
                    monto_convertido = monto * tipo_cambio
                else:
                    flash(f'Conversión no soportada: {moneda} → {deuda.moneda}', 'danger')
                    return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))
                
                # Verificar sobrepago (sin mostrar flash aquí)
                monto_convertido_decimal = Decimal(str(monto_convertido))
                saldo_pendiente_decimal = Decimal(str(deuda.saldo_pendiente))
                monto_aplicado = monto_convertido_decimal + (descuento_monto or Decimal('0'))
                es_sobrepago = monto_aplicado > saldo_pendiente_decimal
                sobrepago_info = f'Sobrepago: {float(monto_aplicado - saldo_pendiente_decimal):.2f} {deuda.moneda}' if es_sobrepago else None
            else:
                # Verificar sobrepago (sin mostrar flash aquí)
                monto_decimal = Decimal(str(monto))
                saldo_pendiente_decimal = Decimal(str(deuda.saldo_pendiente))
                monto_aplicado = monto_decimal + (descuento_monto or Decimal('0'))
                es_sobrepago = monto_aplicado > saldo_pendiente_decimal
                sobrepago_info = f'Sobrepago: {float(monto_aplicado - saldo_pendiente_decimal):.2f} {deuda.moneda}' if es_sobrepago else None
            
            # Crear el nuevo pago
            nuevo_pago = PagosDeudas(
                deuda_id=deuda_id,
                fecha_pago=fecha_pago,
                monto=monto,
                moneda=moneda,
                tipo_cambio=tipo_cambio,
                banco=banco if banco else None,
                nr_operacion=nr_operacion if nr_operacion else None,
                tipo_pago=tipo_pago,
                observaciones=observaciones if observaciones else None,
                descuento_monto=descuento_monto,
                descuento_motivo=descuento_motivo
            )
            
            db.session.add(nuevo_pago)
            
            # Actualizar el estado de la deuda si está completamente pagada
            estado_cambiado = deuda.actualizar_estado_por_pagos()
            
            db.session.commit()
            
            # VERIFICACIÓN FINAL FORZADA - Asegurar que el estado sea correcto
            db.session.refresh(deuda)

            # Verificación directa del estado final (incluye vencimiento)
            if deuda.actualizar_estado_por_pagos():
                db.session.commit()
                estado_cambiado = True
            
            # Mensaje de éxito (incluyendo información de sobrepago si aplica)
            mensaje = f'Pago de {monto} {moneda} registrado exitosamente.'
            if descuento_monto and descuento_monto > 0:
                mensaje += f' Descuento: {descuento_monto} {deuda.moneda} ({descuento_motivo}).'
            if estado_cambiado:
                mensaje += f' La deuda ha sido marcada como {deuda.estado_deuda}.'
            
            # Agregar información de sobrepago al mensaje de éxito
            if 'sobrepago_info' in locals() and sobrepago_info:
                mensaje += f' {sobrepago_info}'
            
            flash(mensaje, 'success')
            return redirect(next_url)
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error al registrar el pago: {str(e)}', 'danger')
            return redirect(url_for('pagos.nuevo_pago', deuda_id=deuda_id))
    
    # GET: Mostrar formulario
    return render_template('buttons/nuevo_pago.html', 
                         deuda=deuda, 
                         next_url=next_url,
                         fecha_actual=date.today().strftime('%Y-%m-%d'))


# -------------------------------------------------------------------------
# 4. RUTA PARA EDITAR UN PAGO
# -------------------------------------------------------------------------
@pagos_bp.route('/editar/<int:pago_id>', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_COBRANZA)
def editar_pago(pago_id):
    """Editar un pago existente"""
    pago = PagosDeudas.query.get_or_404(pago_id)
    deuda = pago.deuda
    
    # Obtener la URL de retorno
    next_url = request.args.get('next') or request.referrer or url_for('pagos.ver_pagos_deuda', deuda_id=deuda.id)
    
    if request.method == 'POST':
        try:
            # Obtener datos del formulario
            fecha_pago_str = request.form.get('fecha_pago', '').strip()
            monto_str = request.form.get('monto', '').strip()
            moneda = request.form.get('moneda', 'PEN').strip()
            tipo_cambio_str = request.form.get('tipo_cambio', '').strip()
            banco = request.form.get('banco', '').strip()
            nr_operacion = request.form.get('nr_operacion', '').strip()
            tipo_pago = _normalizar_tipo_pago(request.form.get('tipo_pago', 'BANCOS'))
            observaciones = request.form.get('observaciones', '').strip()

            aplicar_descuento = (request.form.get('aplicar_descuento') or '').strip() in {'1', 'true', 'on', 'yes'}
            descuento_monto_str = request.form.get('descuento_monto', '').strip()
            descuento_motivo = request.form.get('descuento_motivo', '').strip()

            if tipo_pago not in _TIPOS_PAGO_PERMITIDOS:
                flash('Tipo de pago inválido. Debe ser: BANCOS, YAPE, EFECTIVO o CHEQUE.', 'danger')
                return redirect(url_for('pagos.editar_pago', pago_id=pago_id))
            
            # Validaciones básicas
            if not fecha_pago_str or not monto_str:
                flash('La fecha de pago y el monto son obligatorios.', 'danger')
                return redirect(url_for('pagos.editar_pago', pago_id=pago_id))
            
            try:
                fecha_pago = datetime.strptime(fecha_pago_str, '%Y-%m-%d').date()
                monto = Decimal(monto_str)
                if monto <= 0:
                    raise ValueError("Monto debe ser mayor a 0")
            except ValueError as e:
                flash(f'Datos inválidos: {str(e)}', 'danger')
                return redirect(url_for('pagos.editar_pago', pago_id=pago_id))

            descuento_monto = None
            if aplicar_descuento:
                if not descuento_monto_str:
                    flash('El monto del descuento es obligatorio.', 'danger')
                    return redirect(url_for('pagos.editar_pago', pago_id=pago_id))
                try:
                    descuento_monto = Decimal(descuento_monto_str)
                    if descuento_monto <= 0:
                        flash('El monto del descuento debe ser mayor a 0.', 'danger')
                        return redirect(url_for('pagos.editar_pago', pago_id=pago_id))
                except (ValueError, TypeError):
                    flash('Monto de descuento inválido.', 'danger')
                    return redirect(url_for('pagos.editar_pago', pago_id=pago_id))

                if not descuento_motivo or descuento_motivo not in _MOTIVOS_DESCUENTO_PERMITIDOS:
                    flash('Motivo de descuento inválido. Debe ser CONDONACION o EXONERACION.', 'danger')
                    return redirect(url_for('pagos.editar_pago', pago_id=pago_id))
            else:
                descuento_motivo = None
            
            # Procesar tipo de cambio si hay conversión de moneda
            tipo_cambio = None
            if moneda != deuda.moneda:
                if not tipo_cambio_str:
                    flash(f'Debe especificar el tipo de cambio para convertir de {moneda} a {deuda.moneda}.', 'danger')
                    return redirect(url_for('pagos.editar_pago', pago_id=pago_id))
                
                try:
                    tipo_cambio = Decimal(tipo_cambio_str)
                    if tipo_cambio <= 0:
                        flash('El tipo de cambio debe ser mayor a 0.', 'danger')
                        return redirect(url_for('pagos.editar_pago', pago_id=pago_id))
                except (ValueError, TypeError):
                    flash('Tipo de cambio inválido.', 'danger')
                    return redirect(url_for('pagos.editar_pago', pago_id=pago_id))
            
            # Calcular monto convertido para información
            if moneda != deuda.moneda and tipo_cambio:
                if moneda == 'PEN' and deuda.moneda == 'USD':
                    monto_convertido = monto / tipo_cambio
                elif moneda == 'USD' and deuda.moneda == 'PEN':
                    monto_convertido = monto * tipo_cambio
                else:
                    flash(f'Conversión no soportada: {moneda} → {deuda.moneda}', 'danger')
                    return redirect(url_for('pagos.editar_pago', pago_id=pago_id))
            else:
                monto_convertido = monto
            
            # Nota: Se permite que los pagos excedan el total de la deuda (sobrepagos)
            # Calcular total después de esta edición
            total_otros_pagos_convertidos = sum(p.monto_convertido for p in deuda.pagos if p.id != pago.id)
            total_otros_descuentos = sum(float(getattr(p, 'descuento_monto', 0) or 0) for p in deuda.pagos if p.id != pago.id)
            total_despues_edicion = total_otros_pagos_convertidos + float(monto_convertido) + total_otros_descuentos + float(descuento_monto or 0)
            
            # Mostrar advertencia si excede, pero permitir continuar
            sobrepago_info = None
            monto_base = float(deuda.monto or 0) if deuda.tipo == 'Letra' else float(deuda.monto_total)
            if total_despues_edicion > monto_base:
                total_despues_decimal = Decimal(str(total_despues_edicion))
                monto_total_decimal = Decimal(str(monto_base))
                sobrepago_exceso = total_despues_decimal - monto_total_decimal
                sobrepago_info = f'Sobrepago: {float(sobrepago_exceso):.2f} {deuda.moneda}'
            
            # Actualizar el pago
            pago.fecha_pago = fecha_pago
            pago.monto = monto
            pago.moneda = moneda
            pago.tipo_cambio = tipo_cambio
            pago.banco = banco if banco else None
            pago.nr_operacion = nr_operacion if nr_operacion else None
            pago.tipo_pago = tipo_pago
            pago.observaciones = observaciones if observaciones else None
            pago.descuento_monto = descuento_monto
            pago.descuento_motivo = descuento_motivo
            
            # Actualizar el estado de la deuda
            estado_cambiado = deuda.actualizar_estado_por_pagos()
            
            db.session.commit()
            
            # VERIFICACIÓN FINAL FORZADA
            db.session.refresh(deuda)

            # Verificación directa del estado final (incluye vencimiento)
            if deuda.actualizar_estado_por_pagos():
                db.session.commit()
                estado_cambiado = True
            
            # Mensaje de éxito (incluyendo información de sobrepago si aplica)
            mensaje = f'Pago actualizado exitosamente.'
            if estado_cambiado:
                mensaje += f' El estado de la deuda ha sido actualizado a {deuda.estado_deuda}.'
            
            # Agregar información de sobrepago al mensaje de éxito
            if sobrepago_info:
                mensaje += f' {sobrepago_info}'
            
            flash(mensaje, 'success')
            return redirect(next_url)
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error al actualizar el pago: {str(e)}', 'danger')
            return redirect(url_for('pagos.editar_pago', pago_id=pago_id))
    
    # GET: Mostrar formulario de edición
    return render_template('buttons/nuevo_pago.html', 
                         deuda=deuda, 
                         pago=pago,
                         next_url=next_url)


# -------------------------------------------------------------------------
# 5. RUTA PARA ACTUALIZAR ESTADOS DE TODAS LAS DEUDAS
# -------------------------------------------------------------------------
@pagos_bp.route('/actualizar_estados_masivo', methods=['POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_COBRANZA)
def actualizar_estados_masivo():
    """Actualiza el estado de todas las deudas basado en sus pagos"""
    try:
        deudas_actualizadas = Deudas.actualizar_todos_los_estados()
        
        if deudas_actualizadas:
            mensaje = f"Se actualizaron {len(deudas_actualizadas)} deudas:\n"
            for deuda in deudas_actualizadas:
                mensaje += f"• {deuda['tipo']} {deuda.get('numero', '')} → {deuda['estado_nuevo']}\n"
            flash(mensaje, 'success')
        else:
            flash('Todos los estados de deudas están correctos.', 'info')
            
    except Exception as e:
        flash(f'Error al actualizar estados: {str(e)}', 'danger')
    
    return redirect(request.referrer or url_for('deuda.lista_deudas'))


# -------------------------------------------------------------------------
# 7. RUTA PARA ELIMINAR UN PAGO
# -------------------------------------------------------------------------
@pagos_bp.route('/eliminar/<int:pago_id>', methods=['POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_COBRANZA)
def eliminar_pago(pago_id):
    """Eliminar un pago"""
    pago = PagosDeudas.query.get_or_404(pago_id)
    deuda = pago.deuda
    
    try:
        db.session.delete(pago)
        
        # Actualizar el estado de la deuda después de eliminar el pago
        estado_cambiado = deuda.actualizar_estado_por_pagos()
        
        db.session.commit()
        
        # VERIFICACIÓN FINAL FORZADA
        db.session.refresh(deuda)

        # Verificar estado directamente (incluye vencimiento)
        if deuda.actualizar_estado_por_pagos():
            db.session.commit()
            estado_cambiado = True
        
        mensaje = f'Pago eliminado correctamente.'
        if estado_cambiado:
            mensaje += f' El estado de la deuda ha sido actualizado a {deuda.estado_deuda}.'
        
        flash(mensaje, 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Error al eliminar el pago: {str(e)}', 'danger')
    
    # Redirigir al referrer si existe, sino a la lista de pagos de la deuda
    next_url = request.referrer
    if next_url and 'pagos' in next_url:
        return redirect(next_url)
    return redirect(url_for('pagos.ver_pagos_deuda', deuda_id=deuda.id))


# -------------------------------------------------------------------------
# 6. API PARA OBTENER RESUMEN DE PAGOS DE UNA DEUDA
# -------------------------------------------------------------------------
@pagos_bp.route('/api/deuda/<int:deuda_id>/resumen', methods=['GET'])
@login_required
def api_resumen_pagos_deuda(deuda_id):
    """API para obtener resumen de pagos de una deuda"""
    deuda = Deudas.query.get_or_404(deuda_id)
    
    pagos_data = []
    for pago in deuda.pagos:
        pagos_data.append(pago.to_dict())
    
    return jsonify({
        'deuda': deuda.to_dict(),
        'pagos': pagos_data,
        'total_pagos': len(pagos_data),
        'resumen': {
            'monto_total': deuda.monto_total,
            'total_pagado': deuda.total_pagado,
            'saldo_pendiente': deuda.saldo_pendiente,
            'esta_completamente_pagada': deuda.esta_completamente_pagada,
            'porcentaje_pagado': (deuda.total_pagado / deuda.monto_total * 100) if deuda.monto_total > 0 else 0
        }
    })


# -------------------------------------------------------------------------
# 7. RUTA PARA VER RESUMEN GENERAL DE PAGOS
# -------------------------------------------------------------------------
@pagos_bp.route('/', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def resumen_pagos():
    """Ver resumen general de pagos"""
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '', type=str)
    
    # Query base para pagos con información de deuda y tractor
    query = db.session.query(PagosDeudas)\
                     .join(Deudas)\
                     .outerjoin(Tractor)\
                     .outerjoin(Contrato, Deudas.contrato_id == Contrato.id)
    
    # Aplicar filtro de búsqueda si existe
    if search_query:
        search_like = f'%{search_query}%'
        query = query.filter(
            db.or_(
                Tractor.serie.ilike(search_like),
                Tractor.marca.ilike(search_like),
                Deudas.tipo.ilike(search_like),
                PagosDeudas.banco.ilike(search_like),
                PagosDeudas.nr_operacion.ilike(search_like)
            )
        )
    
    # Ordenar por fecha de pago más reciente
    query = query.order_by(PagosDeudas.fecha_pago.desc())
    
    # Paginar resultados
    pagos = query.paginate(page=page, per_page=15, error_out=False)
    
    return render_template('insides/resumen_pagos.html', 
                         pagos=pagos, 
                         search_query=search_query,
                         now=datetime.now())