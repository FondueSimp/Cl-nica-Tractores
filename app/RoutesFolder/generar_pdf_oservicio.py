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

def generar_pdf_oservicio(data):
    """
    Genera un PDF de Orden de Trabajo para Otros Servicios.
    
    Args:
        data (dict): Diccionario con los siguientes campos:
            - 'oservicio': objeto Oservicios con los datos del servicio
            - 'tecnico_nombre': nombre del técnico principal (string)
            - 'variant': (opcional) 'lovol' u otro identificador para logos personalizados
    """
    # Desempaquetar los datos
    oservicio = data['oservicio']
    tecnico_nombre = data.get('tecnico_nombre', '')

    # Helper para asegurar que nunca pasemos None a FPDF
    def safe_field(val):
        return str(val) if val is not None else ''

    def safe_attr(obj, attr):
        return safe_field(getattr(obj, attr, ''))

    # Inicializar el PDF
    pdf = SafeFPDF(orientation='P', unit='mm', format='A4')
    pdf.set_auto_page_break(auto=True, margin=15)
    
    # Manejo de fuentes para caracteres especiales
    FONT_FAMILY = 'Arial'
    try:
        font_path = os.path.join(STATIC_DIR, 'fonts', 'DejaVuSansCondensed.ttf')
        if os.path.exists(font_path):
            pdf.add_font('DejaVuSansCondensed', '', font_path, uni=True)
            pdf.add_font('DejaVuSansCondensed', 'B', font_path, uni=True)
            FONT_FAMILY = 'DejaVuSansCondensed'
    except Exception:
        # Si no se encuentra la fuente, usar Arial por defecto
        pass
        
    pdf.add_page()
    
    # Definir colores y estilos
    HEADER_BG = (200, 220, 255) # Color de fondo para encabezados (azul claro)
    FIELD_LABEL_WIDTH = 30
    FIELD_DATA_WIDTH = 65
    LINE_HEIGHT = 5
    
    # ----------------------------------------------------
    # LOGOS Y CABECERA (soporta variantes)
    # ----------------------------------------------------
    variant = data.get('variant')

    # Configuración por defecto
    logo_height = 15
    margin_top = 5
    x_positions = [10, 68, 133]
    logo_files = ['logo1.png', 'logo2.png', 'logo3.png']
    logos_cargados = False

    if variant == 'lovol':
        # Configuración específica para variante Lovol
        # Usa logo4.png centrado (igual que Mantenimientos)
        single_logo = 'logo4.png'
        logo_path = os.path.join(LOGOS_DIR, single_logo)
        
        if os.path.exists(logo_path):
            # Centrar el logo
            display_width_est = 88  # estimación en mm del ancho
            x_center = (pdf.w - display_width_est) / 2
            try:
                pdf.image(logo_path, x=x_center, y=margin_top, h=logo_height)
                logos_cargados = True
            except Exception as e:
                print(f"Error al cargar logo Lovol {single_logo}: {e}")
        
        if not logos_cargados:
            print(f"Logo Lovol no encontrado: {logo_path}")
            print("Intentando con logos estándar como respaldo...")
            # Fallback a logos estándar
            for idx, (x_pos, logo_file_std) in enumerate(zip(x_positions, ['logo1.png', 'logo2.png', 'logo3.png'])):
                logo_path_std = os.path.join(LOGOS_DIR, logo_file_std)
                if os.path.exists(logo_path_std):
                    try:
                        pdf.image(logo_path_std, x=x_pos, y=margin_top, h=logo_height)
                        logos_cargados = True
                    except Exception:
                        pass
    else:
        # Comportamiento por defecto: tres logos distribuidos horizontalmente
        for idx, (x_pos, logo_file) in enumerate(zip(x_positions, logo_files)):
            logo_path = os.path.join(LOGOS_DIR, logo_file)
            if os.path.exists(logo_path):
                try:
                    pdf.image(logo_path, x=x_pos, y=margin_top, h=logo_height)
                    logos_cargados = True
                except Exception as e:
                    print(f"Error al cargar logo {logo_file}: {e}")
            else:
                print(f"Logo no encontrado: {logo_path}")

    # Espaciado después de los logos (ajustado para evitar colisión con el título)
    if logos_cargados:
        pdf.ln(logo_height -4)  # Espacio = altura de logo + 3mm de margen
    else:
        pdf.ln(5)  # Espacio mínimo si no hay logos

    # Título principal (centrado)
    pdf.set_font(FONT_FAMILY, 'B', 14)
    pdf.cell(200, 8, "ORDEN DE TRABAJO - OTROS SERVICIOS", 0, 0, 'C')
    # Número de OT (Alineado a la derecha)
    pdf.set_font(FONT_FAMILY, 'B', 10)
    ot_str = safe_attr(oservicio, 'OT')
    pdf.cell(-50, 8, f"Nº {ot_str}", 0, 1, 'C')
    pdf.ln(3)

    # ----------------------------------------------------
    # I. DATOS DEL SERVICIO
    # ----------------------------------------------------
    pdf.set_fill_color(*HEADER_BG)
    pdf.set_font(FONT_FAMILY, 'B', 10)
    pdf.set_x(10)
    
    pdf.set_font(FONT_FAMILY, size=9)
    
    # Fila 1: Tipo de Servicio / Fecha Inicial
    pdf.set_x(10)
    pdf.cell(FIELD_LABEL_WIDTH, LINE_HEIGHT, "Tipo de Servicio:", 1, 0, 'L')
    pdf.cell(105, LINE_HEIGHT, safe_attr(oservicio, 'tipo_servicio'), 1, 0, 'L')
    
    pdf.cell(30, LINE_HEIGHT, "Fecha de Inicio:", 1, 0, 'L')
    fecha_inicio_str = safe_attr(oservicio, 'fecha_inicio')
    try:
        if oservicio.fecha_inicio:
            fecha_inicio_str = oservicio.fecha_inicio.strftime('%d/%m/%Y')
    except Exception:
        pass
    pdf.cell(25, LINE_HEIGHT, fecha_inicio_str, 1, 1, 'L')
    
    # Fila 2: Requerimiento / Fecha Término
    pdf.set_x(10)
    pdf.cell(FIELD_LABEL_WIDTH, LINE_HEIGHT, "Requerimiento:", 1, 0, 'L')
    pdf.cell(105, LINE_HEIGHT, safe_attr(oservicio, 'requerimiento'), 1, 0, 'L')
    
    pdf.cell(30, LINE_HEIGHT, "Fecha de Termino:", 1, 0, 'L')
    fecha_fin_str = safe_attr(oservicio, 'fecha_fin')
    try:
        if oservicio.fecha_fin:
            fecha_fin_str = oservicio.fecha_fin.strftime('%d/%m/%Y')
    except Exception:
        pass
    pdf.cell(25, LINE_HEIGHT, fecha_fin_str, 1, 1, 'L')

    # Fila 3: Código Requerimiento y Hora Inicio
    pdf.set_x(10)
    pdf.cell(FIELD_LABEL_WIDTH, LINE_HEIGHT, "Cod. Requerimiento:", 1, 0, 'L')
    pdf.cell(60, LINE_HEIGHT, safe_attr(oservicio, 'codigo_requerimiento'), 1, 0, 'L')
    
    pdf.cell(25, LINE_HEIGHT, "Hora Inicio:", 1, 0, 'L')
    hora_inicio_str = safe_attr(oservicio, 'hora_inicio')
    pdf.cell(20, LINE_HEIGHT, hora_inicio_str, 1, 0, 'L')
    pdf.cell(30, LINE_HEIGHT, "Hora Final:", 1, 0, 'L')
    hora_final_str = safe_attr(oservicio, 'hora_fin')
    pdf.cell(25, LINE_HEIGHT, hora_final_str, 1, 1, 'L')

    # Fila 4: Ubicación del Servicio
    pdf.set_x(10)
    pdf.cell(FIELD_LABEL_WIDTH, LINE_HEIGHT, "Ubicación:", 1, 0, 'L')
    ubicacion_completa = f"{safe_attr(oservicio, 'departamento_servicio')} - {safe_attr(oservicio, 'provincia_servicio')} - {safe_attr(oservicio, 'distrito_servicio')}"
    pdf.cell(160, LINE_HEIGHT, ubicacion_completa, 1, 1, 'L')

    # Fila 5: Dirección del Servicio
    pdf.set_x(10)
    pdf.cell(FIELD_LABEL_WIDTH, LINE_HEIGHT, "Dirección:", 1, 0, 'L')
    pdf.cell(160, LINE_HEIGHT, safe_attr(oservicio, 'direccion_servicio'), 1, 1, 'L')

    # ----------------------------------------------------
    # II. DATOS DEL VEHÍCULO
    # ----------------------------------------------------
    pdf.ln(2)
    pdf.set_fill_color(*HEADER_BG)
    pdf.set_font(FONT_FAMILY, 'B', 10)
    pdf.set_x(10)
    pdf.cell(CONTENT_WIDTH, 7, "I. DATOS DEL VEHÍCULO", 1, 1, 'C', 1)
    
    pdf.set_font(FONT_FAMILY, size=9)
    
    # Fila 1: Tipo / Marca / Modelo
    pdf.set_x(10)
    pdf.cell(FIELD_LABEL_WIDTH, LINE_HEIGHT, "Tipo de Vehículo:", 1, 0, 'L')
    pdf.cell(40, LINE_HEIGHT, safe_attr(oservicio, 'tipo_vehiculo'), 1, 0, 'L')
    pdf.cell(20, LINE_HEIGHT, "Marca:", 1, 0, 'L')
    pdf.cell(40, LINE_HEIGHT, safe_attr(oservicio, 'marca'), 1, 0, 'L')
    pdf.cell(20, LINE_HEIGHT, "Modelo:", 1, 0, 'L')
    pdf.cell(40, LINE_HEIGHT, safe_attr(oservicio, 'modelo'), 1, 1, 'L')
    
    # Fila 2: Placa / Técnico
    pdf.set_x(10)
    pdf.cell(FIELD_LABEL_WIDTH, LINE_HEIGHT, "Placa:", 1, 0, 'L')
    pdf.cell(70, LINE_HEIGHT, safe_attr(oservicio, 'placa'), 1, 0, 'L')
    pdf.cell(40, LINE_HEIGHT, "Técnico Responsable:", 1, 0, 'L')
    pdf.cell(50, LINE_HEIGHT, safe_field(tecnico_nombre), 1, 1, 'L')

    # ----------------------------------------------------
    # III. ESTADO DEL SERVICIO
    # ----------------------------------------------------
    pdf.ln(2)
    pdf.set_fill_color(*HEADER_BG)
    pdf.set_font(FONT_FAMILY, 'B', 10)
    pdf.set_x(10)

    pdf.set_font(FONT_FAMILY, size=9)

    # Estado del servicio
    estado = safe_field(getattr(oservicio, 'estado', '')).strip()
    
    ESTADOS = ["Pendiente", "Asignado", "En Curso", "Finalizado", "Cancelado"]
    BOX_SIZE = 4
    CELL_WIDTH = CONTENT_WIDTH / len(ESTADOS)
    
    # Altura de la celda para los estados
    estado_cell_height = 6
    y_start = pdf.get_y()
    
    for idx, label in enumerate(ESTADOS):
        # Posición X de la celda actual
        cell_x = 10 + (idx * CELL_WIDTH)
        
        # Dibujar la celda con borde
        pdf.set_xy(cell_x, y_start)
        pdf.cell(CELL_WIDTH, estado_cell_height, "", 0, 0, 'C')
        
        # Dibujar el checkbox
        box_x = cell_x + 2
        box_y = y_start + 1
        pdf.rect(box_x, box_y, BOX_SIZE, BOX_SIZE)
        
        # Marcar con X si coincide con el estado actual
        if label.lower() == estado.lower():
            pdf.set_font(FONT_FAMILY, 'B', 8)
            pdf.text(box_x + 0.8, box_y + 3.2, "X")
            pdf.set_font(FONT_FAMILY, size=9)
        
        # Escribir el texto del label alineado a la derecha del checkbox
        pdf.set_xy(cell_x + BOX_SIZE + 3, y_start + 1.5)
        pdf.cell(CELL_WIDTH - BOX_SIZE - 3, 4, label, 0, 0, 'L')
    
    pdf.set_y(y_start + estado_cell_height)
    pdf.ln(1)

    # ----------------------------------------------------
    # IV. DESCRIPCIÓN DEL TRABAJO
    # ----------------------------------------------------
    pdf.ln(2)
    pdf.set_fill_color(*HEADER_BG)
    pdf.set_font(FONT_FAMILY, 'B', 10)
    pdf.set_x(10)
    pdf.cell(CONTENT_WIDTH, 7, "III. DESCRIPCIÓN DEL TRABAJO", 1, 1, 'C', 1) 
        
    pdf.set_font(FONT_FAMILY, size=9)
    detalle_raw = getattr(oservicio, 'detalle', None)
    detalle = safe_field(detalle_raw) if detalle_raw is not None else ""
        
    # Altura Mínima deseada (20mm)
    h_detalle_min = 15
    x_start = pdf.get_x()
    y_start = pdf.get_y()
        
    # 1. Imprimir el texto con multi_cell sin borde
    pdf.set_xy(x_start, y_start) 
    pdf.multi_cell(CONTENT_WIDTH, LINE_HEIGHT, detalle, 0, 'L', fill=0)

    # 2. Obtener la coordenada Y donde terminó
    y_end_multicell = pdf.get_y()
    altura_real = y_end_multicell - y_start

    # 3. Determinar la altura final
    altura_final = max(altura_real, h_detalle_min)
        
    # 4. Dibujar el rectángulo de borde
    pdf.set_xy(x_start, y_start) 
    pdf.rect(x_start, y_start, CONTENT_WIDTH, altura_final)
        
    # 5. Avanzar el cursor
    pdf.set_y(y_start + altura_final)

    # ----------------------------------------------------
    # V. OBSERVACIONES DEL MECÁNICO
    # ----------------------------------------------------
    pdf.ln(2)
    pdf.set_fill_color(*HEADER_BG)
    pdf.set_font(FONT_FAMILY, 'B', 10)
    pdf.set_x(10)
    pdf.cell(CONTENT_WIDTH, 7, "IV. OBSERVACIONES DEL MECÁNICO", 1, 1, 'C', 1)
        
    pdf.set_font(FONT_FAMILY, size=9)
    observacion_raw = getattr(oservicio, 'observacion_mecanico', None)
    observacion = safe_field(observacion_raw) if observacion_raw is not None else ""
        
    h_obs_min = 15
    x_start = pdf.get_x()
    y_start = pdf.get_y()
        
    pdf.set_xy(x_start, y_start) 
    pdf.multi_cell(CONTENT_WIDTH, LINE_HEIGHT, observacion, 0, 'L', fill=0)
    y_end_multicell = pdf.get_y()
    altura_real = y_end_multicell - y_start
    altura_final = max(altura_real, h_obs_min)
        
    pdf.set_xy(x_start, y_start) 
    pdf.rect(x_start, y_start, CONTENT_WIDTH, altura_final)
    pdf.set_y(y_start + altura_final)

    # ----------------------------------------------------
    # VI. REPUESTOS E INSUMOS (paginación y 10 filas por página con relleno)
    # ----------------------------------------------------
    def print_repuestos_section_header():
        pdf.ln(2)
        pdf.set_fill_color(*HEADER_BG)
        pdf.set_font(FONT_FAMILY, 'B', 10)
        pdf.set_x(10)
        pdf.cell(CONTENT_WIDTH, 7, "V. REPUESTOS E INSUMOS", 1, 1, 'C', 1)

    def print_repuestos_table_header():
        pdf.set_font(FONT_FAMILY, 'B', 9)
        pdf.set_x(10)
        pdf.cell(20, 5, "Código", 1, 0, 'C', 1)
        pdf.cell(90, 5, "Descripción", 1, 0, 'C', 1)
        pdf.cell(40, 5, "Unidad", 1, 0, 'C', 1)
        pdf.cell(40, 5, "Cantidad", 1, 1, 'C', 1)
        pdf.set_font(FONT_FAMILY, size=9)

    # Obtener repuestos
    try:
        repuestos = list(getattr(oservicio, 'repuestos_insumos', []) or [])
    except Exception:
        repuestos = []

    row_height = 5
    printable_bottom = pdf.h - pdf.b_margin
    rows_per_page = 10  # extender a nueva página después de 10 filas

    print_repuestos_section_header()
    print_repuestos_table_header()

    rows_on_current_page = 0

    if repuestos:
        for item in repuestos:
            # salto de página si se excede
            if rows_on_current_page >= rows_per_page or pdf.get_y() + row_height > printable_bottom:
                # rellenar con filas vacías si quedó a medias
                if 0 < rows_on_current_page < rows_per_page:
                    remaining = rows_per_page - rows_on_current_page
                    for _ in range(remaining):
                        if pdf.get_y() + row_height > printable_bottom:
                            pdf.add_page()
                            print_repuestos_section_header()
                            print_repuestos_table_header()
                        pdf.set_x(10)
                        pdf.cell(20, row_height, "", 1, 0, 'C')
                        pdf.cell(90, row_height, "", 1, 0, 'L')
                        pdf.cell(40, row_height, "", 1, 0, 'C')
                        pdf.cell(40, row_height, "", 1, 1, 'C')
                pdf.add_page()
                print_repuestos_section_header()
                print_repuestos_table_header()
                rows_on_current_page = 0

            codigo = safe_field(getattr(item, 'codigo', ''))
            descripcion = safe_field(getattr(item, 'descripcion', ''))
            unidad = safe_field(getattr(item, 'unidad_medida', ''))
            cantidad = safe_field(getattr(item, 'cantidad', ''))

            pdf.set_x(10)
            pdf.cell(20, row_height, codigo, 1, 0, 'C')
            pdf.cell(90, row_height, descripcion, 1, 0, 'L')
            pdf.cell(40, row_height, unidad, 1, 0, 'C')
            pdf.cell(40, row_height, cantidad, 1, 1, 'C')

            rows_on_current_page += 1

        # completar la última página hasta rows_per_page
        if 0 < rows_on_current_page < rows_per_page:
            remaining = rows_per_page - rows_on_current_page
            for _ in range(remaining):
                if pdf.get_y() + row_height > printable_bottom:
                    pdf.add_page()
                    print_repuestos_section_header()
                    print_repuestos_table_header()
                pdf.set_x(10)
                pdf.cell(20, row_height, "", 1, 0, 'C')
                pdf.cell(90, row_height, "", 1, 0, 'L')
                pdf.cell(40, row_height, "", 1, 0, 'C')
                pdf.cell(40, row_height, "", 1, 1, 'C')
    else:
        # sin repuestos: imprime 10 filas vacías
        for _ in range(rows_per_page):
            if pdf.get_y() + row_height > printable_bottom:
                pdf.add_page()
                print_repuestos_section_header()
                print_repuestos_table_header()
            pdf.set_x(10)
            pdf.cell(20, row_height, "", 1, 0, 'C')
            pdf.cell(90, row_height, "", 1, 0, 'L')
            pdf.cell(40, row_height, "", 1, 0, 'C')
            pdf.cell(40, row_height, "", 1, 1, 'C')

    # ----------------------------------------------------
    # VII. RECOMENDACIONES Y/O SUGERENCIAS
    # ----------------------------------------------------
    pdf.ln(2)
    pdf.set_fill_color(*HEADER_BG)
    pdf.set_font(FONT_FAMILY, 'B', 10)
    pdf.set_x(10)
    pdf.cell(CONTENT_WIDTH, 7, "VI. RECOMENDACIONES Y/O SUGERENCIAS", 1, 1, 'C', 1)

    pdf.set_font(FONT_FAMILY, size=9)
    recomendaciones = safe_field(getattr(oservicio, 'recomendaciones', None)) or ""

    h_reco_min = 15
    x_start = pdf.get_x()
    y_start = pdf.get_y()
    pdf.set_xy(x_start, y_start)
    pdf.multi_cell(CONTENT_WIDTH, LINE_HEIGHT, recomendaciones, 0, 'L', fill=0)
    y_end_multicell = pdf.get_y()
    altura_real = y_end_multicell - y_start
    altura_final = max(altura_real, h_reco_min)
    pdf.set_xy(x_start, y_start)
    pdf.rect(x_start, y_start, CONTENT_WIDTH, altura_final)
    pdf.set_y(y_start + altura_final)

    # ----------------------------------------------------
    # VIII. CALIFICACIÓN DEL CLIENTE
    # ----------------------------------------------------
    calificacion_str = safe_field(getattr(oservicio, 'calificacion_servicio', None)).strip()
    comentario_str = safe_field(getattr(oservicio, 'comentario_servicio', None)) or ""

    is_insatisfactorio = calificacion_str.lower() == 'insatisfactorio'
    is_satisfactorio = calificacion_str.lower() == 'satisfactorio'
    is_bueno = calificacion_str.lower() == 'bueno'
    is_excelente = calificacion_str.lower() == 'excelente'

    pdf.ln(2)
    pdf.set_fill_color(*HEADER_BG)
    pdf.set_font(FONT_FAMILY, 'B', 10)
    pdf.set_x(10)
    pdf.cell(CONTENT_WIDTH, 7, "VII. CALIFICACIÓN DEL CLIENTE", 1, 1, 'C', 1)

    pdf.set_font(FONT_FAMILY, 'B', 9)
    pdf.set_x(10)
    pdf.cell(CONTENT_WIDTH/2, 7, "Comentario del Servicio", 1, 0, 'C')
    pdf.cell(CONTENT_WIDTH/2, 7, "Calificación del Servicio", 1, 1, 'C')

    CHECK_WIDTH = 7
    TEXT_WIDTH = (CONTENT_WIDTH/4 - CHECK_WIDTH)
    CELL_HEIGHT = 7
    TOTAL_CELL_HEIGHT = CELL_HEIGHT * 2
    BOX_SIZE = 3
    X_MARK_HEIGHT_OFFSET = 4.5
    w_comment = CONTENT_WIDTH/2

    pdf.set_font(FONT_FAMILY, size=9)
    # Izquierda: comentario
    x_start_comment = 10
    y_start_comment = pdf.get_y()
    pdf.set_x(x_start_comment)
    pdf.cell(w_comment, TOTAL_CELL_HEIGHT, "", 1, 0, 'L')
    pdf.set_xy(x_start_comment + 1, y_start_comment + 1)
    pdf.multi_cell(w_comment - 2, 4, comentario_str, 0, 'L', fill=0)
    pdf.set_y(y_start_comment)

    # Derecha: calificaciones
    pdf.set_x(10 + w_comment)
    current_y_1 = pdf.get_y()

    # Insatisfactorio
    box_x_1 = pdf.get_x()
    pdf.cell(CHECK_WIDTH, CELL_HEIGHT, "", 1, 0, 'C')
    if is_insatisfactorio:
        pdf.set_font(FONT_FAMILY, 'B', 10)
        pdf.text(box_x_1 + 1.5, current_y_1 + X_MARK_HEIGHT_OFFSET, "X")
        pdf.set_font(FONT_FAMILY, size=9)
    pdf.cell(TEXT_WIDTH, CELL_HEIGHT, "Insatisfactorio", 1, 0, 'C')

    # Bueno
    box_x_2 = pdf.get_x()
    pdf.cell(CHECK_WIDTH, CELL_HEIGHT, "", 1, 0, 'C')
    if is_bueno:
        pdf.set_font(FONT_FAMILY, 'B', 10)
        pdf.text(box_x_2 + 1.5, current_y_1 + X_MARK_HEIGHT_OFFSET, "X")
        pdf.set_font(FONT_FAMILY, size=9)
    pdf.cell(TEXT_WIDTH, CELL_HEIGHT, "Bueno", 1, 1, 'C')

    # Segunda fila
    pdf.set_x(10 + w_comment)
    current_y_2 = pdf.get_y()

    # Satisfactorio
    box_x_3 = pdf.get_x()
    pdf.cell(CHECK_WIDTH, CELL_HEIGHT, "", 1, 0, 'C')
    if is_satisfactorio:
        pdf.set_font(FONT_FAMILY, 'B', 10)
        pdf.text(box_x_3 + 1.5, current_y_2 + X_MARK_HEIGHT_OFFSET, "X")
        pdf.set_font(FONT_FAMILY, size=9)
    pdf.cell(TEXT_WIDTH, CELL_HEIGHT, "Satisfactorio", 1, 0, 'C')

    # Excelente
    box_x_4 = pdf.get_x()
    pdf.cell(CHECK_WIDTH, CELL_HEIGHT, "", 1, 0, 'C')
    if is_excelente:
        pdf.set_font(FONT_FAMILY, 'B', 10)
        pdf.text(box_x_4 + 1.5, current_y_2 + X_MARK_HEIGHT_OFFSET, "X")
        pdf.set_font(FONT_FAMILY, size=9)
    pdf.cell(TEXT_WIDTH, CELL_HEIGHT, "Excelente", 1, 1, 'C')

    # ----------------------------------------------------
    # IX. SECCIÓN DE FIRMAS
    # ----------------------------------------------------
    pdf.ln(2)
    sig_x = 10
    sig_y = pdf.get_y()
    sig_w = CONTENT_WIDTH
    sig_h_title = 6
    sig_h_firma = 20
    col_w = sig_w / 3.0

    pdf.set_fill_color(*HEADER_BG)
    pdf.set_font(FONT_FAMILY, 'B', 9)
    pdf.set_line_width(0.3)

    pdf.set_x(sig_x)
    pdf.cell(col_w, sig_h_title, "TÉCNICO", 1, 0, 'C', 1)
    pdf.cell(col_w, sig_h_title, "JEFE DE TALLER", 1, 0, 'C', 1)
    pdf.cell(col_w, sig_h_title, "CLIENTE", 1, 1, 'C', 1)

    pdf.set_fill_color(255, 255, 255)
    pdf.set_font(FONT_FAMILY, size=8)
    pdf.set_x(sig_x)
    pdf.cell(col_w, sig_h_firma, "", 1, 0, 'C', 0)
    pdf.cell(col_w, sig_h_firma, "", 1, 0, 'C', 0)
    pdf.cell(col_w, sig_h_firma, "", 1, 1, 'C', 0)

    pdf.set_font(FONT_FAMILY, size=8)
    recibi_x = sig_x + 2*col_w + 4
    recibi_y = sig_y + sig_h_title + sig_h_firma - 5
    pdf.set_xy(recibi_x, recibi_y)
    pdf.cell(col_w - 8, 5, "Recibí conforme", 0, 0, 'C')

    pdf.set_line_width(0.0)

    # ----------------------------------------------------
    # DEVOLUCIÓN DEL PDF
    # ----------------------------------------------------
    pdf_content = pdf.output(dest='S')
    if isinstance(pdf_content, str):
        pdf_bytes = pdf_content.encode('latin-1')
    else:
        pdf_bytes = pdf_content
    pdf_output = BytesIO(pdf_bytes)
    return pdf_output
