from io import BytesIO 

from app.RoutesFolder.pdf_utils import SafeFPDF
from datetime import datetime
import os

# Configuración de rutas para las imágenes
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(CURRENT_DIR)), 'app', 'static')
LOGOS_DIR = os.path.join(STATIC_DIR, 'Images', 'logos')

# Ancho total de la página A4 (aproximadamente 210mm) - Usaremos 190mm como ancho de contenido
CONTENT_WIDTH = 190

def generar_pdf_ot(data):
    # Desempaquetar los datos para facilitar el uso
    # Asumimos que los modelos 'mantenimiento', 'tractor', 'propietario' tienen los atributos correctos
    mantenimiento = data['mantenimiento']
    tractor = data['tractor']
    propietario = data['propietario']
    tecnico_nombre = data.get('tecnico_nombre', '')

    # Helper para asegurar que nunca pasemos None a FPDF (que internamente usa .replace sobre strings)
    def safe_field(val):
        return "" if val is None else str(val)

    def safe_attr(obj, attr):
        return safe_field(getattr(obj, attr, None)) if obj else ""

    # Inicializar el PDF
    pdf = SafeFPDF(orientation='P', unit='mm', format='A4')
    pdf.set_auto_page_break(auto=True, margin=15)
    
    # Manejo de fuentes para caracteres especiales (incluida la ñ)
    # **REQUIERE QUE EL ARCHIVO 'DejaVuSansCondensed.ttf' ESTÉ DISPONIBLE**
    try:
        # Intenta usar una fuente Unicode
        # Esta es la parte CLAVE para que funcione la 'ñ' y otros caracteres
        pdf.add_font('DejaVu', '', 'DejaVuSansCondensed.ttf', uni=True)
        pdf.set_font("DejaVu", size=9)
        # Usar la fuente bold también para los encabezados si es necesario:
        pdf.add_font('DejaVu', 'B', 'DejaVuSansCondensed-Bold.ttf', uni=True) 
        FONT_FAMILY = "DejaVu"
    except Exception:
        # Fallback a Arial si la fuente personalizada falla
        # Nota: En este modo, la 'ñ' puede no renderizarse correctamente.
        pdf.set_font("Arial", size=9) 
        FONT_FAMILY = "Arial"
        
    pdf.add_page()
    
    # Definir colores y estilos
    HEADER_BG = (200, 220, 255) # Color de fondo para encabezados (azul claro)
    FIELD_LABEL_WIDTH = 30
    FIELD_DATA_WIDTH = 65
    LINE_HEIGHT = 5
    
    # ----------------------------------------------------
    # LOGOS Y CABECERA (soporta variantes)
    # ----------------------------------------------------
    # variant puede venir en data['variant'] (p.ej. 'lovol')
    variant = data.get('variant') if isinstance(data, dict) else None

    # Configuración por defecto para los logos múltiples
    logo_height = 15  # altura fija para los logos múltiples
    margin_top = 5
    x_positions = [10, 68, 133]
    logo_files = ['logo1.png', 'logo2.png', 'logo3.png']
    logos_cargados = False

    if variant == 'lovol':
        # Variante Lovol: un único logo centrado (logo4.png)
        single_logo = 'logo4.png'
        logo_path = os.path.join(LOGOS_DIR, single_logo)
        if os.path.exists(logo_path):
            # Centrar el logo usando una estimación del ancho del logo.
            # Usamos la misma altura que los otros logos (logo_height) para mantener tamaño consistente.
            display_width_est = 88  # estimación en mm del ancho que ocupará el logo
            x_center = (pdf.w - display_width_est) / 2
            try:
                pdf.image(logo_path, x=x_center, y=margin_top, h=logo_height)
                logos_cargados = True
            except Exception as e:
                print(f"Error al cargar logo Lovol {single_logo}: {e}")
        else:
            print(f"Logo Lovol no encontrado: {logo_path}")
            print("Intentando con logos estándar como respaldo...")
            # Fallback a logos estándar
            current_y = margin_top
            for i, logo_file in enumerate(logo_files):
                logo_path = os.path.join(LOGOS_DIR, logo_file)
                if os.path.exists(logo_path):
                    try:
                        pdf.image(logo_path, x=x_positions[i], y=current_y, h=logo_height)
                        logos_cargados = True
                    except Exception:
                        pass
    else:
        # Comportamiento por defecto: tres logos distribuidos horizontalmente
        current_y = margin_top
        for i, logo_file in enumerate(logo_files):
            logo_path = os.path.join(LOGOS_DIR, logo_file)
            if os.path.exists(logo_path):
                try:
                    pdf.image(logo_path, x=x_positions[i], y=current_y, h=logo_height)
                    logos_cargados = True
                except Exception:
                    # ignora si no se puede insertar una imagen
                    pass
    
    # Espaciado después de los logos (ajustado para evitar colisión con el título)
    if logos_cargados:
        pdf.ln(logo_height -2)  # Espacio = altura de logo + 3mm de margen
    else:
        pdf.ln(5)  # Espacio mínimo si no hay logos

    # Título principal (centrado)
    pdf.set_font(FONT_FAMILY, 'B', 14)
    pdf.cell(200, 8, "ORDEN DE TRABAJO", 0, 0, 'C')
    # Número de OT (Alineado a la derecha)
    pdf.set_font(FONT_FAMILY, 'B', 10)
    ot_str = safe_attr(mantenimiento, 'OT')
    pdf.cell(-50, 8, f"Nº {ot_str}", 0, 1, 'C')
    pdf.ln(3)

    # ----------------------------------------------------
    # I. DATOS DEL CLIENTE
    # ----------------------------------------------------
    pdf.set_fill_color(*HEADER_BG)
    pdf.set_font(FONT_FAMILY, 'B', 10)
    
    pdf.set_font(FONT_FAMILY, size=9)
    
    # Fila 1: Señores / RUC / Fecha Inicial
    
    # 1. Señores (Label y Data)
    pdf.set_x(10)
    pdf.cell(FIELD_LABEL_WIDTH, LINE_HEIGHT, "Señores:", 1, 0, 'L')
    # Ajustamos el ancho para que la segunda celda sea más larga y permita el nombre completo
    pdf.cell(105, LINE_HEIGHT, safe_attr(propietario, 'nombre'), 1, 0, 'L') 
    
    pdf.cell(30, LINE_HEIGHT, "Fecha de Inicio:", 1, 0, 'L')
    fecha_inicio_str = safe_attr(mantenimiento, 'fecha_inicio')
    # si es un datetime, formatearlo
    try:
        if fecha_inicio_str:
            fecha_inicio_str = mantenimiento.fecha_inicio.strftime('%d/%m/%Y')
    except Exception:
        pass
    pdf.cell(25, LINE_HEIGHT, fecha_inicio_str, 1, 1, 'L')
    
    # Fila 2: Dirección / Fecha Término
    pdf.set_x(10)
    pdf.cell(FIELD_LABEL_WIDTH, LINE_HEIGHT, "Dirección:", 1, 0, 'L')
    pdf.cell(105, LINE_HEIGHT, safe_attr(propietario, 'direccion'), 1, 0, 'L')
    
    pdf.cell(30, LINE_HEIGHT, "Fecha de Termino:", 1, 0, 'L')
    fecha_fin_str = safe_attr(mantenimiento, 'fecha_fin')
    try:
        if fecha_fin_str:
            fecha_fin_str = mantenimiento.fecha_fin.strftime('%d/%m/%Y')
    except Exception:
        pass
    pdf.cell(25, LINE_HEIGHT, fecha_fin_str, 1, 1, 'L')

    # Fila 3: Contacto y Teléfono
    pdf.set_x(10)
    pdf.cell(FIELD_LABEL_WIDTH, LINE_HEIGHT, "Contacto:", 1, 0, 'L')
    contacto = safe_attr(propietario, 'nombre_contacto') or safe_attr(propietario, 'nombre')
    pdf.cell(60, LINE_HEIGHT, contacto, 1, 0, 'L') 

    # Teléfono y Hora Inicio (mostrar el CELULAR en Teléfono según petición: invertir)
    telefono_str = safe_attr(propietario, 'celular')  # ahora muestra el celular en el campo "Teléfono"
    hora_inicio_str = safe_attr(mantenimiento, 'hora_inicio')
    pdf.cell(25, LINE_HEIGHT, "Teléfono:", 1, 0, 'L')
    pdf.cell(20, LINE_HEIGHT, telefono_str, 1, 0, 'L')
    pdf.cell(30, LINE_HEIGHT, "Hora Inicio:", 1, 0, 'L')
    pdf.cell(25, LINE_HEIGHT, hora_inicio_str, 1, 1, 'L')
    
    # Fila 4: Email y Celular
    pdf.set_x(10)
    pdf.cell(FIELD_LABEL_WIDTH, LINE_HEIGHT, "E-mail:", 1, 0, 'L')
    pdf.cell(60, LINE_HEIGHT, safe_attr(propietario, 'email'), 1, 0, 'L')

    # Celular y Hora Final (mostrar el TELEFONO en Celular según petición: invertir)
    pdf.cell(25, LINE_HEIGHT, "Celular:", 1, 0, 'L')
    celular_str = safe_attr(propietario, 'contacto')  # ahora muestra el teléfono en el campo "Celular"
    pdf.cell(20, LINE_HEIGHT, celular_str, 1, 0, 'L')
    hora_final_str = safe_attr(mantenimiento, 'hora_fin')
    pdf.cell(30, LINE_HEIGHT, "Hora Final:", 1, 0, 'L')
    pdf.cell(25, LINE_HEIGHT, hora_final_str, 1, 1, 'L')

    # ----------------------------------------------------
    # II. ESPECIFICACIONES TÉCNICAS (Tractor)
    # ----------------------------------------------------
    pdf.ln(2)
    pdf.set_fill_color(*HEADER_BG)
    pdf.set_font(FONT_FAMILY, 'B', 10)
    pdf.set_x(10)
    pdf.cell(CONTENT_WIDTH, 7, "I. ESPECIFICACIONES TÉCNICAS", 1, 1, 'C', 1)
    
    pdf.set_font(FONT_FAMILY, size=9)
    
    # Fila 1: Equipo / Serie Equipo / Marca
    pdf.set_x(10)
    pdf.cell(FIELD_LABEL_WIDTH, LINE_HEIGHT, "Equipo:", 1, 0, 'L')
    pdf.cell(40, LINE_HEIGHT, safe_attr(tractor, 'equipo'), 1, 0, 'L')
    pdf.cell(30, LINE_HEIGHT, "Serie de equipo:", 1, 0, 'L')
    pdf.cell(40, LINE_HEIGHT, safe_attr(tractor, 'serie'), 1, 0, 'L')
    pdf.cell(20, LINE_HEIGHT, "Marca:", 1, 0, 'L')
    pdf.cell(30, LINE_HEIGHT, safe_attr(tractor, 'marca'), 1, 1, 'L')
    
    # Fila 2: Modelo
    pdf.set_x(10)
    pdf.cell(FIELD_LABEL_WIDTH, LINE_HEIGHT, "Modelo:", 1, 0, 'L')
    pdf.cell(FIELD_DATA_WIDTH, LINE_HEIGHT, safe_attr(tractor, 'modelo'), 0, 0, 'L')
    # Mover Horometro a la posición derecha
    pdf.set_x(150)
    pdf.cell(20, LINE_HEIGHT, "Horometro:", 1, 0, 'L')
    pdf.cell(CONTENT_WIDTH - FIELD_LABEL_WIDTH - FIELD_DATA_WIDTH - 35 - 60, LINE_HEIGHT, safe_attr(mantenimiento, 'horometro'), 1, 1, 'L')

    # Fila 3: Técnico y Serie Motor en una fila
    pdf.set_x(10)
    pdf.cell(FIELD_LABEL_WIDTH, LINE_HEIGHT, "Técnico Nombre:", 1, 0, 'L')
    pdf.cell(70, LINE_HEIGHT, safe_field(tecnico_nombre), 1, 0, 'L')
    pdf.cell(40, LINE_HEIGHT, "Serie Motor:", 1, 0, 'L')
    pdf.cell(50, LINE_HEIGHT, safe_attr(tractor, 'motor_serie'), 1, 1, 'L')

    # ----------------------------------------------------
    # III. TIPOS DE SERVICIO (marcado automático y texto si no coincide)
    # ----------------------------------------------------
    pdf.ln(2)
    pdf.set_fill_color(*HEADER_BG)
    pdf.set_font(FONT_FAMILY, 'B', 10)
    pdf.set_x(10)

    pdf.set_font(FONT_FAMILY, size=9)

    # Tipo de servicio desde el modelo
    requerimiento = safe_field(getattr(mantenimiento, 'requerimiento', '')).strip()
    requerimiento_lower = requerimiento.lower()

    # Tipos principales que tienen su cuadro
    TIPO_SERVICIOS = [
        "Mantenimiento",
        "Entrega Técnica",
        "Reparación",
        "Garantía",
        "PDI",
        "Otros"
    ]

    BOX_SIZE = 4
    CELL_WIDTH = CONTENT_WIDTH / len(TIPO_SERVICIOS)
    pdf.set_x(10)

    # Determinar si el requerimiento coincide exactamente con alguno de los tipos principales
    match_principal = next(
        (t for t in TIPO_SERVICIOS if t.lower() == requerimiento_lower),
        None
    )

    for idx, label in enumerate(TIPO_SERVICIOS):
        x_start = pdf.get_x()
        label_clean = label.strip().lower()

        # Se marca con X solo si coincide con el requerimiento
        is_checked = match_principal and (label_clean == match_principal.lower())

        if label_clean == "otros":
            # Recuadro y texto para "Otros"
            RECT_WIDTH = 20
            pdf.cell(CELL_WIDTH - RECT_WIDTH - 4, LINE_HEIGHT, label, 0, 0, 'L')

            box_x = x_start + (CELL_WIDTH - RECT_WIDTH - 4) + 4
            rect_y = pdf.get_y() + (LINE_HEIGHT - BOX_SIZE) / 2

            # Dibujar cuadro de "Otros"
            pdf.rect(box_x, rect_y, RECT_WIDTH, BOX_SIZE)

            # Si no coincide con ningún tipo, escribir el requerimiento DENTRO del cuadro
            if not match_principal and requerimiento:
                pdf.set_font(FONT_FAMILY, '', 8)  # letra más pequeña para que entre
                text_x = box_x + 1.2  # pequeño margen interno
                text_y = rect_y + BOX_SIZE - 1  # ajusta verticalmente dentro del cuadro
                pdf.text(text_x, text_y, requerimiento[:12])  # corta si es muy largo
                pdf.set_font(FONT_FAMILY, size=9)

            pdf.cell(RECT_WIDTH + 4, LINE_HEIGHT, '', 0, 0, 'L')


        else:
            # Casillas normales (estas sí pueden tener X)
            pdf.cell(CELL_WIDTH - BOX_SIZE - 4, LINE_HEIGHT, label, 0, 0, 'L')
            box_x = x_start + CELL_WIDTH - BOX_SIZE - 2
            box_y = pdf.get_y() + (LINE_HEIGHT - BOX_SIZE) / 2
            pdf.rect(box_x, box_y, BOX_SIZE, BOX_SIZE)
            if is_checked:
                pdf.set_font(FONT_FAMILY, 'B', 10)
                pdf.text(box_x + 1, box_y + BOX_SIZE - 0.5, "X")
                pdf.set_font(FONT_FAMILY, size=9)
            pdf.cell(BOX_SIZE + 4, LINE_HEIGHT, '', 0, 0, 'L')

    pdf.ln(LINE_HEIGHT)


    
    # ----------------------------------------------------
    # II. DATOS DEL SERVICIO (Versión Corregida)
    # ----------------------------------------------------
    pdf.ln(2)
    pdf.set_fill_color(*HEADER_BG)
    pdf.set_font(FONT_FAMILY, 'B', 10)
    pdf.set_x(10)
    pdf.cell(CONTENT_WIDTH, 7, "II. DATOS DEL SERVICIO", 1, 1, 'C', 1) 
        
    pdf.set_font(FONT_FAMILY, size=9)
    acciones_raw = getattr(mantenimiento, 'observacion_mecanico', None)
    # Aquí se usa el campo 'observacion_mecanico' para el texto
    acciones = safe_field(acciones_raw) if acciones_raw is not None else ""
        
    # Altura Mínima deseada (40mm)
    h_acciones_min = 20
    x_start = pdf.get_x()
    y_start = pdf.get_y()
        
    # 1. Imprimir el texto con multi_cell *sin borde* (borde=0) para que fluya
    pdf.set_xy(x_start, y_start) 
    pdf.multi_cell(CONTENT_WIDTH, LINE_HEIGHT, acciones, 0, 'L', fill=0)

    # 2. Obtener la coordenada Y donde terminó la impresión
    y_end_multicell = pdf.get_y()
    altura_real = y_end_multicell - y_start

    # 3. Determinar la altura final, que es el máximo entre la altura real y la mínima deseada
    altura_final = max(altura_real, h_acciones_min)
        
    # 4. Volver a Y_start y dibujar el rectángulo de borde para la altura final
    pdf.set_xy(x_start, y_start) 
    pdf.rect(x_start, y_start, CONTENT_WIDTH, altura_final)
        
    # 5. Avanzar el cursor a la posición final
    pdf.set_y(y_start + altura_final)
        
    # Encabezado de la tabla de repuestos (dinámico, soporta paginación)
    def print_repuestos_section_header():
        pdf.ln(2)
        pdf.set_fill_color(*HEADER_BG)
        pdf.set_font(FONT_FAMILY, 'B', 10)
        pdf.set_x(10)
        pdf.cell(CONTENT_WIDTH, 7, "III. REPUESTOS Y/O INSUMOS", 1, 1, 'C', 1)

    def print_repuestos_table_header():
        pdf.set_font(FONT_FAMILY, 'B', 8)
        pdf.set_x(10)
        pdf.cell(30, 5, "CÓDIGO", 1, 0, 'C', 1)
        pdf.cell(100, 5, "DESCRIPCIÓN", 1, 0, 'C', 1)
        pdf.cell(30, 5, "UNIDAD DE MEDIDA", 1, 0, 'C', 1)
        pdf.cell(30, 5, "CANT.", 1, 1, 'C', 1)
        pdf.set_font(FONT_FAMILY, size=8)

    # Preparar datos
    try:
        repuestos = list(getattr(mantenimiento, 'repuestos_insumos', []) or [])
    except Exception:
        repuestos = []

    row_height = 5
    printable_bottom = pdf.h - pdf.b_margin
    rows_per_page = 14  # paginar después de 15 filas por página

    # Imprimir sección + encabezado inicial
    print_repuestos_section_header()
    print_repuestos_table_header()

    rows_on_current_page = 0

    if repuestos:
        for idx, item in enumerate(repuestos):
            # Si ya imprimimos rows_per_page filas en esta página, saltar a la siguiente
            if rows_on_current_page >= rows_per_page or pdf.get_y() + row_height > printable_bottom:
                # completar con filas vacías la página actual si está parcialmente llena
                if rows_on_current_page > 0 and rows_on_current_page < rows_per_page:
                    remaining = rows_per_page - rows_on_current_page
                    for _ in range(remaining):
                        if pdf.get_y() + row_height > printable_bottom:
                            pdf.add_page()
                            print_repuestos_section_header()
                            print_repuestos_table_header()
                        pdf.set_x(10)
                        pdf.cell(30, row_height, "", 1, 0, 'C')
                        pdf.cell(100, row_height, "", 1, 0, 'L')
                        pdf.cell(30, row_height, "", 1, 0, 'C')
                        pdf.cell(30, row_height, "", 1, 1, 'C')
                pdf.add_page()
                print_repuestos_section_header()
                print_repuestos_table_header()
                rows_on_current_page = 0

            codigo = safe_field(getattr(item, 'codigo', ''))
            descripcion = safe_field(getattr(item, 'descripcion', ''))
            unidad = safe_field(getattr(item, 'unidad_medida', ''))
            cantidad = safe_field(getattr(item, 'cantidad', ''))

            pdf.set_x(10)
            pdf.cell(30, row_height, codigo, 1, 0, 'C')
            pdf.cell(100, row_height, descripcion, 1, 0, 'L')
            pdf.cell(30, row_height, unidad, 1, 0, 'C')
            pdf.cell(30, row_height, cantidad, 1, 1, 'C')

            rows_on_current_page += 1

        # Después de imprimir todos los repuestos, rellenar la última página hasta rows_per_page
        if rows_on_current_page > 0 and rows_on_current_page < rows_per_page:
            remaining = rows_per_page - rows_on_current_page
            for _ in range(remaining):
                if pdf.get_y() + row_height > printable_bottom:
                    pdf.add_page()
                    print_repuestos_section_header()
                    print_repuestos_table_header()
                pdf.set_x(10)
                pdf.cell(30, row_height, "", 1, 0, 'C')
                pdf.cell(100, row_height, "", 1, 0, 'L')
                pdf.cell(30, row_height, "", 1, 0, 'C')
                pdf.cell(30, row_height, "", 1, 1, 'C')
    else:
        # Si no hay repuestos, imprimir rows_per_page filas vacías en la primera página
        for _ in range(rows_per_page):
            if pdf.get_y() + row_height > printable_bottom:
                pdf.add_page()
                print_repuestos_section_header()
                print_repuestos_table_header()
            pdf.set_x(10)
            pdf.cell(30, row_height, "", 1, 0, 'C')
            pdf.cell(100, row_height, "", 1, 0, 'L')
            pdf.cell(30, row_height, "", 1, 0, 'C')
            pdf.cell(30, row_height, "", 1, 1, 'C')
        
    # ----------------------------------------------------
    # V. RECOMENDACIONES Y/O SUGERENCIAS (Con altura mínima y texto integrado)
    # ----------------------------------------------------
    pdf.ln(2)
    pdf.set_fill_color(*HEADER_BG)
    pdf.set_font(FONT_FAMILY, 'B', 10)
    pdf.set_x(10)
    pdf.cell(CONTENT_WIDTH, 7, "IV. RECOMENDACIONES Y/O SUGERENCIAS", 1, 1, 'C', 1)

    pdf.set_font(FONT_FAMILY, size=9)
    recomendaciones = safe_field(getattr(mantenimiento, 'recomendaciones', None)) or ""

    # Altura Mínima deseada (30mm)
    h_recomendaciones_min = 15
    x_start = pdf.get_x()
    y_start = pdf.get_y()

    # Imprimir el texto que fluye (sin borde inicialmente)
    pdf.set_xy(x_start, y_start)
    pdf.multi_cell(CONTENT_WIDTH, LINE_HEIGHT, recomendaciones, 0, 'L', fill=0)

    # Mover el cursor a la posición correcta después de la multi_cell()
    y_end_multicell = pdf.get_y()
    altura_real = y_end_multicell - y_start

    # Si la altura real es menor que la mínima deseada, forzamos el avance y redibujamos el borde.
    if altura_real < h_recomendaciones_min:
        # Paso 1: Retroceder a Y_start
        pdf.set_y(y_start)
        # Paso 2: Dibujar un rectángulo completo que abarque la altura mínima.
        pdf.rect(x_start, y_start, CONTENT_WIDTH, h_recomendaciones_min)
        # Paso 3: Volver a poner el texto dentro del rectángulo
        pdf.set_xy(x_start, y_start)
        pdf.multi_cell(CONTENT_WIDTH, LINE_HEIGHT, recomendaciones, 0, 'L', fill=0) # borde=0

        # Paso 4: Avanzar el cursor a la posición correcta
        pdf.set_y(y_start + h_recomendaciones_min)
    # Si la altura real es mayor o igual a la mínima, solo necesitamos dibujar el rectángulo de borde
    else:
        pdf.set_y(y_start) # Retrocede
        pdf.rect(x_start, y_start, CONTENT_WIDTH, altura_real)
        pdf.set_y(y_end_multicell) # Avanza el cursor

    # ----------------------------------------------------
    # V. CALIFICACIÓN DEL CLIENTE (MODIFICADA)
    # ----------------------------------------------------

    # Preparar datos de calificación
    calificacion_str = safe_field(getattr(mantenimiento, 'calificacion_servicio', None)).strip()
    comentario_str = safe_field(getattr(mantenimiento, 'comentario_servicio', None)) or ""

    is_insatisfactorio = calificacion_str.lower() == 'insatisfactorio'
    is_satisfactorio = calificacion_str.lower() == 'satisfactorio'
    is_bueno = calificacion_str.lower() == 'bueno'
    is_excelente = calificacion_str.lower() == 'excelente'


    pdf.ln(2)
    pdf.set_fill_color(*HEADER_BG)
    pdf.set_font(FONT_FAMILY, 'B', 10)
    pdf.set_x(10)
    pdf.cell(CONTENT_WIDTH, 7, "V. CALIFICACIÓN DEL CLIENTE", 1, 1, 'C', 1)
    
    # Tabla de comentario y calificación
    pdf.set_font(FONT_FAMILY, 'B', 9)
    
    # Encabezados de columnas
    pdf.set_x(10)
    pdf.cell(CONTENT_WIDTH/2, 7, "Comentario del Servicio", 1, 0, 'C')
    pdf.cell(CONTENT_WIDTH/2, 7, "Calificación del Servicio", 1, 1, 'C')
    
    # Constantes para la tabla de calificación
    CHECK_WIDTH = 7
    TEXT_WIDTH = (CONTENT_WIDTH/4 - CHECK_WIDTH)
    CELL_HEIGHT = 7 
    TOTAL_CELL_HEIGHT = CELL_HEIGHT * 2
    # BOX_SIZE=4 viene de la sección III, se usa para centrar la 'X' verticalmente
    BOX_SIZE = 4 
    X_MARK_HEIGHT_OFFSET = 4.5 # Offset desde el tope de la celda de 7mm (aprox. centro para baseline de la X)
    w_comment = CONTENT_WIDTH/2

    pdf.set_font(FONT_FAMILY, size=9)
    
    # ----------------------------------------------------
    # 1. Izquierda: Comentario del Servicio (con multi_cell)
    # ----------------------------------------------------
    x_start_comment = 10
    y_start_comment = pdf.get_y()

    # Dibujar la celda grande vacía para el borde (altura 14mm) y mantener el cursor en la línea
    pdf.set_x(x_start_comment)
    pdf.cell(w_comment, TOTAL_CELL_HEIGHT, "", 1, 0, 'L') 

    # Imprimir el texto del comentario con multi_cell DENTRO de la caja
    pdf.set_xy(x_start_comment + 1, y_start_comment + 1) # Mover ligeramente adentro
    pdf.multi_cell(w_comment - 2, 4, comentario_str, 0, 'L', fill=0) # Usar altura 4mm para el salto de línea

    # Restaurar la posición Y para continuar dibujando la derecha
    pdf.set_y(y_start_comment) 

    # ----------------------------------------------------
    # 2. Derecha: Calificaciones (con 'X' si corresponde)
    # ----------------------------------------------------
    
    # Fila 1 de calificaciones (Insatisfactorio / Bueno)
    pdf.set_x(10 + w_comment) # Mover al inicio de la columna derecha
    current_y_1 = pdf.get_y()

    # --- Insatisfactorio ---
    box_x_1 = pdf.get_x()
    pdf.cell(CHECK_WIDTH, CELL_HEIGHT, "", 1, 0, 'C')
    if is_insatisfactorio:
        pdf.set_font(FONT_FAMILY, 'B', 10)
        # Posición Y para la 'X' (alrededor del centro de la celda)
        pdf.text(box_x_1 + 1.5, current_y_1 + X_MARK_HEIGHT_OFFSET, "X") 
        pdf.set_font(FONT_FAMILY, size=9)
    pdf.cell(TEXT_WIDTH, CELL_HEIGHT, "Insatisfactorio", 1, 0, 'C')

    # --- Bueno ---
    box_x_2 = pdf.get_x()
    pdf.cell(CHECK_WIDTH, CELL_HEIGHT, "", 1, 0, 'C')
    if is_bueno:
        pdf.set_font(FONT_FAMILY, 'B', 10)
        pdf.text(box_x_2 + 1.5, current_y_1 + X_MARK_HEIGHT_OFFSET, "X")
        pdf.set_font(FONT_FAMILY, size=9)
    pdf.cell(TEXT_WIDTH, CELL_HEIGHT, "Bueno", 1, 1, 'C') # Salto de línea de 7mm

    # Fila 2 de calificaciones (Satisfactorio / Excelente)
    pdf.set_x(10 + w_comment) 
    current_y_2 = pdf.get_y()

    # --- Satisfactorio ---
    box_x_3 = pdf.get_x()
    pdf.cell(CHECK_WIDTH, CELL_HEIGHT, "", 1, 0, 'C')
    if is_satisfactorio:
        pdf.set_font(FONT_FAMILY, 'B', 10)
        pdf.text(box_x_3 + 1.5, current_y_2 + X_MARK_HEIGHT_OFFSET, "X")
        pdf.set_font(FONT_FAMILY, size=9)
    pdf.cell(TEXT_WIDTH, CELL_HEIGHT, "Satisfactorio", 1, 0, 'C')

    # --- Excelente ---
    box_x_4 = pdf.get_x()
    pdf.cell(CHECK_WIDTH, CELL_HEIGHT, "", 1, 0, 'C')
    if is_excelente:
        pdf.set_font(FONT_FAMILY, 'B', 10)
        pdf.text(box_x_4 + 1.5, current_y_2 + X_MARK_HEIGHT_OFFSET, "X")
        pdf.set_font(FONT_FAMILY, size=9)
    pdf.cell(TEXT_WIDTH, CELL_HEIGHT, "Excelente", 1, 1, 'C')
    # ----------------------------------------------------
    
    # ----------------------------------------------------
    # VI. SECCIÓN DE FIRMAS (Tabla Completa con fondo azul)
    # ----------------------------------------------------
    pdf.ln(2)

    sig_x = 10
    sig_y = pdf.get_y()
    sig_w = CONTENT_WIDTH
    sig_h_title = 6 
    sig_h_firma = 20
    col_w = sig_w / 3.0

    # 1. Títulos de la tabla con borde completo (1) y color de relleno (1)
    pdf.set_fill_color(*HEADER_BG) # <-- APLICA EL COLOR DE FONDO AZUL
    pdf.set_font(FONT_FAMILY, 'B', 9)
    pdf.set_line_width(0.3) 

    pdf.set_x(sig_x)
    # '1' en el parámetro de relleno (fill) activa el color de fondo azul
    pdf.cell(col_w, sig_h_title, "TÉCNICO", 1, 0, 'C', 1) 
    pdf.cell(col_w, sig_h_title, "JEFE DE TALLER", 1, 0, 'C', 1)
    pdf.cell(col_w, sig_h_title, "CLIENTE", 1, 1, 'C', 1) # '1' aquí hace un salto de línea

    # 2. Filas de espacio para la firma (celdas vacías) - Sin color de relleno
    pdf.set_fill_color(255, 255, 255) # Opcional: Asegurar que el relleno sea blanco para estas celdas
    pdf.set_font(FONT_FAMILY, size=8)

    pdf.set_x(sig_x)
    # Dibuja la celda principal para las firmas con borde completo
    pdf.cell(col_w, sig_h_firma, "", 1, 0, 'C', 0) # fill=0 o sin especificar
    pdf.cell(col_w, sig_h_firma, "", 1, 0, 'C', 0)
    pdf.cell(col_w, sig_h_firma, "", 1, 1, 'C', 0)

    # 3. Añadir texto pequeño "Recibí conforme"
    pdf.set_font(FONT_FAMILY, size=8)
    recibi_x = sig_x + 2*col_w + 4
    recibi_y = sig_y + sig_h_title + sig_h_firma - 5 
    pdf.set_xy(recibi_x, recibi_y)
    pdf.cell(col_w - 8, 5, "Recibí conforme", 0, 0, 'C') 

    pdf.set_line_width(0.0) # Restaurar el grosor de línea por defecto

    # ----------------------------------------------------
    # DEVOLUCIÓN DEL PDF
    # ----------------------------------------------------
    pdf_content = pdf.output(dest='S')
    
    if isinstance(pdf_content, str):
        # La salida de fpdf.output(dest='S') en modo Unicode a veces puede ser bytes,
        # pero si no, la codificación latin-1 es un buen fallback para reportar.
        pdf_bytes = pdf_content.encode('latin-1')
    else:
        pdf_bytes = pdf_content

    pdf_output = BytesIO(pdf_bytes)
    return pdf_output