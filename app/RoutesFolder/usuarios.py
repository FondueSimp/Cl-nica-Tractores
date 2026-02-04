from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required
from sqlalchemy.orm import joinedload
from sqlalchemy import or_ 
from app import db 
from app.models import Usuario, Rol 
from app.security import role_required, ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR
from flask_bcrypt import Bcrypt
from app import app

bcrypt = Bcrypt(app)
from sqlalchemy.exc import IntegrityError
# Crea el Blueprint
usuarios_bp = Blueprint('usuarios', __name__, template_folder='templates')
ELEMENTOS_POR_PAGINA = 10 

# =================================================================
# RUTA: LISTA DE USUARIOS Y ROLES (CON BÚSQUEDA Y PAGINACIÓN)
# =================================================================
@usuarios_bp.route('/', methods=['GET'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def lista_usuarios():
    # Parámetros de Paginación y Búsqueda
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '', type=str)

    # Consulta base con precarga del rol
    query = Usuario.query.options(joinedload(Usuario.rol))
    
    # Aplicar filtro de búsqueda si existe
    if search_query:
        # La búsqueda se realiza en nombre_usuario y nombre_persona
        search_like = f"%{search_query}%"
        query = query.filter(or_(
            Usuario.nombre_usuario.ilike(search_like),
            Usuario.nombre_persona.ilike(search_like),
            Usuario.rol.has(Rol.nombre.ilike(search_like)) 
        ))

    # Realizar la paginación
    usuarios_paginados = query.order_by(Usuario.fecha_creacion.desc()).paginate(
        page=page, 
        per_page=ELEMENTOS_POR_PAGINA, 
        error_out=False
    )
    
    return render_template(
        'insides/usuarios.html',
        title='Gestión de Usuarios',
        usuarios=usuarios_paginados, 
        search_query=search_query
    )

# =================================================================
# RUTA: AGREGAR NUEVO USUARIO (GET/POST)
# =================================================================
@usuarios_bp.route('/nuevo', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR)
def nuevo_usuario():
    # Obtener todos los roles disponibles para el select
    roles = Rol.query.all()
    
    # Inicializar form_data para GET o POST con error
    form_data = {}
    
    if request.method == 'POST':
        # 1. Recoger datos
        nombre_persona = request.form.get('nombre_persona')
        nombre_usuario = request.form.get('nombre_usuario')
        contraseña = request.form.get('contraseña')
        rol_id = request.form.get('rol_id') 
        
        # 2. Rellenar form_data con datos del POST (útil si hay error de validación)
        form_data = request.form.to_dict()

        # 3. Validaciones básicas
        if not nombre_persona or not nombre_usuario or not contraseña or not rol_id:
            flash("Faltan campos obligatorios: Nombre, Usuario, Contraseña o Rol.", 'danger')
            return render_template('buttons/nuevo_usuario.html', title='Nuevo Usuario', roles=roles, form_data=form_data)

        # 4. Verificar si el nombre de usuario ya existe
        if Usuario.query.filter_by(nombre_usuario=nombre_usuario).first():
            flash(f"El usuario '{nombre_usuario}' ya está registrado.", 'danger')
            return render_template('buttons/nuevo_usuario.html', title='Nuevo Usuario', roles=roles, form_data=form_data)
        
        try:
            # 5. Hashear la contraseña
            contraseña_hash = bcrypt.generate_password_hash(contraseña).decode('utf-8')

            # 6. Crear el nuevo objeto Usuario
            nuevo_usuario = Usuario(
                nombre_persona=nombre_persona,
                nombre_usuario=nombre_usuario,
                contraseña_hash=contraseña_hash,
                rol_id=int(rol_id)
            )
            
            # 7. Guardar en la base de datos
            db.session.add(nuevo_usuario)
            db.session.commit()
            
            flash(f"Usuario '{nombre_usuario}' (Registro: {nombre_persona}) creado y asignado exitosamente.", 'success')
            
            # Redirigir a una nueva página de nuevo usuario para limpiar completamente el formulario
            return redirect(url_for('usuarios.nuevo_usuario'))
            
        except IntegrityError:
            db.session.rollback()
            flash("Error de integridad de datos (puede que el nombre de usuario esté duplicado o el rol_id no exista).", 'danger')
        except Exception as e:
            db.session.rollback()
            flash(f"Ocurrió un error inesperado al guardar el usuario: {str(e)}", 'danger')

        # Si hubo un error (excepción o validación), volvemos a renderizar con los datos ingresados
        return render_template(
            'buttons/nuevo_usuario.html', 
            title='Nuevo Usuario', 
            roles=roles, 
            form_data=form_data
        )

    # Lógica GET: Mostrar formulario vacío
    # Asegurar que form_data esté completamente vacío para un nuevo usuario
    form_data = {}
    return render_template(
        'buttons/nuevo_usuario.html',
        title='Nuevo Usuario',
        roles=roles,
        form_data=form_data
    )

# =================================================================
# RUTA: EDITAR USUARIO (GET/POST)
# =================================================================
@usuarios_bp.route('/editar/<int:user_id>', methods=['GET', 'POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR) 
def editar_usuario(user_id):
    # 1. Obtener usuario o 404
    usuario = Usuario.query.get_or_404(user_id)
    roles = Rol.query.all()
    form_data = {} # Inicializar form_data

    if request.method == 'GET':
        # Cargar los datos del usuario en el diccionario form_data para precargar el formulario
        form_data = {
            'nombre_persona': usuario.nombre_persona,
            'nombre_usuario': usuario.nombre_usuario,
            'rol_id': str(usuario.rol_id)
        }
        
    elif request.method == 'POST':
        # 2. Recoger datos
        nombre_persona = request.form.get('nombre_persona')
        nombre_usuario = request.form.get('nombre_usuario')
        contraseña = request.form.get('contraseña') # Opcional en edición
        rol_id = request.form.get('rol_id')
        
        form_data = request.form.to_dict()

        # 3. Validaciones básicas
        if not nombre_persona or not nombre_usuario or not rol_id:
            flash("Faltan campos obligatorios: Nombre, Usuario o Rol.", 'danger')
            return render_template('buttons/nuevo_usuario.html', title='Editar Usuario', roles=roles, form_data=form_data)

        # 4. Verificar si el nombre de usuario ya existe (excluyendo el usuario actual)
        usuario_existente = Usuario.query.filter(
            Usuario.nombre_usuario == nombre_usuario,
            Usuario.id != user_id
        ).first()
        
        if usuario_existente:
            flash(f"El usuario '{nombre_usuario}' ya está registrado por otro usuario.", 'danger')
            return render_template('buttons/nuevo_usuario.html', title='Editar Usuario', roles=roles, form_data=form_data)
        
        try:
            # 5. Actualizar los datos del usuario
            usuario.nombre_persona = nombre_persona
            usuario.nombre_usuario = nombre_usuario
            usuario.rol_id = int(rol_id)
            
            # 6. Actualizar la contraseña SOLO si se proporciona una nueva
            if contraseña:
                usuario.contraseña_hash = bcrypt.generate_password_hash(contraseña).decode('utf-8')

            # 7. Guardar en la base de datos
            db.session.commit()
            
            flash(f"Usuario '{usuario.nombre_usuario}' actualizado exitosamente.", 'success')
            
            # Re-poblar form_data del objeto usuario recién guardado para mantener los valores
            form_data = {
                'nombre_persona': usuario.nombre_persona,
                'nombre_usuario': usuario.nombre_usuario,
                'rol_id': str(usuario.rol_id)
            }
            return render_template(
                'buttons/nuevo_usuario.html', 
                title='Editar Usuario', 
                roles=roles, 
                form_data=form_data,
                usuario_editando=usuario 
            )
            
        except Exception as e:
            db.session.rollback()
            flash(f"Ocurrió un error inesperado al actualizar el usuario: {str(e)}", 'danger')

    # Renderizar la plantilla (para GET o POST con error)
    return render_template(
        'buttons/nuevo_usuario.html', 
        title='Editar Usuario', 
        roles=roles, 
        form_data=form_data,
        usuario_editando=usuario 
    )

# =================================================================
# RUTA: ELIMINAR USUARIO (POST) - Muestra flash y redirige
# =================================================================
@usuarios_bp.route('/eliminar/<int:user_id>', methods=['POST'])
@login_required
@role_required(ROLE_ADMIN, ROLE_GERENTE, ROLE_ASESOR) 
def eliminar_usuario(user_id):
    # 1. Obtener el usuario
    usuario = Usuario.query.get_or_404(user_id)
    nombre_usuario = usuario.nombre_usuario
    
    # IMPORTANTE: Prevenir que el usuario logueado se borre a sí mismo
    # from flask_login import current_user
    # if usuario.id == current_user.id:
    #     flash("No puedes eliminar tu propia cuenta mientras estás logueado.", 'danger')
    #     return redirect(url_for('usuarios.lista_usuarios'))

    try:
        # 2. Eliminar de la base de datos
        db.session.delete(usuario)
        db.session.commit()
        
        # 💥 MENSAJE DE ÉXITO ANTES DE LA REDIRECCIÓN
        flash(f"El usuario '{nombre_usuario}' ha sido eliminado exitosamente.", 'success')
        
    except IntegrityError:
        db.session.rollback()
        # Esto ocurre si el usuario está en uso (ej. asignado a un servicio u OT)
        flash(f"No se pudo eliminar el usuario '{nombre_usuario}' porque está asociado a otros registros del sistema.", 'danger')
    except Exception as e:
        db.session.rollback()
        flash(f"Ocurrió un error inesperado al intentar eliminar el usuario: {str(e)}", 'danger')

    # 3. Redirigir siempre a la lista de usuarios para que se recargue la tabla
    return redirect(url_for('usuarios.lista_usuarios'))
