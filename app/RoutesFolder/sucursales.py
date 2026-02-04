from flask import Blueprint, render_template, request, redirect, url_for, flash
from app import db  # Importa la instancia de SQLAlchemy
from app.models import Sucursal, Tractor  # Asegúrate de que Tractor esté importado si lo vas a usar
from app.security import role_required, ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_MECANICO  # Añadimos ROLE_MECANICO para esta ruta
from flask_login import login_user, logout_user, current_user, login_required
from sqlalchemy import or_
import pandas as pd
from io import BytesIO
from flask import make_response

# Define el Blueprint. El prefijo ('/tractores/sucursales') define la ruta base.
# Nota: La ruta base será '/sucursales' si lo llamas 'sucursales_bp', y luego
# la ruta específica será @sucursales_bp.route('/')
# Para mantener la estructura '/tractores/sucursales' como la querías, 
# la definiremos al registrar el Blueprint en app.py.

sucursales_bp = Blueprint('sucursales', __name__, template_folder='../templates/insides')

# =================================================================
# RUTA: LISTA DE SUCURSALES
# =================================================================

@sucursales_bp.route('/', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def lista_sucursales():
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '').strip()
    per_page = 10

    query = Sucursal.query

    if search_query:
        search_pattern = f"%{search_query.lower()}%"
        query = query.filter(
            or_(
                db.func.lower(Sucursal.id.cast(db.String)).like(search_pattern),
                db.func.lower(Sucursal.ubicacion).like(search_pattern),
            )
        )

    sucursales_list = query.order_by(Sucursal.id.desc()).paginate(page=page, per_page=per_page, error_out=False)

    return render_template(
        'tractores_sucursales.html',
        title='Sucursales',
        sucursales=sucursales_list,
        search_query=search_query
    )

# =================================================================
# RUTA: LISTA DE TRACTORES POR SUCURSAL (NUEVA)
# =================================================================

@sucursales_bp.route('/tractores/<int:sucursal_id>', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR, ROLE_MECANICO)
def lista_tractores_sucursales(sucursal_id):
    sucursal = Sucursal.query.get_or_404(sucursal_id)

    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '').strip()
    per_page = 10

    query = Tractor.query.filter_by(sucursal_id=sucursal_id)

    if search_query:
        search_pattern = f"%{search_query.lower()}%"
        query = query.filter(
            or_(
                db.func.lower(Tractor.serie).like(search_pattern),
                db.func.lower(Tractor.modelo).like(search_pattern),
            )
        )

    tractores_list = query.order_by(Tractor.id.desc()).paginate(page=page, per_page=per_page, error_out=False)

    return render_template(
        'lista_tractores_sucursales.html',
        title=f'Tractores en {sucursal.ubicacion}',
        sucursal=sucursal,
        tractores=tractores_list,
        search_query=search_query
    )

# =================================================================
# RUTA: NUEVA SUCURSAL
# =================================================================

@sucursales_bp.route('/nueva', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def nueva_sucursal():
    form_data = {}

    if request.method == 'POST':
        form_data = request.form
        ubicacion_nombre = form_data.get('ubicacion', '').strip()
        nombre_contacto = form_data.get('nombre_contacto', '').strip()
        telefono = form_data.get('telefono', '').strip()

        if not ubicacion_nombre:
            flash('El nombre de la ubicación no puede estar vacío.', 'danger')
            return render_template('buttons/nueva_sucursal.html', title='Nueva Sucursal', form_data=form_data)

        if Sucursal.query.filter(db.func.lower(Sucursal.ubicacion) == ubicacion_nombre.lower()).first():
            flash(f"La sucursal '{ubicacion_nombre}' ya existe.", 'danger')
            return render_template('buttons/nueva_sucursal.html', title='Nueva Sucursal', form_data=form_data)

        try:
            nueva = Sucursal(
                ubicacion=ubicacion_nombre,
                nombre_contacto=nombre_contacto if nombre_contacto else None,
                telefono=telefono if telefono else None
            )
            db.session.add(nueva)
            db.session.commit()
            flash(f"Sucursal '{ubicacion_nombre}' creada exitosamente.", 'success')
            return redirect(url_for('sucursales.nueva_sucursal'))
        except Exception as e:
            db.session.rollback()
            flash(f"Error al guardar: {e}", 'danger')
            return render_template('buttons/nueva_sucursal.html', title='Nueva Sucursal', form_data=form_data)

    return render_template('buttons/nueva_sucursal.html', title='Nueva Sucursal', form_data=form_data)

# =================================================================
# RUTA: EDITAR SUCURSAL
# =================================================================

@sucursales_bp.route('/<int:sucursal_id>', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def editar_sucursal(sucursal_id):
    sucursal = Sucursal.query.get_or_404(sucursal_id)
    form_data = {}

    if request.method == 'POST':
        form_data = request.form
        nueva_ubicacion = form_data.get('ubicacion', '').strip()
        nuevo_nombre_contacto = form_data.get('nombre_contacto', '').strip()
        nuevo_telefono = form_data.get('telefono', '').strip()

        if not nueva_ubicacion:
            flash('El nombre de la ubicación no puede estar vacío.', 'danger')
            return render_template('buttons/editar_sucursal.html', title='Editar Sucursal', sucursal=sucursal, form_data=form_data)

        if Sucursal.query.filter(
            db.func.lower(Sucursal.ubicacion) == nueva_ubicacion.lower(),
            Sucursal.id != sucursal.id
        ).first():
            flash(f"La sucursal '{nueva_ubicacion}' ya existe.", 'danger')
            return render_template('buttons/editar_sucursal.html', title='Editar Sucursal', sucursal=sucursal, form_data=form_data)

        try:
            sucursal.ubicacion = nueva_ubicacion
            sucursal.nombre_contacto = nuevo_nombre_contacto if nuevo_nombre_contacto else None
            sucursal.telefono = nuevo_telefono if nuevo_telefono else None
            db.session.commit()
            flash(f"Sucursal actualizada exitosamente.", 'success')
            return redirect(url_for('sucursales.editar_sucursal', sucursal_id=sucursal.id))
        except Exception as e:
            db.session.rollback()
            flash(f"Error al actualizar: {e}", 'danger')
            return render_template('buttons/editar_sucursal.html', title='Editar Sucursal', sucursal=sucursal, form_data=form_data)

    return render_template('buttons/editar_sucursal.html', title='Editar Sucursal', sucursal=sucursal, form_data=form_data)

# =================================================================
# Exportar Excel Sucursales
# =================================================================

@sucursales_bp.route('/exportar_excel/<int:sucursal_id>', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def exportar_sucursales_excel(sucursal_id):
    sucursal = Sucursal.query.get_or_404(sucursal_id)
    # Obtener filtro de búsqueda (si existe) — se usará para filtrar los tractores a exportar
    search_query = request.args.get('q', '', type=str).strip()

    # Query base: solo tractores de la sucursal seleccionada (hacemos join para permitir búsquedas por ubicación)
    tractores_query = db.session.query(Tractor).outerjoin(Sucursal).filter(Tractor.sucursal_id == sucursal_id)

    # Aplicar filtro de búsqueda si viene en la query string
    if search_query:
        search_like = f"%{search_query}%"
        tractores_query = tractores_query.filter(
            or_(
                Tractor.serie.ilike(search_like),
                Tractor.modelo.ilike(search_like),
                Tractor.estado.ilike(search_like),
                db.func.cast(Tractor.ano, db.String).ilike(search_like),
                Sucursal.ubicacion.ilike(search_like)
            )
        )

    # Traer todos los resultados (sin paginación)
    tractores_data = tractores_query.order_by(Tractor.id.desc()).all()

    # Preparar datos para el Excel (usamos getattr con valores por defecto para evitar AttributeError si faltan campos)
    DATE_FORMAT = '%Y-%m-%d'
    DATETIME_FORMAT = '%Y-%m-%d %H:%M:%S'

    data_for_excel = []
    for t in tractores_data:
        data_for_excel.append({
            'ID': getattr(t, 'id', ''),
            'Serie': getattr(t, 'serie', '') or '-',
            'Modelo': getattr(t, 'modelo', '') or '-',
            'Estado': getattr(t, 'estado', '') or '-',
            'Año': getattr(t, 'ano', '') or '',
            'Sucursal': getattr(t, 'sucursal').ubicacion if getattr(t, 'sucursal', None) else sucursal.ubicacion,
            # Campos opcionales (si existen en tu modelo, se incluirán; si no, se deja '-')
            'Equipo': getattr(t, 'equipo', '-') or '-',
            'Marca': getattr(t, 'marca', '-') or '-',
            'Empresa': getattr(t, 'empresa', '-') or '-',
            'Ubicación Actual': getattr(t, 'ubicacionA', '-') or '-',
            'Propietario ID': getattr(t, 'propietario_id', '') or '-',
            # Fechas (si existen)
            'Fecha Creación': getattr(t, 'fecha_creacion').strftime(DATETIME_FORMAT) if getattr(t, 'fecha_creacion', None) else '-',
            'Fecha Salida': getattr(t, 'fecha_salida').strftime(DATE_FORMAT) if getattr(t, 'fecha_salida', None) else '-',
            'Fecha Llegada': getattr(t, 'fecha_llegada').strftime(DATE_FORMAT) if getattr(t, 'fecha_llegada', None) else '-',
        })

    # Crear DataFrame
    df = pd.DataFrame(data_for_excel)

    # Escribir el Excel en memoria (intentar xlsxwriter, fallback a openpyxl)
    output = BytesIO()
    try:
        writer = pd.ExcelWriter(output, engine='xlsxwriter')
    except Exception:
        writer = pd.ExcelWriter(output, engine='openpyxl')

    df.to_excel(writer, index=False, sheet_name='Tractores')
    writer.close()
    output.seek(0)

    # Construir nombre de archivo seguro
    safe_location = ''.join(c for c in sucursal.ubicacion if c.isalnum() or c.isspace()).strip().replace(' ', '_')
    safe_query = ''.join(c for c in search_query if c.isalnum() or c == ' ').strip().replace(' ', '_')
    timestamp = pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')
    if safe_query:
        filename = f"tractores_{safe_location}_filtrados_{safe_query}_{timestamp}.xlsx"
    else:
        filename = f"tractores_{safe_location}_{timestamp}.xlsx"

    # Preparar y devolver la respuesta con el archivo
    response = make_response(output.getvalue())
    response.headers['Content-Disposition'] = f'attachment; filename={filename}'
    response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    return response


# =================================================================
# Exportar Excel: TODAS LAS SUCURSALES
# =================================================================
@sucursales_bp.route('/exportar_todas_sucursales', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def exportar_todas_sucursales_excel():
    """Exporta todas las sucursales a Excel. Si se pasa `q` en la query string,
    se filtra por ID o ubicación."""
    search_query = request.args.get('q', '', type=str).strip()

    query = Sucursal.query
    if search_query:
        search_like = f"%{search_query}%"
        query = query.filter(
            or_(
                db.func.cast(Sucursal.id, db.String).ilike(search_like),
                Sucursal.ubicacion.ilike(search_like)
            )
        )

    sucursales_list = query.order_by(Sucursal.id.desc()).all()

    data_for_excel = []
    for s in sucursales_list:
        data_for_excel.append({
            'Ubicación': getattr(s, 'ubicacion', '') or '-',
        })

    df = pd.DataFrame(data_for_excel)

    # Escribir Excel en memoria
    output = BytesIO()
    try:
        writer = pd.ExcelWriter(output, engine='xlsxwriter')
    except Exception:
        writer = pd.ExcelWriter(output, engine='openpyxl')

    df.to_excel(writer, index=False, sheet_name='Sucursales')
    writer.close()
    output.seek(0)

    # Nombre de archivo
    safe_query = ''.join(c for c in search_query if c.isalnum() or c.isspace()).strip().replace(' ', '_')
    timestamp = pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')
    if safe_query:
        filename = f"sucursales_filtradas_{safe_query}_{timestamp}.xlsx"
    else:
        filename = f"sucursales_{timestamp}.xlsx"

    response = make_response(output.getvalue())
    response.headers['Content-Disposition'] = f'attachment; filename={filename}'
    response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    return response
    