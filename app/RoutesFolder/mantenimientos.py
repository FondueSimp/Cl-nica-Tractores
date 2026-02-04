from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, session, Response
from app import db
from datetime import datetime
# Importaciones de Modelos y Seguridad (AJUSTA LAS RUTAS SI ES NECESARIO)
from app.models import Tractor, Propietario, Mantenimiento, Usuario, Rol, RepuestoInsumo, UtilitarioGasto, Departamento, Provincia, Distrito, LlamadaCRM
from flask_login import login_required, current_user
from sqlalchemy.orm import joinedload 
from sqlalchemy.exc import IntegrityError, SQLAlchemyError 
from werkzeug.exceptions import NotFound
from sqlalchemy import or_, cast, String, and_, extract, func
import pandas as pd
import io
from fpdf import FPDF
from app.RoutesFolder.generar_pdf_ot import generar_pdf_ot
from app.RoutesFolder.generar_pdf_gastos import generar_pdf_gastos
from app.navigation_utils import get_back_url, set_navigation_context

# ⭐ IMPORTA ESTO DESDE TU ARCHIVO DE SEGURIDAD
# from app.security import role_required, ROLE_ADMIN, ROLE_GERENTE, ROLE_MECANICO, ROLE_ASESOR 
from app.security import role_required, ROLE_ADMIN, ROLE_ASESOR, ROLE_GERENTE, ROLE_MECANICO, ROLE_COBRANZA

# =================================================================
# DEFINICIÓN DEL BLUEPRINT 
# =================================================================
mantenimientos_bp = Blueprint('mantenimientos', __name__, url_prefix='/mantenimientos', template_folder='templates')

# =================================================================
# FUNCIÓN AUXILIAR: Obtener Usuarios por Rol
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

# aux
def get_ubigeo_names(depto_id_str, prov_id_str, dist_id_str):
  """Convierte los IDs de Ubigeo (str) en nombres (str)"""
  # Las variables 'Departamento', 'Provincia' y 'Distrito' deben estar importadas
  # desde 'app.models' al inicio del archivo.

  depto_id = int(depto_id_str) if depto_id_str and depto_id_str.isdigit() else None
  prov_id = int(prov_id_str) if prov_id_str and prov_id_str.isdigit() else None
  dist_id = int(dist_id_str) if dist_id_str and dist_id_str.isdigit() else None

  # Busca los objetos en la base de datos
  depto = Departamento.query.filter_by(idDepartamento=depto_id).first()
  prov = Provincia.query.filter_by(idProvincia=prov_id).first()
  dist = Distrito.query.filter_by(idDistrito=dist_id).first()

  # Retorna un diccionario con los nombres
  return {
    'departamento': depto.departamento if depto else '',
    'provincia': prov.provincia if prov else '',
    'distrito': dist.distrito if dist else ''
  }

# =================================================================
# FUNCIÓN AUXILIAR: Convertir Fecha de String a Date
# =================================================================
def parse_date(date_str):
    """Convierte una cadena de fecha 'YYYY-MM-DD' a un objeto date o None."""
    return datetime.strptime(date_str, '%Y-%m-%d').date() if date_str else None

# aux 2
def get_ubigeo_ids_from_names(depto_name, prov_name, dist_name):
    """Convierte los nombres de Ubigeo (str) en IDs (str)"""
    depto_id = None
    prov_id = None
    dist_id = None

    if depto_name:
        depto = Departamento.query.filter_by(departamento=depto_name).first()
        if depto:
            depto_id = depto.idDepartamento

    if prov_name:
        prov = Provincia.query.filter_by(provincia=prov_name).first()
        if prov:
            prov_id = prov.idProvincia

    if dist_name:
        dist = Distrito.query.filter_by(distrito=dist_name).first()
        if dist:
            dist_id = dist.idDistrito

    return {
        'departamento_id': depto_id,
        'provincia_id': prov_id,
        'distrito_id': dist_id
    }


# =================================================================
# RUTA: LISTA GLOBAL DE MANTENIMIENTOS
# =================================================================
@mantenimientos_bp.route('/lista', methods=['GET'])
@login_required
# Solo roles permitidos, excluyendo COBRANZA
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_MECANICO, ROLE_ASESOR)
def lista_mantenimientos():
    # Guardar contexto de navegación
    set_navigation_context()
    
    page = request.args.get('page', 1, type=int)
    per_page = 10
    # 🔑 NUEVO: Capturar el término de búsqueda de la URL
    search_query = request.args.get('q', '').strip() 

    mantenimientos_query = Mantenimiento.query \
        .options(
            joinedload(Mantenimiento.tractor).load_only(Tractor.equipo, Tractor.serie), 
            joinedload(Mantenimiento.propietario).load_only(Propietario.nombre),
            joinedload(Mantenimiento.tecnico_principal).load_only(Usuario.nombre_usuario) 
        )

    # 🔑 Lógica de Búsqueda: Filtrar si hay un término de búsqueda
    if search_query:
        # Buscar por fecha exacta YYYY-MM-DD en fecha_creacion
        try:
            date_query = datetime.strptime(search_query, '%Y-%m-%d').date()
            mantenimientos_query = mantenimientos_query.filter(
                cast(Mantenimiento.fecha_creacion, String).like(f"{date_query}%")
            )
        except ValueError:
            pass
        mantenimientos_query = mantenimientos_query.join(Mantenimiento.tractor)

        # 🧩 --- Buscar por código tipo "REQ2501" ---
        if search_query.upper().startswith("REQ"):
            try:
                code = search_query.upper().replace("REQ", "").strip()
                year_part = code[:2]   # "25"
                id_part = code[2:]     # "01"

                if year_part.isdigit() and id_part.isdigit():
                    # Convertimos "25" -> 2025
                    year_full = 2000 + int(year_part)
                    mant_id = int(id_part)

                    # Preferir coincidencia directa por campo persistido si existe
                    mantenimientos_query = mantenimientos_query.filter(
                        or_(
                            Mantenimiento.codigo_req.ilike(f"REQ{year_part}{mant_id}"),
                            and_(
                                extract('year', Mantenimiento.fecha_creacion) == year_full,
                                Mantenimiento.id == mant_id
                            )
                        )
                    )
                else:
                    mantenimientos_query = mantenimientos_query.filter(False)  # No devuelve nada
            except Exception:
                mantenimientos_query = mantenimientos_query.filter(False)

        # 🔍 --- Búsqueda general ---
        else:
            search_term = f"%{search_query}%"
            mantenimientos_query = mantenimientos_query.filter(
                or_(
                    cast(Mantenimiento.id, String).ilike(search_term),
                    Mantenimiento.codigo_req.ilike(search_term),
                    Mantenimiento.requerimiento.ilike(search_term),
                    Mantenimiento.OT.ilike(search_term),
                    Mantenimiento.estado.ilike(search_term),
                    Mantenimiento.tecnico_principal.has(Usuario.nombre_persona.ilike(search_term)),
                    Mantenimiento.tecnico_principal.has(Usuario.nombre_usuario.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.serie.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.marca.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.equipo.ilike(search_term)),
                    Mantenimiento.fecha_creacion.cast(String).ilike(search_term),
                    Mantenimiento.fecha_inicio.cast(String).ilike(search_term),
                    Mantenimiento.observacion_mecanico.ilike(search_term),
                    Mantenimiento.observacion_postventa.ilike(search_term),
                    # 🆕 Búsqueda por propietario
                    Mantenimiento.propietario.has(Propietario.nombre.ilike(search_term)),
                    Mantenimiento.propietario.has(Propietario.dni_ruc.ilike(search_term))
                )
            )

    mantenimientos_query = mantenimientos_query.order_by(Mantenimiento.fecha_inicio.desc()) 

    mantenimientos_paginados = mantenimientos_query.paginate(page=page, per_page=per_page, error_out=False)

    return render_template('insides/lista_mantenimientos.html',
                            mantenimientos=mantenimientos_paginados,
                            search_query=search_query, # 🔑 NUEVO: Pasar el query a la plantilla
                            title='Gestión Global de Servicios')

# (El flujo de inicio fue removido; usar nuevo_servicio_libre o nuevo_mantenimiento directo)

# =================================================================
# RUTA: NUEVO SERVICIO LIBRE (SIN SERIE, FORMULARIO DIRECTO)
# =================================================================
@mantenimientos_bp.route('/nuevo_libre', methods=['GET', 'POST'])
@login_required
def nuevo_servicio_libre():
    """Renderiza un formulario similar a nuevo_mantenimiento pero sin pre-cargar datos de tractor.
    El usuario ingresará manualmente toda la información.
    """
    # Si POST: procesar y dar feedback mínimo
    if request.method == 'POST':
        try:
            # 1) Captura de datos del formulario
            f = request.form
            serie = (f.get('serie') or '').strip()
            equipo = (f.get('equipo') or '').strip()
            marca = (f.get('marca') or '').strip()
            modelo = (f.get('modelo') or '').strip()
            ano = f.get('ano')
            motor_marca = (f.get('motor_marca') or '').strip()
            motor_serie = (f.get('motor_serie') or '').strip()

            propietario_nombre = (f.get('propietario_nombre') or '').strip()
            propietario_dni = (f.get('propietario_dni') or '').strip()

            id_dep = f.get('id_departamento_servicio') or ''
            id_prov = f.get('id_provincia_servicio') or ''
            id_dist = f.get('id_distrito_servicio') or ''
            ubigeo_names = get_ubigeo_names(id_dep, id_prov, id_dist)
            direccion_servicio = (f.get('direccion_servicio') or '').strip()

            requerimiento = (f.get('requerimiento') or '').strip()
            estado = (f.get('estado') or '').strip()
            ot = (f.get('ot') or '').strip()
            horometro = f.get('horometro')
            fecha_inicio_str = f.get('fecha_inicio')
            fecha_fin_str = f.get('fecha_fin')
            hora_inicio = f.get('hora_inicio')
            hora_fin = f.get('hora_fin')
            observacion_mecanico = f.get('observacion_mecanico')
            observacion_postventa = f.get('observacion_postventa')
            recomendaciones = f.get('recomendaciones')
            comentario_servicio = f.get('comentario_servicio')
            calificacion_servicio = f.get('calificacion_servicio')

            codigo_requerimiento = f.get('codigo_requerimiento')
            total_viaticos = f.get('total_viaticos')
            total_gastos = f.get('total_gastos')
            total_gastosD = f.get('total_gastosD')
            factura = f.get('factura')
            moneda_factura = f.get('moneda_factura')
            monto_factura = f.get('monto_factura')

            # Validaciones mínimas
            if not serie:
                flash('Debe ingresar la serie del equipo para crear el servicio.', 'warning')
                raise ValueError('Serie requerida')
            if not requerimiento or not estado:
                flash('Debe seleccionar Requerimiento y Estado.', 'warning')
                raise ValueError('Campos requeridos faltantes')

            # 2) Crear o reutilizar Propietario (opcional)
            propietario = None
            if propietario_dni:
                propietario = Propietario.query.filter_by(dni_ruc=propietario_dni).first()
                if not propietario:
                    propietario = Propietario(dni_ruc=propietario_dni, nombre=propietario_nombre)
                    db.session.add(propietario)

            # 3) Crear o reutilizar Tractor (necesario)
            tractor = Tractor.query.filter_by(serie=serie).first()
            if not tractor:
                tractor = Tractor(
                    serie=serie,
                    equipo=equipo or 'N/A',
                    marca=marca or 'N/A',
                    modelo=modelo or 'N/A',
                    ano=int(ano) if ano and ano.isdigit() else None,
                    motor_marca=motor_marca or None,
                    motor_serie=motor_serie or None,
                    estado='Activo',
                    propietario=propietario
                )
                db.session.add(tractor)
            else:
                # actualizar mínimos si vienen nuevos datos
                if equipo: tractor.equipo = equipo
                if marca: tractor.marca = marca
                if modelo: tractor.modelo = modelo
                if ano and ano.isdigit(): tractor.ano = int(ano)
                if motor_marca: tractor.motor_marca = motor_marca
                if motor_serie: tractor.motor_serie = motor_serie
                if propietario and not tractor.propietario: tractor.propietario = propietario

            # Determinar propietario efectivo para el mantenimiento/llamada
            used_propietario = propietario or getattr(tractor, 'propietario', None)

            # 4) Crear Mantenimiento
            mant = Mantenimiento(
                tractor=tractor,
                propietario=used_propietario,
                requerimiento=requerimiento,
                horometro=float(horometro) if horometro else None,
                OT=ot or None,
                estado=estado,
                fecha_inicio=parse_date(fecha_inicio_str) if fecha_inicio_str else None,
                fecha_fin=parse_date(fecha_fin_str) if fecha_fin_str else None,
                hora_inicio=hora_inicio or None,
                hora_fin=hora_fin or None,
                observacion_mecanico=observacion_mecanico or None,
                observacion_postventa=observacion_postventa or None,
                recomendaciones=recomendaciones or None,
                total_gastos=float(total_gastos) if total_gastos else None,
                total_viaticos=float(total_viaticos) if total_viaticos else None,
                total_gastosD=float(total_gastosD) if total_gastosD else None,
                factura=factura or None,
                moneda_factura=moneda_factura or None,
                monto_factura=float(monto_factura) if monto_factura else None,
                codigo_requerimiento=codigo_requerimiento or None,
                departamento_servicio=ubigeo_names.get('departamento') or None,
                provincia_servicio=ubigeo_names.get('provincia') or None,
                distrito_servicio=ubigeo_names.get('distrito') or None,
                direccion_servicio=direccion_servicio or None,
                calificacion_servicio=calificacion_servicio or None,
                comentario_servicio=comentario_servicio or None
            )
            # Asignaciones de personal
            tecnico_principal_id = f.get('tecnico_principal_id')
            ayudante_1_id = f.get('ayudante_1_id')
            ayudante_2_id = f.get('ayudante_2_id')
            mant.tecnico_principal_id = int(tecnico_principal_id) if tecnico_principal_id and tecnico_principal_id.isdigit() else None
            mant.ayudante_1_id = int(ayudante_1_id) if ayudante_1_id and ayudante_1_id.isdigit() else None
            mant.ayudante_2_id = int(ayudante_2_id) if ayudante_2_id and ayudante_2_id.isdigit() else None

            # Para que el event after_insert cree la llamada CRM con el asesor correcto
            mant._creator_user_id = current_user.id

            # Procesar repuestos/insumos enviados en el formulario
            try:
                repuestos_data = []
                index = 0
                form_keys = set(request.form.keys())
                while True:
                    prefix = f'repuestos[{index}]'
                    if not any(k.startswith(prefix) for k in form_keys):
                        break
                    codigo = request.form.get(f'{prefix}[codigo]')
                    descripcion = request.form.get(f'{prefix}[descripcion]')
                    unidad = request.form.get(f'{prefix}[unidad_medida]')
                    cantidad_raw = request.form.get(f'{prefix}[cantidad]')

                    try:
                        cantidad_val = int(cantidad_raw) if (cantidad_raw is not None and cantidad_raw != '') else None
                    except (ValueError, TypeError):
                        cantidad_val = None

                    # Si el ítem está completamente vacío, avanzar
                    if not any([codigo, descripcion, unidad, cantidad_val]):
                        index += 1
                        continue

                    repuesto = RepuestoInsumo(
                        codigo=codigo,
                        descripcion=descripcion,
                        unidad_medida=unidad,
                        cantidad=cantidad_val,
                        mantenimiento=mant
                    )
                    repuestos_data.append(repuesto)
                    db.session.add(repuesto)
                    index += 1

                if repuestos_data:
                    # Asignación de relación en memoria (opcional)
                    mant.repuestos_insumos = repuestos_data
            except Exception as e:
                # No bloquear guardado por error en repuestos; solo registrar
                print(f"Error procesando repuestos en nuevo_servicio_libre: {e}")

            db.session.add(mant)
            db.session.commit()

            # Cargar código REQ generado por evento after_insert
            try:
                db.session.refresh(mant)
            except Exception:
                pass

            # Procesar gastos utilitarios (detalle)
            try:
                gastos_data = []
                index = 0
                form_keys = set(request.form.keys())
                while True:
                    prefix = f'gastos[{index}]'
                    if not any(k.startswith(prefix) for k in form_keys):
                        break

                    gid = request.form.get(f'{prefix}[id]')
                    fecha_registro_str = request.form.get(f'{prefix}[fecha_registro]')
                    nmr_documento = request.form.get(f'{prefix}[nmr_documento]')
                    concepto_gasto = request.form.get(f'{prefix}[concepto_gasto]')
                    tipo = request.form.get(f'{prefix}[tipo]')
                    cantidad_raw = request.form.get(f'{prefix}[cantidad]')
                    costo_total_raw = request.form.get(f'{prefix}[costo_total]')

                    # Parseos seguros
                    try:
                        cantidad_val = int(cantidad_raw) if (cantidad_raw is not None and cantidad_raw != '') else None
                    except (ValueError, TypeError):
                        cantidad_val = None

                    def pfloat(v):
                        try:
                            return float(v) if v not in (None, '') else None
                        except (ValueError, TypeError):
                            return None

                    costo_total = pfloat(costo_total_raw)

                    fecha_registro = parse_date(fecha_registro_str) or datetime.now().date()

                    # Si el item está vacío, continuar
                    if not any([nmr_documento, concepto_gasto, tipo, cantidad_val, costo_total]):
                        index += 1
                        continue

                    gasto = UtilitarioGasto(
                        fecha_registro=fecha_registro,
                        nmr_documento=nmr_documento,
                        concepto_gasto=concepto_gasto,
                        tipo=tipo,
                        cantidad=cantidad_val,
                        costo_total=costo_total,
                        
                        codigo_req=getattr(mant, 'codigo_req', None)
                    )
                    db.session.add(gasto)
                    gastos_data.append(gasto)
                    index += 1

                if gastos_data:
                    db.session.commit()
            except Exception as e:
                print(f"Error procesando gastos en nuevo_servicio_libre: {e}")

            # Preparar código REQ para feedback inmediato
            try:
                yy = (mant.fecha_creacion or datetime.now()).strftime('%y')
                codigo_req_msg = getattr(mant, 'codigo_req', None) or f"REQ{yy}{int(mant.id):02d}"
            except Exception:
                codigo_req_msg = f"REQ{datetime.now().strftime('%y')}{int(mant.id):02d}"

            composite_msg = f"✅ Servicio guardado correctamente. Código: {codigo_req_msg}. ID #{mant.id} para el tractor {tractor.serie}."
            composite_msg += "\n🛠️ La llamada CRM se creará automáticamente si corresponde."
            flash(composite_msg, 'success')

            return redirect(url_for('mantenimientos.lista_mantenimientos'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al guardar el servicio: {e}', 'danger')

    # GET: Renderizar
    departamentos = Departamento.query.order_by(Departamento.departamento).all()
    mecanicos_list = get_mecanicos()

    form_data = {
        'id_departamento_servicio': '',
        'id_provincia_servicio': '',
        'id_distrito_servicio': '',
        'direccion_servicio': '',
        'comentario_servicio': '',
        'calificacion_servicio': '',
        'repuestos_insumos': [],
        'utilitarios_gastos': [],
    }

    # Vista: incluir vista previa del código REQ del año actual
    from datetime import timezone, timedelta
    yy_preview = datetime.now(timezone(timedelta(hours=-5))).strftime('%y')
    codigo_req_preview = f"REQ{yy_preview}XX (automático al guardar)"

    return render_template(
        'buttons/nuevo_servicio_libre.html',
        title='Nuevo Servicio',
        departamentos=departamentos,
        mecanicos=mecanicos_list,
        form_data=form_data,
        codigo_req_preview=codigo_req_preview
    )

# =================================================================
# API: Obtener código REQ tentativo (usando próximo AUTO_INCREMENT)
# =================================================================
@mantenimientos_bp.route('/next_codigo_req', methods=['GET'])
@login_required
def next_codigo_req():
    try:
        # Intentar obtener el próximo AUTO_INCREMENT de MySQL
        row = db.session.execute(
            db.text(
                """
                SELECT AUTO_INCREMENT
                FROM information_schema.TABLES
                WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'mantenimientos'
                """
            )
        ).fetchone()
        next_id = int(row[0]) if row and row[0] else None
    except Exception:
        next_id = None

    if not next_id:
        # Fallback: calcular con MAX(id)+1
        try:
            max_id = db.session.query(func.max(Mantenimiento.id)).scalar() or 0
            next_id = int(max_id) + 1
        except Exception:
            return jsonify({
                'ok': False,
                'message': 'No se pudo calcular el correlativo'
            }), 500

    yy = datetime.now().strftime('%y')
    code = f"REQ{yy}{next_id:02d}"
    return jsonify({'ok': True, 'codigo_req': code})

# =================================================================
# API: Buscar Tractor por Serie (para auto-completar en nuevo_servicio_libre)
# =================================================================
@mantenimientos_bp.route('/api/tractor_por_serie', methods=['GET'])
@login_required
def api_tractor_por_serie():
    serie = (request.args.get('serie') or '').strip()
    if not serie:
        return jsonify({'ok': False, 'error': 'Serie requerida'}), 400
    tr = Tractor.query.options(joinedload(Tractor.propietario)).filter_by(serie=serie).first()
    if not tr:
        return jsonify({'ok': False, 'error': 'No encontrado'}), 404
    propietario = tr.propietario
    return jsonify({
        'ok': True,
        'tractor': {
            'equipo': tr.equipo,
            'marca': tr.marca,
            'modelo': tr.modelo,
            'ano': tr.ano,
            'motor_marca': tr.motor_marca,
            'motor_serie': tr.motor_serie
        },
        'propietario': propietario and {
            'nombre': propietario.nombre,
            'dni_ruc': propietario.dni_ruc
        }
    })

# =================================================================
# API: Autocomplete de Tractores por serie (parcial) con estado
# =================================================================
@mantenimientos_bp.route('/api/tractores_buscar', methods=['GET'])
@login_required
def api_tractores_buscar():
    """Devuelve una lista de tractores que coincidan parcialmente con 'q'.
    Respuesta: [{"serie": "...", "estado": "...", "marca": "...", "modelo": "..."}]
    """
    q = (request.args.get('q') or '').strip()
    limit = request.args.get('limit', 10, type=int)
    if not q or len(q) < 2:
        # Requiere al menos 2 caracteres para evitar respuestas muy grandes
        return jsonify([])

    try:
        like_q = f"%{q}%"
        results = (
            Tractor.query
            .filter(Tractor.serie.ilike(like_q))
            .order_by(Tractor.serie.asc())
            .limit(limit)
            .all()
        )
        return jsonify([
            {
                'serie': t.serie,
                'estado': getattr(t, 'estado', None),
                'marca': getattr(t, 'marca', None),
                'modelo': getattr(t, 'modelo', None)
            }
            for t in results
        ])
    except SQLAlchemyError as e:
        return jsonify({'error': str(e)}), 500

# =================================================================
# 🆕 RUTA: MANTENIMIENTOS PENDIENTES (CON BÚSQUEDA Y FILTROS)
# =================================================================
@mantenimientos_bp.route('/pendientes', methods=['GET'])
@login_required
def lista_pendientes():
    """Muestra solo los mantenimientos con estado 'Pendiente', con filtros de búsqueda."""
    
    # 1. Parámetros de búsqueda y paginación
    page = request.args.get('page', 1, type=int)
    per_page = 10 # Mantenemos el valor de tu código original
    search_query = request.args.get('q', '').strip()
    fecha_inicio_str = request.args.get('fecha_inicio')
    fecha_fin_str = request.args.get('fecha_fin')
    
    # Base Query: Mantenimientos 'Pendiente' con carga de relaciones (para rendimiento)
    # Importante: Cargamos Marca en Tractor y nombre_usuario en Usuario para la búsqueda.
    query = Mantenimiento.query \
        .filter(Mantenimiento.estado == 'Pendiente') \
        .options(
            joinedload(Mantenimiento.tractor).load_only(Tractor.equipo, Tractor.serie, Tractor.marca), 
            joinedload(Mantenimiento.propietario).load_only(Propietario.nombre),
            joinedload(Mantenimiento.tecnico_principal).load_only(Usuario.nombre_persona, Usuario.nombre_usuario) 
        ) \
        .order_by(Mantenimiento.fecha_creacion.asc())

    # 2. Aplicar filtros dinámicos (Búsqueda por texto)
    if search_query:
        # Buscar por fecha exacta YYYY-MM-DD en fecha_creacion
        try:
            date_query = datetime.strptime(search_query, '%Y-%m-%d').date()
            query = query.filter(
                cast(Mantenimiento.fecha_creacion, String).like(f"{date_query}%")
            )
        except ValueError:
            pass
        query = query.join(Mantenimiento.tractor)

        # 🧩 --- Buscar por código tipo "REQ2501" ---
        if search_query.upper().startswith("REQ"):
            try:
                code = search_query.upper().replace("REQ", "").strip()
                year_part = code[:2]   # "25"
                id_part = code[2:]     # "01"

                if year_part.isdigit() and id_part.isdigit():
                    # Convertimos "25" -> 2025
                    year_full = 2000 + int(year_part)
                    mant_id = int(id_part)

                    query = query.filter(
                        and_(
                            extract('year', Mantenimiento.fecha_creacion) == year_full,
                            Mantenimiento.id == mant_id
                        )
                    )
                else:
                    query = query.filter(False)  # No devuelve nada
            except Exception:
                query = query.filter(False)

        # 🔍 --- Búsqueda general ---
        else:
            search_term = f"%{search_query}%"
            query = query.filter(
                or_(
                    cast(Mantenimiento.id, String).ilike(search_term),
                    Mantenimiento.requerimiento.ilike(search_term),
                    Mantenimiento.OT.ilike(search_term),
                    Mantenimiento.estado.ilike(search_term),
                    Mantenimiento.tecnico_principal.has(Usuario.nombre_persona.ilike(search_term)),
                    Mantenimiento.tecnico_principal.has(Usuario.nombre_usuario.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.serie.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.marca.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.equipo.ilike(search_term)),
                    Mantenimiento.fecha_creacion.cast(String).ilike(search_term),
                    Mantenimiento.fecha_inicio.cast(String).ilike(search_term),
                    Mantenimiento.observacion_mecanico.ilike(search_term),
                    Mantenimiento.observacion_postventa.ilike(search_term),
                    # 🆕 Búsqueda por propietario
                    Mantenimiento.propietario.has(Propietario.nombre.ilike(search_term)),
                    Mantenimiento.propietario.has(Propietario.dni_ruc.ilike(search_term))
                )
            )


    
        
    # 3. Aplicar filtros de fecha (basado en la fecha de creación del mantenimiento)
    try:
        if fecha_inicio_str:
            fecha_inicio = datetime.strptime(fecha_inicio_str, '%Y-%m-%d').date()
            query = query.filter(Mantenimiento.fecha_creacion >= fecha_inicio)

        if fecha_fin_str:
            fecha_fin = datetime.strptime(fecha_fin_str, '%Y-%m-%d').date()
            query = query.filter(Mantenimiento.fecha_creacion <= fecha_fin)
            
    except ValueError:
        flash("Una o ambas fechas proporcionadas son inválidas.", 'warning')
        
    # 4. Paginación
    mantenimientos_paginados = query.paginate(page=page, per_page=per_page, error_out=False)

    return render_template('insides/lista_pendientes.html',
                            mantenimientos=mantenimientos_paginados,
                            title='Servicios Pendientes')

@mantenimientos_bp.route('/en_curso', methods=['GET'])
@login_required
def lista_curso():
    """Muestra un listado de mantenimientos cuyo estado es 'En Curso'."""
    
    # 1. Parámetros de búsqueda y paginación
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '').strip()
    fecha_inicio_str = request.args.get('fecha_inicio')
    fecha_fin_str = request.args.get('fecha_fin')
    
    # Base Query: Mantenimientos 'En Curso' con carga de relaciones (para rendimiento)
    query = Mantenimiento.query.options(
        # Carga el tractor, propietario y el técnico principal en la misma consulta
        joinedload(Mantenimiento.tractor),
        joinedload(Mantenimiento.propietario).load_only(Propietario.nombre),
        joinedload(Mantenimiento.tecnico_principal)
    ).filter(
        # FILTRO CLAVE: Solo mantenimientos en estado 'En Curso'
        Mantenimiento.estado == 'En Curso'
    ).order_by(Mantenimiento.fecha_inicio.desc())
    
    # 2. Aplicar filtros dinámicos (Búsqueda por texto)
    if search_query:
        # Buscar por fecha exacta YYYY-MM-DD en fecha_creacion
        try:
            date_query = datetime.strptime(search_query, '%Y-%m-%d').date()
            query = query.filter(
                cast(Mantenimiento.fecha_creacion, String).like(f"{date_query}%")
            )
        except ValueError:
            pass
        query = query.join(Mantenimiento.tractor)

        # 🧩 --- Buscar por código tipo "REQ2501" ---
        if search_query.upper().startswith("REQ"):
            try:
                code = search_query.upper().replace("REQ", "").strip()
                year_part = code[:2]   # "25"
                id_part = code[2:]     # "01"

                if year_part.isdigit() and id_part.isdigit():
                    # Convertimos "25" -> 2025
                    year_full = 2000 + int(year_part)
                    mant_id = int(id_part)

                    query = query.filter(
                        and_(
                            extract('year', Mantenimiento.fecha_creacion) == year_full,
                            Mantenimiento.id == mant_id
                        )
                    )
                else:
                    query = query.filter(False)  # No devuelve nada
            except Exception:
                query = query.filter(False)

        # 🔍 --- Búsqueda general ---
        else:
            search_term = f"%{search_query}%"
            query = query.filter(
                or_(
                    cast(Mantenimiento.id, String).ilike(search_term),
                    Mantenimiento.requerimiento.ilike(search_term),
                    Mantenimiento.OT.ilike(search_term),
                    Mantenimiento.estado.ilike(search_term),
                    Mantenimiento.tecnico_principal.has(Usuario.nombre_persona.ilike(search_term)),
                    Mantenimiento.tecnico_principal.has(Usuario.nombre_usuario.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.serie.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.marca.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.equipo.ilike(search_term)),
                    Mantenimiento.fecha_creacion.cast(String).ilike(search_term),
                    Mantenimiento.fecha_inicio.cast(String).ilike(search_term),
                    Mantenimiento.observacion_mecanico.ilike(search_term),
                    Mantenimiento.observacion_postventa.ilike(search_term),
                    Mantenimiento.propietario.has(Propietario.nombre.ilike(search_term)),
                    Mantenimiento.propietario.has(Propietario.dni_ruc.ilike(search_term))
                )
            )
            
    # 3. Aplicar filtros de fecha (basado en la fecha de creación del mantenimiento)
    try:
        if fecha_inicio_str:
            fecha_inicio = datetime.strptime(fecha_inicio_str, '%Y-%m-%d').date()
            query = query.filter(Mantenimiento.fecha_creacion >= fecha_inicio)

        if fecha_fin_str:
            fecha_fin = datetime.strptime(fecha_fin_str, '%Y-%m-%d').date()
            query = query.filter(Mantenimiento.fecha_creacion <= fecha_fin)
            
    except ValueError:
        flash("Una o ambas fechas proporcionadas son inválidas.", 'warning')
        
    # 4. Paginación (10 elementos por página)
    mantenimientos = query.paginate(page=page, per_page=10, error_out=False)

    return render_template(
        'insides/lista_curso.html',
        title='Servicios En Curso',
        mantenimientos=mantenimientos
    )

@mantenimientos_bp.route('/completados', methods=['GET'])
@login_required
def lista_completados():
    """Muestra un listado de mantenimientos cuyo estado es 'En Curso'."""
    
    # 1. Parámetros de búsqueda y paginación
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '').strip()
    fecha_inicio_str = request.args.get('fecha_inicio')
    fecha_fin_str = request.args.get('fecha_fin')
    
    # Base Query: Mantenimientos 'Completado' con carga de relaciones (para rendimiento)
    query = Mantenimiento.query.options(
        # Carga el tractor, propietario y el técnico principal en la misma consulta
        joinedload(Mantenimiento.tractor),
        joinedload(Mantenimiento.propietario).load_only(Propietario.nombre),
        joinedload(Mantenimiento.tecnico_principal)
    ).filter(
        # FILTRO CLAVE: Solo mantenimientos en estado 'Completado'
        Mantenimiento.estado == 'Completado'
    ).order_by(Mantenimiento.fecha_inicio.desc())
    
    # 2. Aplicar filtros dinámicos (Búsqueda por texto)
    if search_query:
        # Buscar por fecha exacta YYYY-MM-DD en fecha_creacion
        try:
            date_query = datetime.strptime(search_query, '%Y-%m-%d').date()
            query = query.filter(
                cast(Mantenimiento.fecha_creacion, String).like(f"{date_query}%")
            )
        except ValueError:
            pass
        query = query.join(Mantenimiento.tractor)

        # 🧩 --- Buscar por código tipo "REQ2501" ---
        if search_query.upper().startswith("REQ"):
            try:
                code = search_query.upper().replace("REQ", "").strip()
                year_part = code[:2]   # "25"
                id_part = code[2:]     # "01"

                if year_part.isdigit() and id_part.isdigit():
                    # Convertimos "25" -> 2025
                    year_full = 2000 + int(year_part)
                    mant_id = int(id_part)

                    query = query.filter(
                        and_(
                            extract('year', Mantenimiento.fecha_creacion) == year_full,
                            Mantenimiento.id == mant_id
                        )
                    )
                else:
                    query = query.filter(False)  # No devuelve nada
            except Exception:
                query = query.filter(False)

        # 🔍 --- Búsqueda general ---
        else:
            search_term = f"%{search_query}%"
            query = query.filter(
                or_(
                    cast(Mantenimiento.id, String).ilike(search_term),
                    Mantenimiento.requerimiento.ilike(search_term),
                    Mantenimiento.OT.ilike(search_term),
                    Mantenimiento.estado.ilike(search_term),
                    Mantenimiento.tecnico_principal.has(Usuario.nombre_persona.ilike(search_term)),
                    Mantenimiento.tecnico_principal.has(Usuario.nombre_usuario.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.serie.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.marca.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.equipo.ilike(search_term)),
                    Mantenimiento.fecha_creacion.cast(String).ilike(search_term),
                    Mantenimiento.fecha_inicio.cast(String).ilike(search_term),
                    Mantenimiento.observacion_mecanico.ilike(search_term),
                    Mantenimiento.observacion_postventa.ilike(search_term),
                    # 🆕 Búsqueda por propietario
                    Mantenimiento.propietario.has(Propietario.nombre.ilike(search_term)),
                    Mantenimiento.propietario.has(Propietario.dni_ruc.ilike(search_term))
                )
            )

    # 3. Aplicar filtros de fecha (basado en la fecha de creación del mantenimiento)
    try:
        if fecha_inicio_str:
            fecha_inicio = datetime.strptime(fecha_inicio_str, '%Y-%m-%d').date()
            query = query.filter(Mantenimiento.fecha_creacion >= fecha_inicio)

        if fecha_fin_str:
            fecha_fin = datetime.strptime(fecha_fin_str, '%Y-%m-%d').date()
            query = query.filter(Mantenimiento.fecha_creacion <= fecha_fin)
            
    except ValueError:
        flash("Una o ambas fechas proporcionadas son inválidas.", 'warning')
        
    # 4. Paginación (10 elementos por página)
    mantenimientos = query.paginate(page=page, per_page=10, error_out=False)

    return render_template(
        'insides/lista_completados.html',
        title='Servicios Completados',
        mantenimientos=mantenimientos
    )

@mantenimientos_bp.route('/cancelados', methods=['GET'])
@login_required
def lista_cancelados():
    """Muestra un listado de mantenimientos cuyo estado es 'En Curso'."""
    
    # 1. Parámetros de búsqueda y paginación
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '').strip()
    fecha_inicio_str = request.args.get('fecha_inicio')
    fecha_fin_str = request.args.get('fecha_fin')
    
    # Base Query: Mantenimientos 'Cancelado' con carga de relaciones (para rendimiento)
    query = Mantenimiento.query.options(
        # Carga el tractor, propietario y el técnico principal en la misma consulta
        joinedload(Mantenimiento.tractor),
        joinedload(Mantenimiento.propietario).load_only(Propietario.nombre),
        joinedload(Mantenimiento.tecnico_principal)
    ).filter(
        # FILTRO CLAVE: Solo mantenimientos en estado 'Cancelado'
        Mantenimiento.estado == 'Cancelado'
    ).order_by(Mantenimiento.fecha_inicio.desc())
    
    # 2. Aplicar filtros dinámicos (Búsqueda por texto)
    if search_query:
        # Buscar por fecha exacta YYYY-MM-DD en fecha_creacion
        try:
            date_query = datetime.strptime(search_query, '%Y-%m-%d').date()
            query = query.filter(
                cast(Mantenimiento.fecha_creacion, String).like(f"{date_query}%")
            )
        except ValueError:
            pass
        query = query.join(Mantenimiento.tractor)

        # 🧩 --- Buscar por código tipo "REQ2501" ---
        if search_query.upper().startswith("REQ"):
            try:
                code = search_query.upper().replace("REQ", "").strip()
                year_part = code[:2]   # "25"
                id_part = code[2:]     # "01"

                if year_part.isdigit() and id_part.isdigit():
                    # Convertimos "25" -> 2025
                    year_full = 2000 + int(year_part)
                    mant_id = int(id_part)

                    query = query.filter(
                        and_(
                            extract('year', Mantenimiento.fecha_creacion) == year_full,
                            Mantenimiento.id == mant_id
                        )
                    )
                else:
                    query = query.filter(False)  # No devuelve nada
            except Exception:
                query = query.filter(False)

        # 🔍 --- Búsqueda general ---
        else:
            search_term = f"%{search_query}%"
            query = query.filter(
                or_(
                    cast(Mantenimiento.id, String).ilike(search_term),
                    Mantenimiento.requerimiento.ilike(search_term),
                    Mantenimiento.OT.ilike(search_term),
                    Mantenimiento.estado.ilike(search_term),
                    Mantenimiento.tecnico_principal.has(Usuario.nombre_persona.ilike(search_term)),
                    Mantenimiento.tecnico_principal.has(Usuario.nombre_usuario.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.serie.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.marca.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.equipo.ilike(search_term)),
                    Mantenimiento.fecha_creacion.cast(String).ilike(search_term),
                    Mantenimiento.fecha_inicio.cast(String).ilike(search_term),
                    Mantenimiento.observacion_mecanico.ilike(search_term),
                    Mantenimiento.observacion_postventa.ilike(search_term),
                    # 🆕 Búsqueda por propietario
                    Mantenimiento.propietario.has(Propietario.nombre.ilike(search_term)),
                    Mantenimiento.propietario.has(Propietario.dni_ruc.ilike(search_term))
                )
            )
        
    # 3. Aplicar filtros de fecha (basado en la fecha de creación del mantenimiento)
    try:
        if fecha_inicio_str:
            fecha_inicio = datetime.strptime(fecha_inicio_str, '%Y-%m-%d').date()
            query = query.filter(Mantenimiento.fecha_creacion >= fecha_inicio)

        if fecha_fin_str:
            fecha_fin = datetime.strptime(fecha_fin_str, '%Y-%m-%d').date()
            query = query.filter(Mantenimiento.fecha_creacion <= fecha_fin)
            
    except ValueError:
        flash("Una o ambas fechas proporcionadas son inválidas.", 'warning')
        
    # 4. Paginación (10 elementos por página)
    mantenimientos = query.paginate(page=page, per_page=10, error_out=False)

    return render_template(
        'insides/lista_cancelados.html',
        title='Servicios Cancelados',
        mantenimientos=mantenimientos
    )

@mantenimientos_bp.route('/asignados', methods=['GET'])
@login_required
def lista_asignados():
    """Muestra un listado de mantenimientos cuyo estado es 'En Curso'."""
    
    # 1. Parámetros de búsqueda y paginación
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '').strip()
    fecha_inicio_str = request.args.get('fecha_inicio')
    fecha_fin_str = request.args.get('fecha_fin')
    
    # Base Query: Mantenimientos 'Asignado' con carga de relaciones (para rendimiento)
    query = Mantenimiento.query.options(
        # Carga el tractor, propietario y el técnico principal en la misma consulta
        joinedload(Mantenimiento.tractor),
        joinedload(Mantenimiento.propietario).load_only(Propietario.nombre),
        joinedload(Mantenimiento.tecnico_principal)
    ).filter(
        # FILTRO CLAVE: Solo mantenimientos en estado 'Asignado'
        Mantenimiento.estado == 'Asignado'
    ).order_by(Mantenimiento.fecha_inicio.desc())
    
    # 2. Aplicar filtros dinámicos (Búsqueda por texto)
    if search_query:
        # Buscar por fecha exacta YYYY-MM-DD en fecha_creacion
        try:
            date_query = datetime.strptime(search_query, '%Y-%m-%d').date()
            query = query.filter(
                cast(Mantenimiento.fecha_creacion, String).like(f"{date_query}%")
            )
        except ValueError:
            pass
        query = query.join(Mantenimiento.tractor)

        # 🧩 --- Buscar por código tipo "REQ2501" ---
        if search_query.upper().startswith("REQ"):
            try:
                code = search_query.upper().replace("REQ", "").strip()
                year_part = code[:2]   # "25"
                id_part = code[2:]     # "01"

                if year_part.isdigit() and id_part.isdigit():
                    # Convertimos "25" -> 2025
                    year_full = 2000 + int(year_part)
                    mant_id = int(id_part)

                    query = query.filter(
                        and_(
                            extract('year', Mantenimiento.fecha_creacion) == year_full,
                            Mantenimiento.id == mant_id
                        )
                    )
                else:
                    query = query.filter(False)  # No devuelve nada
            except Exception:
                query = query.filter(False)

        # 🔍 --- Búsqueda general ---
        else:
            search_term = f"%{search_query}%"
            query = query.filter(
                or_(
                    cast(Mantenimiento.id, String).ilike(search_term),
                    Mantenimiento.requerimiento.ilike(search_term),
                    Mantenimiento.OT.ilike(search_term),
                    Mantenimiento.estado.ilike(search_term),
                    Mantenimiento.tecnico_principal.has(Usuario.nombre_persona.ilike(search_term)),
                    Mantenimiento.tecnico_principal.has(Usuario.nombre_usuario.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.serie.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.marca.ilike(search_term)),
                    Mantenimiento.tractor.has(Tractor.equipo.ilike(search_term)),
                    Mantenimiento.fecha_creacion.cast(String).ilike(search_term),
                    Mantenimiento.fecha_inicio.cast(String).ilike(search_term),
                    Mantenimiento.observacion_mecanico.ilike(search_term),
                    Mantenimiento.observacion_postventa.ilike(search_term),
                    # 🆕 Búsqueda por propietario
                    Mantenimiento.propietario.has(Propietario.nombre.ilike(search_term)),
                    Mantenimiento.propietario.has(Propietario.dni_ruc.ilike(search_term))
                )
            )
        
    # 3. Aplicar filtros de fecha (basado en la fecha de creación del mantenimiento)
    try:
        if fecha_inicio_str:
            fecha_inicio = datetime.strptime(fecha_inicio_str, '%Y-%m-%d').date()
            query = query.filter(Mantenimiento.fecha_creacion >= fecha_inicio)

        if fecha_fin_str:
            fecha_fin = datetime.strptime(fecha_fin_str, '%Y-%m-%d').date()
            query = query.filter(Mantenimiento.fecha_creacion <= fecha_fin)
            
    except ValueError:
        flash("Una o ambas fechas proporcionadas son inválidas.", 'warning')
        
    # 4. Paginación (10 elementos por página)
    mantenimientos = query.paginate(page=page, per_page=10, error_out=False)

    return render_template(
        'insides/lista_asignados.html',
        title='Servicios Asignados',
        mantenimientos=mantenimientos
    )

## =================================================================
# RUTA: NUEVO MANTENIMIENTO (CORREGIDA - UBICACIÓN DEL SERVICIO Y CALIFICACIÓN)
# =================================================================
@mantenimientos_bp.route('/nuevo/<string:serie>', methods=['GET', 'POST'])
@login_required
def nuevo_mantenimiento(serie):
    # 1. Buscar el Tractor y sus relaciones
    tractor = Tractor.query.filter_by(serie=serie).options(joinedload(Tractor.propietario)).first_or_404(description=f"Tractor con serie {serie} no encontrado.")

    propietario = tractor.propietario
    
    # Lista de mecánicos
    mecanicos_list = get_mecanicos()
    
    # Datos base del formulario
    form_data = {
        'equipo': tractor.equipo,
        'serie': tractor.serie,
        'propietario_nombre': propietario.nombre if propietario else "N/A",
        'propietario_dni': propietario.dni_ruc if propietario else "N/A",
        # 💡 Campos de Ubicación (IDs para precargar selects)
        'id_departamento_servicio': '', 
        'id_provincia_servicio': '',
        'id_distrito_servicio': '',
        'direccion_servicio': '', 
        # 💡 Campos de Calificación (para precargar si hay error)
        'comentario_servicio': '',
        'calificacion_servicio': '',
        'repuestos_insumos': [], 
        'utilitarios_gastos': [],
    }

    # Capturar parámetro 'source'
    source = request.args.get('source')
    if source:
        form_data['source'] = source

    # ================================================================
    # BLOQUE POST - CONVERSIÓN DE CAMPOS VACÍOS
    # ================================================================
    if request.method == 'POST':
        post_data = request.form.to_dict()

        # Convertir campos vacíos ('') a None
        for key, value in post_data.items():
            if value == '':
                post_data[key] = None

        # Mantener valores en el form
        form_data.update(post_data)

        try:
            ot = post_data.get('ot')
            tecnico_principal_id = post_data.get('tecnico_principal_id')
            
            # 1. CAPTURAR IDs y Dirección con los nombres del input HTML
            departamento_id = post_data.get('id_departamento_servicio')
            provincia_id = post_data.get('id_provincia_servicio')
            distrito_id = post_data.get('id_distrito_servicio')
            direccion_servicio = post_data.get('direccion_servicio') 

            # 2. CAPTURAR CAMPOS DE CALIFICACIÓN 👈 AGREGADOS
            comentario_servicio = post_data.get('comentario_servicio')
            calificacion_servicio = post_data.get('calificacion_servicio')

            # 3. CONVERTIR IDs a NOMBRES para guardar en el modelo
            ubigeo_names = get_ubigeo_names(departamento_id, provincia_id, distrito_id) # Usa la función auxiliar 

            # Permitir guardar sin OT: se elimina el aviso
            # Permitir guardar sin técnico principal: se elimina el aviso

            # Convertir valores numéricos
            def parse_float(v):
                try:
                    return float(v) if v not in (None, '') else None
                except ValueError:
                    return None

            horometro = parse_float(post_data.get('horometro'))
            total_gastos = parse_float(post_data.get('total_gastos'))
            total_viaticos = parse_float(post_data.get('total_viaticos'))
            total_gastosD = parse_float(post_data.get('total_gastosD'))
            monto_factura = parse_float(post_data.get('monto_factura'))

            # Crear nuevo mantenimiento
            nuevo = Mantenimiento(
                OT=ot,
                requerimiento=post_data.get('requerimiento'),
                horometro=horometro,
                estado=post_data.get('estado'),

                # Relaciones
                tractor_id=tractor.id,
                propietario_id=propietario.id if propietario else None,
                tecnico_principal_id=tecnico_principal_id,
                ayudante_1_id=post_data.get('ayudante_1_id'),
                ayudante_2_id=post_data.get('ayudante_2_id'),
                
                # Tiempos
                hora_inicio=post_data.get('hora_inicio'),
                hora_fin=post_data.get('hora_fin'),
                codigo_requerimiento=post_data.get('codigo_requerimiento'),

                # Fechas
                fecha_inicio=parse_date(post_data.get('fecha_inicio')),
                fecha_fin=parse_date(post_data.get('fecha_fin')),

                # Observaciones
                observacion_postventa=post_data.get('observacion_postventa'),
                observacion_mecanico=post_data.get('observacion_mecanico'),
                recomendaciones=post_data.get('recomendaciones'),

                # Gastos y factura
                total_gastos=total_gastos,
                total_viaticos=total_viaticos,
                total_gastosD=total_gastosD,
                factura=post_data.get('factura'),
                moneda_factura=post_data.get('moneda_factura'),
                monto_factura=monto_factura,
                
                # UBICACIÓN DEL SERVICIO
                departamento_servicio=ubigeo_names['departamento'],
                provincia_servicio=ubigeo_names['provincia'],
                distrito_servicio=ubigeo_names['distrito'],
                direccion_servicio=direccion_servicio,
                
                # 💡 CALIFICACIÓN DEL CLIENTE 👈 AGREGADOS
                comentario_servicio=comentario_servicio,
                calificacion_servicio=calificacion_servicio
            )

            # Para que el event after_insert cree la llamada CRM con el asesor correcto
            nuevo._creator_user_id = current_user.id

            # Procesar repuestos/insumos (se mantiene la lógica)
            repuestos_data = []
            index = 0
            form_keys = set(request.form.keys())
            while True:
                prefix = f'repuestos[{index}]'
                if not any(k.startswith(prefix) for k in form_keys): break
                codigo = request.form.get(f'{prefix}[codigo]')
                descripcion = request.form.get(f'{prefix}[descripcion]')
                unidad = request.form.get(f'{prefix}[unidad_medida]')
                cantidad_raw = request.form.get(f'{prefix}[cantidad]')

                try:
                    cantidad_val = int(cantidad_raw) if (cantidad_raw is not None and cantidad_raw != '') else None
                except (ValueError, TypeError):
                    cantidad_val = None

                if not any([codigo, descripcion, unidad, cantidad_val]):
                    index += 1
                    continue

                repuesto = RepuestoInsumo(
                    codigo=codigo, descripcion=descripcion, unidad_medida=unidad, cantidad=cantidad_val
                )
                repuestos_data.append(repuesto)
                index += 1

            if repuestos_data:
                nuevo.repuestos_insumos = repuestos_data

            db.session.add(nuevo)
            db.session.commit()

            # Asegurar que codigo_req esté disponible (evento after_insert)
            try:
                db.session.refresh(nuevo)
            except Exception:
                pass

            # Procesar gastos utilitarios enviados en el formulario
            try:
                gastos_data = []
                index = 0
                form_keys = set(request.form.keys())
                while True:
                    prefix = f'gastos[{index}]'
                    if not any(k.startswith(prefix) for k in form_keys):
                        break
                    gid = request.form.get(f'{prefix}[id]')
                    fecha_registro_str = request.form.get(f'{prefix}[fecha_registro]')
                    nmr_documento = request.form.get(f'{prefix}[nmr_documento]')
                    concepto_gasto = request.form.get(f'{prefix}[concepto_gasto]')
                    tipo = request.form.get(f'{prefix}[tipo]')
                    cantidad_raw = request.form.get(f'{prefix}[cantidad]')
                    costo_total_raw = request.form.get(f'{prefix}[costo_total]')

                    # Parseos
                    try:
                        cantidad_val = int(cantidad_raw) if (cantidad_raw is not None and cantidad_raw != '') else None
                    except (ValueError, TypeError):
                        cantidad_val = None
                    def pfloat(v):
                        try:
                            return float(v) if v not in (None, '') else None
                        except (ValueError, TypeError):
                            return None
                    costo_total = pfloat(costo_total_raw)

                    fecha_registro = parse_date(fecha_registro_str) or datetime.now().date()

                    if not any([nmr_documento, concepto_gasto, tipo, cantidad_val, costo_total]):
                        index += 1
                        continue

                    gasto = UtilitarioGasto(
                        fecha_registro=fecha_registro,
                        nmr_documento=nmr_documento,
                        concepto_gasto=concepto_gasto,
                        tipo=tipo,
                        cantidad=cantidad_val,
                        costo_total=costo_total,
                        
                        codigo_req=getattr(nuevo, 'codigo_req', None)
                    )
                    db.session.add(gasto)
                    gastos_data.append(gasto)
                    index += 1
                if gastos_data:
                    db.session.commit()
            except Exception as e:
                print(f"Error procesando gastos en nuevo_mantenimiento: {e}")

            # Mensaje de confirmación (la llamada CRM se gestiona vía evento after_insert)
            composite_msg = f"✅ Mantenimiento '{nuevo.OT}' guardado para el tractor {serie}."
            composite_msg += "\n🛠️ La llamada CRM se creará automáticamente si corresponde."
            flash(composite_msg, 'success')

            # Redirigir al mismo formulario con el 'source' original
            source_param = form_data.get('source')
            return redirect(url_for('mantenimientos.nuevo_mantenimiento',
                                     serie=tractor.serie,
                                     source=source_param))

        except IntegrityError as e:
            db.session.rollback()
            error_str = str(e.orig)
            if '1062' in error_str and 'UQ_mantenimientos_OT' in error_str:
                flash("❌ Error: Ya existe una Orden de Trabajo (OT) registrada con ese código.", 'danger')
            else:
                flash(f"Error de integridad en la base de datos: {error_str}", 'danger')

        except Exception as e:
            db.session.rollback()
            flash(f"Error al guardar el mantenimiento: {str(e)}", 'danger')

        # 4. Mantener selección de IDs y Dirección tras error
        form_data['tecnico_principal_id'] = form_data.get('tecnico_principal_id', '')
        form_data['ayudante_1_id'] = form_data.get('ayudante_1_id', '')
        form_data['ayudante_2_id'] = form_data.get('ayudante_2_id', '')
        
        # Usamos los nombres del input HTML para que se precarguen los selects de Ubigeo
        form_data['id_departamento_servicio'] = post_data.get('id_departamento_servicio', '')
        form_data['id_provincia_servicio'] = post_data.get('id_provincia_servicio', '')
        form_data['id_distrito_servicio'] = post_data.get('id_distrito_servicio', '')
        form_data['direccion_servicio'] = post_data.get('direccion_servicio', '')
        # 💡 Mantener datos de Calificación tras error 👈 AGREGADOS
        form_data['comentario_servicio'] = post_data.get('comentario_servicio', '')
        form_data['calificacion_servicio'] = post_data.get('calificacion_servicio', '')


    # ================================================================
    # BLOQUE GET (O POST CON ERROR)
    # ================================================================
    current_source = form_data.get('source', 'tractores')
    
    # Cargar todos los departamentos
    try:
        # Asumiendo que 'Departamento' está correctamente importado (como en la metadata)
        departamentos = Departamento.query.order_by(Departamento.departamento).all()
    except Exception as e:
        print(f"Error al cargar departamentos: {e}")
        flash(f"Error crítico al cargar la lista de departamentos: {str(e)}", "danger")
        departamentos = []


    return render_template(
        'buttons/nuevo_mantenimiento.html',
        title='Nuevo Mantenimiento',
        form_data=form_data,
        tractor=tractor,
        mecanicos=mecanicos_list,
        current_source=current_source,
        departamentos=departamentos 
    )

# =================================================================
# RUTA: VER HISTORIAL POR TRACTOR (CON PAGINACIÓN)
# =================================================================
@mantenimientos_bp.route('/historial/<string:serie>', methods=['GET'])
@login_required
def ver_historial(serie):
    """Muestra el historial de mantenimientos de un tractor con paginación."""
    
    # Parámetros de Paginación
    page = request.args.get('page', 1, type=int)
    ELEMENTOS_POR_PAGINA = 10  # Definimos el límite de 10 elementos

    # Manejo del origen de retorno
    source = request.args.get('source')
    if not source:
        # Inferir desde el referrer si viene de una lista de servicios
        try:
            from urllib.parse import urlparse
            ref = request.referrer or ''
            path = urlparse(ref).path if ref else ''
            if '/mantenimientos/pendientes' in path:
                source = 'mantenimientos.lista_pendientes'
            elif '/mantenimientos/en_curso' in path:
                source = 'mantenimientos.lista_curso'
            elif '/mantenimientos/completados' in path:
                source = 'mantenimientos.lista_completados'
            elif '/mantenimientos/cancelados' in path:
                source = 'mantenimientos.lista_cancelados'
            elif '/mantenimientos/asignados' in path:
                source = 'mantenimientos.lista_asignados'
            elif '/mantenimientos/lista' in path or '/mantenimientos' in path:
                source = 'mantenimientos.lista_mantenimientos'
        except Exception:
            pass
    # Fallback a último listado de tractores solo si no hay source de servicios
    if not source or source == 'all':
        source = session.get('last_tractor_list', 'tractores')

    # Mantener última vista de tractores solo cuando aplique
    if source in ('tractores', 'tractores_stock', 'tractores_vendidos', 'tractores_alquilados', 'tractores_transito', 'credito.tractores_credito'):
        session['last_tractor_list'] = source

    # Determinar el URL de Retorno (legacy, no usado en template)
    return_url = url_for('tractores_vendidos') if source == 'vendidos' else url_for('tractores') 

    # Buscar el Tractor
    tractor = Tractor.query.filter_by(serie=serie).first_or_404(description=f"Tractor con serie {serie} no encontrado.")
    
    # Consulta base del Historial
    historial_query = Mantenimiento.query.filter_by(tractor_id=tractor.id) \
        .options(joinedload(Mantenimiento.tecnico_principal).load_only(Usuario.nombre_usuario)) \
        .order_by(Mantenimiento.fecha_inicio.desc())

    # ⭐ APLICAR PAGINACIÓN AQUÍ
    historial_paginado = historial_query.paginate(
        page=page, 
        per_page=ELEMENTOS_POR_PAGINA, 
        error_out=False
    )

    # 🔔 Llamadas CRM asociadas a este tractor por serie
    try:
        from app.models import LlamadaCRM
        llamadas_query = LlamadaCRM.query.filter(LlamadaCRM.serie_equipo == tractor.serie).order_by(LlamadaCRM.fecha_creacion.desc())
        llamadas = llamadas_query.all()
    except Exception as e:
        print(f"Error cargando llamadas CRM para serie {tractor.serie}: {e}")
        llamadas = []

    return render_template(
        'insides/historial_mantenimientos.html',
        title=f'Historial de Servicios: {serie}',
        return_url=return_url,
        tractor=tractor,
        # ⭐ PASAMOS EL OBJETO PAGINADO
        historial=historial_paginado,
        llamadas=llamadas,
        current_source=source
    )

# =================================================================
# 📝 RUTA: EDITAR MANTENIMIENTO (CORREGIDA - UBICACIÓN DEL SERVICIO Y CALIFICACIÓN)
# =================================================================
@mantenimientos_bp.route('/editar/<int:id_mantenimiento>', methods=['GET', 'POST'])
@login_required
def editar_mantenimiento(id_mantenimiento):
    try:
        mantenimiento = Mantenimiento.query.options(
            joinedload(Mantenimiento.tractor).joinedload(Tractor.propietario),
            joinedload(Mantenimiento.tecnico_principal)
        ).get_or_404(id_mantenimiento, description=f"Mantenimiento con ID {id_mantenimiento} no encontrado.")
    except Exception as e:
        flash(f'Error al cargar el mantenimiento: {str(e)}', 'error')
        return redirect(url_for('mantenimientos.lista_mantenimientos'))

    # 1. Buscar el mantenimiento con relaciones
    tractor = mantenimiento.tractor
    propietario = tractor.propietario
    source = request.args.get('source')

    mecanicos_list = get_mecanicos()
    form_data = {}

    # Cargar todos los departamentos
    try:
        # Asumiendo que 'Departamento' está correctamente importado
        departamentos = Departamento.query.order_by(Departamento.departamento).all()
    except Exception as e:
        flash(f"Error crítico al cargar la lista de departamentos: {str(e)}", "danger")
        departamentos = [] 

    # Función auxiliar para float seguro
    def parse_float(v):
        try:
            # Convierte campos vacíos ('') a None antes de intentar float
            v_clean = v if v is not None and v != '' else None
            return float(v_clean) if v_clean is not None else None
        except ValueError:
            return None

    # ===============================================================
    # 🔹 BLOQUE POST - ACTUALIZACIÓN (USANDO IDs y CONVIRTIENDO a NOMBRES)
    # ===============================================================
    if request.method == 'POST':
        post_data = request.form.to_dict()
        
        # Convertir campos vacíos ('') a None
        for key, value in post_data.items():
            if value == '':
                post_data[key] = None
        
        try:
            tecnico_principal_id = post_data.get('tecnico_principal_id')
            # Permitir actualizar sin técnico principal: no mostrar aviso ni bloquear

            # 💡 PASO 1: Capturar IDs de Ubigeo y Dirección
            departamento_id = post_data.get('id_departamento_servicio')
            provincia_id = post_data.get('id_provincia_servicio')
            distrito_id = post_data.get('id_distrito_servicio')
            direccion_servicio = post_data.get('direccion_servicio')
            
            # 💡 NUEVO: Capturar Calificación del Cliente
            comentario_servicio = post_data.get('comentario_servicio')
            calificacion_servicio = post_data.get('calificacion_servicio')

            # 💡 PASO 2: Convertir IDs a NOMBRES para el modelo
            # Asumiendo que get_ubigeo_names está definida y accesible
            ubigeo_names = get_ubigeo_names(departamento_id, provincia_id, distrito_id) 

            # Actualizar campos del Mantenimiento
            mantenimiento.OT = post_data.get('ot')
            mantenimiento.requerimiento = post_data.get('requerimiento')
            mantenimiento.horometro = parse_float(post_data.get('horometro'))
            mantenimiento.estado = post_data.get('estado')

            # IDs de técnicos
            mantenimiento.tecnico_principal_id = tecnico_principal_id
            mantenimiento.ayudante_1_id = post_data.get('ayudante_1_id')
            mantenimiento.ayudante_2_id = post_data.get('ayudante_2_id')

            # Fechas y Tiempos
            mantenimiento.fecha_inicio = parse_date(post_data.get('fecha_inicio'))
            mantenimiento.fecha_fin = parse_date(post_data.get('fecha_fin'))
            mantenimiento.hora_inicio = post_data.get('hora_inicio')
            mantenimiento.hora_fin = post_data.get('hora_fin')
            mantenimiento.codigo_requerimiento = post_data.get('codigo_requerimiento')

            # Observaciones
            mantenimiento.observacion_postventa = post_data.get('observacion_postventa')
            mantenimiento.observacion_mecanico = post_data.get('observacion_mecanico')
            mantenimiento.recomendaciones = post_data.get('recomendaciones')
            
            # 💡 NUEVO: Guardar Calificación del Cliente
            mantenimiento.comentario_servicio = comentario_servicio
            mantenimiento.calificacion_servicio = calificacion_servicio

            # Gastos y Factura
            mantenimiento.total_gastos = parse_float(post_data.get('total_gastos'))
            mantenimiento.total_viaticos = parse_float(post_data.get('total_viaticos'))
            mantenimiento.total_gastosD = parse_float(post_data.get('total_gastosD'))
            mantenimiento.factura = post_data.get('factura')
            mantenimiento.moneda_factura = post_data.get('moneda_factura')
            mantenimiento.monto_factura = parse_float(post_data.get('monto_factura'))

            # 💡 PASO 3: Guardar los NOMBRES y la DIRECCIÓN en el objeto Mantenimiento
            mantenimiento.departamento_servicio = ubigeo_names['departamento']
            mantenimiento.provincia_servicio = ubigeo_names['provincia']
            mantenimiento.distrito_servicio = ubigeo_names['distrito']
            mantenimiento.direccion_servicio = direccion_servicio # Guardar la dirección

            # ... (Lógica de repuestos se mantiene igual)
            # Actualizar repuestos/insumos existentes, crear nuevos y eliminar los que ya no están
            repuestos_actuales = {str(r.id): r for r in mantenimiento.repuestos_insumos}
            ids_formulario = set()
            index = 0
            while True:
                repuesto_id = request.form.get(f'repuestos[{index}][id]')
                codigo = request.form.get(f'repuestos[{index}][codigo]')
                if codigo is None: break
                descripcion = request.form.get(f'repuestos[{index}][descripcion]')
                unidad = request.form.get(f'repuestos[{index}][unidad_medida]')
                cantidad_raw = request.form.get(f'repuestos[{index}][cantidad]')
                try: cantidad_val = int(cantidad_raw) if (cantidad_raw is not None and cantidad_raw != '') else None
                except (ValueError, TypeError): cantidad_val = None
                
                # Si el repuesto está vacío, saltar
                if not any([codigo, descripcion, unidad, cantidad_val]):
                    index += 1; continue
                    
                if repuesto_id and repuesto_id in repuestos_actuales:
                    repuesto = repuestos_actuales[repuesto_id]
                    repuesto.codigo = codigo; repuesto.descripcion = descripcion
                    repuesto.unidad_medida = unidad; repuesto.cantidad = cantidad_val
                    ids_formulario.add(repuesto_id)
                else:
                    # Crear nuevo repuesto
                    # Nota: Asegúrate de que 'RepuestoInsumo' esté importado y que la relación 'mantenimiento' sea correcta.
                    nuevo_repuesto = RepuestoInsumo(
                        codigo=codigo, descripcion=descripcion, unidad_medida=unidad,
                        cantidad=cantidad_val, mantenimiento=mantenimiento
                    )
                    db.session.add(nuevo_repuesto)
                index += 1
                
            # Eliminar repuestos que existían en DB pero no en el formulario POST
            for rid, repuesto in repuestos_actuales.items():
                if rid not in ids_formulario:
                    db.session.delete(repuesto)
            # ... (Fin Lógica de repuestos)

            # ==============================
            # Lógica de gastos utilitarios
            # ==============================
            gastos_actuales = {str(g.id): g for g in mantenimiento.utilitarios_gastos}
            gastos_ids_formulario = set()
            index = 0
            while True:
                prefix = f'gastos[{index}]'
                nmr_documento = request.form.get(f'{prefix}[nmr_documento]')
                concepto_gasto = request.form.get(f'{prefix}[concepto_gasto]')
                tipo = request.form.get(f'{prefix}[tipo]')
                if nmr_documento is None and concepto_gasto is None and tipo is None:
                    # No hay más items
                    break

                gid = request.form.get(f'{prefix}[id]')
                fecha_registro_str = request.form.get(f'{prefix}[fecha_registro]')
                cantidad_raw = request.form.get(f'{prefix}[cantidad]')
                costo_total_raw = request.form.get(f'{prefix}[costo_total]')

                try:
                    cantidad_val = int(cantidad_raw) if (cantidad_raw is not None and cantidad_raw != '') else None
                except (ValueError, TypeError):
                    cantidad_val = None

                def pfloat(v):
                    try:
                        return float(v) if v not in (None, '') else None
                    except (ValueError, TypeError):
                        return None

                costo_total = pfloat(costo_total_raw)

                fecha_registro = parse_date(fecha_registro_str) or datetime.now().date()

                # Item vacío → saltar
                if not any([nmr_documento, concepto_gasto, tipo, cantidad_val, costo_total]):
                    index += 1
                    continue

                if gid and gid in gastos_actuales:
                    gasto = gastos_actuales[gid]
                    gasto.fecha_registro = fecha_registro
                    gasto.nmr_documento = nmr_documento
                    gasto.concepto_gasto = concepto_gasto
                    gasto.tipo = tipo
                    gasto.cantidad = cantidad_val
                    gasto.costo_total = costo_total
                    
                    gastos_ids_formulario.add(gid)
                else:
                    nuevo_gasto = UtilitarioGasto(
                        fecha_registro=fecha_registro,
                        nmr_documento=nmr_documento,
                        concepto_gasto=concepto_gasto,
                        tipo=tipo,
                        cantidad=cantidad_val,
                        costo_total=costo_total,
                        
                        codigo_req=mantenimiento.codigo_req
                    )
                    db.session.add(nuevo_gasto)
                index += 1

            # Eliminar gastos que no vinieron en el formulario
            for gid, gasto in gastos_actuales.items():
                if gid not in gastos_ids_formulario:
                    db.session.delete(gasto)

            db.session.commit()
            flash(f"✅ Mantenimiento '{mantenimiento.OT}' actualizado exitosamente.", 'success')
            
            # Recargar datos y redirigir
            return redirect(url_for('mantenimientos.editar_mantenimiento', 
                                     id_mantenimiento=mantenimiento.id, 
                                     source=post_data.get('source')))


        except (ValueError, SQLAlchemyError) as e:
            db.session.rollback()
            flash(f"⚠️ Error al actualizar el mantenimiento: {str(e)}", 'danger')
            
            # 💡 PASO 4: Mantener datos del formulario en caso de error
            form_data = post_data.copy()
            # Ubigeo
            form_data['id_departamento_servicio'] = post_data.get('id_departamento_servicio')
            form_data['id_provincia_servicio'] = post_data.get('id_provincia_servicio')
            form_data['id_distrito_servicio'] = post_data.get('id_distrito_servicio')
            form_data['direccion_servicio'] = post_data.get('direccion_servicio')
            # Calificación 👈 AGREGADOS
            form_data['comentario_servicio'] = post_data.get('comentario_servicio')
            form_data['calificacion_servicio'] = post_data.get('calificacion_servicio')


    # ===============================================================
    # 🔹 BLOQUE GET (O POST CON ERROR) - PRECARGA
    # ===============================================================
    if request.method == 'GET' or 'ot' not in form_data:
        
        try:
            # 💡 Búsqueda de IDs (Nombre a ID): Se requiere esta función auxiliar
            # para que los SELECTS de Ubigeo muestren la ubicación correcta.
            ubigeo_ids = get_ubigeo_ids_from_names(
                mantenimiento.departamento_servicio, 
                mantenimiento.provincia_servicio, 
                mantenimiento.distrito_servicio
            )
        except NameError:
            ubigeo_ids = {'departamento_id': '', 'provincia_id': '', 'distrito_id': ''}
            # Se omite el flash para evitar spam en GET, asumiendo que el desarrollador conoce la dependencia.

        # Cargar datos desde el objeto mantenimiento (GET)
        form_data = {
            # ... (resto de campos)
            'id_mantenimiento': mantenimiento.id, 'ot': mantenimiento.OT, 'requerimiento': mantenimiento.requerimiento, 
            'hora_inicio': mantenimiento.hora_inicio, 'hora_fin': mantenimiento.hora_fin, 'codigo_requerimiento': mantenimiento.codigo_requerimiento, 
            'horometro': mantenimiento.horometro, 'estado': mantenimiento.estado, 'observacion_postventa': mantenimiento.observacion_postventa, 
            'observacion_mecanico': mantenimiento.observacion_mecanico, 'recomendaciones': mantenimiento.recomendaciones, 
            'total_gastos': mantenimiento.total_gastos, 'total_viaticos': mantenimiento.total_viaticos, 'total_gastosD': mantenimiento.total_gastosD, 
            'factura': mantenimiento.factura, 'moneda_factura': mantenimiento.moneda_factura, 'monto_factura': mantenimiento.monto_factura,
            'tecnico_principal_id': str(mantenimiento.tecnico_principal_id) if mantenimiento.tecnico_principal_id else '',
            'ayudante_1_id': str(mantenimiento.ayudante_1_id) if mantenimiento.ayudante_1_id else '',
            'ayudante_2_id': str(mantenimiento.ayudante_2_id) if mantenimiento.ayudante_2_id else '',
            'fecha_inicio': mantenimiento.fecha_inicio.isoformat() if mantenimiento.fecha_inicio else '',
            'fecha_fin': mantenimiento.fecha_fin.isoformat() if mantenimiento.fecha_fin else '',
            'equipo': tractor.equipo, 'serie': tractor.serie, 'propietario_nombre': propietario.nombre if propietario else "N/A",
            'propietario_dni': propietario.dni_ruc if propietario else "N/A",
            
            # 💡 CALIFICACIÓN DEL CLIENTE 👈 AGREGADOS
            'comentario_servicio': mantenimiento.comentario_servicio or '',
            'calificacion_servicio': mantenimiento.calificacion_servicio or '',
            
            # 💡 PASO 5: Cargar IDs de Ubigeo para los SELECTS (IDs) y la Dirección (Texto)
            'id_departamento_servicio': str(ubigeo_ids['departamento_id']) if ubigeo_ids['departamento_id'] else '',
            'id_provincia_servicio': str(ubigeo_ids['provincia_id']) if ubigeo_ids['provincia_id'] else '',
            'id_distrito_servicio': str(ubigeo_ids['distrito_id']) if ubigeo_ids['distrito_id'] else '',
            'direccion_servicio': mantenimiento.direccion_servicio or '',
            
            'repuestos_insumos': [
                {'id': r.id, 'codigo': r.codigo, 'descripcion': r.descripcion, 'unidad_medida': r.unidad_medida, 'cantidad': r.cantidad}
                for r in mantenimiento.repuestos_insumos
            ],
            'utilitarios_gastos': [
                {
                    'id': g.id,
                    'fecha_registro': g.fecha_registro.isoformat() if getattr(g, 'fecha_registro', None) else '',
                    'nmr_documento': g.nmr_documento,
                    'concepto_gasto': g.concepto_gasto,
                    'tipo': g.tipo,
                    'cantidad': g.cantidad,
                    'costo_total': g.costo_total
                }
                for g in mantenimiento.utilitarios_gastos
            ]
        }

        if source:
            form_data['source'] = source
            
    # Convertir IDs a string (por compatibilidad en selects)
    form_data['tecnico_principal_id'] = str(form_data.get('tecnico_principal_id', ''))
    form_data['ayudante_1_id'] = str(form_data.get('ayudante_1_id', ''))
    form_data['ayudante_2_id'] = str(form_data.get('ayudante_2_id', ''))

    return render_template(
        'buttons/nuevo_mantenimiento.html',
        title='Editar Mantenimiento',
        form_data=form_data,
        tractor=tractor,
        mecanicos=mecanicos_list,
        departamentos=departamentos,
        codigo_req_display=(
            mantenimiento.codigo_req
            if getattr(mantenimiento, 'codigo_req', None)
            else f"REQ{(mantenimiento.fecha_creacion or datetime.now()).strftime('%y')}{int(mantenimiento.id):02d}"
        )
    )
# =================================================================
# Asegúrate de importar Usuario y los roles si no están en este archivo

@mantenimientos_bp.route('/<int:mantenimiento_id>/exportar-ot', methods=['GET'])
@login_required
def exportar_ot(mantenimiento_id):
    # 1. Obtener la data del Mantenimiento y sus relaciones
    mantenimiento = Mantenimiento.query.get_or_404(mantenimiento_id)
    
    # Asumimos que existen estas relaciones:
    tractor = mantenimiento.tractor 
    propietario = tractor.propietario if tractor and tractor.propietario else None
    tecnico = Usuario.query.get(mantenimiento.tecnico_principal_id) 

    # 2. Organizar la data en un diccionario
    # Permitir una variante (query param) para elegir formato de logo: e.g. ?variant=lovol
    variant = request.args.get('variant')
    data = {
        'mantenimiento': mantenimiento,
        'tractor': tractor,
        'propietario': propietario,
        
        # Pasamos el nombre del técnico usando el atributo correcto
        'tecnico_nombre': tecnico.nombre_persona if tecnico else "N/A",
        'variant': variant
    }

    # 3. Generar el PDF
    try:
        # La función generar_pdf_ot devuelve el objeto BytesIO (el buffer del archivo)
        pdf_output = generar_pdf_ot(data)
        
        # ⚠️ CORRECCIÓN CLAVE: Se extrae el contenido binario (bytes)
        # Esto soluciona el error 'expected str, bytes or os.PathLike object, not BytesIO'
        pdf_bytes = pdf_output.getvalue() 
        pdf_output.close() 
        
        # 4. Enviar la respuesta en vista previa (abrir en el navegador)
        # Cambiamos 'attachment' por 'inline' para que el navegador lo muestre en una nueva pestaña
        return Response(
            pdf_bytes,  # Pasamos los bytes puros
            mimetype='application/pdf',
            headers={
                'Content-Disposition': f'inline; filename="OT_{mantenimiento_id}.pdf"',
                'Cache-Control': 'no-cache, no-store, must-revalidate',
                'Pragma': 'no-cache',
                'Expires': '0'
            }
        )
    except Exception as e:
        # Manejo de errores y redirección con el argumento correcto
        flash(f"Error al generar el PDF: {e}", 'danger')
        # Utilizamos el nombre de argumento correcto para la redirección
        return redirect(url_for('mantenimientos.editar_mantenimiento', id_mantenimiento=mantenimiento_id))


@mantenimientos_bp.route('/<int:mantenimiento_id>/exportar-gastos-pdf', methods=['GET'])
@login_required
def exportar_gastos_pdf(mantenimiento_id):
    """Exporta el detalle de gastos del servicio en el formato administrativo (PDF)."""
    mantenimiento = Mantenimiento.query.get_or_404(mantenimiento_id)
    tractor = mantenimiento.tractor

    tecnico = Usuario.query.get(mantenimiento.tecnico_principal_id) if getattr(mantenimiento, 'tecnico_principal_id', None) else None

    # Ordenar gastos por fecha_registro (si existe) y luego por id
    gastos = list(getattr(mantenimiento, 'utilitarios_gastos', []) or [])
    try:
        gastos.sort(key=lambda g: (g.fecha_registro or datetime.min.date(), g.id or 0))
    except Exception:
        pass

    # Campos opcionales por query string
    variant = (request.args.get('variant', 'orbes') or 'orbes').strip().lower()
    anticipo = request.args.get('anticipo', '')
    area = request.args.get('area', '')
    autoriza = request.args.get('autoriza', '')
    empresa = request.args.get('empresa', '')
    # Nota: 'motivo' se toma del servicio/OT (mantenimiento.requerimiento)
    imputar_cc = request.args.get('cc', '')

    data = {
        'mantenimiento': mantenimiento,
        'tractor': tractor,
        'gastos': gastos,
        'variant': variant,
        # ✅ Solicitante: Técnico Principal del servicio
        'solicitante': (tecnico.nombre_persona if tecnico else 'N/A'),
        'area': area,
        'empresa': empresa,
        'autoriza': autoriza,
        # ✅ Motivo del gasto: Tipo de Servicio (requerimiento)
        'motivo': getattr(mantenimiento, 'requerimiento', '') or '',
        'imputar_cc': imputar_cc,
        'anticipo': anticipo,
        # ✅ Fechas desde el servicio/OT
        'fecha_salida': getattr(mantenimiento, 'fecha_inicio', None),
        'fecha_retorno': getattr(mantenimiento, 'fecha_fin', None),
    }

    try:
        pdf_output = generar_pdf_gastos(data)
        pdf_bytes = pdf_output.getvalue()
        pdf_output.close()
        return Response(
            pdf_bytes,
            mimetype='application/pdf',
            headers={
                'Content-Disposition': f'inline; filename="GASTOS_{mantenimiento_id}_{variant}.pdf"',
                'Cache-Control': 'no-cache, no-store, must-revalidate',
                'Pragma': 'no-cache',
                'Expires': '0'
            }
        )
    except Exception as e:
        flash(f"Error al generar el PDF de gastos: {e}", 'danger')
        return redirect(url_for('mantenimientos.editar_mantenimiento', id_mantenimiento=mantenimiento_id))
    
# RUTAS API: UBIGEO (Usadas por el JS en el formulario de mantenimiento)
# El archivo 'models.py' define el formato de to_dict() que usa el JS.
# =================================================================

@mantenimientos_bp.route('/eliminar/<int:id_mantenimiento>', methods=['POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_ASESOR, ROLE_GERENTE)
def eliminar_mantenimiento(id_mantenimiento):
    """Elimina un mantenimiento (servicio) por ID y retorna a la lista o referrer."""
    try:
        mantenimiento = Mantenimiento.query.get_or_404(id_mantenimiento)
        db.session.delete(mantenimiento)
        db.session.commit()
        # Usa categoría 'info' para evitar el modal de éxito adicional
        flash('Servicio eliminado correctamente.', 'info')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al eliminar el servicio: {str(e)}', 'danger')

    # Volver a la página anterior si es posible, si no a la lista global
    return redirect(request.referrer or url_for('mantenimientos.lista_mantenimientos'))

@mantenimientos_bp.route('/api/provincias/<int:departamento_id>', methods=['GET'])
def get_provincias(departamento_id):
    """Retorna las provincias asociadas a un departamento en formato JSON."""
    try:
        # Consulta las provincias filtrando por el ID del departamento
        provincias = Provincia.query.filter_by(idDepartamento=departamento_id).all()
        # Convierte la lista de objetos Provincia a una lista de diccionarios JSON
        return jsonify([p.to_dict() for p in provincias])
    except Exception as e:
        print(f"Error al obtener provincias: {e}")
        return jsonify([]), 500

@mantenimientos_bp.route('/api/distritos/<int:provincia_id>', methods=['GET'])
def get_distritos(provincia_id):
    """Retorna los distritos asociados a una provincia en formato JSON."""
    try:
        # Consulta los distritos filtrando por el ID de la provincia
        distritos = Distrito.query.filter_by(idProvincia=provincia_id).all()
        # Convierte la lista de objetos Distrito a una lista de diccionarios JSON
        return jsonify([d.to_dict() for d in distritos])
    except Exception as e:
        print(f"Error al obtener distritos: {e}")
        return jsonify([]), 500
    