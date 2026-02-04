from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
import re
from flask_login import login_required, current_user
from sqlalchemy import or_
from sqlalchemy.orm import joinedload
from app import db
from app.models import LlamadaCRM, Propietario, Usuario, Departamento, Provincia, Distrito, SeguimientoLlamada, Tractor
from app.security import role_required, ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA, ROLE_MECANICO
from app.navigation_utils import set_navigation_context

llamadas_bp = Blueprint('llamadas', __name__)

# Auxiliar: convertir IDs de ubigeo a nombres

def get_ubigeo_names(depto_id_str, prov_id_str, dist_id_str):
    depto_id = int(depto_id_str) if depto_id_str and str(depto_id_str).isdigit() else None
    prov_id = int(prov_id_str) if prov_id_str and str(prov_id_str).isdigit() else None
    dist_id = int(dist_id_str) if dist_id_str and str(dist_id_str).isdigit() else None

    depto = Departamento.query.filter_by(idDepartamento=depto_id).first()
    prov = Provincia.query.filter_by(idProvincia=prov_id).first()
    dist = Distrito.query.filter_by(idDistrito=dist_id).first()

    return {
        'departamento': depto.departamento if depto else '',
        'provincia': prov.provincia if prov else '',
        'distrito': dist.distrito if dist else ''
    }


@llamadas_bp.route('/lista', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def lista_llamadas():
    set_navigation_context()

    page = request.args.get('page', 1, type=int)
    per_page = 10
    q = request.args.get('q', '').strip()

    query = LlamadaCRM.query.options(
        joinedload(LlamadaCRM.asesor).load_only(Usuario.nombre_usuario, Usuario.nombre_persona),
        joinedload(LlamadaCRM.asignado_usuario).load_only(Usuario.nombre_usuario, Usuario.nombre_persona),
        joinedload(LlamadaCRM.propietario).load_only(Propietario.nombre, Propietario.dni_ruc)
    ).order_by(LlamadaCRM.fecha_creacion.desc())

    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                LlamadaCRM.codigo.ilike(like),
                LlamadaCRM.tipo.ilike(like),
                LlamadaCRM.nombre.ilike(like),
                LlamadaCRM.contacto.ilike(like),
                LlamadaCRM.telefono.ilike(like),
                LlamadaCRM.email.ilike(like),
                LlamadaCRM.dni_ruc.ilike(like),
                LlamadaCRM.departamento.ilike(like),
                LlamadaCRM.provincia.ilike(like),
                LlamadaCRM.distrito.ilike(like),
                LlamadaCRM.comentario.ilike(like),
            )
        )

    llamadas = query.paginate(page=page, per_page=per_page, error_out=False)

    return render_template('insides/llamadas.html', title='Llamadas a Clientes', llamadas=llamadas, search_query=q)


@llamadas_bp.route('/nueva', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def nueva_llamada():
    if request.method == 'POST':
        form = request.form
        tipo = form.get('tipo')
        captacion = form.get('captacion')
        canal = form.get('canal')
        nombre = form.get('nombre')
        contacto = form.get('contacto')
        telefono = form.get('telefono')
        email = form.get('email')
        dni_ruc = form.get('dni_ruc')

        # Ubigeo IDs -> Nombres
        departamento_id = form.get('departamento')
        provincia_id = form.get('provincia')
        distrito_id = form.get('distrito')
        ubigeo_names = get_ubigeo_names(departamento_id, provincia_id, distrito_id)
        direccion = form.get('direccion')

        comentario = form.get('comentario')
        # Equipo asociado (requerido y validado)
        serie_equipo = (form.get('serie_equipo') or '').strip()
        modelo_equipo = form.get('modelo_equipo')
        estado = form.get('estado') or 'Abierto'

        # Mecánico asignado (opcional)
        asignado_id_raw = (form.get('asignado') or '').strip()
        asignado_id = int(asignado_id_raw) if asignado_id_raw.isdigit() else None

        # Propietario por DNI/RUC si existe
        propietario_id = None
        if dni_ruc:
            propietario = Propietario.query.filter_by(dni_ruc=dni_ruc.strip()).first()
            if propietario:
                propietario_id = propietario.id
                # Si falta nombre/contacto, completar desde propietario
                if not nombre:
                    nombre = propietario.nombre
                if not contacto:
                    contacto = propietario.contacto

        # Validaciones
        if not tipo:
            flash('Debe seleccionar el tipo de llamada.', 'error')
            return render_template('buttons/nueva_llamada.html', title='Registrar Llamada')

        # Validar serie: existe y estado vendido/alquilado
        if not serie_equipo:
            departamentos = Departamento.query.order_by(Departamento.departamento).all()
            flash('Debe ingresar la serie del equipo.', 'error')
            return render_template('buttons/nueva_llamada.html', title='Registrar Llamada', departamentos=departamentos)

        tractor_ok = None
        try:
            tractor_ok = Tractor.query.filter(Tractor.serie == serie_equipo).first()
        except Exception:
            tractor_ok = None
        if not tractor_ok:
            departamentos = Departamento.query.order_by(Departamento.departamento).all()
            flash('No se puede guardar: la serie no existe.', 'error')
            return render_template('buttons/nueva_llamada.html', title='Registrar Llamada', departamentos=departamentos)
        estado_tractor = (tractor_ok.estado or '').strip().lower()
        if estado_tractor not in ['vendido', 'alquilado']:
            departamentos = Departamento.query.order_by(Departamento.departamento).all()
            flash('No se puede guardar: el equipo no está Vendido o Alquilado.', 'error')
            return render_template('buttons/nueva_llamada.html', title='Registrar Llamada', departamentos=departamentos)

        # Completar modelo del equipo si falta
        if not modelo_equipo:
            modelo_equipo = tractor_ok.modelo

        # Validar que el asignado (si existe) sea mecánico
        if asignado_id:
            mecanico = (
                Usuario.query
                .join(Usuario.rol)
                .filter(Usuario.id == asignado_id)
                .filter_by(nombre=ROLE_MECANICO)
                .first()
            )
            if not mecanico:
                departamentos = Departamento.query.order_by(Departamento.departamento).all()
                flash('El usuario seleccionado en "Asignar a" no es un mecánico válido.', 'error')
                return render_template('buttons/nueva_llamada.html', title='Registrar Llamada', departamentos=departamentos)

        try:
            llamada = LlamadaCRM(
                tipo=tipo,
                captacion=captacion,
                canal=canal,
                nombre=nombre,
                contacto=contacto,
                telefono=telefono,
                email=email,
                dni_ruc=dni_ruc,
                propietario_id=propietario_id,
                departamento=ubigeo_names['departamento'],
                provincia=ubigeo_names['provincia'],
                distrito=ubigeo_names['distrito'],
                direccion=direccion,
                asesor_id=current_user.id,
                asignado=asignado_id,
                comentario=comentario,
                estado=estado,
                modelo_equipo=modelo_equipo,
                serie_equipo=serie_equipo,
            )
            db.session.add(llamada)
            # Flush para obtener ID y asignar código legible
            db.session.flush()
            if llamada.id and not llamada.codigo:
                llamada.codigo = f"SC{llamada.id:04d}"
            db.session.commit()
            flash(f"Llamada registrada correctamente. Código: {llamada.codigo}", 'success')
            return redirect(url_for('llamadas.nueva_llamada'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al registrar la llamada: {str(e)}', 'error')

    # GET o POST con error
    departamentos = Departamento.query.order_by(Departamento.departamento).all()
    # Previsualización de código: SC + próximo ID (solo visual, el definitivo se asigna al guardar)
    try:
        from sqlalchemy import func
        last_id = db.session.query(func.max(LlamadaCRM.id)).scalar() or 0
        next_code = f"SC{(last_id + 1):04d}"
    except Exception:
        next_code = "SC0001"
    return render_template(
        'buttons/nueva_llamada.html',
        title='Registrar Llamada',
        departamentos=departamentos,
        codigo_preview=next_code,
        mecanicos_api_url=url_for('llamadas.buscar_mecanicos')
    )


@llamadas_bp.route('/api/mecanicos', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def buscar_mecanicos():
    """Devuelve lista de usuarios con rol mecánico, filtrable por 'q'."""
    q = (request.args.get('q') or '').strip()
    query = (
        Usuario.query
        .join(Usuario.rol)
        .filter_by(nombre=ROLE_MECANICO)
        .order_by(Usuario.nombre_persona.asc(), Usuario.nombre_usuario.asc())
    )
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                Usuario.nombre_persona.ilike(like),
                Usuario.nombre_usuario.ilike(like)
            )
        )
    users = query.limit(30).all()
    return jsonify([
        {
            'id': u.id,
            'nombre_persona': u.nombre_persona,
            'nombre_usuario': u.nombre_usuario,
            'label': f"{(u.nombre_persona or '').strip()} ({u.nombre_usuario})".strip()
        }
        for u in users
    ])


@llamadas_bp.route('/<int:id>', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def detalle_llamada(id):
    llamada = LlamadaCRM.query.options(
        joinedload(LlamadaCRM.asesor),
        joinedload(LlamadaCRM.asignado_usuario),
        joinedload(LlamadaCRM.propietario)
    ).get_or_404(id)

    if request.method == 'POST':
        form = request.form
        llamada.tipo = form.get('tipo') or llamada.tipo
        llamada.captacion = form.get('captacion') or llamada.captacion
        llamada.canal = form.get('canal') or llamada.canal
        llamada.nombre = form.get('nombre') or llamada.nombre
        llamada.contacto = form.get('contacto') or llamada.contacto
        llamada.telefono = form.get('telefono') or llamada.telefono
        llamada.email = form.get('email') or llamada.email
        llamada.dni_ruc = form.get('dni_ruc') or llamada.dni_ruc
        existing_comment = llamada.comentario or ''
        tag_match = re.search(r"\[MANT:(\d+)\]", existing_comment)
        new_comment = form.get('comentario')
        if tag_match:
            tag = tag_match.group(0)
            if new_comment:
                if tag not in new_comment:
                    new_comment = (new_comment.strip() + " " + tag).strip()
            else:
                new_comment = tag
        llamada.comentario = new_comment
        llamada.estado = form.get('estado') or llamada.estado

        # Editar mecánico asignado (opcional)
        asignado_id_raw = (form.get('asignado') or '').strip()
        asignado_id = int(asignado_id_raw) if asignado_id_raw.isdigit() else None
        if asignado_id:
            mecanico = (
                Usuario.query
                .join(Usuario.rol)
                .filter(Usuario.id == asignado_id)
                .filter_by(nombre=ROLE_MECANICO)
                .first()
            )
            if not mecanico:
                flash('El usuario seleccionado en "Asignado a" no es un mecánico válido.', 'danger')
                return redirect(url_for('llamadas.detalle_llamada', id=llamada.id, next=request.args.get('next')))
        llamada.asignado = asignado_id

        # Ubigeo actualización
        departamento_id = form.get('departamento')
        provincia_id = form.get('provincia')
        distrito_id = form.get('distrito')
        ubigeo_names = get_ubigeo_names(departamento_id, provincia_id, distrito_id)
        llamada.departamento = ubigeo_names['departamento']
        llamada.provincia = ubigeo_names['provincia']
        llamada.distrito = ubigeo_names['distrito']
        llamada.direccion = form.get('direccion')

        seg = SeguimientoLlamada(
            llamada_id=llamada.id,
            asesor_id=current_user.id,
            codigo_llamada=llamada.codigo or f"SC{llamada.id:04d}",
            serie_equipo=llamada.serie_equipo,
            tipo_llamada=llamada.tipo,
            captacion=llamada.captacion,
            canal=llamada.canal,
            estado=llamada.estado,
            nombre_razon=llamada.nombre,
            contacto=llamada.contacto,
            comentario=llamada.comentario,
        )

        try:
            db.session.add(seg)
            db.session.commit()
            flash('Llamada actualizada y seguimiento registrado.', 'success')
            return redirect(url_for('llamadas.detalle_llamada', id=llamada.id))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al actualizar la llamada: {str(e)}', 'danger')

    # GET: preparar departamentos y precarga por nombres → intentar seleccionar en UI
    departamentos = Departamento.query.order_by(Departamento.departamento).all()
    # Cargar seguimientos existentes ordenados por fecha desc
    seguimientos = SeguimientoLlamada.query.filter_by(llamada_id=llamada.id).order_by(SeguimientoLlamada.fecha.desc()).all()

    # Resolver equipo/tractor por serie para mostrar estadoP y otros datos
    tractor_equipo = None
    try:
        if llamada.serie_equipo:
            tractor_equipo = Tractor.query.filter_by(serie=llamada.serie_equipo).first()
    except Exception:
        tractor_equipo = None

    # Para cada seguimiento, intentar obtener el tractor por serie del seguimiento
    seg_tractores = []
    for s in seguimientos:
        tr = None
        try:
            if s.serie_equipo:
                tr = Tractor.query.filter_by(serie=s.serie_equipo).first()
        except Exception:
            tr = None
        seg_tractores.append(tr)

    return render_template(
        'insides/llamada_detalle.html',
        title=f'Detalle Llamada #{llamada.id}',
        departamentos=departamentos,
        llamada=llamada,
        seguimientos=seguimientos,
        tractor_equipo=tractor_equipo,
        seg_tractores=seg_tractores,
        mecanicos_api_url=url_for('llamadas.buscar_mecanicos'),
    )


@llamadas_bp.route('/<int:id>/seguimiento', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def seguimiento_llamada(id):
    return redirect(url_for('llamadas.detalle_llamada', id=id))
