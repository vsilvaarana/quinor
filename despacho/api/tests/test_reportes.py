"""Reporte de discrepancias. HU-15 del Excel (HU-14 del documento funcional).

  1. El reporte se genera en PDF y Excel desde el dashboard.
  2. Incluye tabla resumen y grafico de eventos por dia.
  3. Se puede elegir cualquier rango de fechas.

Contra MySQL de verdad, como el resto de la suite. Los eventos se siembran con
SQL de la propia sesion y una marca de tiempo exacta: lo que se prueba aqui es
en que dia, turno y columna cae cada uno, y eso depende del segundo.

Los archivos se abren con un lector de verdad (pypdf y openpyxl) y no se
comparan por tamano: un PDF de 2 KB puede estar vacio, y uno de 20 KB puede
decir otra cosa que la pantalla.
"""
from __future__ import annotations

import datetime as dt
import io
from decimal import Decimal

import pytest
from tests.conftest import ContadorDeConsultas

from app import reportes
from app.reportes import PeriodoInvalido, resolver_periodo, turno_de
from app.reportes_archivos import a_excel, a_pdf, kg, porcentaje

LUNES = dt.date(2026, 11, 23)
DOMINGO = dt.date(2026, 11, 29)
SEMANA = reportes.Periodo(desde=LUNES, hasta=DOMINGO)


# ------------------------------------------------------------------ utilidades
def _orden(sesion, numero="ORD-2026-0148"):
    from app.models import OrdenDespacho

    orden = sesion.query(OrdenDespacho).filter_by(numero_orden=numero).first()
    if orden is None:
        orden = OrdenDespacho(
            numero_orden=numero, cliente="Andean Grains LLC",
            producto="Quinua blanca organica", peso_esperado_kg=Decimal("20000.00"),
            sacos_esperados=400, fecha=LUNES, sincronizado_en=dt.datetime.now())
        sesion.add(orden)
        sesion.flush()
    return orden


def sembrar(sesion, cuando: dt.datetime, *, estado="pendiente", severidad="media",
            diferencia_kg="-150.00", sacos_contados=None, diferencia_sacos=None):
    """Un evento con su pesada, creado exactamente en `cuando`."""
    from app.models import Evento, Pesada

    orden = _orden(sesion)
    pesada = Pesada(orden_id=orden.id, bascula_id="BASCULA-01",
                    peso_real_kg=Decimal("19850.00"), fecha_hora=cuando,
                    origen="bascula")
    sesion.add(pesada)
    sesion.flush()
    evento = Evento(pesada_id=pesada.id, diferencia_kg=Decimal(diferencia_kg),
                    diferencia_pct=Decimal("-0.75"), estado=estado,
                    severidad=severidad, sacos_contados=sacos_contados,
                    diferencia_sacos=diferencia_sacos, creado_en=cuando)
    sesion.add(evento)
    sesion.commit()
    return evento


def _usuario(sesion, nombre="Luis Paredes"):
    from app.models import Usuario

    u = Usuario(nombre=nombre, correo=f"{nombre.split()[0].lower()}@quinor.local",
                rol="supervisor", hash_password="x" * 60, activo=True)
    sesion.add(u)
    sesion.commit()
    return u


def veredicto(sesion, evento, usuario, estado, cuando):
    from app.models import Veredicto

    sesion.add(Veredicto(evento_id=evento.id, usuario_id=usuario.id,
                         estado_nuevo=estado, comentario="Revisado contra el clip.",
                         fecha=cuando))
    sesion.commit()


def a_las(fecha: dt.date, hora: int, minuto: int = 0, segundo: int = 0):
    return dt.datetime.combine(fecha, dt.time(hora, minuto, segundo))


@pytest.fixture()
def semana(sesion):
    """Una semana con un poco de todo, y lo que queda justo fuera de ella.

    Lunes 23:  alta confirmado 09:00 (-400 kg), media falso positivo 15:00,
               baja pendiente 23:30.
    Martes 24: media confirmado 07:00 (+80 kg, sobrepeso), sin severidad
               pendiente_analisis 03:00.
    Jueves 26: alta en revision 13:59:59, baja sin_clip 14:00.
    Domingo 29: media confirmado 23:59:59 (-120.50 kg).
    Fuera: domingo 22 a las 23:59:59 (periodo anterior) y lunes 30 a las 00:00.
    """
    return {
        "lun_alta": sembrar(sesion, a_las(LUNES, 9), estado="confirmado",
                            severidad="alta", diferencia_kg="-400.00",
                            sacos_contados=392, diferencia_sacos=-8),
        "lun_fp": sembrar(sesion, a_las(LUNES, 15), estado="falso_positivo"),
        "lun_baja": sembrar(sesion, a_las(LUNES, 23, 30), estado="pendiente",
                            severidad="baja"),
        "mar_sobre": sembrar(sesion, a_las(LUNES + dt.timedelta(1), 7),
                             estado="confirmado", diferencia_kg="80.00"),
        "mar_sin": sembrar(sesion, a_las(LUNES + dt.timedelta(1), 3),
                           estado="pendiente_analisis", severidad=None),
        "jue_rev": sembrar(sesion, a_las(LUNES + dt.timedelta(3), 13, 59, 59),
                           estado="en_revision", severidad="alta"),
        "jue_clip": sembrar(sesion, a_las(LUNES + dt.timedelta(3), 14),
                            estado="sin_clip", severidad="baja"),
        "dom": sembrar(sesion, a_las(DOMINGO, 23, 59, 59), estado="confirmado",
                       diferencia_kg="-120.50"),
        "antes": sembrar(sesion, a_las(LUNES - dt.timedelta(1), 23, 59, 59)),
        "despues": sembrar(sesion, a_las(DOMINGO + dt.timedelta(1), 0)),
    }


# --------------------------------------------------------------------- turnos
@pytest.mark.parametrize("hora, minuto, esperado", [
    (0, 0, "noche"), (5, 59, "noche"), (6, 0, "manana"), (13, 59, "manana"),
    (14, 0, "tarde"), (21, 59, "tarde"), (22, 0, "noche"), (23, 59, "noche"),
])
def test_cada_hora_cae_en_un_solo_turno(hora, minuto, esperado):
    assert turno_de(dt.datetime(2026, 11, 23, hora, minuto)) == esperado


def test_los_turnos_cubren_el_dia_sin_huecos():
    """Si alguien cambia TURNOS y deja una hora fuera, esto lo dice."""
    for hora in range(24):
        assert turno_de(dt.datetime(2026, 11, 23, hora)) in reportes.CLAVES_DE_TURNO


# ------------------------------------------------------------ criterio 3: rango
def test_sin_fechas_es_la_ultima_semana_completa():
    """El viernes 04/12/2026 la ultima semana completa es la del 23 al 29."""
    periodo = resolver_periodo(hoy=dt.date(2026, 12, 4))

    assert (periodo.desde, periodo.hasta) == (LUNES, DOMINGO)
    assert periodo.por_defecto
    assert periodo.dias == 7


def test_un_lunes_la_semana_anterior_no_es_la_que_empieza_hoy():
    periodo = resolver_periodo(hoy=dt.date(2026, 11, 30))
    assert (periodo.desde, periodo.hasta) == (LUNES, DOMINGO)


def test_cualquier_rango_es_valido_hasta_el_maximo():
    periodo = resolver_periodo(dt.date(2026, 1, 1), dt.date(2026, 12, 31),
                               turno="noche")
    assert periodo.dias == 365 and periodo.turno == "noche"
    assert not periodo.por_defecto
    assert resolver_periodo(dt.date(2028, 1, 1), dt.date(2028, 12, 31)).dias == 366
    assert resolver_periodo(LUNES, LUNES).dias == 1


@pytest.mark.parametrize("desde, hasta, turno, mensaje", [
    (DOMINGO, LUNES, None, "posterior a Hasta"),
    (LUNES, None, None, "las dos fechas"),
    (None, DOMINGO, None, "las dos fechas"),
    (dt.date(2026, 1, 1), dt.date(2027, 1, 2), None, "máximo es 366"),
    (LUNES, DOMINGO, "madrugada", "Turno 'madrugada' no existe"),
])
def test_un_periodo_invalido_dice_que_corregir(desde, hasta, turno, mensaje):
    with pytest.raises(PeriodoInvalido, match=mensaje):
        resolver_periodo(desde, hasta, turno)


def test_el_periodo_anterior_tiene_el_mismo_largo_y_termina_justo_antes():
    anterior = reportes.Periodo(desde=LUNES, hasta=dt.date(2026, 11, 25),
                                turno="tarde").anterior
    assert (anterior.desde, anterior.hasta) == (dt.date(2026, 11, 20),
                                                dt.date(2026, 11, 22))
    assert anterior.turno == "tarde"


# ------------------------------------------------- criterio 2: tabla resumen
def test_los_bordes_del_periodo_incluyen_el_ultimo_segundo(sesion, semana):
    reporte = reportes.generar(sesion, SEMANA)

    ids = {e.id for e in reporte.eventos}
    assert semana["dom"].id in ids
    assert semana["antes"].id not in ids
    assert semana["despues"].id not in ids
    assert reporte.total == 8


def test_tabla_por_severidad_y_estado(sesion, semana):
    filas = {f["severidad"]: f for f in reportes.generar(sesion, SEMANA).por_severidad()}

    assert filas["alta"] == {"severidad": "alta", "confirmado": 1,
                             "falso_positivo": 0, "en_revision": 1,
                             "pendiente": 0, "total": 2}
    # Pendiente agrupa pendiente, pendiente_analisis y sin_clip.
    assert filas["baja"]["pendiente"] == 2
    assert filas["media"]["confirmado"] == 2
    assert filas["media"]["falso_positivo"] == 1
    # NULL no es cero: el evento sin severidad tiene su propia fila.
    assert filas["sin_severidad"]["pendiente"] == 1
    assert sum(f["total"] for f in filas.values()) == 8


def test_sin_eventos_sin_severidad_no_hay_fila_vacia(sesion):
    sembrar(sesion, a_las(LUNES, 9), severidad="alta")
    filas = reportes.generar(sesion, SEMANA).por_severidad()
    assert [f["severidad"] for f in filas] == ["alta", "media", "baja"]


def test_totales_por_estado_cuadran_con_las_cifras(sesion, semana):
    reporte = reportes.generar(sesion, SEMANA)
    total = reporte.total_por_estado()

    assert total == {"confirmado": 3, "falso_positivo": 1, "en_revision": 1,
                     "pendiente": 3, "total": 8}
    assert reporte.confirmados == 3 and reporte.pendientes == 3
    assert reporte.en_revision == 1 and reporte.sin_severidad == 1


def test_la_tasa_de_falsos_positivos_es_sobre_los_clasificados(sesion, semana):
    """Un pendiente no es un acierto: dividir entre los 8 eventos daria 12 %
    sin que nadie haya revisado la mitad."""
    reporte = reportes.generar(sesion, SEMANA)

    assert reporte.clasificados == 4
    assert reporte.tasa_falsos_positivos == pytest.approx(0.25)


def test_sin_clasificados_la_tasa_no_es_cero_sino_desconocida(sesion):
    sembrar(sesion, a_las(LUNES, 9))
    reporte = reportes.generar(sesion, SEMANA)

    assert reporte.tasa_falsos_positivos is None
    assert porcentaje(reporte.tasa_falsos_positivos) == "Sin datos"


def test_la_perdida_solo_suma_faltantes_confirmados(sesion, semana):
    """El sobrepeso de 80 kg del martes no compensa los 520,50 kg que faltaron,
    y el falso positivo de 150 kg no es perdida."""
    reporte = reportes.generar(sesion, SEMANA)
    assert reporte.perdida_confirmada_kg == Decimal("520.50")


def test_tabla_por_turno(sesion, semana):
    turnos = {t["turno"]: t for t in reportes.generar(sesion, SEMANA).por_turno()}

    # Manana: lunes 09:00, martes 07:00, jueves 13:59:59.
    assert turnos["manana"]["eventos"] == 3
    assert turnos["manana"]["perdida_confirmada_kg"] == Decimal("400.00")
    # Tarde: lunes 15:00 (falso positivo) y jueves 14:00.
    assert turnos["tarde"]["eventos"] == 2
    assert turnos["tarde"]["falsos_positivos"] == 1
    # Noche: lunes 23:30, martes 03:00, domingo 23:59:59.
    assert turnos["noche"]["eventos"] == 3
    assert turnos["noche"]["confirmados"] == 1
    assert turnos["noche"]["horario"] == "22:00 a 06:00"


def test_filtrar_por_turno_deja_solo_sus_eventos_y_su_fila(sesion, semana):
    periodo = reportes.Periodo(desde=LUNES, hasta=DOMINGO, turno="noche")
    reporte = reportes.generar(sesion, periodo)

    assert reporte.total == 3
    assert [t["turno"] for t in reporte.por_turno()] == ["noche"]
    # El evento de antes del periodo es de las 23:59:59: tambien es de noche.
    assert reporte.eventos_periodo_anterior == 1


# ------------------------------------------------ criterio 2: eventos por dia
def test_cada_dia_del_periodo_tiene_su_fila_aunque_no_haya_eventos(sesion, semana):
    dias = reportes.generar(sesion, SEMANA).por_dia()

    assert [d["fecha"] for d in dias] == [LUNES + dt.timedelta(n) for n in range(7)]
    assert [d["total"] for d in dias] == [3, 2, 0, 2, 0, 0, 1]
    assert dias[0]["alta"] == 1 and dias[0]["media"] == 1 and dias[0]["baja"] == 1
    assert dias[1]["sin_severidad"] == 1
    assert dias[6]["perdida_confirmada_kg"] == Decimal("120.50")


# ----------------------------------------------- comparacion y veredictos
def test_compara_con_el_periodo_anterior(sesion, semana):
    sembrar(sesion, a_las(LUNES - dt.timedelta(7), 0))
    sembrar(sesion, a_las(LUNES - dt.timedelta(8), 23))     # fuera de los 7 dias
    reporte = reportes.generar(sesion, SEMANA)

    assert reporte.eventos_periodo_anterior == 2
    assert reporte.variacion == 6


def test_el_ultimo_veredicto_es_el_que_cuenta(sesion, semana):
    """Una correccion de Confirmado a Falso positivo deja como firmante a quien
    corrigio, no a quien se equivoco primero."""
    luis, ana = _usuario(sesion, "Luis Paredes"), _usuario(sesion, "Ana Rojas")
    veredicto(sesion, semana["lun_fp"], luis, "confirmado", a_las(LUNES, 16))
    veredicto(sesion, semana["lun_fp"], ana, "falso_positivo", a_las(LUNES, 18))

    por_id = {e.id: e for e in reportes.generar(sesion, SEMANA).eventos}

    assert por_id[semana["lun_fp"].id].veredicto_por == "Ana Rojas"
    assert por_id[semana["lun_fp"].id].veredicto_en == a_las(LUNES, 18)
    assert por_id[semana["lun_baja"].id].veredicto_por is None


def test_el_reporte_cuesta_tres_consultas_sea_cual_sea_el_volumen(sesion, motor):
    """Convencion 9. Con 3 eventos o con 60, las mismas tres sentencias."""
    usuario = _usuario(sesion)
    for i in range(3):
        e = sembrar(sesion, a_las(LUNES, 9, i))
        veredicto(sesion, e, usuario, "confirmado", a_las(LUNES, 10, i))
    with ContadorDeConsultas(motor) as pocas:
        reportes.generar(sesion, SEMANA)

    for i in range(57):
        e = sembrar(sesion, a_las(LUNES + dt.timedelta(i % 7), i % 24, i % 60))
        veredicto(sesion, e, usuario, "confirmado", a_las(DOMINGO, 23, i % 60))
    with ContadorDeConsultas(motor) as muchas:
        reporte = reportes.generar(sesion, SEMANA)

    assert reporte.total == 60
    assert len(pocas) == len(muchas) == 3


def test_con_turno_el_periodo_anterior_tambien_se_filtra(sesion, motor):
    sembrar(sesion, a_las(LUNES - dt.timedelta(1), 10))     # manana
    sembrar(sesion, a_las(LUNES - dt.timedelta(1), 15))     # tarde
    periodo = reportes.Periodo(desde=LUNES, hasta=DOMINGO, turno="tarde")

    assert reportes.generar(sesion, periodo).eventos_periodo_anterior == 1


def test_nombre_de_archivo():
    assert (reportes.nombre_de_archivo(SEMANA, "pdf")
            == "reporte_discrepancias_2026-11-23_2026-11-29.pdf")
    noche = reportes.Periodo(desde=LUNES, hasta=DOMINGO, turno="noche")
    assert (reportes.nombre_de_archivo(noche, "xlsx")
            == "reporte_discrepancias_2026-11-23_2026-11-29_noche.xlsx")


# -------------------------------------------------- criterio 1: los archivos
def _texto_del_pdf(contenido: bytes) -> tuple[int, str]:
    from pypdf import PdfReader

    lector = PdfReader(io.BytesIO(contenido))
    return len(lector.pages), "\n".join(p.extract_text() for p in lector.pages)


def test_el_pdf_lleva_cifras_grafico_y_las_dos_tablas(sesion, semana):
    reporte = reportes.generar(sesion, SEMANA, ahora=dt.datetime(2026, 12, 4, 23, 31))
    contenido = a_pdf(reporte, "Ana Rojas")

    assert contenido.startswith(b"%PDF")
    paginas, texto = _texto_del_pdf(contenido)
    assert paginas == 1
    for esperado in ("QUINOR S.A.C.", "Reporte de discrepancias",
                     "Periodo: 23/11/2026 al 29/11/2026 (7 días)",
                     "Generado el 04/12/2026 23:31", "por Ana Rojas",
                     "Eventos por día y severidad", "Lun 23", "Dom 29",
                     "Resumen por severidad y estado", "Resumen por turno",
                     "Sin severidad", "520,5 kg", "25 %", "1 de 4 clasificados",
                     "Mañana (06:00 a 14:00)", "Página 1 de 1"):
        assert esperado in texto, esperado


def test_el_pdf_de_un_periodo_vacio_lo_dice(sesion):
    _, texto = _texto_del_pdf(a_pdf(reportes.generar(sesion, SEMANA), "Ana"))
    assert "No hubo eventos de discrepancia en este periodo." in texto
    assert "Sin datos" in texto


def test_el_pdf_de_un_trimestre_cabe_en_una_pagina(sesion):
    """Con 91 dias se rotula un dia de cada siete, y el grafico no se sale."""
    sembrar(sesion, a_las(dt.date(2026, 10, 15), 9), estado="confirmado")
    periodo = resolver_periodo(dt.date(2026, 9, 1), dt.date(2026, 11, 30))
    paginas, texto = _texto_del_pdf(a_pdf(reportes.generar(sesion, periodo), "Ana"))

    assert paginas == 1
    assert "(91 días)" in texto


def test_el_pdf_escapa_el_nombre_de_quien_lo_genera(sesion):
    _, texto = _texto_del_pdf(a_pdf(reportes.generar(sesion, SEMANA), "R&D <ti>"))
    assert "por R&D <ti>" in texto


def test_el_excel_tiene_resumen_por_dia_y_detalle(sesion, semana):
    from openpyxl import load_workbook

    luis = _usuario(sesion)
    veredicto(sesion, semana["lun_alta"], luis, "confirmado", a_las(LUNES, 10))
    libro = load_workbook(io.BytesIO(a_excel(reportes.generar(sesion, SEMANA),
                                             "Ana Rojas")))

    assert libro.sheetnames == ["Resumen", "Por día", "Detalle"]

    resumen = libro["Resumen"]
    celdas = {resumen.cell(r, 1).value: resumen.cell(r, 2).value
              for r in range(1, resumen.max_row + 1)}
    assert celdas["Eventos"] == 8
    assert celdas["Pérdida confirmada"] == pytest.approx(520.5)
    assert celdas["Falsos positivos"] == pytest.approx(0.25)
    assert celdas["Pendientes de revisión"] == 3
    assert "Ana Rojas" in resumen["A3"].value
    # El grafico es nativo de Excel, no una imagen.
    assert len(resumen._charts) == 1

    por_dia = libro["Por día"]
    assert por_dia.max_row == 1 + 7
    assert por_dia["A2"].value.date() == LUNES

    detalle = libro["Detalle"]
    assert detalle.max_row == 1 + 8
    filas = {detalle.cell(r, 1).value: [c.value for c in detalle[r]]
             for r in range(2, detalle.max_row + 1)}
    alta = filas[semana["lun_alta"].id]
    assert alta[2] == "Mañana" and alta[11] == "Alta" and alta[12] == "Confirmado"
    assert alta[9] == 392 and alta[13] == "Luis Paredes"
    # NULL no es cero: sin conteo, la celda queda vacia.
    assert filas[semana["lun_fp"].id][9] is None
    assert filas[semana["mar_sin"].id][11] == "Sin severidad"


def test_el_excel_de_un_periodo_vacio_se_abre(sesion):
    from openpyxl import load_workbook

    libro = load_workbook(io.BytesIO(a_excel(reportes.generar(sesion, SEMANA), "Ana")))
    assert libro["Detalle"].max_row == 1
    valores = [libro["Resumen"].cell(r, 2).value for r in range(6, 10)]
    assert valores[2] == "Sin datos"


def test_formato_de_kilos():
    assert kg(Decimal("1240.00")) == "1 240 kg"
    assert kg(Decimal("520.50")) == "520,5 kg"
    assert kg(Decimal("0.00")) == "0 kg"


# --------------------------------------------------------------------- API
def test_api_vista_previa_para_el_rol_consulta(client_consulta, sesion, semana):
    """El gerente entra con Consulta (documento funcional, apartado 4)."""
    resp = client_consulta.get("/reportes/discrepancias",
                               params={"desde": "2026-11-23", "hasta": "2026-11-29"})

    assert resp.status_code == 200, resp.text
    cuerpo = resp.json()
    assert cuerpo["dias"] == 7 and not cuerpo["periodo_por_defecto"]
    assert cuerpo["anterior_desde"] == "2026-11-16"
    assert cuerpo["cifras"]["eventos"] == 8
    assert cuerpo["cifras"]["tasa_falsos_positivos"] == pytest.approx(0.25)
    assert Decimal(cuerpo["cifras"]["perdida_confirmada_kg"]) == Decimal("520.50")
    assert cuerpo["por_severidad"][-1] == {
        "severidad": "total", "confirmado": 3, "falso_positivo": 1,
        "en_revision": 1, "pendiente": 3, "total": 8}
    assert len(cuerpo["por_dia"]) == 7
    assert [t["turno"] for t in cuerpo["por_turno"]] == ["manana", "tarde", "noche"]


def test_api_sin_fechas_usa_la_ultima_semana_y_lo_dice(client):
    cuerpo = client.get("/reportes/discrepancias").json()

    assert cuerpo["periodo_por_defecto"] is True
    assert cuerpo["dias"] == 7
    assert dt.date.fromisoformat(cuerpo["desde"]).weekday() == 0


def test_api_con_turno(client, sesion, semana):
    cuerpo = client.get("/reportes/discrepancias", params={
        "desde": "2026-11-23", "hasta": "2026-11-29", "turno": "tarde"}).json()
    assert cuerpo["turno"] == "tarde" and cuerpo["cifras"]["eventos"] == 2


@pytest.mark.parametrize("ruta", ["/reportes/discrepancias",
                                  "/reportes/discrepancias.pdf",
                                  "/reportes/discrepancias.xlsx"])
def test_api_rechaza_un_rango_invertido_con_un_mensaje_util(client, ruta):
    resp = client.get(ruta, params={"desde": "2026-11-30", "hasta": "2026-11-24"})
    assert resp.status_code == 422
    assert "posterior a Hasta" in resp.json()["detail"]


@pytest.mark.parametrize("ruta", ["/reportes/discrepancias",
                                  "/reportes/discrepancias.pdf",
                                  "/reportes/discrepancias.xlsx"])
def test_api_sin_token_no_hay_reporte(app, ruta):
    from fastapi.testclient import TestClient

    with TestClient(app) as anonimo:
        assert anonimo.get(ruta).status_code == 401


def test_api_descarga_el_pdf(client_consulta, sesion, semana):
    resp = client_consulta.get("/reportes/discrepancias.pdf", params={
        "desde": "2026-11-23", "hasta": "2026-11-29", "turno": "noche"})

    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.headers["content-disposition"] == (
        'attachment; filename="reporte_discrepancias_2026-11-23_2026-11-29_noche.pdf"')
    _, texto = _texto_del_pdf(resp.content)
    assert "Turno: Noche" in texto
    assert "por Usuario consulta" in texto


def test_api_descarga_el_excel(client, sesion, semana):
    from openpyxl import load_workbook

    resp = client.get("/reportes/discrepancias.xlsx",
                      params={"desde": "2026-11-23", "hasta": "2026-11-29"})

    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    assert 'filename="reporte_discrepancias_2026-11-23_2026-11-29.xlsx"' in (
        resp.headers["content-disposition"])
    assert load_workbook(io.BytesIO(resp.content))["Detalle"].max_row == 9
