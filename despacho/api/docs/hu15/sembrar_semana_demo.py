"""Siembra una semana de eventos (23 al 29/11/2026) parecida a la del prototipo.

Evidencia de HU-15 del Excel (reporte de discrepancias). Solo para una base de
demostracion vacia recien creada desde db/01_esquema.sql: NUNCA contra la base
real. Crea a Luis Paredes (supervisor) y Ana Rojas (consulta, la gerente).

    DEMO_DATABASE_URL=mysql+pymysql://u:c@127.0.0.1:3306/quinor_demo \
        python docs/hu15/sembrar_semana_demo.py      # desde despacho/api
"""
import datetime as dt
import os
import random
from decimal import Decimal
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from passlib.hash import bcrypt
from app.models import Evento, OrdenDespacho, Pesada, Usuario, Veredicto
random.seed(7)
m = create_engine(os.environ["DEMO_DATABASE_URL"])
L = dt.date(2026, 11, 23)
with Session(m) as s:
    luis = Usuario(nombre="Luis Paredes", correo="luis.paredes@quinor.local", rol="supervisor",
                   hash_password=bcrypt.hash("clave-supervisor-1"), activo=True)
    ana = Usuario(nombre="Ana Rojas", correo="ana.rojas@quinor.local", rol="consulta",
                  hash_password=bcrypt.hash("clave-gerente-1"), activo=True)
    s.add_all([luis, ana]); s.flush()
    datos = [(1,3,2),(2,2,1),(0,4,2),(1,2,3),(3,3,1),(0,2,2),(1,2,1)]
    estados = (["confirmado"]*20 + ["falso_positivo"]*7 + ["en_revision"]*6 +
               ["pendiente"]*3 + ["sin_clip", "pendiente_analisis"])
    random.shuffle(estados)
    n = 140
    def evento(cuando, sev, est):
        global n
        n += 1
        o = OrdenDespacho(numero_orden=f"ORD-2026-0{n}", cliente=random.choice(["Andean Foods GmbH","Andean Grains LLC","Inca Organics BV"]),
                          producto="Quinua blanca organica", peso_esperado_kg=Decimal("20000.00"),
                          sacos_esperados=400, fecha=cuando.date(), sincronizado_en=cuando)
        s.add(o); s.flush()
        kg = Decimal(-random.choice([60, 95, 150, 210, 350, 400]))
        p = Pesada(orden_id=o.id, bascula_id="BASCULA-01", peso_real_kg=Decimal("20000")+kg,
                   fecha_hora=cuando, origen="bascula"); s.add(p); s.flush()
        contados = None if est == "sin_clip" else 400 - random.choice([0, 0, 1, 3, 8])
        e = Evento(pesada_id=p.id, diferencia_kg=kg, diferencia_pct=(kg / 200).quantize(Decimal("0.01")),
                   estado=est, severidad=sev, sacos_contados=contados,
                   diferencia_sacos=None if contados is None else contados - 400, creado_en=cuando)
        s.add(e); s.flush()
        if est in ("confirmado", "falso_positivo", "en_revision"):
            s.add(Veredicto(evento_id=e.id, usuario_id=luis.id, estado_nuevo=est,
                            comentario="Revisado contra el clip y la orden.",
                            fecha=cuando + dt.timedelta(hours=2)))
    for d, (a, me, b) in enumerate(datos):
        for sev, k in (("alta", a), ("media", me), ("baja", b)):
            for _ in range(k):
                est = estados.pop()
                cuando = dt.datetime.combine(L + dt.timedelta(d), dt.time(random.randrange(24), random.randrange(60)))
                evento(cuando, None if est == "pendiente_analisis" else sev, est)
    # Semana anterior: 32 eventos, para la comparacion.
    for i in range(32):
        evento(dt.datetime.combine(L - dt.timedelta(days=1 + i % 7), dt.time(8 + i % 12)), "media", "confirmado")
    s.commit()
print("sembrado")
