from flask import Blueprint, render_template, redirect, url_for, flash, request, make_response, Response
from flask_login import login_required, current_user
from app import db
# Importa los modelos necesarios
from app.models import Oservicios, Usuario, Rol, Departamento, Provincia, Distrito, RepuestoInsumo, LlamadaCRM
from app.security import role_required, ROLE_ADMIN, ROLE_GERENTE, ROLE_MECANICO, ROLE_ASESOR, ROLE_COBRANZA
from sqlalchemy.exc import IntegrityError, SQLAlchemyError 
from sqlalchemy import or_, cast, String, and_, extract
import re
import pandas as pd
import io
from app.RoutesFolder.generar_pdf_oservicio import generar_pdf_oservicio

# Crea el Blueprint
oservicios_bp = Blueprint('oservicios', __name__, template_folder='templates')

# =================================================================
# FUNCIÓN AUXILIAR: Obtener Usuarios por Rol (Mecánico)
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
# RUTA: LISTA DE OTROS SERVICIOS (GET)
# =================================================================
# ==========================================================
# 🧩 RUTA: LISTA DE OTROS SERVICIOS (con búsqueda avanzada)
# ==========================================================
@oservicios_bp.route('/', methods=['GET'])
@login_required
# Solo roles permitidos, excluyendo COBRANZA
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_MECANICO, ROLE_ASESOR)
def lista_servicios():
    page = request.args.get('page', 1, type=int)
    query = request.args.get('q', '').strip()
    per_page = 10

    # Alias para evitar conflictos en joins
    TecnicoPrincipal = db.aliased(Usuario, name='tp')
    Ayudante1 = db.aliased(Usuario, name='a1')
    Ayudante2 = db.aliased(Usuario, name='a2')

    # Base query
    servicios_query = (
        Oservicios.query
        .order_by(Oservicios.id.desc())
        .outerjoin(TecnicoPrincipal, Oservicios.tecnico_principal_id == TecnicoPrincipal.id)
        .outerjoin(Ayudante1, Oservicios.ayudante_1_id == Ayudante1.id)
        .outerjoin(Ayudante2, Oservicios.ayudante_2_id == Ayudante2.id)
    )

    # ==========================================================
    # 🔍 FILTRO DE BÚSQUEDA AVANZADO
    # ==========================================================
    if query:
        # Buscar por fecha exacta YYYY-MM-DD en fecha_creacion
        from datetime import datetime
        try:
            date_query = datetime.strptime(query, '%Y-%m-%d').date()
            servicios_query = servicios_query.filter(
                cast(Oservicios.fecha_creacion, String).like(f"{date_query}%")
            )
        except ValueError:
            pass
        # --- Buscar por código tipo "REQ2501" ---
        if query.upper().startswith("OREQ"):
            try:
                code = query.upper().replace("OREQ", "").strip()
                year_part = code[:2]   # "25"
                id_part = code[2:]     # "01"

                if year_part.isdigit() and id_part.isdigit():
                    year_full = 2000 + int(year_part)  # "25" → 2025
                    serv_id = int(id_part)

                    servicios_query = servicios_query.filter(
                        and_(
                            extract('year', Oservicios.fecha_creacion) == year_full,
                            Oservicios.id == serv_id
                        )
                    )
                else:
                    servicios_query = servicios_query.filter(False)  # no devuelve nada
            except Exception:
                servicios_query = servicios_query.filter(False)

        # --- Búsqueda general ---
        else:
            search_term = f"%{query}%"
            servicios_query = servicios_query.filter(
                or_(
                    Oservicios.tipo_servicio.ilike(search_term),
                    Oservicios.detalle.ilike(search_term),
                    Oservicios.OT.ilike(search_term),
                    Oservicios.estado.ilike(search_term),
                    Oservicios.factura.ilike(search_term),
                    Oservicios.moneda_factura.ilike(search_term),
                    cast(Oservicios.monto_factura, String).ilike(search_term),
                    cast(Oservicios.total_viaticos, String).ilike(search_term),
                    cast(Oservicios.total_gastosD, String).ilike(search_term),
                    cast(Oservicios.id, String).ilike(search_term),
                    # 🆕 Campos de vehículo
                    Oservicios.tipo_vehiculo.ilike(search_term),
                    Oservicios.marca.ilike(search_term),
                    Oservicios.modelo.ilike(search_term),
                    Oservicios.placa.ilike(search_term),
                    TecnicoPrincipal.nombre_persona.ilike(search_term),
                    TecnicoPrincipal.nombre_usuario.ilike(search_term),
                    Ayudante1.nombre_persona.ilike(search_term),
                    Ayudante1.nombre_usuario.ilike(search_term),
                    Ayudante2.nombre_persona.ilike(search_term),
                    Ayudante2.nombre_usuario.ilike(search_term),
                )
            )

    # ==========================================================
    # 📄 PAGINACIÓN
    # ==========================================================
    servicios = servicios_query.paginate(page=page, per_page=per_page, error_out=False)

    return render_template(
        'insides/lista_servicios.html',
        title='Listado de Otros Servicios',
        servicios=servicios
    )


# =================================================================
# RUTA: AGREGAR NUEVO OTRO SERVICIO (GET/POST)
# =================================================================
@oservicios_bp.route('/nuevo', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_MECANICO, ROLE_ASESOR)
def nuevo_servicio():
    mecanicos_list = get_mecanicos()
    departamentos = Departamento.query.order_by(Departamento.departamento).all()
    form_data = request.form.to_dict() if request.method == 'POST' else {}

    if request.method == 'POST':
        tipo_servicio = request.form.get('tipo_servicio')
        descripcion_trabajo = request.form.get('detalle')
        OT = request.form.get('ot')
        OT = OT.strip() if OT and OT.strip() != '' else None
        estado = request.form.get('estado')

        tecnico_principal_id = request.form.get('tecnico_principal_id')
        ayudante_1_id = request.form.get('ayudante_1_id')
        ayudante_2_id = request.form.get('ayudante_2_id')

        fecha_inicio = request.form.get('fecha_inicio') or None
        fecha_fin = request.form.get('fecha_fin') or None
        total_gastos = request.form.get('total_gastos')
        observacion_mecanico = request.form.get('observacion_mecanico')
        observacion_postventa = request.form.get('observacion_postventa')

        # 🆕 Nuevos campos
        total_viaticos = request.form.get('total_viaticos')
        total_gastosD = request.form.get('total_gastosD')
        factura = request.form.get('factura')
        moneda_factura = request.form.get('moneda_factura')
        monto_factura = request.form.get('monto_factura')
        
        # 🆕 Campos de vehículo
        tipo_vehiculo = request.form.get('tipo_vehiculo')
        marca = request.form.get('marca')
        modelo = request.form.get('modelo')
        placa = request.form.get('placa')
        
        # 🆕 Nuevos campos agregados (ubicación, horas, requerimiento, calificación)
        requerimiento = request.form.get('requerimiento')
        hora_inicio = request.form.get('hora_inicio')
        hora_fin = request.form.get('hora_fin')
        codigo_requerimiento = request.form.get('codigo_requerimiento')
        id_departamento_servicio = request.form.get('id_departamento_servicio')
        id_provincia_servicio = request.form.get('id_provincia_servicio')
        id_distrito_servicio = request.form.get('id_distrito_servicio')
        direccion_servicio = request.form.get('direccion_servicio')
        calificacion_servicio = request.form.get('calificacion_servicio')
        comentario_servicio = request.form.get('comentario_servicio')
        recomendaciones = request.form.get('recomendaciones')

        try:
            nuevo_oservicio = Oservicios(
                tipo_servicio=tipo_servicio.strip() if tipo_servicio else None,
                detalle=descripcion_trabajo.strip() if descripcion_trabajo else None,
                OT=OT,
                estado=estado.strip() if estado else None,
                tecnico_principal_id=int(tecnico_principal_id) if tecnico_principal_id else None,
                ayudante_1_id=int(ayudante_1_id) if ayudante_1_id and ayudante_1_id.isdigit() else None,
                ayudante_2_id=int(ayudante_2_id) if ayudante_2_id and ayudante_2_id.isdigit() else None,
                fecha_inicio=fecha_inicio,
                fecha_fin=fecha_fin,
                observacion_mecanico=observacion_mecanico.strip() if observacion_mecanico else None,
                observacion_postventa=observacion_postventa.strip() if observacion_postventa else None,
                total_gastos=float(total_gastos) if total_gastos else 0.0,
                # 🆕 Nuevos campos
                total_viaticos=float(total_viaticos) if total_viaticos else 0.0,
                total_gastosD=float(total_gastosD) if total_gastosD else 0.0,
                factura=factura.strip() if factura else None,
                moneda_factura=moneda_factura.strip() if moneda_factura else None,
                monto_factura=float(monto_factura) if monto_factura else 0.0,
                # 🆕 Campos de vehículo
                tipo_vehiculo=tipo_vehiculo.strip() if tipo_vehiculo else None,
                marca=marca.strip() if marca else None,
                modelo=modelo.strip() if modelo else None,
                placa=placa.strip() if placa else None,
                # 🆕 Nuevos campos agregados
                requerimiento=requerimiento.strip() if requerimiento else None,
                hora_inicio=hora_inicio.strip() if hora_inicio else None,
                hora_fin=hora_fin.strip() if hora_fin else None,
                codigo_requerimiento=codigo_requerimiento.strip() if codigo_requerimiento else None,
                departamento_servicio=id_departamento_servicio.strip() if id_departamento_servicio else None,
                provincia_servicio=id_provincia_servicio.strip() if id_provincia_servicio else None,
                distrito_servicio=id_distrito_servicio.strip() if id_distrito_servicio else None,
                direccion_servicio=direccion_servicio.strip() if direccion_servicio else None,
                calificacion_servicio=calificacion_servicio.strip() if calificacion_servicio else None,
                comentario_servicio=comentario_servicio.strip() if comentario_servicio else None,
                recomendaciones=recomendaciones.strip() if recomendaciones else None,
            )

            db.session.add(nuevo_oservicio)
            db.session.commit()

            # Auto-crear llamada CRM para tipos solicitados
            try:
                tipos_llamada = {"Mantenimiento preventivo", "Mantenimiento correctivo", "Garantía"}
                if nuevo_oservicio.tipo_servicio and nuevo_oservicio.tipo_servicio in tipos_llamada:
                    llamada = LlamadaCRM(
                        tipo='Servicios',
                        nombre=None,
                        contacto=None,
                        telefono=None,
                        email=None,
                        dni_ruc=None,
                        propietario_id=None,
                        departamento=nuevo_oservicio.departamento_servicio,
                        provincia=nuevo_oservicio.provincia_servicio,
                        distrito=nuevo_oservicio.distrito_servicio,
                        direccion=nuevo_oservicio.direccion_servicio,
                        asesor_id=current_user.id,
                        asignado=int(tecnico_principal_id) if tecnico_principal_id and tecnico_principal_id.isdigit() else None,
                        comentario=f"Auto: {nuevo_oservicio.tipo_servicio}. {nuevo_oservicio.detalle or ''}",
                        estado='Abierto',
                        modelo_equipo=nuevo_oservicio.modelo,
                        serie_equipo=nuevo_oservicio.placa
                    )
                    db.session.add(llamada)
                    db.session.flush()
                    if llamada.id and not llamada.codigo:
                        llamada.codigo = f"SC{llamada.id:04d}"
                    db.session.commit()
                    flash(f"Se creó automáticamente una llamada CRM: {llamada.codigo}", 'success')
            except Exception as e:
                db.session.rollback()
                flash(f"Servicio creado, pero falló la creación de llamada CRM: {str(e)}", 'warning')

            # 🆕 Guardar Repuestos e Insumos
            repuestos_data = {}
            # Usar regex para parsear claves tipo: repuestos[0][campo]
            repuesto_key_re = re.compile(r"^repuestos\[(\d+)\]\[(\w+)\]$")

            for key in request.form.keys():
                m = repuesto_key_re.match(key)
                if m:
                    idx, campo = m.groups()
                    repuestos_data.setdefault(idx, {})[campo] = request.form.get(key, '').strip()

            # Crear objetos RepuestoInsumo y asociarlos al servicio
            for _, data in repuestos_data.items():
                # Solo guardar si tiene al menos descripción o código
                if data.get('descripcion') or data.get('codigo'):
                    repuesto = RepuestoInsumo(
                        codigo=data.get('codigo'),
                        descripcion=data.get('descripcion'),
                        unidad_medida=data.get('unidad_medida'),
                        cantidad=int(data.get('cantidad', 0)) if data.get('cantidad') else 0,
                        oservicio_id=nuevo_oservicio.id
                    )
                    db.session.add(repuesto)

            db.session.commit()

            flash(f"✅ Servicio '{descripcion_trabajo or 'Sin descripción'}' (OT: {OT or 'N/A'}) creado exitosamente.", 'success')
            return redirect(url_for('oservicios.nuevo_servicio'))

        except Exception as e:
            db.session.rollback()
            flash(f"⚠️ Error: {str(e)}", 'danger')

        return render_template('buttons/nuevo_oservicio.html',
                               title='Nuevo Otro Servicio',
                               mecanicos=mecanicos_list,
                               departamentos=departamentos,
                               form_data=form_data)

    return render_template('buttons/nuevo_oservicio.html',
                           title='Nuevo Otro Servicio',
                           mecanicos=mecanicos_list,
                           departamentos=departamentos,
                           form_data=form_data)

# =================================================================
# RUTA: EDITAR OTRO SERVICIO (GET/POST)
# =================================================================
@oservicios_bp.route('/editar/<int:id_servicio>', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_MECANICO, ROLE_ASESOR)
def editar_servicio(id_servicio):
    servicio_a_editar = Oservicios.query.get_or_404(id_servicio)
    mecanicos_list = get_mecanicos()
    departamentos = Departamento.query.order_by(Departamento.departamento).all()

    def format_date(date_obj):
        return date_obj.strftime('%Y-%m-%d') if date_obj else ''

    if request.method == 'POST':
        tipo_servicio = request.form.get('tipo_servicio')
        descripcion_trabajo = request.form.get('detalle')
        OT = request.form.get('ot')
        OT = OT.strip() if OT and OT.strip() != '' else None
        estado = request.form.get('estado')

        tecnico_principal_id = request.form.get('tecnico_principal_id')
        ayudante_1_id = request.form.get('ayudante_1_id')
        ayudante_2_id = request.form.get('ayudante_2_id')

        fecha_inicio = request.form.get('fecha_inicio') or None
        fecha_fin = request.form.get('fecha_fin') or None
        total_gastos = request.form.get('total_gastos')
        observacion_mecanico = request.form.get('observacion_mecanico')
        observacion_postventa = request.form.get('observacion_postventa')

        # 🆕 Nuevos campos
        total_viaticos = request.form.get('total_viaticos')
        total_gastosD = request.form.get('total_gastosD')
        factura = request.form.get('factura')
        moneda_factura = request.form.get('moneda_factura')
        monto_factura = request.form.get('monto_factura')
        
        # 🆕 Campos de vehículo
        tipo_vehiculo = request.form.get('tipo_vehiculo')
        marca = request.form.get('marca')
        modelo = request.form.get('modelo')
        placa = request.form.get('placa')
        
        # 🆕 Nuevos campos agregados (ubicación, horas, requerimiento, calificación)
        requerimiento = request.form.get('requerimiento')
        hora_inicio = request.form.get('hora_inicio')
        hora_fin = request.form.get('hora_fin')
        codigo_requerimiento = request.form.get('codigo_requerimiento')
        id_departamento_servicio = request.form.get('id_departamento_servicio')
        id_provincia_servicio = request.form.get('id_provincia_servicio')
        id_distrito_servicio = request.form.get('id_distrito_servicio')
        direccion_servicio = request.form.get('direccion_servicio')
        calificacion_servicio = request.form.get('calificacion_servicio')
        comentario_servicio = request.form.get('comentario_servicio')
        recomendaciones = request.form.get('recomendaciones')

        try:
            servicio_a_editar.tipo_servicio = tipo_servicio.strip() if tipo_servicio else None
            servicio_a_editar.detalle = descripcion_trabajo.strip() if descripcion_trabajo else None
            servicio_a_editar.OT = OT
            servicio_a_editar.estado = estado.strip() if estado else None
            servicio_a_editar.tecnico_principal_id = int(tecnico_principal_id) if tecnico_principal_id else None
            servicio_a_editar.ayudante_1_id = int(ayudante_1_id) if ayudante_1_id else None
            servicio_a_editar.ayudante_2_id = int(ayudante_2_id) if ayudante_2_id else None
            servicio_a_editar.fecha_inicio = fecha_inicio
            servicio_a_editar.fecha_fin = fecha_fin
            servicio_a_editar.total_gastos = float(total_gastos) if total_gastos else 0.0
            servicio_a_editar.observacion_mecanico = observacion_mecanico or None
            servicio_a_editar.observacion_postventa = observacion_postventa or None

            # 🆕 Nuevos campos
            servicio_a_editar.total_viaticos = float(total_viaticos) if total_viaticos else 0.0
            servicio_a_editar.total_gastosD = float(total_gastosD) if total_gastosD else 0.0
            servicio_a_editar.factura = factura.strip() if factura else None
            servicio_a_editar.moneda_factura = moneda_factura.strip() if moneda_factura else None
            servicio_a_editar.monto_factura = float(monto_factura) if monto_factura else 0.0
            
            # 🆕 Campos de vehículo
            servicio_a_editar.tipo_vehiculo = tipo_vehiculo.strip() if tipo_vehiculo else None
            servicio_a_editar.marca = marca.strip() if marca else None
            servicio_a_editar.modelo = modelo.strip() if modelo else None
            servicio_a_editar.placa = placa.strip() if placa else None
            
            # 🆕 Nuevos campos agregados
            servicio_a_editar.requerimiento = requerimiento.strip() if requerimiento else None
            servicio_a_editar.hora_inicio = hora_inicio.strip() if hora_inicio else None
            servicio_a_editar.hora_fin = hora_fin.strip() if hora_fin else None
            servicio_a_editar.codigo_requerimiento = codigo_requerimiento.strip() if codigo_requerimiento else None
            servicio_a_editar.departamento_servicio = id_departamento_servicio.strip() if id_departamento_servicio else None
            servicio_a_editar.provincia_servicio = id_provincia_servicio.strip() if id_provincia_servicio else None
            servicio_a_editar.distrito_servicio = id_distrito_servicio.strip() if id_distrito_servicio else None
            servicio_a_editar.direccion_servicio = direccion_servicio.strip() if direccion_servicio else None
            servicio_a_editar.calificacion_servicio = calificacion_servicio.strip() if calificacion_servicio else None
            servicio_a_editar.comentario_servicio = comentario_servicio.strip() if comentario_servicio else None
            servicio_a_editar.recomendaciones = recomendaciones.strip() if recomendaciones else None

            # 🆕 Gestión de Repuestos e Insumos
            # 1. Extraer datos de repuestos del form (regex robusto)
            repuestos_data = {}
            repuesto_key_re = re.compile(r"^repuestos\[(\d+)\]\[(\w+)\]$")
            for key in request.form.keys():
                m = repuesto_key_re.match(key)
                if m:
                    idx, campo = m.groups()
                    repuestos_data.setdefault(idx, {})[campo] = request.form.get(key, '').strip()

            # 2. Obtener IDs de repuestos existentes del formulario
            ids_en_form = set()
            for idx, data in repuestos_data.items():
                if data.get('id'):
                    ids_en_form.add(int(data['id']))

            # 3. Eliminar repuestos que ya no están en el formulario
            repuestos_actuales = RepuestoInsumo.query.filter_by(oservicio_id=servicio_a_editar.id).all()
            for rep in repuestos_actuales:
                if rep.id not in ids_en_form:
                    db.session.delete(rep)

            # 4. Actualizar/Crear repuestos
            for idx, data in repuestos_data.items():
                if data.get('descripcion') or data.get('codigo'):
                    rep_id = int(data['id']) if data.get('id') else None
                    
                    if rep_id:
                        # Actualizar existente
                        repuesto = RepuestoInsumo.query.get(rep_id)
                        if repuesto and repuesto.oservicio_id == servicio_a_editar.id:
                            repuesto.codigo = data.get('codigo')
                            repuesto.descripcion = data.get('descripcion')
                            repuesto.unidad_medida = data.get('unidad_medida')
                            repuesto.cantidad = int(data.get('cantidad', 0)) if data.get('cantidad') else 0
                    else:
                        # Crear nuevo
                        repuesto = RepuestoInsumo(
                            codigo=data.get('codigo'),
                            descripcion=data.get('descripcion'),
                            unidad_medida=data.get('unidad_medida'),
                            cantidad=int(data.get('cantidad', 0)) if data.get('cantidad') else 0,
                            oservicio_id=servicio_a_editar.id
                        )
                        db.session.add(repuesto)

            db.session.commit()
            flash(f"✅ Servicio '{servicio_a_editar.detalle or 'Sin descripción'}' actualizado correctamente.", 'success')
            return redirect(url_for('oservicios.editar_servicio', id_servicio=id_servicio))

        except Exception as e:
            db.session.rollback()
            flash(f"⚠️ Error inesperado: {str(e)}", 'danger')

    # GET
    form_data = {
        'id_servicio': servicio_a_editar.id,
        'tipo_servicio': servicio_a_editar.tipo_servicio,
        'detalle': servicio_a_editar.detalle,
        'ot': servicio_a_editar.OT or '',
        'estado': servicio_a_editar.estado,
        'tecnico_principal_id': str(servicio_a_editar.tecnico_principal_id) if servicio_a_editar.tecnico_principal_id else '',
        'ayudante_1_id': str(servicio_a_editar.ayudante_1_id) if servicio_a_editar.ayudante_1_id else '',
        'ayudante_2_id': str(servicio_a_editar.ayudante_2_id) if servicio_a_editar.ayudante_2_id else '',
        'fecha_inicio': format_date(servicio_a_editar.fecha_inicio),
        'fecha_fin': format_date(servicio_a_editar.fecha_fin),
        'total_gastos': servicio_a_editar.total_gastos,
        'observacion_mecanico': servicio_a_editar.observacion_mecanico or '',
        'observacion_postventa': servicio_a_editar.observacion_postventa or '',
        # 🆕 Nuevos campos
        'total_viaticos': servicio_a_editar.total_viaticos,
        'total_gastosD': servicio_a_editar.total_gastosD,
        'factura': servicio_a_editar.factura or '',
        'moneda_factura': servicio_a_editar.moneda_factura or '',
        'monto_factura': servicio_a_editar.monto_factura,
        # 🆕 Campos de vehículo
        'tipo_vehiculo': servicio_a_editar.tipo_vehiculo or '',
        'marca': servicio_a_editar.marca or '',
        'modelo': servicio_a_editar.modelo or '',
        'placa': servicio_a_editar.placa or '',
        # 🆕 Nuevos campos agregados
        'requerimiento': servicio_a_editar.requerimiento or '',
        'hora_inicio': servicio_a_editar.hora_inicio or '',
        'hora_fin': servicio_a_editar.hora_fin or '',
        'codigo_requerimiento': servicio_a_editar.codigo_requerimiento or '',
        'id_departamento_servicio': servicio_a_editar.departamento_servicio or '',
        'id_provincia_servicio': servicio_a_editar.provincia_servicio or '',
        'id_distrito_servicio': servicio_a_editar.distrito_servicio or '',
        'direccion_servicio': servicio_a_editar.direccion_servicio or '',
        'calificacion_servicio': servicio_a_editar.calificacion_servicio or '',
        'comentario_servicio': servicio_a_editar.comentario_servicio or '',
        'recomendaciones': servicio_a_editar.recomendaciones or '',
        # 🆕 Cargar repuestos e insumos asociados
        'repuestos_insumos': [
            {
                'id': r.id,
                'codigo': r.codigo,
                'descripcion': r.descripcion,
                'unidad_medida': r.unidad_medida,
                'cantidad': r.cantidad
            }
            for r in servicio_a_editar.repuestos_insumos
        ]
    }

    return render_template('buttons/nuevo_oservicio.html',
                           title=f'Edición de Servicio #{id_servicio}',
                           mecanicos=mecanicos_list,
                           departamentos=departamentos,
                           form_data=form_data)

# =================================================================
# Exportar Excel de Otros Servicios
# =================================================================

@oservicios_bp.route('/exportar_excel', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_MECANICO, ROLE_ASESOR)
def exportar_oservicios_excel():
    # Get search query if it exists
    search_query = request.args.get('q', '', type=str)

    # Alias for user joins
    TecnicoPrincipal = db.aliased(Usuario, name='tp')
    Ayudante1 = db.aliased(Usuario, name='a1')
    Ayudante2 = db.aliased(Usuario, name='a2')

    # Base query with joins
    query = (Oservicios.query
        .outerjoin(TecnicoPrincipal, Oservicios.tecnico_principal_id == TecnicoPrincipal.id)
        .outerjoin(Ayudante1, Oservicios.ayudante_1_id == Ayudante1.id)
        .outerjoin(Ayudante2, Oservicios.ayudante_2_id == Ayudante2.id))

    # Apply search filter if query exists
    if search_query:
        search_term = f"%{search_query}%"
        query = query.filter(
            or_(
                Oservicios.tipo_servicio.ilike(search_term),
                Oservicios.detalle.ilike(search_term),
                Oservicios.OT.ilike(search_term),
                Oservicios.estado.ilike(search_term),
                TecnicoPrincipal.nombre_persona.ilike(search_term),
                Ayudante1.nombre_persona.ilike(search_term),
                Ayudante2.nombre_persona.ilike(search_term)
            )
        )

    # Get all records ordered by descending id
    servicios = query.order_by(Oservicios.id.desc()).all()

    # Prepare data for pandas
    data = []
    for s in servicios:
        data.append({
            'ID': s.id,
            'Tipo Servicio': s.tipo_servicio,
            'Requerimiento': s.requerimiento,
            'OT': s.OT,
            'Estado': s.estado,
            'Detalle': s.detalle,
            'Tipo Vehículo': s.tipo_vehiculo,
            'Marca': s.marca,
            'Modelo': s.modelo,
            'Placa': s.placa,
            'Técnico Principal': getattr(s.tecnico_principal, "nombre_persona", None),
            'Ayudante 1': getattr(s.ayudante_1, "nombre_persona", None),
            'Ayudante 2': getattr(s.ayudante_2, "nombre_persona", None),
            'Fecha Creación': s.fecha_creacion.strftime('%Y-%m-%d %H:%M:%S') if s.fecha_creacion else None,
            'Fecha Inicio': s.fecha_inicio.strftime('%Y-%m-%d') if s.fecha_inicio else None,
            'Fecha Fin': s.fecha_fin.strftime('%Y-%m-%d') if s.fecha_fin else None,
            'Hora Inicio': s.hora_inicio,
            'Hora Fin': s.hora_fin,
            'Observación Mecánico': s.observacion_mecanico,
            'Observación Postventa': s.observacion_postventa,
            'Recomendaciones': s.recomendaciones,
            'Código Requerimiento': s.codigo_requerimiento,
            'Total Gastos': float(s.total_gastos) if s.total_gastos is not None else None,
            'Total Viáticos': float(s.total_viaticos) if s.total_viaticos is not None else None,
            'Total Gastos D': float(s.total_gastosD) if s.total_gastosD is not None else None,
            'Factura': s.factura,
            'Moneda Factura': s.moneda_factura,
            'Monto Factura': float(s.monto_factura) if s.monto_factura is not None else None,
            'Departamento Servicio': s.departamento_servicio,
            'Provincia Servicio': s.provincia_servicio,
            'Distrito Servicio': s.distrito_servicio,
            'Dirección Servicio': s.direccion_servicio,
            'Calificación Servicio': s.calificacion_servicio,
            'Comentario Servicio': s.comentario_servicio,
        })

    # Create DataFrame and export to Excel
    df = pd.DataFrame(data)
    output = io.BytesIO()
    writer = pd.ExcelWriter(output, engine='openpyxl')
    df.to_excel(writer, sheet_name='Otros Servicios', index=False)
    writer.close()
    output.seek(0)

    # Prepare downloadable response
    response = make_response(output.getvalue())
    filename = 'otros_servicios.xlsx'
    if search_query:
        filename = f'otros_servicios_filtrados_{search_query.replace(" ", "_")}.xlsx'

    response.headers['Content-Disposition'] = f'attachment; filename={filename}'
    response.headers['Content-type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

    return response

# =================================================================
# RUTA: EXPORTAR PDF DE ORDEN DE TRABAJO PARA OTROS SERVICIOS
# =================================================================
@oservicios_bp.route('/<int:oservicio_id>/exportar-ot', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_MECANICO, ROLE_ASESOR)
def exportar_ot_oservicio(oservicio_id):
    """
    Genera un PDF con la Orden de Trabajo para un Otro Servicio específico.
    Soporta variante 'lovol' para logos personalizados.
    """
    # Obtener el servicio de la base de datos
    oservicio = Oservicios.query.get_or_404(oservicio_id)
    
    # Obtener el nombre del técnico principal
    tecnico_nombre = ''
    if oservicio.tecnico_principal_id:
        tecnico = Usuario.query.get(oservicio.tecnico_principal_id)
        if tecnico:
            tecnico_nombre = tecnico.nombre_persona or tecnico.nombre_usuario
    
    # Obtener variante desde query params (opcional)
    variant = request.args.get('variant', None)
    
    # Preparar los datos para el generador de PDF
    data = {
        'oservicio': oservicio,
        'tecnico_nombre': tecnico_nombre,
        'variant': variant
    }
    
    # Generar el PDF
    try:
        pdf_bytes = generar_pdf_oservicio(data)
        
        # Crear la respuesta con el PDF
        response = Response(pdf_bytes, mimetype='application/pdf')
        
        # Nombre del archivo
        ot_code = oservicio.OT or f"OREQ{oservicio.id}"
        filename = f"OT_{ot_code}.pdf"
        
        response.headers['Content-Disposition'] = f'inline; filename="{filename}"'
        
        return response
        
    except Exception as e:
        flash(f"⚠️ Error al generar el PDF: {str(e)}", 'danger')
        return redirect(url_for('oservicios.editar_servicio', id_servicio=oservicio_id))

# =================================================================
# RUTA: ELIMINAR OTRO SERVICIO (POST)
# =================================================================
@oservicios_bp.route('/eliminar/<int:id_servicio>', methods=['POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_ASESOR, ROLE_GERENTE)
def eliminar_servicio(id_servicio):
    """Elimina un registro de Oservicios por ID."""
    try:
        servicio = Oservicios.query.get_or_404(id_servicio)
        db.session.delete(servicio)
        db.session.commit()
        # Usa categoría 'info' para evitar el modal de éxito adicional
        flash('Servicio eliminado correctamente.', 'info')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al eliminar el servicio: {str(e)}', 'danger')
    return redirect(request.referrer or url_for('oservicios.lista_servicios'))