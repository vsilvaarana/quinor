"""El reporte de discrepancias (HU-15 del Excel, HU-14 del documento) convertido en PDF y en Excel. Criterios 1 y 2.

Los dos archivos llevan lo mismo, la tabla resumen y el grafico de eventos por
dia, porque el gerente reenvia el PDF y trabaja sobre el Excel: si dijeran cosas
distintas, la reunion se iria en averiguar cual tiene razon. El Excel anade dos
hojas que en papel no caben: el desglose por dia y el detalle de cada evento.

Ninguno de los dos lleva imagenes ni enlaces al clip. El reporte sale de la red
interna por correo, y el clip es evidencia con su propio control de acceso
(enlace firmado que caduca, HU-12). Tampoco lleva nada de las personas
detectadas (RN-08).

Los colores son los del dashboard (`.streamlit/config.toml` y `ESTILO`), para
que el PDF se reconozca como salido del mismo sistema.
"""
from __future__ import annotations

import io
from decimal import Decimal

from app.reportes import (COLUMNAS_DE_ESTADO, SEVERIDADES, SIN_SEVERIDAD, TURNOS,
                          Reporte)

# --------------------------------------------------------------- vocabulario
NOMBRE_DEL_TURNO = {clave: nombre for clave, nombre, _i, _f in TURNOS}
NOMBRE_DE_LA_SEVERIDAD = {"alta": "Alta", "media": "Media", "baja": "Baja",
                          SIN_SEVERIDAD: "Sin severidad"}
NOMBRE_DE_LA_COLUMNA = {"confirmado": "Confirmado",
                        "falso_positivo": "Falso positivo",
                        "en_revision": "En revisión", "pendiente": "Pendiente"}
NOMBRE_DEL_ESTADO = {"pendiente": "Pendiente",
                     "pendiente_analisis": "Pendiente de análisis",
                     "en_revision": "En revisión", "confirmado": "Confirmado",
                     "falso_positivo": "Falso positivo", "sin_clip": "Sin clip"}
DIAS_DE_LA_SEMANA = ("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom")

# ------------------------------------------------------------------- colores
VERDE_OSCURO = "1F5C3A"
VERDE_SUAVE = "D5E8DC"
TEXTO = "1E2A23"
TENUE = "5F6B64"
BORDE = "D9D4C7"
SEPARADOR = "E4DFD2"
CREMA = "FAF8F2"
CREMA_LATERAL = "F1EDE2"
COLOR_DE_LA_SEVERIDAD = {"alta": "9B2C14", "media": "A8741A", "baja": "2F5487",
                         SIN_SEVERIDAD: "BDB7A8"}

NOTA_DE_DEFINICIONES = (
    "Falsos positivos: eventos marcados como falso positivo entre los "
    "clasificados (confirmados más falsos positivos). Pérdida: solo faltantes "
    "de peso de eventos confirmados. Pendiente agrupa pendiente, pendiente de "
    "análisis y sin clip.")


# ------------------------------------------------------------------ formatos
def kg(valor: Decimal) -> str:
    """1240.5 -> '1 240,5 kg'. Espacio de miles, como en la pantalla."""
    entero = f"{valor:,.2f}".rstrip("0").rstrip(".")
    return entero.replace(",", " ").replace(".", ",") + " kg"


def porcentaje(tasa: float | None) -> str:
    return "Sin datos" if tasa is None else f"{tasa * 100:.0f} %"


def dia_corto(fecha) -> str:
    return f"{DIAS_DE_LA_SEMANA[fecha.weekday()]} {fecha.day:02d}"


def rango(reporte: Reporte) -> str:
    p = reporte.periodo
    dias = "1 día" if p.dias == 1 else f"{p.dias} días"
    turno = (f"{NOMBRE_DEL_TURNO[p.turno]}" if p.turno else "todos")
    return (f"Periodo: {p.desde:%d/%m/%Y} al {p.hasta:%d/%m/%Y} ({dias}) · "
            f"Turno: {turno}")


def cifras(reporte: Reporte) -> list[tuple[str, str, str]]:
    """(etiqueta, valor, nota) de las cuatro cifras, igual en PDF y Excel."""
    variacion = reporte.variacion
    signo = "+" if variacion > 0 else ""
    return [
        ("Eventos", str(reporte.total),
         f"{signo}{variacion} frente al periodo anterior"),
        ("Pérdida confirmada", kg(reporte.perdida_confirmada_kg),
         f"{reporte.confirmados} eventos confirmados"),
        ("Falsos positivos", porcentaje(reporte.tasa_falsos_positivos),
         f"{reporte.falsos_positivos} de {reporte.clasificados} clasificados"),
        ("Pendientes de revisión", str(reporte.pendientes),
         "Sin abrir por un supervisor"),
    ]


def _filas_de_severidad(reporte: Reporte) -> list[list]:
    filas = [[NOMBRE_DE_LA_SEVERIDAD[f["severidad"]],
              *[f[c] for c in COLUMNAS_DE_ESTADO], f["total"]]
             for f in reporte.por_severidad()]
    total = reporte.total_por_estado()
    filas.append(["Total", *[total[c] for c in COLUMNAS_DE_ESTADO], total["total"]])
    return filas


def _filas_de_turno(reporte: Reporte) -> list[list]:
    filas = [[f"{f['nombre']} ({f['horario']})", f["eventos"], f["confirmados"],
              f["falsos_positivos"], kg(f["perdida_confirmada_kg"])]
             for f in reporte.por_turno()]
    filas.append(["Total", reporte.total, reporte.confirmados,
                  reporte.falsos_positivos, kg(reporte.perdida_confirmada_kg)])
    return filas


CABECERA_DE_SEVERIDAD = ["Severidad", *[NOMBRE_DE_LA_COLUMNA[c] for c in COLUMNAS_DE_ESTADO],
                         "Total"]
CABECERA_DE_TURNO = ["Turno", "Eventos", "Confirmados", "Falsos positivos",
                     "Pérdida confirmada"]


# ======================================================================= PDF
def a_pdf(reporte: Reporte, generado_por: str) -> bytes:
    """Una pagina A4 con membrete, cifras, grafico y las dos tablas.

    reportlab y no una pagina HTML impresa: no necesita navegador ni fuentes del
    sistema dentro del contenedor, y el resultado es el mismo en Windows y en el
    servidor. La fuente es Helvetica, que todo lector de PDF trae; incrustar
    Space Grotesk anadiria peso a cada archivo por un titulo.
    """
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas as lienzo
    from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer, Table,
                                    TableStyle)

    c = lambda h: colors.HexColor(f"#{h}")  # noqa: E731
    base = ParagraphStyle("base", fontName="Helvetica", fontSize=9,
                          textColor=c(TEXTO), leading=12)
    tenue = ParagraphStyle("tenue", parent=base, textColor=c(TENUE), fontSize=8.5)
    titulo = ParagraphStyle("titulo", parent=base, fontName="Helvetica-Bold",
                            fontSize=18, leading=22)
    seccion = ParagraphStyle("seccion", parent=base, fontName="Helvetica-Bold",
                             fontSize=10, spaceBefore=4, spaceAfter=4)
    blanco = ParagraphStyle("blanco", parent=base, textColor=colors.white)
    marca = ParagraphStyle("marca", parent=blanco, fontName="Helvetica-Bold",
                           fontSize=15, leading=18)

    ancho = A4[0] - 40 * mm
    historia = []

    # Membrete
    membrete = Table(
        [[[Paragraph("QUINOR S.A.C.", marca),
           Paragraph("Sistema de custodia digital de despachos",
                     ParagraphStyle("s", parent=blanco, textColor=c(VERDE_SUAVE),
                                    fontSize=8.5))],
          Paragraph(f"Generado el {reporte.generado_en:%d/%m/%Y %H:%M}<br/>"
                    f"por {_escapar(generado_por)}",
                    ParagraphStyle("g", parent=blanco, textColor=c(VERDE_SUAVE),
                                   fontSize=8.5, alignment=2))]],
        colWidths=[ancho * 0.6, ancho * 0.4])
    membrete.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), c(VERDE_OSCURO)),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 14), ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (-1, -1), 12), ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ("ROUNDEDCORNERS", [6, 6, 6, 6]),
    ]))
    historia += [membrete, Spacer(1, 14),
                 Paragraph("Reporte de discrepancias", titulo),
                 Paragraph(rango(reporte), tenue), Spacer(1, 12)]

    # Cifras
    celdas = [[Paragraph(etiqueta, tenue),
               Paragraph(valor, ParagraphStyle("v", parent=base, fontSize=15,
                                               leading=19, fontName="Helvetica-Bold")),
               Paragraph(nota, ParagraphStyle("n", parent=tenue, fontSize=7.5))]
              for etiqueta, valor, nota in cifras(reporte)]
    tarjetas = Table([celdas], colWidths=[ancho / 4] * 4)
    tarjetas.setStyle(TableStyle([
        ("BOX", (0, 0), (0, 0), 0.6, c(BORDE)), ("BOX", (1, 0), (1, 0), 0.6, c(BORDE)),
        ("BOX", (2, 0), (2, 0), 0.6, c(BORDE)), ("BOX", (3, 0), (3, 0), 0.6, c(BORDE)),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    historia += [tarjetas, Spacer(1, 12),
                 Paragraph("Eventos por día y severidad", seccion),
                 _grafico_pdf(reporte, ancho), Spacer(1, 10)]

    # Tablas
    anchos_sev = [ancho * 0.24] + [ancho * 0.152] * 5
    anchos_tur = [ancho * 0.32] + [ancho * 0.17] * 4
    historia += [Paragraph("Resumen por severidad y estado", seccion),
                 _tabla_pdf([CABECERA_DE_SEVERIDAD, *_filas_de_severidad(reporte)],
                            anchos_sev, c),
                 Spacer(1, 10),
                 Paragraph("Resumen por turno", seccion),
                 _tabla_pdf([CABECERA_DE_TURNO, *_filas_de_turno(reporte)],
                            anchos_tur, c)]
    if not reporte.total:
        historia += [Spacer(1, 10), Paragraph(
            "No hubo eventos de discrepancia en este periodo.", base)]

    salida = io.BytesIO()

    class LienzoNumerado(lienzo.Canvas):
        """Pie con "Pagina N de M": M solo se sabe al final, asi que se guardan
        las paginas y se numeran al cerrar el documento."""

        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._paginas = []

        def showPage(self):
            self._paginas.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._paginas)
            for estado in self._paginas:
                self.__dict__.update(estado)
                self.setStrokeColor(c(BORDE))
                self.line(20 * mm, 16 * mm, A4[0] - 20 * mm, 16 * mm)
                self.setFont("Helvetica", 7)
                self.setFillColor(c(TENUE))
                texto = self.beginText(20 * mm, 12 * mm)
                for linea in _partir(NOTA_DE_DEFINICIONES, 120):
                    texto.textLine(linea)
                self.drawText(texto)
                self.drawRightString(A4[0] - 20 * mm, 12 * mm,
                                     f"Página {self._pageNumber} de {total}")
                super().showPage()
            super().save()

    documento = SimpleDocTemplate(
        salida, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
        topMargin=18 * mm, bottomMargin=24 * mm,
        title="Reporte de discrepancias", author="QUINOR S.A.C.",
        subject=rango(reporte))
    documento.build(historia, canvasmaker=LienzoNumerado)
    return salida.getvalue()


def _escapar(texto: str) -> str:
    return texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _partir(texto: str, ancho: int) -> list[str]:
    lineas, actual = [], ""
    for palabra in texto.split():
        if len(actual) + len(palabra) + 1 > ancho:
            lineas.append(actual)
            actual = palabra
        else:
            actual = f"{actual} {palabra}".strip()
    return lineas + [actual]


def _tabla_pdf(filas: list[list], anchos: list[float], c):
    from reportlab.platypus import Table, TableStyle

    tabla = Table([[str(v) for v in fila] for fila in filas], colWidths=anchos)
    tabla.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("TEXTCOLOR", (0, 0), (-1, -1), c(TEXTO)),
        ("BACKGROUND", (0, 0), (-1, 0), c(CREMA_LATERAL)),
        ("TEXTCOLOR", (0, 0), (-1, 0), c("3A4640")),
        ("BACKGROUND", (0, -1), (-1, -1), c(CREMA)),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, c(SEPARADOR)),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return tabla


def _grafico_pdf(reporte: Reporte, ancho: float):
    """Barras apiladas por severidad, un grupo por dia. Criterio 2.

    Con mas de 31 dias las etiquetas del eje no caben: se rotula un dia de cada
    siete y las barras se estrechan. Los datos de todos los dias estan en la
    hoja Por dia del Excel.
    """
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    from reportlab.graphics.charts.legends import Legend
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib import colors

    dias = reporte.por_dia()
    series = [*SEVERIDADES] + ([SIN_SEVERIDAD] if reporte.sin_severidad else [])
    alto = 150
    dibujo = Drawing(ancho, alto)
    barras = VerticalBarChart()
    barras.x, barras.y = 24, 22
    barras.width, barras.height = ancho - 30, alto - 40
    # El orden de las series es el de abajo hacia arriba: Baja en la base, Alta
    # encima, como en la pantalla.
    orden = list(reversed(series))
    barras.data = [[d[s] for d in dias] for s in orden]
    barras.categoryAxis.style = "stacked"
    barras.categoryAxis.categoryNames = [
        dia_corto(d["fecha"]) if len(dias) <= 31 or i % 7 == 0 else ""
        for i, d in enumerate(dias)]
    barras.categoryAxis.labels.fontName = "Helvetica"
    barras.categoryAxis.labels.fontSize = 7
    barras.categoryAxis.strokeColor = colors.HexColor(f"#{BORDE}")
    barras.valueAxis.valueMin = 0
    maximo = max((d["total"] for d in dias), default=0)
    barras.valueAxis.valueMax = max(4, maximo + 1)
    barras.valueAxis.valueStep = max(1, (barras.valueAxis.valueMax + 3) // 4)
    barras.valueAxis.labels.fontName = "Helvetica"
    barras.valueAxis.labels.fontSize = 7
    barras.valueAxis.strokeColor = colors.HexColor(f"#{BORDE}")
    barras.valueAxis.gridStrokeColor = colors.HexColor(f"#{SEPARADOR}")
    barras.valueAxis.visibleGrid = True
    barras.barSpacing = 0
    barras.groupSpacing = 6 if len(dias) <= 31 else 1
    for i, s in enumerate(orden):
        barras.bars[i].fillColor = colors.HexColor(f"#{COLOR_DE_LA_SEVERIDAD[s]}")
        barras.bars[i].strokeColor = None
    dibujo.add(barras)

    leyenda = Legend()
    leyenda.x, leyenda.y = ancho - 10, alto - 2
    leyenda.boxAnchor = "ne"
    leyenda.columnMaximum = 1
    leyenda.alignment = "right"
    leyenda.fontName = "Helvetica"
    leyenda.fontSize = 7.5
    leyenda.dx = leyenda.dy = 7
    leyenda.deltax = 54
    leyenda.colorNamePairs = [
        (colors.HexColor(f"#{COLOR_DE_LA_SEVERIDAD[s]}"), NOMBRE_DE_LA_SEVERIDAD[s])
        for s in series]
    dibujo.add(leyenda)
    return dibujo


# ===================================================================== Excel
def a_excel(reporte: Reporte, generado_por: str) -> bytes:
    """Libro con tres hojas: Resumen, Por dia y Detalle.

    Los numeros van como numeros y no como texto con "kg" pegado: el Excel es
    para sumar, filtrar y hacer graficos propios. El formato de celda pone la
    unidad sin convertir el valor en texto.
    """
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, Reference
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    libro = Workbook()
    resumen = libro.active
    resumen.title = "Resumen"
    por_dia = libro.create_sheet("Por día")
    detalle = libro.create_sheet("Detalle")

    negrita = Font(name="Calibri", bold=True, color=TEXTO)
    tenue = Font(name="Calibri", color=TENUE, size=10)
    cabecera = PatternFill("solid", fgColor=CREMA_LATERAL)
    pie = PatternFill("solid", fgColor=CREMA)
    linea = Border(bottom=Side(style="thin", color=SEPARADOR))
    formato_kg = '#,##0.00 "kg"'

    def encabezar(hoja, fila: int, nombres: list[str]) -> None:
        for col, nombre in enumerate(nombres, start=1):
            celda = hoja.cell(row=fila, column=col, value=nombre)
            celda.font = negrita
            celda.fill = cabecera
            celda.border = linea
            if col > 1:
                celda.alignment = Alignment(horizontal="right")

    # ---------------------------------------------------------- Resumen
    resumen["A1"] = "QUINOR S.A.C. · Reporte de discrepancias"
    resumen["A1"].font = Font(name="Calibri", bold=True, size=16, color=VERDE_OSCURO)
    resumen["A2"] = rango(reporte)
    resumen["A2"].font = tenue
    resumen["A3"] = (f"Generado el {reporte.generado_en:%d/%m/%Y %H:%M} por "
                     f"{generado_por}")
    resumen["A3"].font = tenue

    encabezar(resumen, 5, ["Cifra", "Valor", "Nota"])
    valores = [reporte.total, float(reporte.perdida_confirmada_kg),
               reporte.tasa_falsos_positivos, reporte.pendientes]
    for i, ((etiqueta, texto, nota), valor) in enumerate(zip(cifras(reporte), valores,
                                                             strict=True), start=6):
        resumen.cell(row=i, column=1, value=etiqueta)
        celda = resumen.cell(row=i, column=2, value=valor if valor is not None else texto)
        if etiqueta == "Pérdida confirmada":
            celda.number_format = formato_kg
        elif etiqueta == "Falsos positivos" and valor is not None:
            celda.number_format = "0%"
        resumen.cell(row=i, column=3, value=nota).font = tenue

    fila = 11
    resumen.cell(row=fila, column=1, value="Resumen por severidad y estado").font = negrita
    encabezar(resumen, fila + 1, CABECERA_DE_SEVERIDAD)
    for n, valores_fila in enumerate(_filas_de_severidad(reporte), start=fila + 2):
        for col, valor in enumerate(valores_fila, start=1):
            resumen.cell(row=n, column=col, value=valor)
    _pie_de_tabla(resumen, n, len(CABECERA_DE_SEVERIDAD), pie, negrita)

    fila = n + 2
    resumen.cell(row=fila, column=1, value="Resumen por turno").font = negrita
    encabezar(resumen, fila + 1, CABECERA_DE_TURNO)
    turnos = reporte.por_turno()
    for n, t in enumerate(turnos, start=fila + 2):
        for col, valor in enumerate(
                [f"{t['nombre']} ({t['horario']})", t["eventos"], t["confirmados"],
                 t["falsos_positivos"], float(t["perdida_confirmada_kg"])], start=1):
            resumen.cell(row=n, column=col, value=valor)
        resumen.cell(row=n, column=5).number_format = formato_kg
    n += 1
    for col, valor in enumerate(["Total", reporte.total, reporte.confirmados,
                                 reporte.falsos_positivos,
                                 float(reporte.perdida_confirmada_kg)], start=1):
        resumen.cell(row=n, column=col, value=valor)
    resumen.cell(row=n, column=5).number_format = formato_kg
    _pie_de_tabla(resumen, n, len(CABECERA_DE_TURNO), pie, negrita)

    resumen.cell(row=n + 2, column=1, value=NOTA_DE_DEFINICIONES).font = tenue
    fila_del_grafico = n + 4

    # ---------------------------------------------------------- Por dia
    series = [*SEVERIDADES, SIN_SEVERIDAD]
    encabezar(por_dia, 1, ["Fecha", "Día", *[NOMBRE_DE_LA_SEVERIDAD[s] for s in series],
                           "Total", "Confirmados", "Pérdida confirmada"])
    dias = reporte.por_dia()
    for n, d in enumerate(dias, start=2):
        celdas = [d["fecha"], DIAS_DE_LA_SEMANA[d["fecha"].weekday()],
                  *[d[s] for s in series], d["total"], d["confirmados"],
                  float(d["perdida_confirmada_kg"])]
        for col, valor in enumerate(celdas, start=1):
            por_dia.cell(row=n, column=col, value=valor)
        por_dia.cell(row=n, column=1).number_format = "dd/mm/yyyy"
        por_dia.cell(row=n, column=9).number_format = formato_kg

    # Grafico nativo de Excel y no una imagen: se puede editar, y si el gerente
    # corrige un dato en la hoja Por dia, el grafico lo sigue.
    grafico = BarChart()
    grafico.type = "col"
    grafico.grouping = "stacked"
    grafico.overlap = 100
    grafico.title = "Eventos por día y severidad"
    grafico.y_axis.title = "Eventos"
    grafico.height, grafico.width = 8, 22
    ultima = len(dias) + 1
    # Las series se anaden de abajo hacia arriba (Sin severidad, Baja, Media,
    # Alta) para que la Alta quede encima, como en la pantalla y en el PDF. En la
    # hoja van en el orden en que se leen, Alta primero.
    apiladas = list(reversed(series))
    for s in apiladas:
        columna = 3 + series.index(s)
        grafico.add_data(Reference(por_dia, min_col=columna, max_col=columna,
                                   min_row=1, max_row=ultima), titles_from_data=True)
    categorias = Reference(por_dia, min_col=1, min_row=2, max_row=ultima)
    grafico.set_categories(categorias)
    grafico.x_axis.number_format = "dd/mm"
    for serie, s in zip(grafico.series, apiladas, strict=True):
        serie.graphicalProperties.solidFill = COLOR_DE_LA_SEVERIDAD[s]
        serie.graphicalProperties.line.noFill = True
    resumen.add_chart(grafico, f"A{fila_del_grafico}")

    # ---------------------------------------------------------- Detalle
    columnas = ["ID", "Fecha y hora", "Turno", "Orden", "Cliente", "Producto",
                "Diferencia (kg)", "Diferencia (%)", "Sacos esperados",
                "Sacos contados", "Diferencia de sacos", "Severidad", "Estado",
                "Último veredicto por", "Fecha del veredicto"]
    encabezar(detalle, 1, columnas)
    for n, e in enumerate(reporte.eventos, start=2):
        celdas = [e.id, e.creado_en, NOMBRE_DEL_TURNO[e.turno], e.numero_orden,
                  e.cliente, e.producto, float(e.diferencia_kg),
                  float(e.diferencia_pct) / 100, e.sacos_esperados,
                  # NULL no es cero: sin conteo, la celda queda vacia.
                  e.sacos_contados, e.diferencia_sacos,
                  NOMBRE_DE_LA_SEVERIDAD[e.fila_de_severidad],
                  NOMBRE_DEL_ESTADO[e.estado], e.veredicto_por, e.veredicto_en]
        for col, valor in enumerate(celdas, start=1):
            detalle.cell(row=n, column=col, value=valor)
        detalle.cell(row=n, column=2).number_format = "dd/mm/yyyy hh:mm"
        detalle.cell(row=n, column=7).number_format = formato_kg
        detalle.cell(row=n, column=8).number_format = "0.00%"
        detalle.cell(row=n, column=15).number_format = "dd/mm/yyyy hh:mm"
    detalle.freeze_panes = "A2"
    if reporte.eventos:
        detalle.auto_filter.ref = f"A1:{get_column_letter(len(columnas))}{len(reporte.eventos) + 1}"
    por_dia.freeze_panes = "A2"

    for hoja, anchos in ((resumen, [34, 14, 16, 14, 14, 14]),
                         (por_dia, [12, 6, 8, 8, 8, 14, 8, 13, 18]),
                         (detalle, [7, 17, 9, 16, 24, 26, 15, 14, 15, 14, 18, 13,
                                    20, 22, 18])):
        for i, w in enumerate(anchos, start=1):
            hoja.column_dimensions[get_column_letter(i)].width = w

    libro.properties.title = "Reporte de discrepancias"
    libro.properties.creator = "QUINOR S.A.C."
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _pie_de_tabla(hoja, fila: int, columnas: int, relleno, fuente) -> None:
    for col in range(1, columnas + 1):
        celda = hoja.cell(row=fila, column=col)
        celda.fill = relleno
        celda.font = fuente
