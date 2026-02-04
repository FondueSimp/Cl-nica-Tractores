from flask import render_template, request, redirect, url_for, flash, jsonify, session
from flask_login import login_user, logout_user, current_user, login_required
from app import app, db
from app.forms import LoginForm # Asumo que tienes este formulario
from app.models import Usuario, Rol, Propietario, Tractor, Departamento, Provincia, Distrito, Sucursal 
from flask_bcrypt import Bcrypt

bcrypt = Bcrypt(app)
from app.security import role_required, ROLE_MECANICO, ROLE_ADMIN, ROLE_ASESOR, ROLE_GERENTE, ROLE_COBRANZA
from datetime import datetime
from sqlalchemy.exc import IntegrityError
from sqlalchemy import or_, func, union_all
from sqlalchemy.orm import joinedload
from app.models import Mantenimiento, Oservicios
from datetime import datetime, date, timedelta
from app.navigation_utils import get_back_url, set_navigation_context
    
# =================================================================
# FUNCIONES AUXILIARES
# =================================================================
def get_departamento_name_by_id(departamento_id_str):
    """Busca el nombre de un departamento por su ID (string) usando el modelo Departamento."""
    if not departamento_id_str:
        return None


# =================================================================
# API: Ubigeo y Autocompletado para Nueva Llamada
# =================================================================

@app.route('/api/provincias/<int:depto_id>', methods=['GET'], endpoint='api_provincias_by_depto')
@login_required
def api_provincias(depto_id):
    try:
        provs = Provincia.query.filter_by(idDepartamento=depto_id).order_by(Provincia.provincia).all()
        return jsonify([p.to_dict() for p in provs])
    except Exception as e:
        return jsonify({'message': f'Error cargando provincias: {str(e)}'}), 500


@app.route('/api/distritos/<int:prov_id>', methods=['GET'], endpoint='api_distritos_by_prov')
@login_required
def api_distritos(prov_id):
    try:
        dists = Distrito.query.filter_by(idProvincia=prov_id).order_by(Distrito.distrito).all()
        return jsonify([d.to_dict() for d in dists])
    except Exception as e:
        return jsonify({'message': f'Error cargando distritos: {str(e)}'}), 500


@app.route('/api/propietario/<dni_ruc>', methods=['GET'], endpoint='api_propietario_by_dni_ruc')
@login_required
def api_propietario(dni_ruc):
    dni_ruc = (dni_ruc or '').strip()
    if not dni_ruc:
        return jsonify({'message': 'DNI/RUC requerido'}), 400
    try:
        p = Propietario.query.filter_by(dni_ruc=dni_ruc).first()
        if not p:
            return jsonify({'message': 'Propietario no encontrado'}), 404
        return jsonify({
            'id': p.id,
            'nombre': p.nombre,
            'nombre_contacto': p.nombre_contacto,
            'dni_ruc': p.dni_ruc,
            'contacto': p.celular or p.contacto,
            'email': p.email,
            'direccion': p.direccion,
            'departamento_nombre': p.departamento or '',
            'provincia_nombre': p.provincia or '',
            'distrito_nombre': p.distrito or ''
        })
    except Exception as e:
        return jsonify({'message': f'Error cargando propietario: {str(e)}'}), 500


@app.route('/api/series', methods=['GET'], endpoint='api_series_lookup')
@login_required
def api_series():
    q = (request.args.get('q') or '').strip()
    if not q:
        return jsonify([])
    try:
        like = f"%{q}%"
        rows = (
            Tractor.query
            .filter(
                Tractor.serie.ilike(like),
                db.func.lower(Tractor.estado).in_(['vendido', 'alquilado'])
            )
            .order_by(Tractor.id.desc())
            .limit(15)
            .all()
        )
        return jsonify([{'serie': t.serie, 'modelo': t.modelo} for t in rows])
    except Exception as e:
        return jsonify({'message': f'Error buscando series: {str(e)}'}), 500


@app.route('/api/tractor_por_serie/<serie>', methods=['GET'], endpoint='api_tractor_por_serie_lookup')
@login_required
def api_tractor_por_serie(serie):
    serie = (serie or '').strip()
    if not serie:
        return jsonify({'message': 'Serie requerida'}), 400
    try:
        t = Tractor.query.filter_by(serie=serie).first()
        if not t:
            return jsonify({'message': 'Serie no encontrada'}), 404
        estado_norm = (t.estado or '').strip().lower()
        if estado_norm not in ['vendido', 'alquilado']:
            return jsonify({'message': 'El equipo no está Vendido o Alquilado'}), 400

        prop = t.propietario
        resp = {
            'id': t.id,
            'marca': t.marca,
            'modelo': t.modelo,
            'serie': t.serie,
            'estado': t.estado,
        }
        if prop:
            resp['propietario'] = {
                'id': prop.id,
                'nombre': prop.nombre,
                'nombre_contacto': prop.nombre_contacto,
                'dni_ruc': prop.dni_ruc,
                'contacto': prop.celular or prop.contacto,
                'email': prop.email,
                'direccion': prop.direccion,
                'departamento_nombre': prop.departamento or '',
                'provincia_nombre': prop.provincia or '',
                'distrito_nombre': prop.distrito or ''
            }
        else:
            resp['propietario'] = None
        return jsonify(resp)
    except Exception as e:
        return jsonify({'message': f'Error consultando serie: {str(e)}'}), 500
    try:
        # La tabla 'Departamento' usa 'idDepartamento' como PK y 'departamento' para el nombre.
        depto_id = int(departamento_id_str)
        depto = Departamento.query.get(depto_id) 
        return depto.departamento if depto else None
    except (ValueError, Exception):
        # Maneja casos donde el ID no es numérico o hay error de DB
        return None


# =================================================================
# RUTAS DE AUTENTICACIÓN Y BASE
# =================================================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        if getattr(current_user, 'rol', None) and current_user.rol.nombre == ROLE_COBRANZA:
            return redirect(url_for('deuda.lista_deudas'))
        return redirect(url_for('dashboard'))

    form = LoginForm()
    if form.validate_on_submit():
        user = Usuario.query.filter_by(nombre_usuario=form.nombre_usuario.data).first()
        
        if user and bcrypt.check_password_hash(user.contraseña_hash, form.contraseña.data):
            login_user(user, remember=form.recordarme.data)
            session.permanent = True
            if getattr(user, 'rol', None) and user.rol.nombre == ROLE_COBRANZA:
                return redirect(url_for('deuda.lista_deudas'))
            return redirect(url_for('dashboard'))
        else:
            flash('Nombre de usuario o contraseña incorrectos.', 'danger')
            
    return render_template('auth/login.html', title='Iniciar Sesión', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    if getattr(current_user, 'rol', None) and current_user.rol.nombre == ROLE_COBRANZA:
        return redirect(url_for('deuda.lista_deudas'))
    # --------------------------------------------------------------------------
    # Inicialización de variables
    # --------------------------------------------------------------------------
    stock_by_marca = []
    vendidos_by_marca = []
    vendidos_by_departamento = []
    services_by_time_data = []
    services_by_year_data = []
    type_labels = []
    type_data_mantenimiento = []
    type_data_oservicios = []

    # --------------------------------------------------------------------------
    # FILTRO GLOBAL DE FECHA (solo por fecha_creacion)
    # --------------------------------------------------------------------------
    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')

    default_start_date = date.today() - timedelta(days=365)
    default_end_date = date.today()

    try:
        start_date_filter = datetime.strptime(start_date_str, '%Y-%m-%d').date() if start_date_str else default_start_date
        end_date_filter = datetime.strptime(end_date_str, '%Y-%m-%d').date() if end_date_str else default_end_date

        # Invertir si las fechas vienen al revés
        if start_date_filter > end_date_filter:
            start_date_filter, end_date_filter = end_date_filter, start_date_filter
    except ValueError:
        flash('Formato de fecha inválido. Usando filtros por defecto (últimos 12 meses).', 'warning')
        start_date_filter = default_start_date
        end_date_filter = default_end_date

    # Creamos límites tipo datetime: inicio al comienzo del día, fin exclusivo al inicio del día siguiente
    start_dt_inclusive = datetime.combine(start_date_filter, datetime.min.time())
    end_dt_exclusive = datetime.combine(end_date_filter + timedelta(days=1), datetime.min.time())

    # Helper para aplicar rango de fechas (usamos inicio inclusive y fin exclusivo para asegurar inclusión del día final)
    def apply_date_range_filter(query, date_field):
        query = query.filter(date_field >= start_dt_inclusive)
        query = query.filter(date_field < end_dt_exclusive)
        return query

    # --------------------------------------------------------------------------
    # CONDICIÓN DE ACCESO
    # --------------------------------------------------------------------------
    if current_user.rol.nombre in ['admin', 'gerente', 'asesor']:

        # ==========================================================
        # 1. Tractores en STOCK (solo por fecha_creacion)
        # ==========================================================
        q_stock = (
            db.session.query(Tractor.marca, func.count(Tractor.id).label('total'))
            .filter(Tractor.estado.ilike('stock'))
        )
        q_stock = apply_date_range_filter(q_stock, Tractor.fecha_creacion)
        stock_by_marca_raw = q_stock.group_by(Tractor.marca).order_by(func.count(Tractor.id).desc()).all()

        stock_main, stock_excepciones = [], []
        for marca, total in stock_by_marca_raw:
            if marca and ('otros' in marca.lower() or 'mantenimiento interno' in marca.lower()):
                stock_excepciones.append((marca, total))
            else:
                stock_main.append((marca, total))
        stock_by_marca = stock_main + stock_excepciones

        # ==========================================================
        # 2. Tractores Vendidos (por Marca) — también por fecha_creacion
        # ==========================================================
        q_vendidos_marca = (
            db.session.query(Tractor.marca, func.count(Tractor.id).label('total'))
            .filter(Tractor.estado.ilike('vendido'))
        )
        q_vendidos_marca = apply_date_range_filter(q_vendidos_marca, Tractor.fecha_creacion)
        vendidos_by_marca_raw = q_vendidos_marca.group_by(Tractor.marca).order_by(func.count(Tractor.id).desc()).all()

        vendidos_main, vendidos_excepciones = [], []
        for marca, total in vendidos_by_marca_raw:
            if marca and ('otros' in marca.lower() or 'mantenimiento interno' in marca.lower()):
                vendidos_excepciones.append((marca, total))
            else:
                vendidos_main.append((marca, total))
        vendidos_by_marca = vendidos_main + vendidos_excepciones

        # ==========================================================
        # 3. Vendidos por Departamento — también por fecha_creacion
        # ==========================================================
        q_vendidos_depto = (
            db.session.query(Tractor.departamento, func.count(Tractor.id).label('total'))
            .filter(
                Tractor.estado.ilike('vendido'),
                Tractor.departamento.isnot(None),
                Tractor.departamento != ''
            )
        )
        q_vendidos_depto = apply_date_range_filter(q_vendidos_depto, Tractor.fecha_creacion)
        vendidos_by_departamento = (
            q_vendidos_depto.group_by(Tractor.departamento)
            .order_by(func.count(Tractor.id).desc())
            .all()
        )

        # ==========================================================
        # 4. Servicios por Año y Mes (fecha_creacion)
        # ==========================================================
        periodo_mantenimiento_mes = func.date_format(Mantenimiento.fecha_creacion, '%Y-%m')
        q_mantenimiento_time = (
            db.session.query(periodo_mantenimiento_mes.label('periodo'),
                             func.count(func.distinct(Mantenimiento.id)).label('total'))
            .filter(Mantenimiento.fecha_creacion.isnot(None))
        )
        q_mantenimiento_time = apply_date_range_filter(q_mantenimiento_time, Mantenimiento.fecha_creacion)
        q_mantenimiento_time = q_mantenimiento_time.group_by(periodo_mantenimiento_mes)

        periodo_oservicios_mes = func.date_format(Oservicios.fecha_creacion, '%Y-%m')
        q_oservicios_time = (
            db.session.query(periodo_oservicios_mes.label('periodo'),
                             func.count(func.distinct(Oservicios.id)).label('total'))
            .filter(Oservicios.fecha_creacion.isnot(None))
        )
        q_oservicios_time = apply_date_range_filter(q_oservicios_time, Oservicios.fecha_creacion)
        q_oservicios_time = q_oservicios_time.group_by(periodo_oservicios_mes)

        union_query_raw = union_all(q_mantenimiento_time.statement, q_oservicios_time.statement).alias('u')
        services_by_time_data_raw = (
            db.session.query(
                union_query_raw.c.periodo,
                func.sum(union_query_raw.c.total).label('consolidated_total')
            )
            .group_by(union_query_raw.c.periodo)
            .order_by(union_query_raw.c.periodo)
            .all()
        )
        services_by_time_data = [{'periodo': p, 'total': t} for p, t in services_by_time_data_raw]

        # ==========================================================
        # 5. Servicios por Año (fecha_creacion)
        # ==========================================================
        periodo_mantenimiento_year = func.date_format(Mantenimiento.fecha_creacion, '%Y')
        q_mantenimiento_year = (
            db.session.query(periodo_mantenimiento_year.label('periodo'),
                             func.count(func.distinct(Mantenimiento.id)).label('total'))
            .filter(Mantenimiento.fecha_creacion.isnot(None))
        )
        q_mantenimiento_year = apply_date_range_filter(q_mantenimiento_year, Mantenimiento.fecha_creacion)
        q_mantenimiento_year = q_mantenimiento_year.group_by(periodo_mantenimiento_year)

        periodo_oservicios_year = func.date_format(Oservicios.fecha_creacion, '%Y')
        q_oservicios_year = (
            db.session.query(periodo_oservicios_year.label('periodo'),
                             func.count(func.distinct(Oservicios.id)).label('total'))
            .filter(Oservicios.fecha_creacion.isnot(None))
        )
        q_oservicios_year = apply_date_range_filter(q_oservicios_year, Oservicios.fecha_creacion)
        q_oservicios_year = q_oservicios_year.group_by(periodo_oservicios_year)

        union_query_raw_year = union_all(q_mantenimiento_year.statement, q_oservicios_year.statement).alias('u')
        services_by_year_data_raw = (
            db.session.query(
                union_query_raw_year.c.periodo,
                func.sum(union_query_raw_year.c.total).label('consolidated_total')
            )
            .group_by(union_query_raw_year.c.periodo)
            .order_by(union_query_raw_year.c.periodo)
            .all()
        )
        services_by_year_data = [{'periodo': p, 'total': t} for p, t in services_by_year_data_raw]

        # ==========================================================
        # 6. Servicios por Tipo (fecha_creacion)
        # ==========================================================
        q_mantenimiento_type = (
            db.session.query(Mantenimiento.requerimiento.label('tipo'),
                             func.count(Mantenimiento.id).label('total'))
            .filter(Mantenimiento.requerimiento.isnot(None))
        )
        q_mantenimiento_type = apply_date_range_filter(q_mantenimiento_type, Mantenimiento.fecha_creacion)
        q_mantenimiento_type_raw = q_mantenimiento_type.group_by(Mantenimiento.requerimiento).all()

        q_oservicios_type = (
            db.session.query(Oservicios.tipo_servicio.label('tipo'),
                             func.count(Oservicios.id).label('total'))
            .filter(Oservicios.tipo_servicio.isnot(None))
        )
        q_oservicios_type = apply_date_range_filter(q_oservicios_type, Oservicios.fecha_creacion)
        q_oservicios_type_raw = q_oservicios_type.group_by(Oservicios.tipo_servicio).all()

        all_types = set([r.tipo for r in q_mantenimiento_type_raw if r.tipo and r.tipo.strip()])
        all_types.update([r.tipo for r in q_oservicios_type_raw if r.tipo and r.tipo.strip()])

        tipos_main, tipos_excepciones = [], []
        for tipo in sorted(list(all_types), key=str.lower):
            if tipo and ('otros' in tipo.lower() or 'mantenimiento interno' in tipo.lower()):
                tipos_excepciones.append(tipo)
            else:
                tipos_main.append(tipo)
        type_labels = tipos_main + tipos_excepciones

        data_mantenimiento = {r.tipo: r.total for r in q_mantenimiento_type_raw if r.tipo and r.tipo.strip()}
        data_oservicios = {r.tipo: r.total for r in q_oservicios_type_raw if r.tipo and r.tipo.strip()}
        type_data_mantenimiento = [data_mantenimiento.get(t, 0) for t in type_labels]
        type_data_oservicios = [data_oservicios.get(t, 0) for t in type_labels]

    # --------------------------------------------------------------------------
    # Renderizar Template
    # --------------------------------------------------------------------------
    return render_template(
        'insides/dashboard.html',
        title='Dashboard',
        stock_by_marca=stock_by_marca,
        vendidos_by_marca=vendidos_by_marca,
        vendidos_by_departamento=vendidos_by_departamento,
        services_by_time_data=services_by_time_data,
        services_by_year_data=services_by_year_data,
        type_labels=type_labels,
        type_data_mantenimiento=type_data_mantenimiento,
        type_data_oservicios=type_data_oservicios,
        current_start_date=start_date_filter.isoformat(),
        current_end_date=end_date_filter.isoformat()
    )


@app.route('/')
def index():
    return redirect(url_for('login'))


# =================================================================
# RUTAS DE TRACTORES Y BÚSQUEDA
# =================================================================

@app.route('/tractores')
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def tractores():
    # Guardar contexto de navegación
    set_navigation_context()
    
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '').strip() 
    per_page = 10
    
    query = db.session.query(Tractor).outerjoin(Sucursal).outerjoin(Propietario).options(
        joinedload(Tractor.sucursal),
        joinedload(Tractor.propietario)
    )
    
    if search_query:
        search_pattern = f"%{search_query.lower()}%"
        
        query = query.filter(
            or_(
                db.func.lower(Tractor.estado).like(search_pattern),
                db.func.lower(Tractor.situacion).like(search_pattern),
                db.func.lower(Tractor.equipo).like(search_pattern),
                db.func.lower(Tractor.ubicacionA).like(search_pattern),
                db.func.lower(Tractor.marca).like(search_pattern),
                db.func.lower(Tractor.modelo).like(search_pattern),
                db.func.lower(Sucursal.ubicacion).like(search_pattern), 
                db.func.lower(Tractor.serie).like(search_pattern),
                db.func.lower(Tractor.ano).cast(db.String).like(search_pattern),
                db.func.lower(Tractor.motor_marca).like(search_pattern),
                db.func.lower(Tractor.motor_modelo).like(search_pattern),
                db.func.lower(Tractor.motor_serie).like(search_pattern),
                db.func.lower(Propietario.nombre).like(search_pattern),
            )
        )
        
    tractores_list = query.order_by(Tractor.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('insides/tractores.html', 
                             title='Tractores', 
                             tractores=tractores_list,
                             search_query=search_query) 

@app.route('/tractores/vendidos')
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def tractores_vendidos():
    # Guardar contexto de navegación
    set_navigation_context()
    
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '').strip() 
    per_page = 10
    
    query = db.session.query(Tractor).outerjoin(Sucursal).outerjoin(Propietario).options(
        joinedload(Tractor.sucursal),
        joinedload(Tractor.propietario)
    )
    query = query.filter(Tractor.estado == 'VENDIDO') 

    if search_query:
        search_pattern = f"%{search_query.lower()}%"
        
        query = query.filter(
            or_(
                db.func.lower(Tractor.situacion).like(search_pattern),
                db.func.lower(Tractor.equipo).like(search_pattern),
                db.func.lower(Tractor.ubicacionA).like(search_pattern),
                db.func.lower(Tractor.marca).like(search_pattern),
                db.func.lower(Tractor.modelo).like(search_pattern),
                db.func.lower(Sucursal.ubicacion).like(search_pattern), 
                db.func.lower(Tractor.serie).like(search_pattern),
                db.func.lower(Tractor.ano).cast(db.String).like(search_pattern),
                db.func.lower(Tractor.motor_marca).like(search_pattern),
                db.func.lower(Tractor.motor_modelo).like(search_pattern),
                db.func.lower(Tractor.motor_serie).like(search_pattern),
                db.func.lower(Propietario.nombre).like(search_pattern),
            )
        )
        
    tractores_list = query.order_by(Tractor.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('insides/tractores_vendidos.html', 
                             title='Tractores Vendidos', 
                             tractores=tractores_list,
                             search_query=search_query)

@app.route('/tractores/alquilados')
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def tractores_alquilados():
    # Guardar contexto de navegación
    set_navigation_context()
    
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '').strip() 
    per_page = 10
    
    query = db.session.query(Tractor).outerjoin(Sucursal).outerjoin(Propietario).options(
        joinedload(Tractor.sucursal),
        joinedload(Tractor.propietario)
    )
    query = query.filter(Tractor.estado == 'ALQUILADO') 

    if search_query:
        search_pattern = f"%{search_query.lower()}%"
        
        query = query.filter(
            or_(
                db.func.lower(Tractor.situacion).like(search_pattern),
                db.func.lower(Tractor.equipo).like(search_pattern),
                db.func.lower(Tractor.ubicacionA).like(search_pattern),
                db.func.lower(Tractor.marca).like(search_pattern),
                db.func.lower(Tractor.modelo).like(search_pattern),
                db.func.lower(Sucursal.ubicacion).like(search_pattern), 
                db.func.lower(Tractor.serie).like(search_pattern),
                db.func.lower(Tractor.ano).cast(db.String).like(search_pattern),
                db.func.lower(Tractor.motor_marca).like(search_pattern),
                db.func.lower(Tractor.motor_modelo).like(search_pattern),
                db.func.lower(Tractor.motor_serie).like(search_pattern),
                db.func.lower(Propietario.nombre).like(search_pattern),
            )
        )
        
    tractores_list = query.order_by(Tractor.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('insides/tractores_alquilados.html', 
                             title='Tractores Alquilados', 
                             tractores=tractores_list,
                             search_query=search_query)

@app.route('/tractores/stock')
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def tractores_stock():
    # Guardar contexto de navegación
    set_navigation_context()
    
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '').strip() 
    per_page = 10
    
    query = db.session.query(Tractor).outerjoin(Sucursal).outerjoin(Propietario).options(
        joinedload(Tractor.sucursal),
        joinedload(Tractor.propietario)
    )
    query = query.filter(Tractor.estado == 'STOCK') 

    if search_query:
        search_pattern = f"%{search_query.lower()}%"
        
        query = query.filter(
            or_(
                db.func.lower(Tractor.situacion).like(search_pattern),
                db.func.lower(Tractor.equipo).like(search_pattern),
                db.func.lower(Tractor.ubicacionA).like(search_pattern),
                db.func.lower(Tractor.marca).like(search_pattern),
                db.func.lower(Tractor.modelo).like(search_pattern),
                db.func.lower(Sucursal.ubicacion).like(search_pattern), 
                db.func.lower(Tractor.serie).like(search_pattern),
                db.func.lower(Tractor.ano).cast(db.String).like(search_pattern),
                db.func.lower(Tractor.motor_marca).like(search_pattern),
                db.func.lower(Tractor.motor_modelo).like(search_pattern),
                db.func.lower(Tractor.motor_serie).like(search_pattern),
                db.func.lower(Propietario.nombre).like(search_pattern),
            )
        )
        
    tractores_list = query.order_by(Tractor.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    
    return render_template('insides/tractores_stock.html', 
                             title='Tractores en Stock', 
                             tractores=tractores_list,
                             search_query=search_query)

# =================================================================
# 🆕 RUTA: TRACTORES EN TRÁNSITO (INTEGRADA DEL BLUEPRINT)
# =================================================================

@app.route('/tractores/transito')
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def tractores_transito():
    # Guardar contexto de navegación
    set_navigation_context()
    
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '').strip() 
    per_page = 10 # Mantener el per_page de 10
    
    # 1. Consulta inicial: Carga Tractor, hace JOIN con Sucursal y Propietario, y precarga las relaciones
    query = db.session.query(Tractor).outerjoin(Sucursal).outerjoin(Propietario).options(
        joinedload(Tractor.sucursal),
        joinedload(Tractor.propietario)
    )
    
    # 2. FILTRO CLAVE: Solo mostrar tractores en SITUACION = 'En Tránsito'
    # Usa .lower() para que sea insensible a mayúsculas/minúsculas.
    query = query.filter(Tractor.estado == 'TRANSITO') 

    # 3. Aplicar Búsqueda Global (insensible a mayúsculas/minúsculas)
    if search_query:
        search_pattern = f"%{search_query.lower()}%"
        
        query = query.filter(
            or_(
                db.func.lower(Tractor.estado).like(search_pattern),
                db.func.lower(Tractor.ubicacionA).like(search_pattern),
                db.func.lower(Tractor.equipo).like(search_pattern),
                db.func.lower(Tractor.marca).like(search_pattern),
                db.func.lower(Tractor.modelo).like(search_pattern),
                db.func.lower(Sucursal.ubicacion).like(search_pattern), 
                db.func.lower(Tractor.serie).like(search_pattern),
                db.func.lower(Tractor.ano.cast(db.String)).like(search_pattern),
                db.func.lower(Tractor.motor_marca).like(search_pattern),
                db.func.lower(Tractor.motor_modelo).like(search_pattern),
                db.func.lower(Tractor.motor_serie).like(search_pattern),
                db.func.lower(Propietario.nombre).like(search_pattern),
            )
        )

    # 4. Ordenar y Paginación
    tractores_paginated = query.order_by(Tractor.id.desc()).paginate(
        page=page, 
        per_page=per_page, 
        error_out=False
    )
    
    return render_template(
        'insides/tractores_transito.html', # Asegúrate de que este archivo existe
        title='Tractores en Tránsito', 
        tractores=tractores_paginated,
        search_query=search_query
    )


@app.route('/asignar')
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def asignar():
    return render_template('insides/asignar.html')

# =================================================================
# FUNCIONES AUXILIARES Y RUTAS API (Ubigeo y Propietario)
# =================================================================

def get_ubigeo_names(depto_id_str, prov_id_str, dist_id_str):
    """Convierte los IDs de Ubigeo (str) en nombres (str)"""
    depto_id = int(depto_id_str) if depto_id_str and depto_id_str.isdigit() else None
    prov_id = int(prov_id_str) if prov_id_str and prov_id_str.isdigit() else None
    dist_id = int(dist_id_str) if dist_id_str and dist_id_str.isdigit() else None

    depto = Departamento.query.filter_by(idDepartamento=depto_id).first()
    prov = Provincia.query.filter_by(idProvincia=prov_id).first()
    dist = Distrito.query.filter_by(idDistrito=dist_id).first()

    return {
        'departamento': depto.departamento if depto else '',
        'provincia': prov.provincia if prov else '',
        'distrito': dist.distrito if dist else ''
    }

@app.route('/api/provincias/<int:departamento_id>', methods=['GET'])
def get_provincias(departamento_id):
    provincias = Provincia.query.filter_by(idDepartamento=departamento_id).all()
    provincias_list = [p.to_dict() for p in provincias] 
    return jsonify(provincias_list)

@app.route('/api/distritos/<int:provincia_id>', methods=['GET'])
def get_distritos(provincia_id):
    distritos = Distrito.query.filter_by(idProvincia=provincia_id).all()
    distritos_list = [d.to_dict() for d in distritos] 
    return jsonify(distritos_list)

@app.route('/api/propietario/<string:dni_ruc>', methods=['GET'])
@login_required 
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def get_propietario_data(dni_ruc):
    propietario = Propietario.query.filter_by(dni_ruc=dni_ruc.strip()).first()
    
    if propietario:
        return jsonify({
            'success': True,
            'nombre': propietario.nombre,
            'contacto': propietario.contacto,
            'nombre_contacto': propietario.nombre_contacto,
            'email': propietario.email,
            'direccion': propietario.direccion,
            'departamento_nombre': propietario.departamento,
            'provincia_nombre': propietario.provincia,
            'distrito_nombre': propietario.distrito,
        })
    else:
        return jsonify({'success': False, 'message': 'Propietario no encontrado'}), 404


# =================================================================
# API: Búsqueda de series de tractores y consulta por serie
# =================================================================
@app.route('/api/series', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def api_series():
    term = (request.args.get('q') or '').strip()
    # Permitimos todas las series, sin filtrar por estado
    query = Tractor.query
    if term:
        like = f"%{term}%"
        query = query.filter(Tractor.serie.ilike(like))
    items = query.order_by(Tractor.serie.asc()).limit(20).all()
    return jsonify([{'serie': t.serie, 'modelo': t.modelo} for t in items])


@app.route('/api/tractor_por_serie/<string:serie>', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def api_tractor_por_serie(serie):
    t = Tractor.query.options(joinedload(Tractor.propietario)).filter_by(serie=serie).first()
    if not t:
        return jsonify({'success': False, 'message': 'Serie no encontrada'}), 404
    p = t.propietario
    return jsonify({
        'success': True,
        'serie': t.serie,
        'modelo': t.modelo,
        'equipo': t.equipo,
        'estado': t.estado,
        'propietario': {
            'dni_ruc': p.dni_ruc if p else '',
            'nombre': p.nombre if p else '',
            'nombre_contacto': p.nombre_contacto if p else '',
            'contacto': (p.contacto or p.celular) if p else '',
            'email': p.email if p else '',
            'direccion': p.direccion if p else '',
            'departamento_nombre': p.departamento if p else '',
            'provincia_nombre': p.provincia if p else '',
            'distrito_nombre': p.distrito if p else ''
        }
    })


# ... (imports y funciones auxiliares como get_departamento_name_by_id)

@app.route('/tractores/nuevo-tractor', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def nuevo_tractor():
    departamentos = Departamento.query.order_by(Departamento.departamento).all()
    sucursales = Sucursal.query.order_by(Sucursal.ubicacion).all()
    form_data = request.form if request.method == 'POST' else {}

    if request.method == 'POST':
        serie = (request.form.get('serie') or '').strip()
        if serie.lower() == 'none':
            serie = ''

        motor_serie_raw = (request.form.get('motor-serie') or '').strip()
        motor_serie = None if not motor_serie_raw or motor_serie_raw.lower() == 'none' else motor_serie_raw
        ano_str = (request.form.get('ano') or '').strip()
        ano_int = int(ano_str) if ano_str.isdigit() else None
        estado_tractor = request.form.get('estado')
        propietario_dni_ruc = request.form.get('dni-ruc')
        situacion_tractor = request.form.get('situacion')
        empresa_tractor = request.form.get('empresa')
        estado_pago = request.form.get('estadoP')  # 🔹 NUEVO CAMPO: Estado de Pago
        departamento_tractor_id = request.form.get('tractor-departamento') 
        departamento_tractor_name = get_departamento_name_by_id(departamento_tractor_id)

        # Verificación de duplicidad
        error_messages = []
        if serie and Tractor.query.filter_by(serie=serie).first():
            error_messages.append(f"El código de serie del tractor '{serie}' ya está registrado.")
        # Motor serie es opcional; si viene vacío se guarda como NULL y no se valida duplicidad.
        if motor_serie and Tractor.query.filter_by(motor_serie=motor_serie).first():
            error_messages.append(f"El código de serie del motor '{motor_serie}' ya está registrado.")

        # Manejar errores
        if error_messages:
            flash("Error: " + " ".join(error_messages), 'danger')
            selected_depto_id = request.form.get('departamento')
            provincias_cargadas = Provincia.query.filter_by(idDepartamento=selected_depto_id).all() if selected_depto_id and selected_depto_id.isdigit() else []
            selected_provincia_id = request.form.get('provincia')
            distritos_cargados = Distrito.query.filter_by(idProvincia=selected_provincia_id).all() if selected_provincia_id and selected_provincia_id.isdigit() else []
            departamento_tractor_id_on_error = request.form.get('tractor-departamento')
            selected_tractor_depto_id = int(departamento_tractor_id_on_error) if departamento_tractor_id_on_error and departamento_tractor_id_on_error.isdigit() else None
            return_url_to_use = session.get('return_url', url_for('tractores'))

            return render_template('buttons/nuevo_tractor.html', 
                                   title='Nuevo Tractor', 
                                   form_data=form_data, 
                                   departamentos=departamentos,
                                   sucursales=sucursales,
                                   provincias_cargadas=provincias_cargadas,
                                   distritos_cargados=distritos_cargados,
                                   selected_depto_id=selected_depto_id,
                                   selected_provincia_id=selected_provincia_id,
                                   selected_tractor_depto_id=selected_tractor_depto_id,
                                   return_url=return_url_to_use)

        # Guardar tractor
        try:
            propietario_id = None
            gta_horas_str = request.form.get('gta-horas')
            gta_vcto_str = request.form.get('gta-vcto')
            gta_horas_int = int(gta_horas_str) if gta_horas_str and gta_horas_str.isdigit() else None
            gta_vcto_date = datetime.strptime(gta_vcto_str, '%Y-%m-%d').date() if gta_vcto_str else None
            fecha_salida_str = request.form.get('fecha_salida')
            fecha_llegada_str = request.form.get('fecha_llegada')
            fecha_salida_date = datetime.strptime(fecha_salida_str, '%Y-%m-%d').date() if fecha_salida_str else None
            fecha_llegada_date = datetime.strptime(fecha_llegada_str, '%Y-%m-%d').date() if fecha_llegada_str else None
            fecha_venta_str = request.form.get('fecha_venta')
            fecha_venta_date = datetime.strptime(fecha_venta_str, '%Y-%m-%d').date() if fecha_venta_str else None

            if estado_tractor.lower() not in ['transito', 'tránsito']:
                fecha_salida_date = None
                fecha_llegada_date = None

            if estado_tractor.lower() not in ['vendido', 'alquilado']:
                fecha_venta_date = None

            if estado_tractor and estado_tractor.lower() in ['vendido', 'alquilado']:
                departamento_id = request.form.get('departamento')
                provincia_id = request.form.get('provincia')
                distrito_id = request.form.get('distrito')
                ubigeo_names = get_ubigeo_names(departamento_id, provincia_id, distrito_id)

                # 🔹 Buscar si ya existe el propietario
                propietario_existente = Propietario.query.filter_by(dni_ruc=propietario_dni_ruc).first()

                if propietario_existente:
                    # ✅ Si ya existe, usamos su ID
                    propietario_id = propietario_existente.id
                else:
                    # 🆕 Si no existe, lo creamos
                    propietario_data = {
                        'nombre': request.form.get('nombre-propietario'),
                        'dni_ruc': propietario_dni_ruc,
                        'contacto': request.form.get('contacto'),
                        'nombre_contacto': request.form.get('nombre-contacto'),
                        'email': request.form.get('email'),
                        'departamento': ubigeo_names['departamento'],
                        'provincia': ubigeo_names['provincia'],
                        'distrito': ubigeo_names['distrito'],
                        'direccion': request.form.get('direccion'),
                    }
                    propietario_nuevo = Propietario(**propietario_data)
                    db.session.add(propietario_nuevo)
                    db.session.flush()  # genera el ID temporalmente antes del commit
                    propietario_id = propietario_nuevo.id


            sucursal_id_str = request.form.get('sucursal_id')

            tractor_data = {
                'equipo': request.form.get('equipo'),
                'ubicacionA': request.form.get('ubicacionA'),
                'marca': request.form.get('marca'),
                'modelo': request.form.get('modelo'),
                'ano': ano_int,
                'serie': serie,
                'situacion': situacion_tractor,
                'motor_marca': request.form.get('motor-marca'),
                'motor_modelo': request.form.get('motor-modelo'),
                'motor_serie': motor_serie,
                'eta': datetime.strptime(request.form.get('eta'), '%Y-%m-%d').date() if request.form.get('eta') else None,
                'gta_fab': datetime.strptime(request.form.get('gta-fab'), '%Y-%m-%d').date() if request.form.get('gta-fab') else None,
                'estado': estado_tractor,
                'sucursal_id': int(sucursal_id_str) if sucursal_id_str and sucursal_id_str.isdigit() else None,
                'propietario_id': propietario_id,
                'gta_horas': gta_horas_int,
                'gta_vcto': gta_vcto_date,
                'fecha_salida': fecha_salida_date, 
                'fecha_llegada' : fecha_llegada_date,
                'empresa': empresa_tractor,
                'departamento': departamento_tractor_name,
                'estadoP': estado_pago,  # 🔹 Guardar estado de pago
                'nro_factura': request.form.get('nro_factura'),
                'tipo_venta': request.form.get('tipo_venta'),
                'fecha_venta': fecha_venta_date,
            }

            tractor_nuevo = Tractor(**tractor_data)
            db.session.add(tractor_nuevo)
            db.session.commit()

            flash("Maquinaria registrada con éxito.", 'success')
            return redirect(url_for('nuevo_tractor')) 

        except Exception as e:
            db.session.rollback()
            flash(f"Error al guardar los datos: {e}", 'danger')
            return render_template('buttons/nuevo_tractor.html', 
                                   title='Nuevo Tractor', 
                                   form_data=request.form,
                                   departamentos=departamentos,
                                   sucursales=sucursales)

    # GET
    session['return_url'] = url_for('tractores')
    return render_template(
        'buttons/nuevo_tractor.html', 
        title='Nuevo Tractor', 
        form_data={}, 
        departamentos=departamentos, 
        sucursales=sucursales,
        return_url=session['return_url']
    )



# =================================================================
# 🗑️ RUTA: ELIMINAR TRACTOR (POST)
# =================================================================
@app.route('/tractores/eliminar/<int:tractor_id>', methods=['POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def eliminar_tractor(tractor_id):
    """Elimina un tractor si no tiene dependencias que lo impidan.
    Redirige de vuelta a la vista de la que se llamó.
    """
    tractor = Tractor.query.get_or_404(tractor_id)
    next_url = request.form.get('next') or request.referrer or url_for('tractores')
    try:
        db.session.delete(tractor)
        db.session.commit()
        flash(f"Tractor '{tractor.serie}' eliminado correctamente.", 'success')
    except IntegrityError:
        db.session.rollback()
        flash("No se puede eliminar el tractor porque está asociado a otros registros (por ejemplo, mantenimientos o deudas).", 'danger')
    except Exception as e:
        db.session.rollback()
        flash(f"Error al eliminar el tractor: {str(e)}", 'danger')
    return redirect(next_url)

# =================================================================
# RUTA: EDITAR TRACTOR (LÓGICA DE PROPIETARIO AJUSTADA + estadoP)
# =================================================================

@app.route('/tractores/<string:serie>', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def editar_tractor(serie):
    
    # ... (CÁLCULO DE RETURN_URL - Se mantiene igual) ...
    source = request.args.get('source', session.get('last_tractor_list_source', 'all'))
    page = request.args.get('page') 
    q = request.args.get('q')
    session['last_tractor_list_source'] = source
    
    # === INICIO DE CÁLCULO DE RETURN_URL ===
    if source.startswith('prop_'):
        try:
            dni_ruc = source.split('_', 1)[1] 
            return_url = url_for('propietarios.ver_tractores_propietario', 
                                 dni_ruc=dni_ruc, 
                                 page=page, 
                                 q=q)
        except IndexError:
            return_url = url_for('tractores', page=page, q=q)
    elif source == 'vendidos':
        return_url = url_for('tractores_vendidos', page=page, q=q) 
    elif source == 'alquilados':
        return_url = url_for('tractores_alquilados', page=page, q=q)
    elif source == 'stock':
        return_url = url_for('tractores_stock', page=page, q=q)
    elif source == 'transito':
        return_url = url_for('tractores_transito', page=page, q=q)
    elif source == 'listamantenimientos':
        return_url = url_for('mantenimientos.lista_mantenimientos', page=page, q=q) 
    elif source.startswith('sucursal_'):
        try:
            sucursal_id = source.split('_', 1)[1]
            return_url = url_for('sucursales.lista_tractores_sucursales', 
                                 sucursal_id=sucursal_id, 
                                 page=page, 
                                 q=q)
        except IndexError:
            return_url = url_for('sucursales.lista_sucursales') 
    else:
        return_url = url_for('tractores', page=page, q=q) 
    # === FIN DE CÁLCULO DE RETURN_URL ===
    
    tractor = Tractor.query.filter_by(serie=serie).first_or_404() 
    propietario = tractor.propietario # Puede ser None
    departamentos = Departamento.query.order_by(Departamento.departamento).all()
    sucursales = Sucursal.query.order_by(Sucursal.ubicacion).all()

    provincias_cargadas = []
    distritos_cargados = []
    selected_depto_id = None
    selected_provincia_id = None
    selected_distrito_id = None
    
    selected_tractor_depto_id = None
    if tractor.departamento:
        depto_tractor_obj = Departamento.query.filter_by(departamento=tractor.departamento).first()
        if depto_tractor_obj:
            selected_tractor_depto_id = depto_tractor_obj.idDepartamento
    
    # Función auxiliar para cargar UBIGEO
    def cargar_ubigeo_seleccionado(propietario_obj, form_data):
        depto_id = None
        prov_id = None
        dist_id = None
        
        if form_data and (form_data.get('departamento') or propietario_obj):
            depto_id_str = form_data.get('departamento') 
            prov_id_str = form_data.get('provincia')
            dist_id_str = form_data.get('distrito')
            
            depto_id = int(depto_id_str) if depto_id_str and depto_id_str.isdigit() else None
            prov_id = int(prov_id_str) if prov_id_str and prov_id_str.isdigit() else None
            dist_id = int(dist_id_str) if dist_id_str and dist_id_str.isdigit() else None
        
        if not depto_id and propietario_obj:
            depto_obj = Departamento.query.filter_by(departamento=propietario_obj.departamento).first()
            if depto_obj:
                depto_id = depto_obj.idDepartamento
                prov_obj = Provincia.query.filter_by(provincia=propietario_obj.provincia, idDepartamento=depto_id).first()
                if prov_obj:
                    prov_id = prov_obj.idProvincia
                    dist_obj = Distrito.query.filter_by(distrito=propietario_obj.distrito, idProvincia=prov_id).first()
                    if dist_obj:
                        dist_id = dist_obj.idDistrito
        
        c_provincias = []
        c_distritos = []
        
        if depto_id:
            c_provincias = Provincia.query.filter_by(idDepartamento=depto_id).all()
        if prov_id:
            c_distritos = Distrito.query.filter_by(idProvincia=prov_id).all()

        return depto_id, prov_id, dist_id, c_provincias, c_distritos
    
    selected_depto_id, selected_provincia_id, selected_distrito_id, provincias_cargadas, distritos_cargados = \
        cargar_ubigeo_seleccionado(propietario, request.form if request.method == 'POST' else {})
    
    if request.method == 'POST':
        try:
            # --- Actualización de campos del Tractor ---
            tractor.equipo = request.form.get('equipo')
            tractor.ubicacionA = request.form.get('ubicacionA')
            tractor.marca = request.form.get('marca')
            tractor.modelo = request.form.get('modelo')
            ano_str = (request.form.get('ano') or '').strip()
            tractor.ano = int(ano_str) if ano_str.isdigit() else None
            tractor.empresa = request.form.get('empresa')
            tractor.situacion = request.form.get('situacion')
            tractor.motor_marca = request.form.get('motor-marca')
            tractor.motor_modelo = request.form.get('motor-modelo')
            # Motor serie es opcional: convertir vacío a NULL y validar unicidad solo si corresponde.
            nuevo_motor_serie_raw = (request.form.get('motor-serie') or '').strip()
            nuevo_motor_serie = None if not nuevo_motor_serie_raw or nuevo_motor_serie_raw.lower() == 'none' else nuevo_motor_serie_raw
            if nuevo_motor_serie != tractor.motor_serie:
                if nuevo_motor_serie:
                    conflicto_motor = Tractor.query.filter(
                        Tractor.motor_serie == nuevo_motor_serie,
                        Tractor.id != tractor.id
                    ).first()
                    if conflicto_motor:
                        flash('La serie de motor ingresada ya existe en otro tractor. Por favor, usa una diferente.', 'warning')
                        raise ValueError('Motor serie duplicada')
                tractor.motor_serie = nuevo_motor_serie
            tractor.nro_factura = request.form.get('nro_factura')
            tractor.tipo_venta = request.form.get('tipo_venta')

            # Validación y actualización de SERIE (único)
            nueva_serie = (request.form.get('serie') or '').strip()
            if nueva_serie.lower() == 'none':
                nueva_serie = ''
            if not nueva_serie:
                raise ValueError('La serie es requerida')
            if nueva_serie != tractor.serie:
                conflicto = Tractor.query.filter(Tractor.serie == nueva_serie, Tractor.id != tractor.id).first()
                if conflicto:
                    flash('La serie ingresada ya existe en otro tractor. Por favor, usa una diferente.', 'warning')
                    raise ValueError('Serie duplicada')
                tractor.serie = nueva_serie

            eta_str = request.form.get('eta')
            gta_fab_str = request.form.get('gta-fab')
            tractor.eta = datetime.strptime(eta_str, '%Y-%m-%d').date() if eta_str else None
            tractor.gta_fab = datetime.strptime(gta_fab_str, '%Y-%m-%d').date() if gta_fab_str else None

            tractor.estado = request.form.get('estado')  # Estado principal
            tractor.estadoP = request.form.get('estadoP')  # 🔹 Nuevo estadoP editable
            sucursal_id_str = request.form.get('sucursal_id')
            tractor.sucursal_id = int(sucursal_id_str) if sucursal_id_str and sucursal_id_str.isdigit() else None

            gta_horas_str = request.form.get('gta-horas')
            gta_vcto_str = request.form.get('gta-vcto')
            tractor.gta_horas = int(gta_horas_str) if gta_horas_str and gta_horas_str.isdigit() else None
            tractor.gta_vcto = datetime.strptime(gta_vcto_str, '%Y-%m-%d').date() if gta_vcto_str else None 

            # Lógica de actualización del departamento del tractor
            departamento_tractor_id = request.form.get('tractor-departamento')
            selected_tractor_depto_id = None

            if departamento_tractor_id and departamento_tractor_id.isdigit():
                depto_obj = Departamento.query.get(int(departamento_tractor_id))
                if depto_obj:
                    tractor.departamento = depto_obj.departamento
                    selected_tractor_depto_id = depto_obj.idDepartamento
            else:
                tractor.departamento = None

            # Lógica de fechas de Tránsito
            nuevo_estado = request.form.get('estado')
            fecha_salida_str = request.form.get('fecha_salida')
            fecha_llegada_str = request.form.get('fecha_llegada')
            fecha_venta_str = request.form.get('fecha_venta')

            if nuevo_estado and nuevo_estado.lower() not in ['transito', 'tránsito']:
                tractor.fecha_salida = None
                tractor.fecha_llegada = None
            else:
                tractor.fecha_salida = datetime.strptime(fecha_salida_str, '%Y-%m-%d').date() if fecha_salida_str else None
                tractor.fecha_llegada = datetime.strptime(fecha_llegada_str, '%Y-%m-%d').date() if fecha_llegada_str else None

            # Fecha de Venta solo para Vendido/Alquilado
            if nuevo_estado and nuevo_estado.lower() in ['vendido', 'alquilado']:
                tractor.fecha_venta = datetime.strptime(fecha_venta_str, '%Y-%m-%d').date() if fecha_venta_str else None
            else:
                tractor.fecha_venta = None
            
            # ==========================================================
            # 🔑 LÓGICA CLAVE DE GESTIÓN DE PROPIETARIO
            # ==========================================================
            nuevo_estado_lower = nuevo_estado.lower()
            propietario_dni_ruc = request.form.get('dni-ruc', '').strip()
            propietario_id_a_asignar = None
            
            if nuevo_estado_lower in ['vendido', 'alquilado']:
                if propietario_dni_ruc:
                    propietario_existente = Propietario.query.filter_by(dni_ruc=propietario_dni_ruc).first()
                    
                    if propietario_existente:
                        propietario_a_actualizar = propietario_existente
                    else:
                        departamento_id = request.form.get('departamento')
                        provincia_id = request.form.get('provincia')
                        distrito_id = request.form.get('distrito')
                        ubigeo_names = get_ubigeo_names(departamento_id, provincia_id, distrito_id)
                        
                        propietario_data = {
                            'nombre': request.form.get('nombre-propietario'),
                            'dni_ruc': propietario_dni_ruc,
                            'contacto': request.form.get('contacto'),
                            'nombre_contacto': request.form.get('nombre-contacto'),
                            'departamento': ubigeo_names['departamento'],
                            'provincia': ubigeo_names['provincia'],
                            'distrito': ubigeo_names['distrito'],
                            'direccion': request.form.get('direccion'),
                        }
                        
                        propietario_nuevo = Propietario(**propietario_data)
                        db.session.add(propietario_nuevo)
                        db.session.flush()
                        propietario_a_actualizar = propietario_nuevo

                    propietario_id_a_asignar = propietario_a_actualizar.id
                    propietario_a_actualizar.nombre = request.form.get('nombre-propietario')
                    propietario_a_actualizar.contacto = request.form.get('contacto')
                    propietario_a_actualizar.nombre_contacto = request.form.get('nombre-contacto')
                    propietario_a_actualizar.email = request.form.get('email')
                    propietario_a_actualizar.direccion = request.form.get('direccion')
                    
                    depto_id_post = request.form.get('departamento')
                    prov_id_post = request.form.get('provincia')
                    dist_id_post = request.form.get('distrito')
                    
                    if depto_id_post and prov_id_post and dist_id_post:
                        ubigeo_names_post = get_ubigeo_names(depto_id_post, prov_id_post, dist_id_post)
                        propietario_a_actualizar.departamento = ubigeo_names_post['departamento']
                        propietario_a_actualizar.provincia = ubigeo_names_post['provincia']
                        propietario_a_actualizar.distrito = ubigeo_names_post['distrito']
                        
                else:
                    propietario_id_a_asignar = None
                    
            elif nuevo_estado_lower in ['transito', 'tránsito', 'stock']:
                propietario_id_a_asignar = None
                
            else:
                propietario_id_a_asignar = tractor.propietario_id
            
            tractor.propietario_id = propietario_id_a_asignar
            
            db.session.commit()
            flash('Maquinaria actualizada con éxito.', 'success')

            return redirect(url_for('editar_tractor', 
                                    serie=tractor.serie, 
                                    source=source,
                                    page=page,
                                    q=q))

        except Exception as e:
            db.session.rollback()
            flash(f"Error al actualizar los datos: {e}", 'danger')
            
            selected_depto_id, selected_provincia_id, selected_distrito_id, provincias_cargadas, distritos_cargados = \
                cargar_ubigeo_seleccionado(tractor.propietario, request.form) 

            initial_form_data = {
                'equipo': request.form.get('equipo'),
                'ubicacionA': request.form.get('ubicacionA'),
                'marca': request.form.get('marca'),
                'modelo': request.form.get('modelo'),
                'ano': request.form.get('ano'),
                'empresa': request.form.get('empresa'),
                'serie': request.form.get('serie'),
                'motor_serie': request.form.get('motor-serie'),
                'estado': request.form.get('estado'),
                'estadoP': request.form.get('estadoP'),  # 🔹 fallback POST
                'situacion': request.form.get('situacion'),
                'sucursal_id': request.form.get('sucursal_id'),
                'gta-horas': request.form.get('gta-horas'),
                'gta-vcto': request.form.get('gta-vcto'),
                'eta': request.form.get('eta'),
                'gta-fab': request.form.get('gta-fab'),
                'fecha_salida': request.form.get('fecha_salida'),
                'fecha_llegada': request.form.get('fecha_llegada'),
                'fecha_venta': request.form.get('fecha_venta'),
                'dni-ruc': request.form.get('dni-ruc'),
                'nombre-propietario': request.form.get('nombre-propietario'),
                'contacto': request.form.get('contacto'),
                'nombre_contacto': request.form.get('nombre-contacto'),
                'direccion': request.form.get('direccion'),
            }

    elif request.method == 'GET':
        initial_form_data = {
            'equipo': tractor.equipo,
            'ubicacionA': tractor.ubicacionA,
            'marca': tractor.marca,
            'modelo': tractor.modelo,
            'ano': tractor.ano,
            'empresa': tractor.empresa,
            'serie': tractor.serie, 
            'motor_serie': tractor.motor_serie,
            'estado': tractor.estado,
            'estadoP': tractor.estadoP,  # 🔹 precarga GET
            'situacion': tractor.situacion,
            'sucursal_id': tractor.sucursal_id,
            'gta-horas': tractor.gta_horas,
            'eta': tractor.eta.isoformat() if tractor.eta else '',
            'gta-fab': tractor.gta_fab.isoformat() if tractor.gta_fab else '',
            'gta-vcto': tractor.gta_vcto.isoformat() if tractor.gta_vcto else '',
            'fecha_salida': tractor.fecha_salida.isoformat() if tractor.fecha_salida else '',
            'fecha_llegada': tractor.fecha_llegada.isoformat() if tractor.fecha_llegada else '',
            'fecha_venta': tractor.fecha_venta.isoformat() if tractor.fecha_venta else '',
            'dni-ruc': propietario.dni_ruc if propietario else '',
            'nombre-propietario': propietario.nombre if propietario else '',
            'contacto': propietario.contacto if propietario else '',
            'nombre_contacto': propietario.nombre_contacto if propietario else '',
            'direccion': propietario.direccion if propietario else '',
        }
    
    return render_template(
        'buttons/nuevo_tractor.html',
        title='Editar Tractor', 
        tractor=tractor, 
        propietario=propietario,
        form_data=initial_form_data, 
        departamentos=departamentos,
        sucursales=sucursales,
        provincias_cargadas=provincias_cargadas,
        distritos_cargados=distritos_cargados,
        selected_depto_id=selected_depto_id,
        selected_provincia_id=selected_provincia_id,
        selected_distrito_id=selected_distrito_id,
        return_url=return_url, 
        selected_tractor_depto_id=selected_tractor_depto_id
    )
