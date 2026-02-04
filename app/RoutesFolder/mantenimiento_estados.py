# RoutesFolder/mantenimiento_estados.py
from flask import Blueprint, request, flash, redirect, url_for, jsonify
from flask_login import login_required
from app.models import Deudas, db
from app.security import role_required, ROLE_ADMIN, ROLE_GERENTE
from datetime import datetime

mantenimiento_bp = Blueprint('mantenimiento', __name__, url_prefix='/mantenimiento')

@mantenimiento_bp.route('/corregir_estados_deudas', methods=['POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE)
def corregir_estados_deudas():
    """Corrige automáticamente los estados de todas las deudas"""
    try:
        # Obtener todas las deudas
        todas_las_deudas = Deudas.query.all()
        correcciones = []
        
        for deuda in todas_las_deudas:
            estado_anterior = deuda.estado_deuda

            # Aplicar la lógica central del modelo (incluye vencimiento)
            if deuda.actualizar_estado_por_pagos():
                correcciones.append({
                    'id': deuda.id,
                    'tipo': deuda.tipo,
                    'numero': deuda.numero or 'S/N',
                    'estado_anterior': estado_anterior,
                    'estado_nuevo': deuda.estado_deuda,
                    'razon': 'Recalculado automáticamente'
                })
        
        if correcciones:
            db.session.commit()
            
            # Crear mensaje detallado
            mensaje = f"✅ Se corrigieron {len(correcciones)} deudas:\n"
            for correccion in correcciones:
                mensaje += f"• ID {correccion['id']} ({correccion['tipo']} {correccion['numero']}): {correccion['estado_anterior']} → {correccion['estado_nuevo']}\n"
            
            flash(mensaje, 'success')
        else:
            flash('✅ Todos los estados de las deudas están correctos.', 'info')
        
        return redirect(request.referrer or url_for('deuda.lista_deudas'))
        
    except Exception as e:
        db.session.rollback()
        flash(f'❌ Error al corregir estados: {str(e)}', 'danger')
        return redirect(request.referrer or url_for('deuda.lista_deudas'))


@mantenimiento_bp.route('/verificar_estados_json')
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE)
def verificar_estados_json():
    """API para verificar estados inconsistentes sin modificar"""
    try:
        todas_las_deudas = Deudas.query.all()
        problemas = []
        
        for deuda in todas_las_deudas:
            if deuda.esta_completamente_pagada and deuda.estado_deuda not in ['Cancelado', 'Refinanciado']:
                problemas.append({
                    'id': deuda.id,
                    'tipo': deuda.tipo,
                    'numero': deuda.numero,
                    'estado_actual': deuda.estado_deuda,
                    'estado_correcto': 'Cancelado',
                    'monto_total': float(deuda.monto_total),
                    'total_pagado': float(deuda.total_pagado),
                    'saldo_pendiente': float(deuda.saldo_pendiente),
                    'problema': 'Deuda pagada pero no marcada como Cancelado'
                })
            elif not deuda.esta_completamente_pagada and deuda.estado_deuda == 'Cancelado':
                problemas.append({
                    'id': deuda.id,
                    'tipo': deuda.tipo,
                    'numero': deuda.numero,
                    'estado_actual': deuda.estado_deuda,
                    'estado_correcto': 'Pendiente',
                    'monto_total': float(deuda.monto_total),
                    'total_pagado': float(deuda.total_pagado),
                    'saldo_pendiente': float(deuda.saldo_pendiente),
                    'problema': 'Deuda marcada como Cancelado pero no está pagada'
                })
        
        return jsonify({
            'problemas_encontrados': len(problemas),
            'deudas_con_problemas': problemas,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@mantenimiento_bp.route('/estado_deuda/<int:deuda_id>')
@login_required
def estado_deuda_detalle(deuda_id):
    """Obtiene el estado detallado de una deuda específica"""
    try:
        deuda = Deudas.query.get_or_404(deuda_id)
        
        return jsonify({
            'id': deuda.id,
            'tipo': deuda.tipo,
            'numero': deuda.numero,
            'monto_total': float(deuda.monto_total),
            'total_pagado': float(deuda.total_pagado),
            'saldo_pendiente': float(deuda.saldo_pendiente),
            'estado_actual': deuda.estado_deuda,
            'completamente_pagada': deuda.esta_completamente_pagada,
            'cantidad_pagos': len(deuda.pagos),
            'pagos': [{
                'id': pago.id,
                'fecha': pago.fecha_pago.isoformat() if pago.fecha_pago else None,
                'monto': float(pago.monto),
                'moneda': pago.moneda,
                'monto_convertido': float(pago.monto_convertido)
            } for pago in deuda.pagos]
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500