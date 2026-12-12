"""Motor y sesiones de SQLAlchemy.

Sin estado de modulo: create_app construye el motor y lo guarda en app.state.
Importar este modulo no abre ninguna conexion, de modo que las pruebas pueden
importar la aplicacion sin que exista una base de datos.

El esquema de referencia es db/01_esquema.sql. Los modelos se mapean contra ese
DDL, no lo generan: SQLAlchemy no sabe expresar los triggers que protegen la
auditoria ni las restricciones CHECK que sostienen las reglas de negocio.
"""
from __future__ import annotations

import os

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker


# Por que 240 s y los limites de tiempo: la base esta en AWS Lightsail y el
# sistema puede correr en Azure, cuya salida a internet descarta en silencio las
# conexiones TCP ociosas a los 4 minutos. Una conexion del pool que paso ese
# tiempo sin uso queda muerta sin saberlo, y el pre_ping se quedaba colgado sobre
# ella hasta que el dashboard se rendia ("httpx.ReadTimeout" en Usuarios).
# Reciclarlas antes de los 4 minutos evita el caso, y los limites de PyMySQL
# hacen que, si aun asi pasa, falle en segundos y el pool abra otra.
#
# Ajustables por entorno (11/12/2026). Con la base lejos, cada viaje cuesta
# ~0,4 s y abrir una conexion ~3,4 s: el pre_ping suma un viaje a cada peticion
# y reciclar cada 4 minutos obliga a reabrir conexiones a menudo. Fuera de Azure
# (una PC de desarrollo, sin el corte de 4 minutos) se pueden relajar:
#   DB_PRE_PING=0  DB_RECICLAR_SEGUNDOS=1800
# Sin definirlas, todo queda como antes.
RECICLAR_SEGUNDOS = int(os.getenv("DB_RECICLAR_SEGUNDOS", "240"))
PRE_PING = os.getenv("DB_PRE_PING", "1").strip().lower() not in ("0", "false", "no")
LIMITES_DE_CONEXION = {"connect_timeout": 10, "read_timeout": 60, "write_timeout": 60}


def crear_motor(database_url: str) -> Engine:
    """Motor con pool_pre_ping (por defecto): descarta conexiones muertas tras un
    reinicio de MySQL en lugar de entregarlas al primer request del dia."""
    return create_engine(database_url, pool_pre_ping=PRE_PING,
                         pool_recycle=RECICLAR_SEGUNDOS,
                         connect_args=LIMITES_DE_CONEXION, future=True)


def crear_fabrica_de_sesiones(motor: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=motor, autoflush=False, expire_on_commit=False, class_=Session)
