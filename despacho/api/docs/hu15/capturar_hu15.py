"""Capturas de evidencia de HU-15 del Excel: dashboard real contra API real.

A diferencia de docs/ux/capturar.py, aqui no hay API simulada: la API corre
con uvicorn contra una base sembrada con sembrar_semana_demo.py, y el dashboard
contra esa API. Ademas de las capturas, descarga de verdad el PDF y el Excel
pulsando los botones.

    python docs/hu15/capturar_hu15.py   # con la API en :8000 y el dashboard en :8601
"""
import pathlib
from playwright.sync_api import sync_playwright
WEB = "http://127.0.0.1:8601"
SAL = pathlib.Path(__file__).resolve().parents[1]; SAL.mkdir(exist_ok=True)

def quieta(p):
    p.wait_for_timeout(700)
    p.wait_for_function("""() => !document.querySelector('[data-testid="stStatusWidget"]')""", timeout=30000)
    p.wait_for_timeout(900)

def foto(p, nombre, alto):
    p.set_viewport_size({"width": 1440, "height": alto}); quieta(p)
    p.screenshot(path=str(SAL / f"{nombre}.png")); print(nombre)

with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page(viewport={"width": 1440, "height": 900}, accept_downloads=True)
    p.goto(WEB)
    p.get_by_label("Correo electrónico").fill("ana.rojas@quinor.local")
    p.get_by_label("Contraseña").fill("clave-gerente-1")
    p.get_by_role("button", name="Iniciar sesión").click()
    p.get_by_role("button", name="Cerrar sesión").wait_for(); quieta(p)
    p.locator('[data-testid="stSidebarNav"]').get_by_text("Reportes").first.click(); quieta(p)
    p.get_by_text("Resumen por turno").wait_for()
    foto(p, "hu15_01_reporte_semana", 1900)
    # Descarga real del PDF y del Excel desde los botones.
    for etiqueta, ext in (("Descargar PDF", "pdf"), ("Descargar Excel", "xlsx")):
        with p.expect_download() as d:
            p.get_by_role("button", name=etiqueta).click()
        dl = d.value; destino = pathlib.Path(__file__).parent / dl.suggested_filename; dl.save_as(destino)
        print("descargado", dl.suggested_filename, destino.stat().st_size)
    # Turno noche
    p.get_by_label("Turno").click(); p.get_by_role("option", name="Noche (22:00 a 06:00)").click(); quieta(p)
    foto(p, "hu15_02_turno_noche", 1900)
    # Rango invertido
    p.get_by_label("Turno").click(); p.get_by_role("option", name="Todos los turnos").click(); quieta(p)
    p.get_by_role("button", name="Personalizado").click(); quieta(p)
    campos = p.locator('[data-testid="stDateInput"] input')
    campos.nth(0).fill("30/11/2026"); campos.nth(0).press("Enter"); quieta(p)
    campos.nth(1).fill("24/11/2026"); campos.nth(1).press("Enter"); quieta(p)
    campos.nth(1).press("Tab")
    p.evaluate("document.activeElement && document.activeElement.blur()")
    p.locator(".q-titulo").click(); quieta(p)
    foto(p, "hu15_03_rango_invalido", 700)
    # Este mes: sin eventos
    p.get_by_role("button", name="Este mes").click(); quieta(p)
    foto(p, "hu15_04_sin_eventos", 1000)
    b.close()
