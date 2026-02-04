from flask import jsonify
from app.models import Contrato
from app.RoutesFolder.deuda import deuda_bp
from flask_login import login_required

@deuda_bp.route('/api/tractores-por-contrato/<int:contrato_id>', methods=['GET'])
@login_required
def api_tractores_por_contrato(contrato_id):
    contrato = Contrato.query.get(contrato_id)
    if not contrato:
        return jsonify([])
    tractores = [
        {
            'id': d.tractor.id,
            'serie': d.tractor.serie,
            'marca': d.tractor.marca,
            'modelo': d.tractor.modelo
        }
        for d in contrato.detalles if d.tractor
    ]
    return jsonify(tractores)
