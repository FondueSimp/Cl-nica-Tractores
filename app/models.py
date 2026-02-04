from app import db
from flask_login import UserMixin
from datetime import datetime, timezone, timedelta
# ================================================================
# Modelos de Contratos y Detalle de Contrato
# ================================================================

class Contrato(db.Model):
    __tablename__ = 'contratos'

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), unique=True, nullable=False)
    moneda = db.Column(db.String(10), nullable=False, default='PEN')
    asesor_comercial = db.Column(db.String(100), nullable=True)
    empresa = db.Column(db.String(50), nullable=True)
    propietario_id = db.Column(db.Integer, db.ForeignKey('propietario.id'), nullable=False)
    total_deuda = db.Column(db.Numeric(12,2), nullable=False)
    adelantado = db.Column(db.Numeric(12,2), default=0)
    monto_final = db.Column(db.Numeric(12,2), nullable=False)
    interes = db.Column(db.Numeric(12,2), default=0)
    monto_total_pagar = db.Column(db.Numeric(12,2), nullable=False)
    fecha_creacion = db.Column(db.DateTime, default=datetime.utcnow)

    propietario = db.relationship('Propietario', backref=db.backref('contratos', lazy=True))
    detalles = db.relationship('ContratoDetalle', backref='contrato', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Contrato {self.id} Propietario:{self.propietario_id}>'

    @staticmethod
    def generar_codigo_lp(contrato_id: int, fecha_creacion=None) -> str:
        """Genera código automático estilo LPYYNN (ej. LP2501, LP25116).

        - YY: año (2 dígitos)
        - NN: correlativo basado en el id (mínimo 2 dígitos)
        """
        try:
            fecha = fecha_creacion or datetime.utcnow()
            yy = fecha.strftime('%y')
        except Exception:
            yy = datetime.utcnow().strftime('%y')
        return f"LP{yy}{int(contrato_id):02d}"

    @property
    def deudas_vigentes(self):
        """Deudas del contrato excluyendo las marcadas como 'Refinanciado'."""
        if not hasattr(self, 'deudas') or not self.deudas:
            return []
        return [d for d in self.deudas if d.estado_deuda != 'Refinanciado']

    @property
    def total_saldo_pen(self):
        return float(sum((d.saldo_pendiente for d in self.deudas_vigentes if d.moneda == 'PEN' and d.saldo_pendiente > 0), 0))

    @property
    def total_saldo_usd(self):
        return float(sum((d.saldo_pendiente for d in self.deudas_vigentes if d.moneda == 'USD' and d.saldo_pendiente > 0), 0))

    @property
    def esta_completamente_pagado(self):
        """Contrato pagado si todas las deudas vigentes están canceladas (saldo <= 0)."""
        dv = self.deudas_vigentes
        if not dv:
            return False
        return all(float(d.saldo_pendiente) <= 0.01 for d in dv)

    @property
    def estado_pago(self):
        """Devuelve 'Pagado', 'En Progreso' o 'Pendiente' según el avance de pagos de sus deudas."""
        if self.esta_completamente_pagado:
            return 'Pagado'
        dv = self.deudas_vigentes
        if not dv:
            return 'Pendiente'
        if any(d.total_pagado > 0 for d in dv):
            return 'En Progreso'
        return 'Pendiente'

class ContratoDetalle(db.Model):
    __tablename__ = 'contrato_detalle'

    id = db.Column(db.Integer, primary_key=True)
    contrato_id = db.Column(db.Integer, db.ForeignKey('contratos.id'), nullable=False)
    tractor_id = db.Column(db.Integer, db.ForeignKey('tractor.id'), nullable=False)
    monto = db.Column(db.Numeric(12,2), nullable=False)
    moneda = db.Column(db.String(10), nullable=False, default='PEN')

    tractor = db.relationship('Tractor')

    def __repr__(self):
        return f'<ContratoDetalle {self.id} Tractor:{self.tractor_id}>'
from app import db
from flask_login import UserMixin
from datetime import datetime, timezone, timedelta
# from sqlalchemy import Date # Se elimina la importación ya que db.Column(db.Date) es suficiente

# =================================================================
# Modelos de Usuarios y Roles
# =================================================================

# Modelo para la tabla de roles
class Rol(db.Model):
    __tablename__ = 'rol'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(20), unique=True, nullable=False)
        # Para facilitar la gestión de permisos, puedes definir constantes aquí
    COBRANZA = 'cobranza'

    # Relación uno a muchos con la tabla de usuario
    usuarios = db.relationship('Usuario', backref='rol', lazy=True)

    def __repr__(self):
        return f'<Rol {self.nombre}>'

# Modelo para la tabla de usuarios
class Usuario(UserMixin, db.Model):
    __tablename__ = 'usuario'

    id = db.Column(db.Integer, primary_key=True)
    nombre_usuario = db.Column(db.String(64), index=True, unique=True, nullable=False)
    nombre_persona = db.Column(db.String(100), nullable=True)
    # Columna real con ñ: aseguramos UTF-8 y nombre correcto
    contraseña_hash = db.Column('contraseña_hash', db.String(255), nullable=True)
    fecha_creacion = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone(timedelta(hours=-5)))
    )

    # Clave foránea que enlaza con la tabla de rol
    rol_id = db.Column(db.Integer, db.ForeignKey('rol.id'), nullable=False)

    def __repr__(self):
        return f'<Usuario {self.nombre_usuario}>'

    # Método para verificar si el usuario tiene un rol específico
    def has_role(self, role_name):
        # Asume que 'rol' es el backref definido en Rol
        return self.rol.nombre == role_name

# =================================================================
# Modelos de Propietarios y Tractores
# =================================================================

# Modelo para la tabla de propietarios
class Propietario(db.Model):
    __tablename__ = 'propietario'

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(255), nullable=True)
    nombre_contacto = db.Column(db.String(255), nullable=True)
    # El dni_ruc sigue con unique=True (para evitar duplicados en la tabla propietario)
    dni_ruc = db.Column(db.String(20), unique=True, nullable=True) 
    contacto = db.Column(db.String(50), nullable=True)
    celular = db.Column(db.String(20), nullable=True)
    departamento = db.Column(db.String(50), nullable=True)
    provincia = db.Column(db.String(50), nullable=True)
    distrito = db.Column(db.String(50), nullable=True)
    direccion = db.Column(db.String(200), nullable=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    email = db.Column(db.String(255), nullable=True)
    
    # Relación uno-a-muchos: Un propietario puede tener muchos tractores.
    tractores = db.relationship('Tractor', backref='propietario', lazy=True)

    def __repr__(self):
        return f'<Propietario {self.nombre}>'
    
# Modelo para la tabla de Sucursales
class Sucursal(db.Model):
    __tablename__ = 'Sucursales' # Nombre real de la tabla en tu DB

    id = db.Column(db.Integer, primary_key=True) 
    ubicacion = db.Column(db.String(255), unique=True, nullable=False)
    nombre_contacto= db.Column(db.String(255), nullable=True)
    telefono = db.Column(db.String(20), nullable=True)

    # Relación backref a 'tractores' está en el modelo Tractor.
    def __repr__(self):
        return f'<Sucursal {self.ubicacion}>'

# Modelo para la tabla de tractores
class Tractor(db.Model):
    __tablename__ = 'tractor'

    id = db.Column(db.Integer, primary_key=True)
    equipo = db.Column(db.String(100), nullable=True)
    marca = db.Column(db.String(50), nullable=False)
    modelo = db.Column(db.String(50), nullable=False)
    ano = db.Column(db.Integer, nullable=True)
    serie = db.Column(db.String(50), nullable=False)
    situacion = db.Column(db.String(50), nullable=True)
    motor_marca = db.Column(db.String(50), nullable=True)
    motor_modelo = db.Column(db.String(50), nullable=True)
    motor_serie = db.Column(db.String(50), nullable=True)
    eta = db.Column(db.Date, nullable=True)
    gta_fab = db.Column(db.Date, nullable=True)
    estado = db.Column(db.String(50), nullable=False)
    estadoP = db.Column(db.String(30), nullable=True)
    ubicacionA = db.Column(db.String(255), nullable=True)
    gta_horas = db.Column(db.Integer, nullable=True)
    gta_vcto = db.Column(db.Date, nullable=True)
    empresa = db.Column(db.String(100), nullable=True)
    departamento = db.Column(db.String(100), nullable=True)
    nro_factura = db.Column(db.String(50), nullable=True)  # Nuevo campo
    tipo_venta = db.Column(db.String(50), nullable=True)   # Nuevo campo
    fecha_creacion = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone(timedelta(hours=-5)))
    )
    
    # ⭐ CAMPOS DE FECHA DE SALIDA Y LLEGADA
    fecha_salida = db.Column(db.Date, nullable=True) 
    fecha_llegada = db.Column(db.Date, nullable=True) 
    fecha_venta = db.Column(db.Date, nullable=True)
    
    # Claves foráneas
    sucursal_id = db.Column(db.Integer, db.ForeignKey('Sucursales.id'), nullable=True)
    propietario_id = db.Column(db.Integer, db.ForeignKey('propietario.id'), nullable=True)
    
    # Relaciones para acceder a objetos relacionados
    sucursal = db.relationship('Sucursal', backref='tractores') 
    
    def __repr__(self):
        return f'<Tractor {self.marca} {self.modelo} - {self.serie}>'

# =================================================================
# Modelos de Ubigeo
# =================================================================

# Nuevo Modelo para la tabla de departamentos
class Departamento(db.Model):
    __tablename__ = 'departamentos'

    idDepartamento = db.Column(db.Integer, primary_key=True)
    departamento = db.Column(db.String(50), nullable=False)
    # Asumo que existe una tabla 'pais'
    idPais = db.Column(db.Integer, db.ForeignKey('pais.idPais'), nullable=False)

    # Relación uno a muchos con la tabla de provincia
    provincias = db.relationship('Provincia', backref='departamento_rel', lazy='dynamic')

    def __repr__(self):
        return f'<Departamento {self.departamento}>'
    
    def to_dict(self):
        return {
            'id': self.idDepartamento,
            'nombre': self.departamento
        }

# Nuevo Modelo para la tabla de provincias
class Provincia(db.Model):
    __tablename__ = 'provincia' 

    idProvincia = db.Column(db.Integer, primary_key=True)
    provincia = db.Column(db.String(50), nullable=False)
    idDepartamento = db.Column(db.Integer, db.ForeignKey('departamentos.idDepartamento'), nullable=False)

    # Relación uno a muchos con la tabla de distrito
    distritos = db.relationship('Distrito', backref='provincia_rel', lazy='dynamic')

    def __repr__(self):
        return f'<Provincia {self.provincia}>'

    def to_dict(self):
        return {
            'idProvincia': self.idProvincia,
            'provincia': self.provincia
        }

# Nuevo Modelo para la tabla de distritos
class Distrito(db.Model):
    __tablename__ = 'distrito' 

    idDistrito = db.Column(db.Integer, primary_key=True)
    distrito = db.Column(db.String(50), nullable=False)
    idProvincia = db.Column(db.Integer, db.ForeignKey('provincia.idProvincia'), nullable=False)

    def __repr__(self):
        return f'<Distrito {self.distrito}>'

    def to_dict(self):
        return {
            'idDistrito': self.idDistrito,
            'distrito': self.distrito
        }
    
# =================================================================
# Modelos de Mantenimiento y Otros Servicios
# =================================================================
    
class Mantenimiento(db.Model):
    __tablename__ = 'mantenimientos'

    id = db.Column(db.Integer, primary_key=True)

    # 1. Relación con el TRACTOR (Clave Foránea Obligatoria)
    tractor_id = db.Column(db.Integer, db.ForeignKey('tractor.id'), nullable=False)
    
    # 2. Relación con el PROPIETARIO (Clave Foránea Opcional)
    propietario_id = db.Column(db.Integer, db.ForeignKey('propietario.id'), nullable=True)

    # 3. Relación con el Personal (Usuarios/Mecánicos)
    tecnico_principal_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    ayudante_1_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    ayudante_2_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)

    # Campos de Mantenimiento
    requerimiento = db.Column(db.String(50), nullable=False)
    horometro = db.Column(db.Numeric(10, 2), nullable=True)
    OT = db.Column(db.String(50), nullable=True)  # Número de Orden de Trabajo
    estado = db.Column(db.String(50), nullable=False)
    hora_inicio = db.Column(db.String(255), nullable=True)
    hora_fin = db.Column(db.String(255), nullable=True) 
    fecha_creacion = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone(timedelta(hours=-5)))
    )

    # Fechas
    fecha_inicio = db.Column(db.Date, nullable=True)
    fecha_fin = db.Column(db.Date, nullable=True)
    
    # Observaciones
    observacion_postventa = db.Column(db.Text, nullable=True)
    observacion_mecanico = db.Column(db.Text, nullable=True)
    recomendaciones = db.Column(db.Text, nullable=True)
    
    # Gastos
    total_gastos = db.Column(db.Numeric(10, 2), nullable=True)
    total_viaticos = db.Column(db.Numeric(10, 2), nullable=True)
    total_gastosD = db.Column(db.Numeric(10, 2), nullable=True)
    factura = db.Column(db.String(255), nullable=True)
    moneda_factura = db.Column(db.String(20), nullable=True)
    monto_factura = db.Column(db.Numeric(10, 2), nullable=True)
    codigo_requerimiento = db.Column(db.String(255), nullable=True)
    # Código persistente estilo REQyyNN (ej. REQ25103)
    codigo_req = db.Column(db.String(20), unique=True, index=True, nullable=True)

    # Enlace opcional a la llamada CRM creada automáticamente (FK a crm_llamadas.codigo)
    cod_llamada = db.Column(db.String(255), db.ForeignKey('crm_llamadas.codigo', ondelete='SET NULL'), index=True, nullable=True)

    # servicio
    departamento_servicio = db.Column(db.String(255), nullable=True)
    provincia_servicio = db.Column(db.String(255), nullable=True)
    distrito_servicio = db.Column(db.String(255), nullable=True)
    direccion_servicio = db.Column(db.String(255), nullable=True)
    calificacion_servicio = db.Column(db.String(255), nullable=True)
    comentario_servicio = db.Column(db.Text, nullable=True)


    # -----------------------------------------------------
    # Definición de Relaciones (Relationships)
    # -----------------------------------------------------
    tractor = db.relationship('Tractor', backref='mantenimientos', lazy=True)
    propietario = db.relationship('Propietario', backref='mantenimientos', lazy=True)

    tecnico_principal = db.relationship(
        'Usuario', 
        foreign_keys=[tecnico_principal_id], 
        backref=db.backref('mantenimientos_como_principal', lazy=True)
    )
    ayudante_1 = db.relationship(
        'Usuario', 
        foreign_keys=[ayudante_1_id], 
        backref=db.backref('mantenimientos_como_ayudante1', lazy=True)
    )
    ayudante_2 = db.relationship(
        'Usuario', 
        foreign_keys=[ayudante_2_id], 
        backref=db.backref('mantenimientos_como_ayudante2', lazy=True)
    )

    def __repr__(self):
        return f'<Mantenimiento OT:{self.OT} - Tractor:{self.tractor_id} - Codigo:{self.codigo_req}>'


# Modelo para la tabla de Otros Servicios (oservicios)
class Oservicios(db.Model):
    __tablename__ = 'oservicios'

    id = db.Column(db.Integer, primary_key=True)

    # 1. Relación con el Personal (Usuarios/Mecánicos) - Mismas relaciones que Mantenimiento
    tecnico_principal_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    ayudante_1_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    ayudante_2_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)

    # Campos específicos del servicio
    tipo_servicio = db.Column(db.String(100), nullable=False)  # Ej: Mantenimiento Interno, Trámites, etc.
    # Nuevo: tipo de requerimiento similar a Mantenimiento
    requerimiento = db.Column(db.String(50), nullable=True)
    OT = db.Column(db.String(50), nullable=True)  # Número de Orden de Trabajo (opcional)
    estado = db.Column(db.String(50), nullable=False)
    tipo_vehiculo = db.Column(db.String(255), nullable=True)
    marca = db.Column(db.String(255), nullable=True)
    modelo = db.Column(db.String(255), nullable=True)
    placa = db.Column(db.String(255), nullable=True)
    detalle = db.Column(db.Text, nullable=True)
    fecha_creacion = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone(timedelta(hours=-5)))
    )

    # Fechas
    fecha_inicio = db.Column(db.Date, nullable=True)
    fecha_fin = db.Column(db.Date, nullable=True)
    # Nuevo: horas de inicio y fin (sin horómetro)
    hora_inicio = db.Column(db.String(255), nullable=True)
    hora_fin = db.Column(db.String(255), nullable=True)
    
    # Observaciones
    observacion_mecanico = db.Column(db.Text, nullable=True)
    observacion_postventa = db.Column(db.Text, nullable=True)
    # Nuevo: recomendaciones/sugerencias
    recomendaciones = db.Column(db.Text, nullable=True)
    
    # Gastos
    total_gastos = db.Column(db.Numeric(10, 2), nullable=True)

    # Nuevas columnas añadidas a la tabla oservicios
    total_viaticos = db.Column(db.Numeric(10, 2), nullable=True, default=0.00)
    total_gastosD = db.Column(db.Numeric(10, 2), nullable=True, default=0.00)
    factura = db.Column(db.String(255), nullable=True)
    moneda_factura = db.Column(db.String(50), nullable=True)
    monto_factura = db.Column(db.Numeric(10, 2), nullable=True, default=0.00)
    # Nuevo: código de requerimiento
    codigo_requerimiento = db.Column(db.String(255), nullable=True)
    # Código persistente estilo OREQyyNN (ej. OREQ25103)
    codigo_oreq = db.Column(db.String(20), unique=True, index=True, nullable=True)

    # Nuevos: Ubicación del servicio y calificación del cliente
    departamento_servicio = db.Column(db.String(255), nullable=True)
    provincia_servicio = db.Column(db.String(255), nullable=True)
    distrito_servicio = db.Column(db.String(255), nullable=True)
    direccion_servicio = db.Column(db.String(255), nullable=True)
    calificacion_servicio = db.Column(db.String(255), nullable=True)
    comentario_servicio = db.Column(db.Text, nullable=True)

    # -----------------------------------------------------
    # Definición de Relaciones (Relationships)
    # -----------------------------------------------------

    tecnico_principal = db.relationship(
        'Usuario', 
        foreign_keys=[tecnico_principal_id], 
        backref=db.backref('oservicios_como_principal', lazy=True)
    )
    
    ayudante_1 = db.relationship(
        'Usuario', 
        foreign_keys=[ayudante_1_id], 
        backref=db.backref('oservicios_como_ayudante1', lazy=True)
    )
    
    ayudante_2 = db.relationship(
        'Usuario', 
        foreign_keys=[ayudante_2_id], 
        backref=db.backref('oservicios_como_ayudante2', lazy=True)
    )

    def __repr__(self):
        return f'<OtroServicio OT:{self.OT} - Tipo:{self.tipo_servicio}>'

# =================================================================
# Modelo País (asumo que existe por la FK en Departamento)
# =================================================================
class Pais(db.Model):
    __tablename__ = 'pais'
    
    idPais = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), nullable=False, unique=True)
    
    # Asumo la relación inversa para departamentos
    departamentos = db.relationship('Departamento', backref='pais_rel', lazy='dynamic')
    
    def __repr__(self):
        return f'<Pais {self.nombre}>'

# =================================================================
# Modelo de Repuestos e Insumos
# =================================================================

class RepuestoInsumo(db.Model):
    __tablename__ = 'repuestos_insumos'

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), nullable=True)
    descripcion = db.Column(db.String(255), nullable=True)
    unidad_medida = db.Column(db.String(50), nullable=True)
    cantidad = db.Column(db.Integer, nullable=True)

    # 🔗 Clave foránea que enlaza con mantenimientos
    mantenimiento_id = db.Column(db.Integer, db.ForeignKey('mantenimientos.id', ondelete='CASCADE'), nullable=True)
    
    # 🔗 Clave foránea que enlaza con oservicios (otros servicios)
    oservicio_id = db.Column(db.Integer, db.ForeignKey('oservicios.id', ondelete='CASCADE'), nullable=True)

    # Relación con el modelo Mantenimiento
    mantenimiento = db.relationship('Mantenimiento', backref=db.backref('repuestos_insumos', lazy=True, cascade='all, delete-orphan'))
    
    # Relación con el modelo Oservicios
    oservicio = db.relationship('Oservicios', backref=db.backref('repuestos_insumos', lazy=True, cascade='all, delete-orphan'))

    def __repr__(self):
        return f'<RepuestoInsumo {self.codigo} - {self.descripcion}>'

# =================================================================
# Modelo de Utilitarios Gastos (detalle de gastos por servicio)
# =================================================================

class UtilitarioGasto(db.Model):
    __tablename__ = 'utilitarios_gastos'

    id = db.Column(db.Integer, primary_key=True)
    fecha_creacion = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone(timedelta(hours=-5)))
    )
    fecha_registro = db.Column(db.Date, nullable=True)
    nmr_documento = db.Column(db.String(50), nullable=True)
    concepto_gasto = db.Column(db.String(255), nullable=True)
    tipo = db.Column(db.String(50), nullable=True)
    cantidad = db.Column(db.Integer, nullable=True)
    costo_total = db.Column(db.Numeric(10, 2), nullable=True)

    # Enlace por código persistente del mantenimiento (REQyyNN)
    codigo_req = db.Column(
        db.String(20),
        db.ForeignKey('mantenimientos.codigo_req', ondelete='SET NULL', onupdate='CASCADE'),
        nullable=True,
        index=True
    )

    # Relación por join manual usando el campo único codigo_req
    mantenimiento = db.relationship(
        'Mantenimiento',
        primaryjoin='foreign(UtilitarioGasto.codigo_req) == Mantenimiento.codigo_req',
        backref=db.backref('utilitarios_gastos', lazy=True, cascade='all, delete-orphan')
    )

    def __repr__(self):
        return f"<UtilitarioGasto id:{self.id} req:{self.codigo_req} concepto:{self.concepto_gasto}>"

    def to_dict(self):
        return {
            'id': self.id,
            'fecha_creacion': self.fecha_creacion.isoformat() if self.fecha_creacion else None,
            'fecha_registro': self.fecha_registro.isoformat() if self.fecha_registro else None,
            'nmr_documento': self.nmr_documento,
            'concepto_gasto': self.concepto_gasto,
            'tipo': self.tipo,
            'cantidad': self.cantidad,
            'costo_total': float(self.costo_total) if self.costo_total is not None else None,
            
            'codigo_req': self.codigo_req,
        }

# =================================================================
# Modelo de Deudas
# =================================================================

class Deudas(db.Model):
    __tablename__ = 'Deudas'

    id = db.Column(db.Integer, primary_key=True)
    tractor_id = db.Column(db.Integer, db.ForeignKey('tractor.id', ondelete='CASCADE', onupdate='CASCADE'), nullable=True)
    # Nuevo: vínculo directo a contrato
    contrato_id = db.Column(db.Integer, db.ForeignKey('contratos.id'), nullable=True)
    fecha_creacion = db.Column(db.DateTime, nullable=True)
    tipo = db.Column(db.String(100), nullable=True)
    monto = db.Column(db.Numeric(10, 2), nullable=True)
    moneda = db.Column(db.String(20), nullable=True)
    fecha_vencimiento = db.Column(db.Date, nullable=True)
    estado_deuda = db.Column(db.String(20), nullable=True, default='Pendiente')
    # Nuevo: numero e interes (opcionales, visibles según tipo)
    numero = db.Column(db.String(255), nullable=True)
    interes = db.Column(db.Numeric(10, 2), nullable=True)
    letra_a_refinanciar = db.Column(db.String(255), nullable=True)  # Para guardar referencia a letra original

    # Relación con el modelo Tractor
    tractor = db.relationship('Tractor', backref=db.backref('deudas', lazy=True, cascade='all, delete-orphan'))
    # Relación con el modelo Contrato
    contrato = db.relationship('Contrato', backref=db.backref('deudas', lazy=True))

    def __repr__(self):
        return f'<Deuda {self.tipo} - Tractor:{self.tractor_id} - Monto:{self.monto} {self.moneda} - Estado:{self.estado_deuda} - Nro:{self.numero} - Interes:{self.interes}>'

    @property
    def monto_total(self):
        """Retorna el monto total de la deuda.

        Nota: El campo `interes` se mantiene como referencia en la base de datos,
        pero no debe afectar montos, saldos ni totales en el sistema.
        """
        return float(self.monto or 0)

    @property
    def total_pagado(self):
        """Calcula el total pagado de esta deuda considerando conversiones de moneda"""
        if not hasattr(self, 'pagos') or not self.pagos:
            return 0
        
        total = 0
        for pago in self.pagos:
            # Usar monto convertido si hay conversión, sino el monto original
            total += pago.monto_convertido
        
        return float(total)

    @property
    def total_descuento(self):
        """Suma de descuentos aplicados (en moneda de la deuda)."""
        if not hasattr(self, 'pagos') or not self.pagos:
            return 0

        total = 0
        for pago in self.pagos:
            try:
                total += float(pago.descuento_monto or 0)
            except Exception:
                continue
        return float(total)

    @property
    def saldo_pendiente(self):
        """Calcula el saldo pendiente de pago"""
        # Si está refinanciada, no debe afectar los montos/saldos del contrato.
        if self.estado_deuda == 'Refinanciado':
            return 0.0
        if self.tipo == 'Letra':
            monto_base = float(self.monto or 0)
        else:
            monto_base = float(self.monto_total)
        total_pagado_float = float(self.total_pagado)
        total_descuento_float = float(self.total_descuento)
        return monto_base - total_pagado_float - total_descuento_float

    @property
    def esta_completamente_pagada(self):
        """Verifica si la deuda está completamente pagada"""
        saldo = float(self.saldo_pendiente)
        return saldo <= 0.01  # Tolerancia de 1 centavo

    @staticmethod
    def actualizar_todos_los_estados():
        """Actualiza el estado de todas las deudas basado en sus pagos"""
        deudas_actualizadas = []
        todas_las_deudas = Deudas.query.all()
        
        for deuda in todas_las_deudas:
            if deuda.actualizar_estado_por_pagos():
                deudas_actualizadas.append({
                    'id': deuda.id,
                    'tipo': deuda.tipo,
                    'numero': deuda.numero,
                    'estado_nuevo': deuda.estado_deuda
                })
        
        if deudas_actualizadas:
            db.session.commit()
            
        return deudas_actualizadas
    
    def forzar_actualizacion_estado(self):
        """Fuerza la actualización del estado y guarda en la base de datos"""
        estado_anterior = self.estado_deuda
        
        # No tocar refinanciadas
        if self.estado_deuda == 'Refinanciado':
            return False
            
        from datetime import date

        # Lógica simple y directa (incluye vencimiento)
        if self.esta_completamente_pagada:
            self.estado_deuda = 'Cancelado'
        elif self.fecha_vencimiento and self.fecha_vencimiento < date.today():
            self.estado_deuda = 'Vencido'
        elif self.total_pagado > 0:
            self.estado_deuda = 'En Progreso'
        else:
            self.estado_deuda = 'Pendiente'
            
        # Guardar si hubo cambio
        if estado_anterior != self.estado_deuda:
            db.session.commit()
            return True
        return False

    def actualizar_estado_por_pagos(self):
        """Actualiza automáticamente el estado de la deuda basado en los pagos"""
        estado_anterior = self.estado_deuda
        
        # No tocar deudas refinanciadas
        if self.estado_deuda == 'Refinanciado':
            return False
            
        from datetime import date

        # PRIORIDAD 1: Si está completamente pagada, debe estar cancelada
        if self.esta_completamente_pagada:
            if self.estado_deuda != 'Cancelado':
                self.estado_deuda = 'Cancelado'
                return True
            return False

        # PRIORIDAD 2: Si venció (y no está pagada), debe estar vencida
        if self.fecha_vencimiento and self.fecha_vencimiento < date.today():
            if self.estado_deuda != 'Vencido':
                self.estado_deuda = 'Vencido'
                return True
            return False

        # PRIORIDAD 3: Si no venció y no está pagada, estado según pagos
        if self.total_pagado > 0:
            if self.estado_deuda != 'En Progreso':
                self.estado_deuda = 'En Progreso'
                return True
        else:
            if self.estado_deuda != 'Pendiente':
                self.estado_deuda = 'Pendiente'
                return True

        return estado_anterior != self.estado_deuda

    def to_dict(self):
        """Convierte la deuda a diccionario para JSON"""
        return {
            'id': self.id,
            'tractor_id': self.tractor_id,
            'contrato_id': self.contrato_id,
            'tipo': self.tipo,
            'numero': self.numero,
            'monto': float(self.monto) if self.monto else 0,
            'interes': float(self.interes) if self.interes else 0,
            'monto_total': self.monto_total,
            'total_pagado': self.total_pagado,
            'saldo_pendiente': self.saldo_pendiente,
            'moneda': self.moneda,
            'estado_deuda': self.estado_deuda,
            'fecha_creacion': self.fecha_creacion.isoformat() if self.fecha_creacion else None,
            'fecha_vencimiento': self.fecha_vencimiento.isoformat() if self.fecha_vencimiento else None,
            'esta_completamente_pagada': self.esta_completamente_pagada
        }

# =================================================================
# Modelo de Pagos de Deudas
# =================================================================

class PagosDeudas(db.Model):
    __tablename__ = 'pagos_deudas'

    id = db.Column(db.Integer, primary_key=True)

    # Relación con la deuda
    deuda_id = db.Column(
        db.Integer, 
        db.ForeignKey('Deudas.id', ondelete='CASCADE', onupdate='CASCADE'),
        nullable=False
    )

    fecha_pago = db.Column(db.Date, nullable=False)
    monto = db.Column(db.Numeric(10, 2), nullable=False)
    moneda = db.Column(db.String(10), nullable=False, default='PEN')
    tipo_cambio = db.Column(db.Numeric(10, 4), nullable=True)  # Tipo de cambio para conversiones
    banco = db.Column(db.String(100), nullable=True)
    nr_operacion = db.Column(db.String(100), nullable=True)
    tipo_pago = db.Column(db.String(50), nullable=False, default='BANCOS')  # BANCOS, YAPE, EFECTIVO, CHEQUE
    observaciones = db.Column(db.Text, nullable=True)

    # Descuento aplicado a la deuda (en moneda de la deuda)
    descuento_monto = db.Column(db.Numeric(10, 2), nullable=True)
    descuento_motivo = db.Column(db.String(20), nullable=True)  # CONDONACION | EXONERACION
    fecha_creacion = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone(timedelta(hours=-5)))
    )

    # Relación con la deuda
    nro_factura = db.Column(db.String(50), nullable=True)
    tipo_venta = db.Column(db.String(30), nullable=True)
    deuda = db.relationship('Deudas', backref=db.backref('pagos', lazy=True, cascade='all, delete-orphan'))

    def __repr__(self):
        return f'<PagoDeuda {self.id}: Deuda {self.deuda_id} - {self.monto} {self.moneda}>'

    @property
    def es_pago_con_conversion(self):
        """Verifica si este pago requiere conversión de moneda"""
        return self.deuda.moneda != self.moneda and self.tipo_cambio is not None

    @property
    def monto_convertido(self):
        """Calcula el monto convertido a la moneda de la deuda"""
        if not self.es_pago_con_conversion:
            return float(self.monto)
        
        # Conversión según la dirección
        if self.moneda == 'PEN' and self.deuda.moneda == 'USD':
            # Pagar deuda USD con PEN: dividir por tipo de cambio
            return float(self.monto) / float(self.tipo_cambio)
        elif self.moneda == 'USD' and self.deuda.moneda == 'PEN':
            # Pagar deuda PEN con USD: multiplicar por tipo de cambio
            return float(self.monto) * float(self.tipo_cambio)
        else:
            return float(self.monto)

    @property
    def descripcion_conversion(self):
        """Descripción legible de la conversión aplicada"""
        if not self.es_pago_con_conversion:
            return None
        
        if self.moneda == 'PEN' and self.deuda.moneda == 'USD':
            return f"{self.monto} PEN ÷ {self.tipo_cambio} = {self.monto_convertido:.2f} USD"
        elif self.moneda == 'USD' and self.deuda.moneda == 'PEN':
            return f"{self.monto} USD × {self.tipo_cambio} = {self.monto_convertido:.2f} PEN"
        return None

    def to_dict(self):
        """Convierte el pago a diccionario para JSON"""
        return {
            'id': self.id,
            'deuda_id': self.deuda_id,
            'fecha_pago': self.fecha_pago.isoformat() if self.fecha_pago else None,
            'monto': float(self.monto) if self.monto else 0,
            'monto_convertido': self.monto_convertido,
            'moneda': self.moneda,
            'tipo_cambio': float(self.tipo_cambio) if self.tipo_cambio else None,
            'es_pago_con_conversion': self.es_pago_con_conversion,
            'descripcion_conversion': self.descripcion_conversion,
            'banco': self.banco,
            'nr_operacion': self.nr_operacion,
            'tipo_pago': self.tipo_pago,
            'observaciones': self.observaciones,
            'descuento_monto': float(self.descuento_monto) if self.descuento_monto else 0,
            'descuento_motivo': self.descuento_motivo,
            'fecha_creacion': self.fecha_creacion.isoformat() if self.fecha_creacion else None
        }
    moneda = db.Column(db.String(10), nullable=True)
    tipo_cambio = db.Column(db.Numeric(10, 4), nullable=True)

    # Relación inversa con Deudas
    deuda = db.relationship('Deudas', backref=db.backref('pagos', lazy=True, cascade='all, delete-orphan'))

    def __repr__(self):
        return f'<PagoDeuda Deuda:{self.deuda_id} - Monto:{self.monto} {self.moneda}>'

# =================================================================
# Modelo CRM: Llamadas a Clientes
# =================================================================

class LlamadaCRM(db.Model):
    __tablename__ = 'crm_llamadas'

    id = db.Column(db.Integer, primary_key=True)
    # Código legible incremental, ej: SC0001
    codigo = db.Column(db.String(10), unique=True, index=True, nullable=True)
    # Tipo de llamada: 'Servicios', 'Repuestos', 'Atención de Servicios'
    tipo = db.Column(db.String(50), nullable=False)
    # Captación: INBOUND / OUTBOUND
    captacion = db.Column(db.String(20), nullable=True)
    # Canal: Teléfono / Whatsapp / Email
    canal = db.Column(db.String(20), nullable=True)

    # Datos del cliente/propietario (capturados en el momento de la llamada)
    nombre = db.Column(db.String(255), nullable=True)
    contacto = db.Column(db.String(255), nullable=True)
    telefono = db.Column(db.String(50), nullable=True)
    email = db.Column(db.String(255), nullable=True)
    dni_ruc = db.Column(db.String(20), nullable=True, index=True)

    # Enlace opcional al propietario existente (si se reconoce por DNI/RUC)
    propietario_id = db.Column(db.Integer, db.ForeignKey('propietario.id'), nullable=True)

    # Ubigeo (guardado como nombres para consistencia con otros modelos)
    departamento = db.Column(db.String(50), nullable=True)
    provincia = db.Column(db.String(50), nullable=True)
    distrito = db.Column(db.String(50), nullable=True)
    direccion = db.Column(db.String(200), nullable=True)
    # Equipo asociado (si viene de mantenimiento/servicio)
    modelo_equipo = db.Column(db.String(100), nullable=True)
    serie_equipo = db.Column(db.String(50), nullable=True)

    # Autor de la llamada (asesor que la registró)
    asesor_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)

    # Mecánico asignado (opcional)
    asignado = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True, index=True)

    # Comentarios de la llamada
    comentario = db.Column(db.Text, nullable=True)

    # Estado de seguimiento: 'Abierto', 'En Proceso', 'Atendido'
    estado = db.Column(db.String(20), nullable=False, default='Abierto')

    # Timestamps
    fecha_creacion = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone(timedelta(hours=-5)))
    )

    # Relaciones
    propietario = db.relationship('Propietario', backref=db.backref('llamadas', lazy=True))
    asesor = db.relationship('Usuario', foreign_keys=[asesor_id], backref=db.backref('llamadas_realizadas', lazy=True))
    asignado_usuario = db.relationship('Usuario', foreign_keys=[asignado], backref=db.backref('llamadas_asignadas', lazy=True))

    def __repr__(self):
        return f"<LlamadaCRM {self.id} codigo:{self.codigo} tipo:{self.tipo} captacion:{self.captacion} canal:{self.canal} dni_ruc:{self.dni_ruc}>"

# ================================================================
# Auto-crear LlamadaCRM al insertar Mantenimiento con requerimiento específico
# ================================================================
from sqlalchemy import event, Table, Column, Integer, String, DateTime, Text, Numeric
from sqlalchemy import inspect as sa_inspect

# Generar codigo_req automáticamente después de insertar un Mantenimiento
@event.listens_for(Mantenimiento, 'after_insert')
def asignar_codigo_req(mapper, connection, target):
    try:
        if getattr(target, 'codigo_req', None):
            return
        fecha = target.fecha_creacion or datetime.now(timezone(timedelta(hours=-5)))
        yy = fecha.strftime('%y')
        code = f"REQ{yy}{int(target.id):02d}"
        connection.execute(
            db.text("UPDATE mantenimientos SET codigo_req = :code WHERE id = :id"),
            {"code": code, "id": target.id}
        )
    except Exception:
        # No bloquear la operación principal
        pass

# Generar codigo_oreq automáticamente después de insertar un Oservicios
@event.listens_for(Oservicios, 'after_insert')
def asignar_codigo_oreq(mapper, connection, target):
    try:
        if getattr(target, 'codigo_oreq', None):
            return
        fecha = target.fecha_creacion or datetime.now(timezone(timedelta(hours=-5)))
        yy = fecha.strftime('%y')
        code = f"OREQ{yy}{int(target.id):02d}"
        connection.execute(
            db.text("UPDATE oservicios SET codigo_oreq = :code WHERE id = :id"),
            {"code": code, "id": target.id}
        )
    except Exception:
        # No bloquear la operación principal
        pass

@event.listens_for(Mantenimiento, 'after_insert')
def crear_llamada_por_mantenimiento(mapper, connection, target):
    try:
        # Comparación insensible a mayúsculas/minúsculas para mayor robustez
        tipos_objetivo = {"mantenimiento preventivo", "mantenimiento correctivo", "garantía", "garantia"}
        req = (target.requerimiento or '').strip()
        if (req or '').lower() not in tipos_objetivo:
            return

        # Obtener modelo y serie del equipo
        modelo_equipo = None
        serie_equipo = None
        if target.tractor_id:
            tr_row = connection.execute(
                db.text("SELECT modelo, serie FROM tractor WHERE id = :tid"),
                {"tid": target.tractor_id}
            ).fetchone()
            if tr_row:
                modelo_equipo = tr_row[0]
                serie_equipo = tr_row[1]

        # Determinar propietario (priorizar target.propietario_id; si no, desde tractor)
        prop_data = None
        if target.propietario_id:
            prop_row = connection.execute(
                db.text(
                    """
                    SELECT id, nombre, contacto, celular, email, dni_ruc,
                           departamento, provincia, distrito, direccion
                    FROM propietario WHERE id = :pid
                    """
                ),
                {"pid": target.propietario_id}
            ).fetchone()
            prop_data = prop_row
        elif target.tractor_id:
            prop_row = connection.execute(
                db.text(
                    """
                    SELECT p.id, p.nombre, p.contacto, p.celular, p.email, p.dni_ruc,
                           p.departamento, p.provincia, p.distrito, p.direccion
                    FROM tractor t
                    JOIN propietario p ON p.id = t.propietario_id
                    WHERE t.id = :tid AND t.propietario_id IS NOT NULL
                    """
                ),
                {"tid": target.tractor_id}
            ).fetchone()
            prop_data = prop_row

        # Si no hay propietario, no crear llamada para evitar datos incorrectos
        if not prop_data:
            return

        # Preparar insert a crm_llamadas
        # Requisito: asesor debe ser el usuario que creó el servicio/mantenimiento.
        # Como este event no tiene acceso a current_user, la ruta setea un atributo transitorio
        # (no persistido) en el objeto: target._creator_user_id
        asesor_id_value = getattr(target, "_creator_user_id", None)

        # Asignado debe ser el técnico principal (puede ser NULL)
        asignado_value = getattr(target, "tecnico_principal_id", None)
        try:
            if isinstance(asignado_value, str):
                asignado_value = int(asignado_value) if asignado_value.isdigit() else None
        except Exception:
            asignado_value = None

        # Fallbacks por compatibilidad: si no viene el creador, usar técnico principal;
        # y si aún no hay, usar cualquier usuario para no romper integridad.
        if not asesor_id_value:
            asesor_id_value = asignado_value
        if not asesor_id_value:
            user_row = connection.execute(
                db.text("SELECT id FROM usuario ORDER BY id ASC LIMIT 1")
            ).fetchone()
            asesor_id_value = user_row[0] if user_row else None

        # Si no hay asesor disponible, no crear la llamada para evitar integridad
        if not asesor_id_value:
            return

        comentario_tag = f"[MANT:{int(target.id)}]"
        comentario_text = f"Auto: {req}. {target.OT or ''} {comentario_tag}".strip()

        result = connection.execute(
            db.text(
                """
                INSERT INTO crm_llamadas (
                    codigo, tipo, captacion, nombre, contacto, telefono, email, dni_ruc,
                    propietario_id, departamento, provincia, distrito, direccion,
                    asesor_id, asignado, comentario, estado, fecha_creacion,
                    modelo_equipo, serie_equipo
                ) VALUES (
                    NULL, :tipo, :captacion, :nombre, :contacto, :telefono, :email, :dni_ruc,
                    :propietario_id, :departamento, :provincia, :distrito, :direccion,
                    :asesor_id, :asignado, :comentario, 'Abierto', :fecha_creacion,
                    :modelo_equipo, :serie_equipo
                )
                """
            ),
            {
                "tipo": "Servicios",
                "captacion": "INBOUND",
                "nombre": prop_data[1],
                "contacto": prop_data[2],
                "telefono": prop_data[3],
                "email": prop_data[4],
                "dni_ruc": prop_data[5],
                "propietario_id": prop_data[0],
                "departamento": prop_data[6],
                "provincia": prop_data[7],
                "distrito": prop_data[8],
                "direccion": prop_data[9],
                "asesor_id": asesor_id_value,
                "asignado": asignado_value,
                "comentario": comentario_text,
                "fecha_creacion": datetime.now(timezone(timedelta(hours=-5))),
                "modelo_equipo": modelo_equipo,
                "serie_equipo": serie_equipo,
            }
        )

        inserted_id = result.lastrowid if hasattr(result, 'lastrowid') else None
        if not inserted_id:
            row = connection.execute(
                db.text("SELECT id FROM crm_llamadas WHERE comentario LIKE :pattern ORDER BY id DESC LIMIT 1"),
                {"pattern": f"%{comentario_tag}%"},
            ).fetchone()
            inserted_id = row[0] if row else None

        if inserted_id:
            codigo_generado = f"SC{inserted_id:04d}"
            connection.execute(
                db.text("UPDATE crm_llamadas SET codigo = :codigo, captacion = 'INBOUND' WHERE id = :id"),
                {"codigo": codigo_generado, "id": inserted_id}
            )

            # Persistir el vínculo FK: mantenimiento -> llamada
            connection.execute(
                db.text("UPDATE mantenimientos SET cod_llamada = :codigo WHERE id = :mid"),
                {"codigo": codigo_generado, "mid": int(target.id)},
            )
    except Exception:
        # Evitar romper el flujo principal; errores se ignoran y se loguean si es necesario
        pass


@event.listens_for(Mantenimiento, 'after_update')
def sincronizar_asignado_llamada_por_mantenimiento(mapper, connection, target):
    try:
        insp = sa_inspect(target)
        if not insp.attrs.tecnico_principal_id.history.has_changes():
            return

        tipos_objetivo = {"mantenimiento preventivo", "mantenimiento correctivo", "garantía", "garantia"}
        req = (getattr(target, 'requerimiento', None) or '').strip()
        if (req or '').lower() not in tipos_objetivo:
            return

        asignado_value = getattr(target, "tecnico_principal_id", None)
        try:
            if isinstance(asignado_value, str):
                asignado_value = int(asignado_value) if asignado_value.isdigit() else None
        except Exception:
            asignado_value = None

        cod_llamada = getattr(target, 'cod_llamada', None)
        if cod_llamada:
            connection.execute(
                db.text("UPDATE crm_llamadas SET asignado = :asignado WHERE codigo = :codigo"),
                {"asignado": asignado_value, "codigo": cod_llamada},
            )
            return

        # Fallback (compatibilidad con registros antiguos sin FK)
        pattern = f"%[MANT:{int(target.id)}]%"
        connection.execute(
            db.text("UPDATE crm_llamadas SET asignado = :asignado WHERE comentario LIKE :pattern"),
            {"asignado": asignado_value, "pattern": pattern},
        )
    except Exception:
        pass

# =================================================================
# Modelo CRM: Seguimientos de Llamadas
# =================================================================

class SeguimientoLlamada(db.Model):
    __tablename__ = 'crm_llamadas_seguimientos'

    id = db.Column(db.Integer, primary_key=True)
    llamada_id = db.Column(db.Integer, db.ForeignKey('crm_llamadas.id', ondelete='CASCADE'), nullable=False, index=True)
    asesor_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)

    # Campos del seguimiento (retrabajados)
    fecha = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone(timedelta(hours=-5))))
    codigo_llamada = db.Column(db.String(10), nullable=True)
    serie_equipo = db.Column(db.String(50), nullable=True)
    tipo_llamada = db.Column(db.String(50), nullable=True)
    captacion = db.Column(db.String(20), nullable=True)
    canal = db.Column(db.String(20), nullable=True)
    estado = db.Column(db.String(20), nullable=True)
    nombre_razon = db.Column(db.String(255), nullable=True)
    contacto = db.Column(db.String(255), nullable=True)
    comentario = db.Column(db.Text, nullable=True)

    # Relaciones
    llamada = db.relationship('LlamadaCRM', backref=db.backref('seguimientos', lazy=True, cascade='all, delete-orphan'))
    asesor = db.relationship('Usuario')

    def __repr__(self):
        return f"<SeguimientoLlamada {self.id} llamada:{self.llamada_id} codigo:{self.codigo_llamada} tipo:{self.tipo_llamada} captacion:{self.captacion} canal:{self.canal} estado:{self.estado}>"
