from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, make_response
from urllib.parse import urlparse
from typing import Optional
from app import db 
from app.models import Propietario, Departamento, Provincia, Distrito, Tractor, Sucursal, Contrato, ContratoDetalle
from app.security import role_required, ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA
from flask_login import login_required
from sqlalchemy import or_
from sqlalchemy.orm import joinedload # Para usar joinedload si lo necesitas en la consulta de tractores
from sqlalchemy.exc import IntegrityError
import pandas as pd
import io
from app.navigation_utils import set_navigation_context
from uuid import uuid4
from sqlalchemy import func
from datetime import datetime, timezone, timedelta


# -------------------------------------------------------------------------
# 1. CREACIÓN DEL BLUEPRINT
# -------------------------------------------------------------------------
propietarios_bp = Blueprint('propietarios', __name__)


def _suggest_next_codigo_lp() -> str:
    """Sugiere el próximo código LPYYNN a mostrar en UI.

    Nota: es una sugerencia; el código final se asigna al guardar.
    """
    max_id = db.session.query(func.max(Contrato.id)).scalar() or 0
    provisional_id = int(max_id) + 1
    fecha = datetime.now(timezone(timedelta(hours=-5)))
    return Contrato.generar_codigo_lp(provisional_id, fecha)


def _get_propietario_or_404(*, dni_ruc=None, propietario_id=None):
    if propietario_id is not None:
        return Propietario.query.get_or_404(propietario_id)
    if dni_ruc is not None:
        return Propietario.query.filter_by(dni_ruc=dni_ruc).first_or_404()
    raise ValueError('Debe enviar dni_ruc o propietario_id')


def _safe_return_url(return_url: Optional[str]):
    """Devuelve return_url si es segura (mismo host o relativa)."""
    if not return_url:
        return None
    try:
        parsed = urlparse(return_url)
        if not parsed.netloc:
            return return_url
        if parsed.netloc == request.host:
            return return_url
    except Exception:
        return None
    return None

# -------------------------------------------------------------------------
# 7b. RUTA PARA INTERFAZ DEDICADA DE CREAR CONTRATO
# -------------------------------------------------------------------------
@propietarios_bp.route('/<string:dni_ruc>/nuevo_contrato', methods=['GET'], endpoint='nueva_interfaz_contrato')
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def nueva_interfaz_contrato(dni_ruc):
    propietario = _get_propietario_or_404(dni_ruc=dni_ruc)
    tractores = Tractor.query.filter_by(propietario_id=propietario.id).all()
    # Capturar URL de retorno desde querystring o referer
    return_url = request.args.get('next') or request.referrer
    return render_template('buttons/nuevo_contrato.html', propietario=propietario, tractores=tractores, return_url=return_url, suggested_codigo=_suggest_next_codigo_lp())


@propietarios_bp.route('/id/<int:propietario_id>/nuevo_contrato', methods=['GET'], endpoint='nueva_interfaz_contrato_id')
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def nueva_interfaz_contrato_id(propietario_id):
    propietario = _get_propietario_or_404(propietario_id=propietario_id)
    tractores = Tractor.query.filter_by(propietario_id=propietario.id).all()
    return_url = request.args.get('next') or request.referrer
    return render_template('buttons/nuevo_contrato.html', propietario=propietario, tractores=tractores, return_url=return_url, suggested_codigo=_suggest_next_codigo_lp())


# -------------------------------------------------------------------------
# 7. RUTA PARA CREAR CONTRATO DE TRACTORES/MAQUINARIAS
# -------------------------------------------------------------------------
@propietarios_bp.route('/<string:dni_ruc>/crear_contrato', methods=['POST'], endpoint='crear_contrato')
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def crear_contrato(dni_ruc):
    propietario = _get_propietario_or_404(dni_ruc=dni_ruc)
    return_url = _safe_return_url(request.form.get('return_url') or request.args.get('next') or request.referrer)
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
            form_data=request.form,
            return_url=return_url,
            suggested_codigo=_suggest_next_codigo_lp(),
        )

    if not tractores_ids:
        flash('Debe seleccionar al menos un tractor o maquinaria para el contrato.', 'danger')
        tractores = Tractor.query.filter_by(propietario_id=propietario.id).all()
        return render_template(
            'buttons/nuevo_contrato.html',
            propietario=propietario,
            tractores=tractores,
            form_data=request.form,
            return_url=return_url,
            suggested_codigo=_suggest_next_codigo_lp(),
        )

    # Crear el contrato principal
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
        monto_total_pagar=monto_final_calc
    )
    db.session.add(contrato)
    db.session.flush()  # Para obtener el ID del contrato

    # Asignar código final LPYYNN basado en id y fecha_creacion
    contrato.codigo = Contrato.generar_codigo_lp(contrato.id, contrato.fecha_creacion)

    # Crear los detalles del contrato
    for tractor_id in tractores_ids:
        monto = request.form.get(f'monto_{tractor_id}', type=float)
        if monto is None:
            monto = 0
        detalle = ContratoDetalle(
            contrato_id=contrato.id,
            tractor_id=tractor_id,
            monto=monto,
            moneda=moneda_contrato.strip()
        )
        db.session.add(detalle)

    db.session.commit()
    flash('Contrato creado exitosamente.', 'success')
    if return_url:
        return redirect(return_url)
    return redirect(url_for('propietarios.ver_tractores_propietario', dni_ruc=dni_ruc))


@propietarios_bp.route('/id/<int:propietario_id>/crear_contrato', methods=['POST'], endpoint='crear_contrato_id')
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def crear_contrato_id(propietario_id):
    propietario = _get_propietario_or_404(propietario_id=propietario_id)
    return_url = _safe_return_url(request.form.get('return_url') or request.args.get('next') or request.referrer)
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
            form_data=request.form,
            return_url=return_url,
            suggested_codigo=_suggest_next_codigo_lp(),
        )

    if not tractores_ids:
        flash('Debe seleccionar al menos un tractor o maquinaria para el contrato.', 'danger')
        tractores = Tractor.query.filter_by(propietario_id=propietario.id).all()
        return render_template(
            'buttons/nuevo_contrato.html',
            propietario=propietario,
            tractores=tractores,
            form_data=request.form,
            return_url=return_url,
            suggested_codigo=_suggest_next_codigo_lp(),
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
        monto_total_pagar=monto_final_calc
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
            moneda=moneda_contrato.strip()
        )
        db.session.add(detalle)

    db.session.commit()
    flash('Contrato creado exitosamente.', 'success')
    if return_url:
        return redirect(return_url)
    return redirect(url_for('propietarios.ver_tractores_propietario_id', propietario_id=propietario.id))

# -------------------------------------------------------------------------
# 2. FUNCIONES AUXILIARES DE UBIGEO
# -------------------------------------------------------------------------

def get_all_departments():
    """Obtiene todos los departamentos como objetos ORM."""
    return Departamento.query.order_by(Departamento.departamento).all()


def _opt_str(value):
    """Normaliza strings opcionales: trim y devuelve None si queda vacío."""
    if value is None:
        return None
    s = str(value).strip()
    return s if s else None

def cargar_ubigeo_propietario(propietario_obj, form_data):
    """
    Convierte los nombres de Ubigeo guardados en el propietario (GET)
    o usa los IDs del formulario (POST con error) para precargar los selects.
    Devuelve los IDs seleccionados y las listas de provincias/distritos a renderizar.
    """
    depto_id, prov_id, dist_id = None, None, None
    provincias_cargadas, distritos_cargados = [], []

    # 1. Modo POST (Error de formulario) - Usar IDs del formulario para mantener la selección
    if request.method == 'POST' and form_data:
        # Se asume que en caso de error, los selects vuelven a enviar los IDs
        depto_id_str = form_data.get('departamento') 
        prov_id_str = form_data.get('provincia')
        dist_id_str = form_data.get('distrito')
        
        # Intenta convertir a int si el valor existe y es un dígito
        depto_id = int(depto_id_str) if depto_id_str and depto_id_str.isdigit() else None
        prov_id = int(prov_id_str) if prov_id_str and prov_id_str.isdigit() else None
        dist_id = int(dist_id_str) if dist_id_str and dist_id_str.isdigit() else None
    
    # 2. Modo GET (Edición) - Convertir Nombres de la DB a IDs para la selección inicial
    elif propietario_obj:
        # Buscar el ID del Departamento por su nombre (el nombre guardado en la DB)
        if propietario_obj.departamento:
            depto_obj = Departamento.query.filter_by(departamento=propietario_obj.departamento).first()
            
            if depto_obj:
                depto_id = depto_obj.idDepartamento
                
                if propietario_obj.provincia:
                    prov_obj = Provincia.query.filter_by(provincia=propietario_obj.provincia, idDepartamento=depto_id).first()
                    if prov_obj:
                        prov_id = prov_obj.idProvincia
                        
                        if propietario_obj.distrito:
                            dist_obj = Distrito.query.filter_by(distrito=propietario_obj.distrito, idProvincia=prov_id).first()
                            if dist_obj:
                                dist_id = dist_obj.idDistrito

    # 3. Cargar las listas dinámicas si se encontró un Departamento/Provincia
    if depto_id:
        provincias_cargadas = Provincia.query.filter_by(idDepartamento=depto_id).all()
    
    if prov_id:
        distritos_cargados = Distrito.query.filter_by(idProvincia=prov_id).all()

    return depto_id, prov_id, dist_id, provincias_cargadas, distritos_cargados


# -------------------------------------------------------------------------
# 3. RUTA DE LISTADO, BÚSQUEDA Y PAGINACIÓN
# -------------------------------------------------------------------------
@propietarios_bp.route('/', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def lista_propietarios():
    # Guardar contexto de navegación
    set_navigation_context()
    
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '', type=str)
    
    query = Propietario.query

    if search_query:
        search_like = f'%{search_query}%' # Definir el patrón una vez
        
        # === CORRECCIÓN CLAVE: Usar or_() para agrupar todas las condiciones ===
        query = query.filter(
            or_(
                Propietario.dni_ruc.ilike(search_like),
                Propietario.nombre.ilike(search_like),
                Propietario.contacto.ilike(search_like),
                Propietario.departamento.ilike(search_like),
                Propietario.direccion.ilike(search_like),
                Propietario.provincia.ilike(search_like),
                Propietario.distrito.ilike(search_like)
            )
        )
        # ======================================================================
    
    query = query.order_by(Propietario.fecha_registro.desc())
    propietarios = query.paginate(page=page, per_page=10, error_out=False)
    
    return render_template(
        'insides/tractores_propietarios.html',
        propietarios=propietarios,
        search_query=search_query
    )
# -------------------------------------------------------------------------
# 4. RUTA PARA AGREGAR UN NUEVO PROPIETARIO
# -------------------------------------------------------------------------
@propietarios_bp.route('/nuevo', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def nuevo_propietario():
    form_data = request.form if request.method == 'POST' else None
    departments_list = get_all_departments()
    
    # Se carga el Ubigeo solo si hubo un error de POST para mantener la selección
    selected_depto_id, selected_provincia_id, selected_distrito_id, provincias_cargadas, distritos_cargados = \
        cargar_ubigeo_propietario(None, form_data)
    
    if request.method == 'POST':
        # --- Lógica de Creación ---
        try:
            nombre = _opt_str(form_data.get('nombre'))
            if not nombre:
                flash('El campo Nombre / Razón Social es obligatorio.', 'danger')
                return render_template(
                    'buttons/nuevo_propietario.html',
                    form_data=form_data,
                    departments_list=departments_list,
                    provincias_cargadas=provincias_cargadas,
                    distritos_cargados=distritos_cargados,
                    selected_depto_id=selected_depto_id,
                    selected_provincia_id=selected_provincia_id,
                    selected_distrito_id=selected_distrito_id,
                )

            # Importante: dni_ruc debe ser None cuando está vacío para evitar conflictos con unique.
            nuevo_propietario = Propietario(
                dni_ruc=_opt_str(form_data.get('dni_ruc')),
                nombre=nombre,
                nombre_contacto=_opt_str(form_data.get('nombre_contacto')),
                contacto=_opt_str(form_data.get('contacto')),
                email=_opt_str(form_data.get('email')),
                departamento=_opt_str(form_data.get('departamento_name')),
                provincia=_opt_str(form_data.get('provincia_name')),
                distrito=_opt_str(form_data.get('distrito_name')),
                direccion=_opt_str(form_data.get('direccion')),
            )
            
            db.session.add(nuevo_propietario)
            db.session.commit()
            flash(f'Propietario {nuevo_propietario.nombre} agregado exitosamente.', 'success')
            return redirect(url_for('propietarios.nuevo_propietario'))

        except IntegrityError:
            db.session.rollback()
            flash('Error al agregar el propietario. El DNI/RUC ya existe.', 'danger')

            return render_template(
                'buttons/nuevo_propietario.html',
                form_data=form_data,
                departments_list=departments_list,
                provincias_cargadas=provincias_cargadas,
                distritos_cargados=distritos_cargados,
                selected_depto_id=selected_depto_id,
                selected_provincia_id=selected_provincia_id,
                selected_distrito_id=selected_distrito_id,
            )

        except Exception as e:
            db.session.rollback()
            flash(f'Error al agregar el propietario. Detalle: {str(e)}', 'danger')
            
            # RENDER: En caso de error, enviar todas las variables de Ubigeo para precarga
            return render_template('buttons/nuevo_propietario.html', 
                                   form_data=form_data,
                                   departments_list=departments_list,
                                   provincias_cargadas=provincias_cargadas,
                                   distritos_cargados=distritos_cargados,
                                   selected_depto_id=selected_depto_id,
                                   selected_provincia_id=selected_provincia_id,
                                   selected_distrito_id=selected_distrito_id)
    
    # GET: Mostrar el formulario vacío
    return render_template('buttons/nuevo_propietario.html', 
                            departments_list=departments_list) 

# -------------------------------------------------------------------------
# 5. RUTA PARA EDITAR UN PROPIETARIO 
# -------------------------------------------------------------------------
@propietarios_bp.route('/editar/<int:id>', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def editar_propietario(id):
    propietario = Propietario.query.get_or_404(id)
    departments_list = get_all_departments() 
    
    # Carga el Ubigeo
    selected_depto_id, selected_provincia_id, selected_distrito_id, provincias_cargadas, distritos_cargados = \
        cargar_ubigeo_propietario(propietario, request.form if request.method == 'POST' else None)

    if request.method == 'POST':
        try:
            form_data = request.form
            
            # 1. ACTUALIZAR Y SANITIZAR CAMPOS
            propietario.dni_ruc = _opt_str(form_data.get('dni_ruc'))
            propietario.nombre = _opt_str(form_data.get('nombre'))
            propietario.nombre_contacto = _opt_str(form_data.get('nombre_contacto'))
            propietario.contacto = _opt_str(form_data.get('contacto'))
            propietario.email = _opt_str(form_data.get('email'))
            propietario.direccion = _opt_str(form_data.get('direccion'))
            
            # 2. Guardar los NOMBRES REALES de Ubigeo (llenados por JS)
            propietario.departamento = _opt_str(form_data.get('departamento_name'))
            propietario.provincia = _opt_str(form_data.get('provincia_name'))
            propietario.distrito = _opt_str(form_data.get('distrito_name'))
            
            db.session.commit()
            
            # 3. Flashear el mensaje de éxito
            dni_label = propietario.dni_ruc or 'sin DNI/RUC'
            flash(f'Propietario {propietario.nombre} ({dni_label}) actualizado correctamente.', 'success')
            
            # 4. Redirección correcta (usar el id)
            return redirect(url_for('propietarios.editar_propietario', id=propietario.id))

        except IntegrityError:
            db.session.rollback()
            flash('Error al actualizar el propietario. El DNI/RUC ya existe.', 'danger')

            return render_template(
                'buttons/nuevo_propietario.html',
                propietario=propietario,
                form_data=form_data,
                departments_list=departments_list,
                provincias_cargadas=provincias_cargadas,
                distritos_cargados=distritos_cargados,
                selected_depto_id=selected_depto_id,
                selected_provincia_id=selected_provincia_id,
                selected_distrito_id=selected_distrito_id,
            )

        except Exception as e:
            db.session.rollback()
            flash(f'Error al actualizar el propietario: {str(e)}', 'danger')
            
            # RENDER: En caso de error
            return render_template('buttons/nuevo_propietario.html', 
                                   propietario=propietario, 
                                   form_data=form_data,
                                   departments_list=departments_list,
                                   provincias_cargadas=provincias_cargadas,
                                   distritos_cargados=distritos_cargados,
                                   selected_depto_id=selected_depto_id,
                                   selected_provincia_id=selected_provincia_id,
                                   selected_distrito_id=selected_distrito_id)
            
    # GET: Mostrar el formulario de edición
    return render_template('buttons/nuevo_propietario.html', 
                            propietario=propietario,
                            departments_list=departments_list,
                            provincias_cargadas=provincias_cargadas,
                            distritos_cargados=distritos_cargados,
                            selected_depto_id=selected_depto_id,
                            selected_provincia_id=selected_provincia_id,
                            selected_distrito_id=selected_distrito_id)

# -------------------------------------------------------------------------
# 6. NUEVA RUTA: VER TRACTORES ASOCIADOS A UN PROPIETARIO
# -------------------------------------------------------------------------
@propietarios_bp.route('/<string:dni_ruc>/tractores', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def ver_tractores_propietario(dni_ruc):
    # Guardar contexto de navegación
    set_navigation_context()
    
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '').strip() 
    per_page = 10
    
    # 1. Buscar el Propietario (necesario para el ID y el título)
    propietario = _get_propietario_or_404(dni_ruc=dni_ruc)
    
    # 2. Preparar la consulta base de Tractores
    # Se une a Sucursal para poder mostrar la ubicación
    query = db.session.query(Tractor).outerjoin(Sucursal).options(joinedload(Tractor.sucursal))
    
    # 🔑 FILTRO CLAVE: Solo tractores asociados a este propietario
    # NOTA: Asume que el modelo Tractor tiene un campo 'propietario_id' que se enlaza con 'propietario.id'
    query = query.filter(Tractor.propietario_id == propietario.id) 

    # 3. APLICAR EL FILTRO DE BÚSQUEDA SI EXISTE (por campos del tractor)
    if search_query:
        search_pattern = f"%{search_query.lower()}%"
        
        query = query.filter(
            or_(
                db.func.lower(Tractor.estado).like(search_pattern),
                db.func.lower(Tractor.situacion).like(search_pattern),
                db.func.lower(Tractor.equipo).like(search_pattern),
                db.func.lower(Tractor.marca).like(search_pattern),
                db.func.lower(Tractor.modelo).like(search_pattern),
                db.func.lower(Tractor.serie).like(search_pattern),
                db.func.lower(Tractor.ano).cast(db.String).like(search_pattern),
                db.func.lower(Sucursal.ubicacion).like(search_pattern),
            )
        )
        
    # 4. APLICAR ORDEN Y PAGINACIÓN
    tractores_list = query.order_by(Tractor.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    
    # 5. Renderizar con la plantilla proporcionada
    return render_template('insides/propietarios_tractoresA.html', 
                             title=f'Tractores de {propietario.nombre}', 
                             propietario=propietario, # Se envía el objeto Propietario para el título y URL
                             tractores=tractores_list,
                             search_query=search_query)


@propietarios_bp.route('/id/<int:propietario_id>/tractores', methods=['GET'], endpoint='ver_tractores_propietario_id')
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_COBRANZA)
def ver_tractores_propietario_id(propietario_id):
    set_navigation_context()

    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '').strip()
    per_page = 10

    propietario = _get_propietario_or_404(propietario_id=propietario_id)

    query = db.session.query(Tractor).outerjoin(Sucursal).options(joinedload(Tractor.sucursal))
    query = query.filter(Tractor.propietario_id == propietario.id)

    if search_query:
        search_pattern = f"%{search_query.lower()}%"
        query = query.filter(
            or_(
                db.func.lower(Tractor.estado).like(search_pattern),
                db.func.lower(Tractor.situacion).like(search_pattern),
                db.func.lower(Tractor.equipo).like(search_pattern),
                db.func.lower(Tractor.marca).like(search_pattern),
                db.func.lower(Tractor.modelo).like(search_pattern),
                db.func.lower(Tractor.serie).like(search_pattern),
                db.func.lower(Tractor.ano).cast(db.String).like(search_pattern),
                db.func.lower(Sucursal.ubicacion).like(search_pattern),
            )
        )

    tractores_list = query.order_by(Tractor.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return render_template(
        'insides/propietarios_tractoresA.html',
        title=f'Tractores de {propietario.nombre}',
        propietario=propietario,
        tractores=tractores_list,
        search_query=search_query,
    )


# -------------------------------------------------------------------------
# 7. API RUTA PARA AUTOCOMPLETADO DE PROPIETARIO (USADO POR JS)
# -------------------------------------------------------------------------
@propietarios_bp.route('/api/propietario/<string:dni_ruc>', methods=['GET'])
@login_required
def api_get_propietario(dni_ruc):
    propietario = Propietario.query.filter_by(dni_ruc=dni_ruc).first()
    if propietario:
        return jsonify({
            'dni_ruc': propietario.dni_ruc,
            'nombre': propietario.nombre,
            'nombre_contacto': propietario.nombre_contacto,
            'contacto': propietario.contacto,
            'email': propietario.email,
            'direccion': propietario.direccion,
            'departamento_nombre': propietario.departamento,
            'provincia_nombre': propietario.provincia,
            'distrito_nombre': propietario.distrito
        })
    return jsonify({'message': 'Propietario no encontrado'}), 404


@propietarios_bp.route('/api/propietarios/buscar', methods=['GET'])
@login_required
def api_buscar_propietarios():
    term = (request.args.get('q') or '').strip()
    if len(term) < 2:
        return jsonify([])

    like_pattern = f"%{term}%"
    propietarios = (
        Propietario.query
        .filter(Propietario.nombre.ilike(like_pattern))
        .order_by(Propietario.nombre.asc())
        .limit(10)
        .all()
    )

    resultados = [
        {
            'id': p.id,
            'nombre': p.nombre,
            'dni_ruc': p.dni_ruc,
            'contacto': p.contacto,
            'nombre_contacto': p.nombre_contacto,
            'email': p.email,
            'departamento': p.departamento,
            'provincia': p.provincia,
            'distrito': p.distrito,
            'direccion': p.direccion,
        }
        for p in propietarios
    ]
    return jsonify(resultados)


# -------------------------------------------------------------------------
# 8. API RUTAS PARA UBIGEO (USADO POR JS)
# -------------------------------------------------------------------------

@propietarios_bp.route('/api/provincias/<int:depto_id>', methods=['GET'])
@login_required
def api_provincias(depto_id):
    provincias = Provincia.query.filter_by(idDepartamento=depto_id).order_by(Provincia.provincia).all()
    provincias_list = [{'idProvincia': p.idProvincia, 'provincia': p.provincia} for p in provincias]
    return jsonify(provincias_list)

@propietarios_bp.route('/api/distritos/<int:provincia_id>', methods=['GET'])
@login_required
def api_distritos(provincia_id):
    distritos = Distrito.query.filter_by(idProvincia=provincia_id).order_by(Distrito.distrito).all()
    distritos_list = [{'idDistrito': d.idDistrito, 'distrito': d.distrito} for d in distritos]
    return jsonify(distritos_list)

# -------------------------------------------------------------------------
# 9. RUTA PARA EXPORTAR DATOS DE PROPIETARIOS A EXCEL
# -------------------------------------------------------------------------
@propietarios_bp.route('/exportar_excel', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def exportar_propietarios_excel():
    # Obtener el query de búsqueda, si existe, para aplicar el filtro a la exportación
    search_query = request.args.get('q', '', type=str)
    
    query = Propietario.query

    if search_query:
        search_like = f'%{search_query}%'
        query = query.filter(
            or_(
                Propietario.dni_ruc.ilike(search_like),
                Propietario.nombre.ilike(search_like),
                Propietario.contacto.ilike(search_like),
                Propietario.departamento.ilike(search_like),
                Propietario.direccion.ilike(search_like),
                Propietario.provincia.ilike(search_like),
                Propietario.distrito.ilike(search_like)
            )
        )
        
    # Consultar todos los datos (sin paginación)
    propietarios_data = query.order_by(Propietario.fecha_registro.desc()).all()
    
    # 1. Preparar los datos para Pandas
    data = []
    for p in propietarios_data:
        data.append({
            'ID': p.id,
            'DNI/RUC': p.dni_ruc,
            'Nombre/Razón Social': p.nombre,
            'Contacto Principal': p.contacto,
            'Nombre Contacto': p.nombre_contacto,
            'Correo': p.email,
            'Departamento': p.departamento,
            'Provincia': p.provincia,
            'Distrito': p.distrito,
            'Dirección': p.direccion,
            'Fecha Registro': p.fecha_registro.strftime('%Y-%m-%d %H:%M:%S') if p.fecha_registro else ''
        })

    # 2. Crear un DataFrame de Pandas
    df = pd.DataFrame(data)

    # 3. Crear un objeto BytesIO en memoria para el archivo Excel
    output = io.BytesIO()
    # Usar el engine 'openpyxl' para archivos xlsx
    writer = pd.ExcelWriter(output, engine='openpyxl') 
    df.to_excel(writer, sheet_name='Propietarios', index=False)
    writer.close() # Usar close() en lugar de save()
    output.seek(0)

    # 4. Crear la respuesta Flask
    response = make_response(output.getvalue())
    
    # 5. Configurar los headers para la descarga del archivo
    filename = 'propietarios_export.xlsx'
    
    # Si se aplicó un filtro, se puede añadir una nota al nombre del archivo
    if search_query:
        filename = f'propietarios_filtrados_{search_query.replace(" ", "_")}.xlsx'
        
    response.headers['Content-Disposition'] = f'attachment; filename={filename}'
    response.headers['Content-type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    
    return response

# -------------------------------------------------------------------------
# 10. RUTA PARA ELIMINAR UN PROPIETARIO
# -------------------------------------------------------------------------
@propietarios_bp.route('/eliminar/<int:id>', methods=['POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_ASESOR, ROLE_GERENTE) # Solo el Administrador debe poder borrar
def eliminar_propietario(id):
    propietario = Propietario.query.get_or_404(id)

    nombre_propietario = propietario.nombre
    
    try:
        db.session.delete(propietario)
        db.session.commit()
        flash(f'El propietario {nombre_propietario} ha sido eliminado correctamente.', 'success')
    except Exception as e:
        db.session.rollback()
        # Se asume un error de clave foránea si hay tractores u otro problema DB
        error_msg = f'Error al eliminar a {nombre_propietario}. Es posible que tenga registros asociados (tractores, etc.). Detalle: {str(e)}'
        flash(error_msg, 'danger')
        
    return redirect(url_for('propietarios.lista_propietarios'))