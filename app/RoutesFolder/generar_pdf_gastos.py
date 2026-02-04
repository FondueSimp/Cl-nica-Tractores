from __future__ import annotations

from io import BytesIO
from datetime import datetime
from decimal import Decimal
import os

from app.RoutesFolder.pdf_utils import SafeFPDF


# Rutas estáticas (logos)
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(CURRENT_DIR)), 'app', 'static')
LOGOS_DIR = os.path.join(STATIC_DIR, 'Images', 'logos')


def _money(val) -> str:
    if val is None:
        return "0.00"
    try:
        if isinstance(val, Decimal):
            v = float(val)
        else:
            v = float(val)
    except Exception:
        return "0.00"
    return f"{v:.2f}"


def generar_pdf_gastos(data: dict) -> BytesIO:
    """Genera PDF tipo "REEMBOLSO DE GASTOS / RENDICIÓN DE ANTICIPO PARA GASTOS".

    data esperado:
      - mantenimiento: Mantenimiento
      - tractor: Tractor | None
      - solicitante: str
      - area: str
      - empresa: str
      - autoriza: str
      - motivo: str
      - imputar_cc: str
      - fecha_salida: date|str
      - fecha_retorno: date|str
      - gastos: list[UtilitarioGasto]
      - anticipo: Decimal|float|str (opcional)
    """

    mantenimiento = data.get('mantenimiento')
    tractor = data.get('tractor')
    gastos = data.get('gastos') or []

    def safe(val) -> str:
        return "" if val is None else str(val)

    def fmt_date(d) -> str:
        if not d:
            return ""
        if hasattr(d, 'strftime'):
            return d.strftime('%d/%m/%Y')
        s = str(d)
        # intenta YYYY-MM-DD
        if len(s) >= 10 and s[4] == '-' and s[7] == '-':
            try:
                y, m, dd = s[:10].split('-')
                return f"{dd}/{m}/{y}"
            except Exception:
                return s
        return s

    total_gastado = sum((g.costo_total or 0) for g in gastos)
    try:
        anticipo = data.get('anticipo')
        anticipo_val = Decimal(str(anticipo)) if anticipo not in (None, "") else Decimal('0')
    except Exception:
        anticipo_val = Decimal('0')

    try:
        total_gastado_val = Decimal(str(total_gastado))
    except Exception:
        total_gastado_val = Decimal('0')

    total_pagar = total_gastado_val - anticipo_val

    pdf = SafeFPDF(orientation='P', unit='mm', format='A4')
    pdf.set_auto_page_break(auto=False)

    # Fuente (reusa patrón del OT)
    try:
        pdf.add_font('DejaVu', '', 'DejaVuSansCondensed.ttf', uni=True)
        pdf.add_font('DejaVu', 'B', 'DejaVuSansCondensed-Bold.ttf', uni=True)
        font = 'DejaVu'
    except Exception:
        font = 'Arial'

    pdf.add_page()

    # Helpers de dibujo
    def rect(x, y, w, h):
        pdf.rect(x, y, w, h)

    def vline(x, y1, y2):
        pdf.line(x, y1, x, y2)

    def hline(x1, y, x2):
        pdf.line(x1, y, x2, y)

    # Márgenes y ancho útil
    x0 = 10
    y0 = 10
    w = 190

    # =========================
    # CABECERA (3 columnas)
    # =========================
    header_h = 20
    rect(x0, y0, w, header_h)
    col1_w = 55
    col3_w = 35
    col2_w = w - col1_w - col3_w
    vline(x0 + col1_w, y0, y0 + header_h)
    vline(x0 + col1_w + col2_w, y0, y0 + header_h)

    # Logo izquierda (según variante)
    # - Orbes: logo2.png
    # - Lovol: logo4.png
    variant = (data.get('variant') or 'orbes').strip().lower()
    # Ajuste de tamaño: ambos más pequeños, y Lovol un poco más.
    logo_h = 8.3 if variant == 'lovol' else 12
    y_logo = y0 + (header_h - logo_h) / 2
    logo_file = 'logo4.png' if variant == 'lovol' else 'logo2.png'
    logo_path = os.path.join(LOGOS_DIR, logo_file)
    try:
        if os.path.exists(logo_path):
            pdf.image(logo_path, x=x0 + 2, y=y_logo, h=logo_h)
    except Exception:
        pass

    # Título centro
    pdf.set_font(font, 'B', 9)
    pdf.set_xy(x0 + col1_w, y0 + 2)
    pdf.multi_cell(col2_w, 5, "REEMBOLSO DE GASTOS / RENDICIÓN DE ANTICIPO PARA GASTOS", border=0, align='C')

    # Formato Administrativo derecha
    pdf.set_font(font, '', 8)
    pdf.set_xy(x0 + col1_w + col2_w, y0 + 6)
    pdf.multi_cell(col3_w, 4, "Formato\nAdministrativo", border=0, align='C')

    # =========================
    # DATOS (bloque)
    # =========================
    y = y0 + header_h + 2
    data_h = 26
    rect(x0, y, w, data_h)

    # 4 filas
    row_h = data_h / 4
    for i in range(1, 4):
        hline(x0, y + row_h * i, x0 + w)

    # columnas: izquierda grande, derecha pequeña
    split_x = x0 + 140
    vline(split_x, y, y + data_h)

    # Solicitante: Técnico Principal del servicio/OT
    solicitante = safe(
        data.get('solicitante')
        or (getattr(getattr(mantenimiento, 'tecnico_principal', None), 'nombre_persona', None) if mantenimiento else None)
        or ''
    )
    area = safe(data.get('area') or 'POSTVENTA')
    empresa = safe(data.get('empresa') or 'LOVOL PERU')
    autoriza = safe(data.get('autoriza') or '')

    # Motivo del gasto: Tipo de Servicio (requerimiento)
    motivo = safe(data.get('motivo') or (getattr(mantenimiento, 'requerimiento', None) if mantenimiento else '') or '')

    imputar_cc = safe(data.get('imputar_cc') or '')
    # Fechas desde el servicio/OT
    fecha_salida = fmt_date(data.get('fecha_salida') or (getattr(mantenimiento, 'fecha_inicio', None) if mantenimiento else None))
    fecha_retorno = fmt_date(data.get('fecha_retorno') or (getattr(mantenimiento, 'fecha_fin', None) if mantenimiento else None))

    def write_row(i, left_label, left_value, right_label=None, right_value=None):
        yy = y + row_h * i
        pad = 1.5
        # Ancho útil del bloque izquierdo (sin invadir la columna derecha)
        left_block_w = (split_x - (x0 + 2))  # 140 - 2 = 138mm
        # Evitar que etiquetas largas (p.ej. 'Motivo del Gasto:') se monten sobre el valor
        label_w = 25 if len(str(left_label)) > 12 else 20
        if label_w > left_block_w - 10:
            label_w = max(20, int(left_block_w * 0.4))
        value_w = left_block_w - label_w

        pdf.set_font(font, 'B', 8)
        pdf.set_xy(x0 + 2, yy + pad)
        pdf.cell(label_w, 4, left_label, 0, 0, 'L')
        pdf.set_font(font, '', 8)
        pdf.cell(value_w, 4, left_value, 0, 0, 'L')
        if right_label is not None:
            pdf.set_font(font, 'B', 8)
            pdf.set_xy(split_x + 2, yy + pad)
            pdf.cell(16, 4, right_label, 0, 0, 'L')
            pdf.set_font(font, '', 8)
            pdf.set_xy(split_x + 18, yy + pad)
            pdf.cell(w - (split_x - x0) - 20, 4, right_value or "", 0, 0, 'L')

    write_row(0, "Solicitante:", solicitante, "Área:", area)
    write_row(1, "Empresa:", empresa, "Autoriza:", autoriza)
    write_row(2, "Motivo del Gasto:", motivo)

    # Fecha Salida (en el cuadro de arriba, lado derecho)
    yy2 = y + row_h * 2
    pdf.set_font(font, 'B', 8)
    pdf.set_xy(split_x + 2, yy2 + 1.5)
    pdf.cell(22, 4, "Fecha Salida:", 0, 0, 'L')
    pdf.set_font(font, '', 8)
    pdf.set_xy(split_x + 24, yy2 + 1.5)
    pdf.cell(24, 4, fecha_salida, 0, 0, 'L')

    # fila 4: Imputar a CC + fechas
    yy = y + row_h * 3
    pdf.set_font(font, 'B', 8)
    pdf.set_xy(x0 + 2, yy + 1.5)
    pdf.cell(20, 4, "Imputar a CC:", 0, 0, 'L')
    pdf.set_font(font, '', 8)
    pdf.cell(118, 4, imputar_cc, 0, 0, 'L')
    # Fecha Retorno (separada, en el cuadro inferior, lado derecho)
    pdf.set_font(font, 'B', 8)
    pdf.set_xy(split_x + 2, yy + 1.5)
    pdf.cell(22, 4, "Fecha Retorno:", 0, 0, 'L')
    pdf.set_font(font, '', 8)
    pdf.set_xy(split_x + 24, yy + 1.5)
    pdf.cell(24, 4, fecha_retorno, 0, 0, 'L')

    # =========================
    # TABLA DE GASTOS
    # =========================
    y_table = y + data_h + 2
    table_h = 145
    rect(x0, y_table, w, table_h)

    col_w = [10, 22, 30, 70, 28, 15, 15]  # total 190
    xs = [x0]
    for cw in col_w[:-1]:
        xs.append(xs[-1] + cw)
    for xcol in xs[1:]:
        vline(xcol, y_table, y_table + table_h)

    header_row_h = 7
    pdf.set_fill_color(230, 230, 230)
    pdf.set_font(font, 'B', 8)
    pdf.set_xy(x0, y_table)
    headers = ["ITEM", "FECHA DOC.", "N DOCUMENTO", "Concepto del Gasto", "Tipo Documento", "Cantidad", "Total"]
    for i, htxt in enumerate(headers):
        pdf.cell(col_w[i], header_row_h, htxt, border=1, ln=0, align='C', fill=True)

    # filas
    pdf.set_font(font, '', 8)
    row_h2 = 6
    max_rows = int((table_h - header_row_h) / row_h2)

    def gasto_val(g, attr):
        return getattr(g, attr, None) if g is not None else None

    def wrap_text(text: str, max_width: float, max_lines: int = 2):
        """Envuelve texto por ancho usando la fuente actual del PDF.

        Mantiene el texto dentro del cuadro (máx. líneas). Si excede, trunca con '…'.
        """
        s = safe(text).strip()
        if not s:
            return [""]

        words = s.split()
        lines = []
        current = ""
        truncated = False

        def fits(val: str) -> bool:
            return pdf.get_string_width(val) <= max_width

        i = 0
        while i < len(words):
            word = words[i]
            candidate = word if not current else (current + " " + word)
            if fits(candidate):
                current = candidate
                i += 1
                continue

            # Si el candidato no entra, cerramos la línea actual
            if current:
                lines.append(current)
                current = ""
                if len(lines) >= max_lines:
                    truncated = True
                    break
                continue

            # Palabra muy larga: partirla por caracteres
            part = ""
            for ch in word:
                if fits(part + ch):
                    part += ch
                else:
                    if part:
                        lines.append(part)
                        part = ch
                        if len(lines) >= max_lines:
                            truncated = True
                            break
            if truncated:
                break
            current = part
            i += 1

        if not truncated and current and len(lines) < max_lines:
            lines.append(current)

        if i < len(words):
            truncated = True

        if truncated and lines:
            # añadir ellipsis en la última línea sin exceder el ancho
            last = lines[-1].rstrip()
            ell = "…"
            if not fits(last + ell):
                while last and not fits(last + ell):
                    last = last[:-1].rstrip()
            lines[-1] = (last + ell) if last else ell

        return lines[:max_lines]

    for idx in range(max_rows):
        yy = y_table + header_row_h + row_h2 * idx
        hline(x0, yy, x0 + w)

        if idx < len(gastos):
            g = gastos[idx]
            item = str(idx + 1)
            fecha = fmt_date(gasto_val(g, 'fecha_registro'))
            doc = safe(gasto_val(g, 'nmr_documento'))
            concepto = safe(gasto_val(g, 'concepto_gasto'))
            tipo_doc = safe(gasto_val(g, 'tipo'))
            cantidad = safe(gasto_val(g, 'cantidad'))
            costo = _money(gasto_val(g, 'costo_total'))
        else:
            item = fecha = doc = concepto = tipo_doc = cantidad = costo = ""

        # Render por columnas, con ajuste de línea solo para "Concepto del Gasto"
        x = x0
        pdf.set_xy(x, yy)
        pdf.cell(col_w[0], row_h2, item, border=0, ln=0, align='C')
        x += col_w[0]
        pdf.set_xy(x, yy)
        pdf.cell(col_w[1], row_h2, fecha, border=0, ln=0, align='C')
        x += col_w[1]
        pdf.set_xy(x, yy)
        pdf.cell(col_w[2], row_h2, doc, border=0, ln=0, align='C')
        x += col_w[2]

        # Concepto con wrap (máx 2 líneas) dentro del mismo cuadro
        concepto_lines = wrap_text(concepto, max_width=col_w[3] - 2, max_lines=2)
        pdf.set_xy(x + 1, yy)
        pdf.multi_cell(col_w[3] - 2, row_h2 / 2, "\n".join(concepto_lines), border=0, align='L')
        x += col_w[3]

        # Volver a la línea para el resto de columnas
        pdf.set_xy(x, yy)
        pdf.cell(col_w[4], row_h2, tipo_doc, border=0, ln=0, align='C')
        x += col_w[4]
        pdf.set_xy(x, yy)
        pdf.cell(col_w[5], row_h2, cantidad, border=0, ln=0, align='C')
        x += col_w[5]
        pdf.set_xy(x, yy)
        pdf.cell(col_w[6], row_h2, costo, border=0, ln=0, align='R')

    # línea final
    hline(x0, y_table + table_h, x0 + w)

    # =========================
    # PIE: nota + totales
    # =========================
    y_footer = y_table + table_h + 2

    pdf.set_font(font, '', 7)
    pdf.set_xy(x0, y_footer)
    pdf.cell(130, 4, "* Adjuntar los comprobantes por cada consumo, solo son válidos facturas o boletas.", 0, 0, 'L')

    totals_w = 50
    # Un poco más alto para que la línea inferior no quede pegada al texto
    totals_h = 16
    rect(x0 + w - totals_w, y_footer - 1, totals_w, totals_h)

    pdf.set_font(font, 'B', 8)
    pdf.set_xy(x0 + w - totals_w + 2, y_footer)
    pdf.cell(30, 4, "Total Gastado", 0, 0, 'L')
    pdf.set_font(font, '', 8)
    pdf.set_xy(x0 + w - 18, y_footer)
    pdf.cell(16, 4, f"S/{_money(total_gastado_val)}", 0, 0, 'R')

    pdf.set_font(font, 'B', 8)
    pdf.set_xy(x0 + w - totals_w + 2, y_footer + 5)
    pdf.cell(30, 4, "Anticipo Recibido", 0, 0, 'L')
    pdf.set_font(font, '', 8)
    pdf.set_xy(x0 + w - 18, y_footer + 5)
    pdf.cell(16, 4, f"S/{_money(anticipo_val)}", 0, 0, 'R')

    pdf.set_font(font, 'B', 8)
    pdf.set_xy(x0 + w - totals_w + 2, y_footer + 10)
    pdf.cell(30, 4, "Total a Pagar/Cobrar", 0, 0, 'L')
    pdf.set_font(font, '', 8)
    pdf.set_xy(x0 + w - 18, y_footer + 10)
    pdf.cell(16, 4, f"S/{_money(total_pagar)}", 0, 0, 'R')

    # =========================
    # Firmas
    # =========================
    # Desplazar firmas un poco hacia abajo para mantener el espacio
    y_sign = y_footer + 19
    sign_h = 18
    rect(x0, y_sign, w, sign_h)

    cols = 4
    cw = w / cols
    for i in range(1, cols):
        vline(x0 + cw * i, y_sign, y_sign + sign_h)

    # líneas para firmar
    line_y = y_sign + 11
    for i in range(cols):
        hline(x0 + cw * i + 5, line_y, x0 + cw * (i + 1) - 5)

    labels = ["Solicitante", "Supervisión", "V°B° Gerencia", "Tesorería"]
    pdf.set_font(font, 'B', 8)
    for i, lab in enumerate(labels):
        pdf.set_xy(x0 + cw * i, y_sign + 12.5)
        pdf.cell(cw, 4, lab, 0, 0, 'C')

    # Fecha
    pdf.set_font(font, 'B', 8)
    pdf.set_xy(x0 + w - 45, y_sign + sign_h + 2)
    pdf.cell(12, 4, "FECHA:", 0, 0, 'L')
    pdf.set_font(font, '', 8)
    pdf.cell(25, 4, datetime.now().strftime('%d/%m/%Y'), 0, 0, 'L')

    out = BytesIO()
    result = pdf.output(dest='S')
    if isinstance(result, str):
        out.write(result.encode('latin-1', errors='ignore'))
    else:
        out.write(result)
    out.seek(0)
    return out
