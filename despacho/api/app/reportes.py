"""Reporte de discrepancias para el gerente de operaciones. HU-15 del Excel.

Numeracion: es la HU-15 de la hoja Backlog del Excel de seguimiento y la HU-14
del documento funcional. El resto del codigo usa la del documento, donde HU-15
es usuarios y tokens (ver README, "Numeracion de las historias").

Como gerente de operaciones, quiero generar un reporte semanal de discrepancias
con totales por severidad, turno y estado, para medir la tendencia de perdidas y
falsos positivos.

Criterios de aceptacion:
  1. El reporte se genera en PDF y Excel desde el dashboard.
  2. Incluye tabla resumen y grafico de eventos por dia.
  3. Se puede elegir cualquier rango de fechas.

Este modulo calcula el reporte; `app/reportes_archivos.py` lo convierte en PDF y
en Excel. Estan separados porque el calculo es lo que hay que probar contra la
base, y el dibujo es lo que cambia cuando alguien pide otro color.

Cuantas consultas cuesta
------------------------
Tres, tenga el periodo un dia o un ano (convencion 9): los eventos del periodo con
su orden, el ultimo veredicto de cada uno, y la cuenta del periodo anterior para
la comparacion. Agrupar por severidad, turno, estado y dia se hace aqui, en
Python, sobre filas que ya llegaron. Con GROUP BY en el motor serian cuatro
consultas mas, y la del turno necesitaria HOUR(), que se comporta igual en MySQL
y MariaDB pero ataria el calculo del turno al motor en lugar de dejarlo en una
tabla que se lee de un vistazo (`TURNOS`).

Decisiones que el backlog no fija
---------------------------------
- Turnos: manana 06:00 a 14:00, tarde 14:00 a 22:00, noche 22:00 a 06:00. El
  documento funcional no los define. Estan en `TURNOS` para cambiarlos en un
  solo sitio si QUINOR trabaja con otros horarios.
- El evento cae en el dia y el turno de su `creado_en`, que es el mismo campo
  con el que filtra la bandeja (HU-11). Un evento de las 02:00 del martes es del
  turno noche del martes, no del lunes: asi el grafico por dia y la bandeja
  cuentan lo mismo.
- Tasa de falsos positivos = falsos positivos / eventos clasificados
  (confirmados + falsos positivos). No se divide entre todos los eventos: un
  pendiente todavia no es ni acierto ni error, y contarlo como acierto bajaria
  la tasa sin que nadie haya revisado nada (convencion 7). Sin clasificados la
  tasa es None, no cero. Es la cifra que el apartado 10.1 exige bajo el 20 %.
- Perdida confirmada = suma de los faltantes de peso de los eventos
  confirmados. Un sobrepeso no compensa un faltante de otra carga, asi que no
  resta.
- La columna "Pendiente" agrupa los estados abiertos que ningun supervisor ha
  tomado: pendiente, pendiente de analisis y sin clip. En revision va aparte
  porque alguien ya lo tiene en la mano.
- Un evento sin severidad (el VLM aun no lo vio) va en su propia fila, "Sin
  severidad". Repartirlo entre las otras tres seria inventar un dato.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import time
from collections import Counter
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Evento, OrdenDespacho, Pesada, Usuario, Veredicto

# Criterio 3 permite "cualquier rango", pero un rango sin techo convierte una
# descarga en una consulta de todo el historico. Un ano y un dia cubre la
# comparacion de un ano entero, incluido uno bisiesto.
DIAS_MAXIMOS = 366

# (clave, nombre en pantalla, hora de inicio, hora de fin). El fin es exclusivo.
TURNOS: tuple[tuple[str, str, int, int], ...] = (
    ("manana", "Mañana", 6, 14),
    ("tarde", "Tarde", 14, 22),
    ("noche", "Noche", 22, 6),
)
CLAVES_DE_TURNO = tuple(t[0] for t in TURNOS)

SEVERIDADES = ("alta", "media", "baja")
SIN_SEVERIDAD = "sin_severidad"

# Columnas de la tabla por estado, en el orden en que se leen.
COLUMNAS_DE_ESTADO = ("confirmado", "falso_positivo", "en_revision", "pendiente")
GRUPO_DEL_ESTADO = {
    "confirmado": "confirmado",
    "falso_positivo": "falso_positivo",
    "en_revision": "en_revision",
    "pendiente": "pendiente",
    "pendiente_analisis": "pendiente",
    "sin_clip": "pendiente",
}


class PeriodoInvalido(ValueError):
    """Un periodo que no se puede reportar. El mensaje dice que corregir."""


def turno_de(momento: dt.datetime) -> str:
    """La clave del turno al que pertenece una hora."""
    hora = momento.hour
    for clave, _nombre, inicio, fin in TURNOS:
        if inicio < fin and inicio <= hora < fin:
            return clave
        if inicio > fin and (hora >= inicio or hora < fin):
            return clave
    raise AssertionError(f"TURNOS no cubre la hora {hora}")  # pragma: no cover


def semana_anterior(hoy: dt.date) -> tuple[dt.date, dt.date]:
    """Lunes y domingo de la ultima semana completa.

    Es el periodo por defecto porque la historia pide un reporte semanal, y una
    semana a medias compararia cinco dias con siete.
    """
    lunes = hoy - dt.timedelta(days=hoy.weekday() + 7)
    return lunes, lunes + dt.timedelta(days=6)


@dataclasses.dataclass(frozen=True)
class Periodo:
    desde: dt.date
    hasta: dt.date
    turno: str | None = None
    # Si las fechas las eligio el sistema. La pantalla lo dice para que nadie
    # crea estar viendo el rango que tenia en la cabeza.
    por_defecto: bool = False

    @property
    def dias(self) -> int:
        return (self.hasta - self.desde).days + 1

    @property
    def anterior(self) -> Periodo:
        """El periodo del mismo largo que termina justo antes de este."""
        hasta = self.desde - dt.timedelta(days=1)
        return Periodo(desde=hasta - dt.timedelta(days=self.dias - 1),
                       hasta=hasta, turno=self.turno)

    @property
    def inicio(self) -> dt.datetime:
        return dt.datetime.combine(self.desde, dt.time.min)

    @property
    def fin(self) -> dt.datetime:
        # Hasta el final del dia, como en la bandeja: "hasta el 30" incluye el 30.
        return dt.datetime.combine(self.hasta, dt.time.max)


def resolver_periodo(desde: dt.date | None = None, hasta: dt.date | None = None,
                     turno: str | None = None,
                     hoy: dt.date | None = None) -> Periodo:
    """Valida lo que llego y completa lo que falta. Criterio 3.

    Sin fechas, la ultima semana completa. Con una sola, se rechaza: completar
    la otra en silencio daria un rango que nadie pidio.
    """
    hoy = hoy or dt.date.today()
    if turno is not None and turno not in CLAVES_DE_TURNO:
        raise PeriodoInvalido(
            f"Turno '{turno}' no existe. Los que hay: {', '.join(CLAVES_DE_TURNO)}.")
    if desde is None and hasta is None:
        desde, hasta = semana_anterior(hoy)
        return Periodo(desde=desde, hasta=hasta, turno=turno, por_defecto=True)
    if desde is None or hasta is None:
        raise PeriodoInvalido("Indique las dos fechas del periodo, desde y hasta.")
    if desde > hasta:
        raise PeriodoInvalido(
            f"La fecha Desde ({desde:%d/%m/%Y}) es posterior a Hasta "
            f"({hasta:%d/%m/%Y}). Corrija el periodo.")
    periodo = Periodo(desde=desde, hasta=hasta, turno=turno)
    if periodo.dias > DIAS_MAXIMOS:
        raise PeriodoInvalido(
            f"El periodo tiene {periodo.dias} días; el máximo es {DIAS_MAXIMOS}. "
            "Para comparar más tiempo, genere un reporte por año.")
    return periodo


@dataclasses.dataclass(frozen=True)
class EventoDelReporte:
    """Una fila de la hoja Detalle del Excel, y la materia de todo lo demas."""

    id: int
    creado_en: dt.datetime
    numero_orden: str
    cliente: str
    producto: str
    diferencia_kg: Decimal
    diferencia_pct: Decimal
    sacos_esperados: int | None
    sacos_contados: int | None
    diferencia_sacos: int | None
    severidad: str | None
    estado: str
    # Quien tomo la ultima decision y cuando. None si nadie lo ha clasificado.
    veredicto_por: str | None = None
    veredicto_en: dt.datetime | None = None

    @property
    def turno(self) -> str:
        return turno_de(self.creado_en)

    @property
    def grupo(self) -> str:
        return GRUPO_DEL_ESTADO[self.estado]

    @property
    def fila_de_severidad(self) -> str:
        return self.severidad or SIN_SEVERIDAD

    @property
    def faltante_kg(self) -> Decimal:
        """Kilos que faltaron. Cero si la carga peso de mas."""
        return -self.diferencia_kg if self.diferencia_kg < 0 else Decimal("0")


@dataclasses.dataclass(frozen=True)
class Reporte:
    periodo: Periodo
    eventos: tuple[EventoDelReporte, ...]
    eventos_periodo_anterior: int
    generado_en: dt.datetime
    segundos: float

    # ------------------------------------------------------------- cifras
    @property
    def total(self) -> int:
        return len(self.eventos)

    def _cuenta(self, grupo: str) -> int:
        return sum(1 for e in self.eventos if e.grupo == grupo)

    @property
    def confirmados(self) -> int:
        return self._cuenta("confirmado")

    @property
    def falsos_positivos(self) -> int:
        return self._cuenta("falso_positivo")

    @property
    def en_revision(self) -> int:
        return self._cuenta("en_revision")

    @property
    def pendientes(self) -> int:
        return self._cuenta("pendiente")

    @property
    def clasificados(self) -> int:
        return self.confirmados + self.falsos_positivos

    @property
    def tasa_falsos_positivos(self) -> float | None:
        if not self.clasificados:
            return None
        return self.falsos_positivos / self.clasificados

    @property
    def perdida_confirmada_kg(self) -> Decimal:
        return sum((e.faltante_kg for e in self.eventos if e.grupo == "confirmado"),
                   Decimal("0.00"))

    @property
    def variacion(self) -> int:
        return self.total - self.eventos_periodo_anterior

    @property
    def sin_severidad(self) -> int:
        return sum(1 for e in self.eventos if e.severidad is None)

    # ------------------------------------------------------------- tablas
    def por_severidad(self) -> list[dict]:
        """Filas Alta, Media, Baja y, solo si hay, Sin severidad. Mas el total."""
        cuenta = Counter((e.fila_de_severidad, e.grupo) for e in self.eventos)
        filas = []
        for severidad in (*SEVERIDADES, SIN_SEVERIDAD):
            fila = {"severidad": severidad,
                    **{g: cuenta[(severidad, g)] for g in COLUMNAS_DE_ESTADO}}
            fila["total"] = sum(fila[g] for g in COLUMNAS_DE_ESTADO)
            if severidad != SIN_SEVERIDAD or fila["total"]:
                filas.append(fila)
        return filas

    def total_por_estado(self) -> dict:
        fila = {g: self._cuenta(g) for g in COLUMNAS_DE_ESTADO}
        fila["total"] = self.total
        return fila

    def por_turno(self) -> list[dict]:
        filas = []
        for clave, nombre, inicio, fin in TURNOS:
            if self.periodo.turno and clave != self.periodo.turno:
                continue
            del_turno = [e for e in self.eventos if e.turno == clave]
            filas.append({
                "turno": clave,
                "nombre": nombre,
                "horario": f"{inicio:02d}:00 a {fin:02d}:00",
                "eventos": len(del_turno),
                "confirmados": sum(1 for e in del_turno if e.grupo == "confirmado"),
                "falsos_positivos": sum(1 for e in del_turno
                                        if e.grupo == "falso_positivo"),
                "perdida_confirmada_kg": sum(
                    (e.faltante_kg for e in del_turno if e.grupo == "confirmado"),
                    Decimal("0.00")),
            })
        return filas

    def por_dia(self) -> list[dict]:
        """Un elemento por cada dia del periodo, tambien los que no tuvieron
        eventos. Un dia sin barra es un dato; un dia que falta en el eje es un
        hueco que el lector tiene que adivinar."""
        cuenta = Counter((e.creado_en.date(), e.fila_de_severidad) for e in self.eventos)
        dias = []
        for n in range(self.periodo.dias):
            fecha = self.periodo.desde + dt.timedelta(days=n)
            fila = {"fecha": fecha,
                    **{s: cuenta[(fecha, s)] for s in (*SEVERIDADES, SIN_SEVERIDAD)}}
            fila["total"] = sum(fila[s] for s in (*SEVERIDADES, SIN_SEVERIDAD))
            fila["confirmados"] = sum(1 for e in self.eventos
                                      if e.creado_en.date() == fecha
                                      and e.grupo == "confirmado")
            fila["perdida_confirmada_kg"] = sum(
                (e.faltante_kg for e in self.eventos
                 if e.creado_en.date() == fecha and e.grupo == "confirmado"),
                Decimal("0.00"))
            dias.append(fila)
        return dias


def _eventos(sesion: Session, periodo: Periodo) -> list:
    """Consulta 1: los eventos del periodo con lo que la hoja Detalle muestra."""
    consulta = (
        select(Evento.id, Evento.creado_en, Evento.diferencia_kg,
               Evento.diferencia_pct, Evento.sacos_contados,
               Evento.diferencia_sacos, Evento.severidad, Evento.estado,
               OrdenDespacho.numero_orden, OrdenDespacho.cliente,
               OrdenDespacho.producto, OrdenDespacho.sacos_esperados)
        .join(Pesada, Evento.pesada_id == Pesada.id)
        .join(OrdenDespacho, Pesada.orden_id == OrdenDespacho.id)
        .where(Evento.creado_en >= periodo.inicio, Evento.creado_en <= periodo.fin)
        .order_by(Evento.creado_en, Evento.id))
    return sesion.execute(consulta).all()


def _ultimos_veredictos(sesion: Session, periodo: Periodo) -> dict[int, tuple]:
    """Consulta 2: quien decidio cada evento del periodo y cuando.

    Se filtra con el mismo rango por subconsulta, no con una lista de ids: con un
    ano de eventos, un IN de miles de valores es una sentencia enorme y el motor
    la planifica peor que un JOIN.
    """
    del_periodo = (select(Evento.id)
                   .where(Evento.creado_en >= periodo.inicio,
                          Evento.creado_en <= periodo.fin))
    consulta = (
        select(Veredicto.evento_id, Veredicto.fecha, Usuario.nombre)
        .join(Usuario, Veredicto.usuario_id == Usuario.id)
        .where(Veredicto.evento_id.in_(del_periodo))
        .order_by(Veredicto.fecha, Veredicto.id))
    # Ordenados por fecha, el ultimo que se escribe en el diccionario es el
    # ultimo veredicto: una correccion de Confirmado a Falso positivo gana.
    return {f.evento_id: (f.nombre, f.fecha) for f in sesion.execute(consulta).all()}


def _cuenta_del_periodo(sesion: Session, periodo: Periodo) -> int:
    """Consulta 3: cuantos eventos tuvo el periodo anterior, para comparar.

    Sin turno basta un COUNT. Con turno hay que mirar la hora de cada uno, y se
    traen solo las marcas de tiempo.
    """
    rango = (Evento.creado_en >= periodo.inicio, Evento.creado_en <= periodo.fin)
    if periodo.turno is None:
        return int(sesion.scalar(select(func.count()).select_from(Evento)
                                 .where(*rango)) or 0)
    marcas = sesion.scalars(select(Evento.creado_en).where(*rango)).all()
    return sum(1 for m in marcas if turno_de(m) == periodo.turno)


def generar(sesion: Session, periodo: Periodo,
            ahora: dt.datetime | None = None) -> Reporte:
    """El reporte completo, en tres consultas."""
    comienzo = time.monotonic()
    veredictos = _ultimos_veredictos(sesion, periodo)
    eventos = []
    for f in _eventos(sesion, periodo):
        if periodo.turno and turno_de(f.creado_en) != periodo.turno:
            continue
        por, en = veredictos.get(f.id, (None, None))
        eventos.append(EventoDelReporte(
            id=f.id, creado_en=f.creado_en, numero_orden=f.numero_orden,
            cliente=f.cliente, producto=f.producto,
            diferencia_kg=f.diferencia_kg, diferencia_pct=f.diferencia_pct,
            sacos_esperados=f.sacos_esperados, sacos_contados=f.sacos_contados,
            diferencia_sacos=f.diferencia_sacos, severidad=f.severidad,
            estado=f.estado, veredicto_por=por, veredicto_en=en))
    anterior = _cuenta_del_periodo(sesion, periodo.anterior)
    return Reporte(periodo=periodo, eventos=tuple(eventos),
                   eventos_periodo_anterior=anterior,
                   generado_en=ahora or dt.datetime.now(),
                   segundos=time.monotonic() - comienzo)


def nombre_de_archivo(periodo: Periodo, extension: str) -> str:
    """reporte_discrepancias_2026-11-24_2026-11-30[_noche].pdf

    Las fechas en ISO para que los archivos se ordenen solos en una carpeta.
    """
    turno = f"_{periodo.turno}" if periodo.turno else ""
    return (f"reporte_discrepancias_{periodo.desde.isoformat()}_"
            f"{periodo.hasta.isoformat()}{turno}.{extension}")
