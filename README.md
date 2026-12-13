# SGR · Sistema de Gestión de Resultados

Aplicación web hecha en Django para registrar y dar seguimiento al trabajo de las delegaciones municipales: atención de público, actividades, compromisos, evidencias, planificación e informes. Cada persona ve solo lo que su rol y sus delegaciones le permiten.

Es un proyecto académico de **Programación Back End / Proyecto Integrado (INACAP)**. Todos los datos son ficticios y no representa un sitio oficial de la Municipalidad de La Serena.

Qué hace cada parte del código (módulos, clases, funciones, modelos, plantillas, JavaScript, estilos y despliegue) está explicado en [`DOCUMENTACION_CODIGO.md`](DOCUMENTACION_CODIGO.md); el código fuente no lleva comentarios.

## Índice

1. [Integrantes](#integrantes)
2. [Descripción](#descripción)
3. [Requisitos](#requisitos)
4. [Instalación](#instalación)
5. [Configuración](#configuración)
6. [Base de datos: migraciones y scripts](#base-de-datos-migraciones-y-scripts)
7. [Despliegue en Amazon Linux 2023](#despliegue-en-amazon-linux-2023)
8. [Datos y cuentas para la revisión en AWS](#datos-y-cuentas-para-la-revisión-en-aws)
9. [App móvil y API](#app-móvil-y-api)
10. [Estado de cada módulo](#estado-de-cada-módulo)
11. [Funciones operativas, simuladas y pendientes](#funciones-operativas-simuladas-y-pendientes)
12. [Instrucciones de pruebas](#instrucciones-de-pruebas)
13. [Entrega y evidencias (A4)](#entrega-y-evidencias-a4)
14. [Estructura del proyecto](#estructura-del-proyecto)

## Integrantes

- Matías Cavieres
- Matías Quiroz
- Sakty Argandoña

Asignatura: Programación Back End · Proyecto Integrado, INACAP. Repositorio: `yuudhar/proyecto-sgr` en GitHub.

## Descripción

El SGR reemplaza las planillas sueltas de las delegaciones municipales por un sistema único con base de datos real:

- **Atención:** buscar a una persona por RUT o nombre e ingresar una atención con su tipo y sub atención. La delegación, el responsable y la fecha se completan solos.
- **Dashboard, tablero de delegación e informes:** indicadores del período, semáforo de metas y exportación a Excel.
- **Mantenedores:** delegaciones, funcionarios, cargos, territorios, beneficiarios, organizaciones comunitarias con su directiva (presidente, secretario, tesorero y demás), catálogo de servicios, períodos, metas, ítems, tipos de atención y sub atención.
- **Operación y evidencias:** la pantalla *Atención* reúne las atenciones (actividades) con su búsqueda, filtros y exportación; además gestiones, agenda colectiva, **Compromisos** (lo físico: las atenciones con visita a terreno llegan solas, en vista de tarjetas por estado), **Cartas** (felicitaciones y reclamos, en vista de tarjetas) y evidencias con archivo real (PDF, imagen, Word o Excel de hasta 10 MB) y su validación.
- **Usuarios y permisos:** roles con permisos por módulo, delegaciones autorizadas por usuario y recuperación de contraseña con un enlace de un solo uso enviado por correo.
- **Auditoría:** cada alta, edición, archivo, exportación y recuperación queda registrada con quién, cuándo y qué valor tenía antes y después.

Todos los listados incluyen búsqueda (sin distinguir mayúsculas ni tildes), paginador, filtros, orden y exportación a Excel. Los formularios se abren en ventanas modales, validan los datos en la pantalla y otra vez en el servidor, y avisan con SweetAlert2.

### Reglas de los datos

- **Contraseñas:** de 8 a 128 caracteres, con al menos una minúscula, una mayúscula, un número y un símbolo (por ejemplo `! # $ %`); además, que no sea de uso común, que no sea solo de números y que no se parezca a los datos del usuario. El mensaje dice exactamente qué le falta. Se revisan al crear un usuario, al cambiar la contraseña desde *Mi perfil* y al recuperarla.
- **Formatos:** RUT con dígito verificador, teléfono, correo, nombres, códigos, usuario y color (`#RRGGBB`) tienen una regla propia en `core/rules.py`, que usan igual el servidor y el navegador.

Los cambios de la versión 16 (archivos de evidencia, foto de perfil, alta única de funcionario y pantalla Atención única) están resumidos en [`docs/CAMBIOS.md`](docs/CAMBIOS.md). En la versión 17, a un funcionario que todavía no tiene usuario se le puede dar el acceso desde su propia pantalla «Editar», sin pasar por Control de usuarios, y su ficha indica con qué usuario ingresa. En la versión 18 los listados y la pantalla Atención buscan mientras se escribe (con una pausa breve) y al cambiar un filtro, sin apretar «Buscar»; el botón y la tecla Enter siguen funcionando. La versión 19 no cambia el sistema ni la base: quita los datos de demostración y deja los scripts de la base al día (ver [`docs/CAMBIOS.md`](docs/CAMBIOS.md)). En la versión 20 el identificador institucional del funcionario se genera solo al guardar y ya no se escribe a mano (ver [`docs/CAMBIOS.md`](docs/CAMBIOS.md)). En la versión 21 los listados ofrecen 5, 15 o 30 filas por página (por defecto 15), la foto de perfil pasa a `ImageField` (ahora requiere Pillow) y se documenta la política de archivos reemplazados (ver [`docs/CAMBIOS.md`](docs/CAMBIOS.md)). En la versión 22 seis mantenedores (Beneficiarios, Territorios, Servicios, Cargos, Tipos de gestión y Agenda) se pueden **eliminar de verdad**, con confirmación de SweetAlert2 y bloqueo si el registro está en uso, y quienes no tenían filtro o buscador lo reciben (ver [`docs/CAMBIOS.md`](docs/CAMBIOS.md)). En la versión 23 el Super Usuario puede **eliminar usuarios**: pasan a «Usuarios eliminados» (no se borran de la base, quedan inactivos y se pueden restaurar) y nadie más ve ni usa esa opción (ver [`docs/CAMBIOS.md`](docs/CAMBIOS.md)). La versión 24 aplica la Clase 11 (Django Channels): los **listados de los mantenedores se actualizan solos** cuando otra persona guarda un cambio y el **dashboard, el tablero de delegación y Validar evidencias también** (si A cambia un dato, B lo ve en su pantalla abierta sin F5); además, el Super Usuario puede ver, cambiar y quitar la foto de perfil de cualquier usuario desde Control de usuarios; el servidor pasa de gunicorn a Daphne (ver [`docs/CAMBIOS.md`](docs/CAMBIOS.md)). La versión 25 implementa tres requisitos del informe: la **meta esperada al día** (cuadro «Ritmo del período» en el dashboard y el tablero), los **estados de compromisos Ingresado, Pendiente, En proceso y Realizado con su historial** y la pantalla **Resumen colectivo** de la agenda (ver [`docs/CAMBIOS.md`](docs/CAMBIOS.md)). La versión 26 calcula **solos** el avance, el cumplimiento y el cumplimiento ponderado de cada meta con las actividades que tienen evidencia aprobada, valida que los ponderadores sumen 100 %, agrega la ficha del funcionario, la actividad reciente, los plazos de compromisos (vencidos, por vencer, fuera de plazo), el inicio personal, la vista por cargos y el control de ediciones simultáneas (ver [`docs/CAMBIOS.md`](docs/CAMBIOS.md)). La versión 27 extiende el **tiempo real a todas las pantallas de consulta** (Atención, fichas de cada registro, historial de estados, Informes, Administración y «Usuarios eliminados»; los formularios de registro y edición no), hace que los **listados también escuchen los cambios hechos desde otras pantallas** y que los catálogos y la auditoría avisen, y agrega la versión de la entrega a los CSS y JS para que el navegador no use archivos viejos y ordena el código (pruebas agrupadas por tema, un solo SQL del esquema vigente y un solo historial de cambios) (ver [`docs/CAMBIOS.md`](docs/CAMBIOS.md)).

## Requisitos

| Qué | Versión |
|---|---|
| Python | 3.12 o superior (en el servidor se usa 3.13) |
| Django | 6.1.1 |
| Pillow | 12.3.0 (lo exige `ImageField` de la foto de perfil; se instala con `requirements.txt`) |
| Base de datos | SQLite (desarrollo, no necesita instalar nada) o MariaDB 10.11 / MySQL 8.4 o superior (producción) |
| `mysqlclient` | 2.2.1 o superior, solo si se usa MariaDB o MySQL |
| Navegador | Chrome, Edge o Firefox actualizados |
| Channels y Daphne | 4.3.2 y 4.2.3 (tiempo real: listados y dashboard en vivo; Daphne es el servidor ASGI, también en local con `runserver`) |
| Servidor (despliegue) | Amazon Linux 2023, Apache, Daphne y certbot |

Las dependencias de Python están en `requirements.txt` (desarrollo) y `deploy/requirements-produccion.txt` (servidor). Bootstrap 5 y SweetAlert2 vienen incluidos en el proyecto: funciona sin internet.

## Instalación

Abre una terminal (Git Bash en Windows) dentro de la carpeta del proyecto, la que contiene `manage.py`.

**Windows (Git Bash):**

```bash
python -m venv venv
source venv/Scripts/activate
python -m pip install -r requirements.txt

cp .env.example .env

python manage.py migrate
python manage.py seed_roles              # crea los 5 roles con sus permisos
python manage.py seed_management_types   # crea los tipos de gestión
python manage.py createsuperuser         # tu propia cuenta de administrador
python manage.py runserver
```

**Linux o macOS:**

```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt

cp .env.example .env

python manage.py migrate
python manage.py seed_roles              # crea los 5 roles con sus permisos
python manage.py seed_management_types   # crea los tipos de gestión
python manage.py createsuperuser         # tu propia cuenta de administrador
python manage.py runserver
```

Luego abre `http://127.0.0.1:8000/`. Las próximas veces solo hacen falta la activación del entorno y `python manage.py runserver`.

### Sin datos de demostración

`migrate` solo crea las tablas, sin datos. El sistema no trae datos ficticios ni cuentas de partida: los roles, los tipos de gestión y tu superusuario se crean con los tres comandos de arriba, y todo lo demás se registra desde el portal o directamente en la base (phpMyAdmin). Los datos que usan las pruebas automáticas están en `core/datos_prueba.py` y solo se cargan en la base temporal de las pruebas: **ese módulo no se carga nunca en el servidor**. Para la revisión grupal existe un comando aparte, `cargar_datos_revision`, que carga datos ficticios y las seis cuentas de prueba (ver [Datos y cuentas para la revisión en AWS](#datos-y-cuentas-para-la-revisión-en-aws)).

### Cuentas

Las cuentas son registros de la base (en el servidor, MariaDB: phpMyAdmin, base `sgr_django`, tabla `auth_user`; la contraseña se guarda cifrada, nunca en texto). Se ingresa con el **usuario** (o con el correo). Se crean, se editan y se desactivan en *Control de usuarios*, y cada persona cambia su contraseña en *Mi perfil*. **La política de contraseña solo se exige en los formularios: las cuentas creadas con `createsuperuser`, `set_password` o `changepassword` no pasan por ella.**

Los roles de la tabla siguiente son los que usan las pruebas automáticas y la guía de pruebas por rol (en el servidor existen las cuentas que el equipo haya creado):

| Usuario | Rol |
|---|---|
| `admin` | Super Usuario, ve todo |
| `coordinacion1` | Coordinación: catálogos y planificación |
| `jefatura1` | Jefatura de la Delegación Norte |
| `supervision1` | Jefatura con las delegaciones Norte y Sur |
| `matias.cavieres` | Funcionario y Verificador, Delegación Norte |
| `matias.quiroz` | Funcionario y Verificador, Delegación Sur |
| `consulta1` | Solo lectura |
| `cliente1` | Cliente (Marta Villarroel Cáceres): portal con solo sus datos y sus atenciones |
| `cliente2` | Cliente (Carla Muñoz): portal con solo sus datos y sus atenciones |

### Verificación en dos pasos (v56 y v57)

Después de la contraseña, el sistema pide el código de 6 dígitos de una app autenticadora del celular (Google Authenticator, Microsoft Authenticator u otra compatible con TOTP). El código cambia cada 30 segundos y no se puede usar dos veces.

- **Opcional por ahora (v57):** cada cuenta la activa en *Mi perfil › Verificación en dos pasos* y desde ese momento se la pide en cada ingreso. Cuando la municipalidad lo decida se hace obligatoria para las cuentas internas con `sudo bash /opt/sgr/app/deploy/al2023/verificacion_obligatoria.sh si` (y `no` para volver atrás). Siendo obligatoria, en el primer ingreso se muestra el QR para activarla. El perfil Cliente siempre puede elegir.
- **Código por correo antes del QR (v57):** para activarla, primero llega un código de 6 dígitos al correo de la cuenta y recién con él se ve el QR. Vence en 10 minutos. Funciona si el servidor tiene correo configurado; sin correo, el QR se muestra directo. `python manage.py estado_verificacion` muestra qué cuentas no tienen un correo donde recibirlo.
- **Cambiar de celular:** *Mi perfil › Verificación en dos pasos › Cambiar de celular*, escribiendo primero el código de la app actual.
- **Códigos de respaldo:** al activarla (y en *Mi perfil › Verificación en dos pasos › Ver códigos de respaldo*, con el código actual de la app) se muestran diez códigos como `ABCDE-FGH23`. Cada uno sirve **una sola vez** en lugar del código de la app, en la web y en la app móvil. *Renovar códigos* invalida los anteriores. No se guardan en la base: se calculan con `SECRET_KEY` y la clave de la app, y cada uso queda en la auditoría.
- **Si se pierde el celular sin códigos de respaldo:** un administrador la restablece con `python manage.py restablecer_verificacion <usuario> --por <su_usuario>` o con la acción del panel de Django (*Perfiles de usuario*). En el siguiente ingreso la persona la configura otra vez. Todo queda en la auditoría.
- **Cinco códigos equivocados** bloquean el ingreso de esa cuenta 15 minutos, igual que las contraseñas.
- **La app móvil también la pide:** si la cuenta la tiene activa, la app muestra el campo del código. Una cuenta interna que aún no la activa debe entrar primero a la web.
- **Configuración:** `SGR_MFA_OBLIGATORIO` (`True` = obligatoria para las cuentas internas; el código trae `True` por omisión y el ejemplo de producción, `False`). `SGR_MFA_CODIGO_CORREO` (vacío = activo si hay `EMAIL_HOST`). `SGR_MFA_EMISOR` cambia el nombre que aparece en la app (por omisión «SGR La Serena»).

### Recuperar la contraseña

En la pantalla de ingreso, *¿Olvidaste tu contraseña?*:

1. Escribes el correo de la cuenta. La respuesta es **siempre la misma**, exista o no ese correo (*«Si ese correo está registrado, te enviamos un enlace…»*): nadie puede averiguar qué correos están registrados.
2. Llega un correo con un **enlace firmado por Django**. Vale **1 hora** (`PASSWORD_RESET_TIMEOUT`) y se usa **una sola vez**: en cuanto cambias la contraseña, ese enlace y cualquier otro pendiente de la cuenta dejan de servir. A cada cuenta se le mandan como máximo **5 enlaces por hora**.
3. Al abrir el enlace eliges la contraseña nueva, que pasa por los validadores de Django (largo, no común, no solo números, no parecida a tus datos) y se confirma con SweetAlert2. Después vuelves al ingreso; las demás sesiones abiertas de esa cuenta se cierran.
4. Un enlace inventado, vencido o ya usado muestra *«Este enlace ya no sirve»* con código **400**, sin detalles técnicos, y ofrece pedir otro.

El correo sale por SMTP con los datos del `.env`. Cada cuenta necesita un correo propio (se edita en *Control de usuarios*). El enlace se arma con la dirección con la que se abrió el sitio, así que en AWS llega como `http://<ip-o-dominio>/recuperar/…` (con `https` si el sitio ya está bajo HTTPS).

**En desarrollo** (sin `EMAIL_HOST`): el correo no sale, se imprime en la terminal donde corre el servidor, con el enlace en una línea propia. Si el enlace es largo, la terminal puede mostrarlo partido con un `=` al final de la línea (así se codifican los correos): junta las líneas y borra esos `=`; en un buzón real se ve entero. Las cuentas demo tienen un correo `usuario@sgr.example`.

**Con correo real** (obligatorio para la revisión en AWS: mostrar solo el enlace en la consola no sirve). Hay tres caminos gratuitos; todos se configuran con las mismas variables del `.env`:

| Servicio | `EMAIL_HOST` | `EMAIL_PORT` | `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | Notas |
|---|---|---|---|---|
| **Gmail** (el más rápido) | `smtp.gmail.com` | `587` (`EMAIL_USE_TLS=True`) | tu cuenta de Gmail y una **contraseña de aplicación** | Exige verificación en dos pasos en esa cuenta; la contraseña de aplicación se crea en *Cuenta de Google → Seguridad → Contraseñas de aplicaciones*. Con las claves normales no funciona. `DEFAULT_FROM_EMAIL` debe ser esa misma cuenta. |
| **Mailtrap** (buzón de pruebas) | `sandbox.smtp.mailtrap.io` | `2525` (también `587`) | usuario y clave de tu *sandbox* (pestaña *Integration*) | Los correos **no llegan a nadie**: se leen en el panel de Mailtrap, que se puede abrir durante la revisión. Ideal para mostrar el enlace sin depender de una casilla real. |
| **Amazon SES** | `email-smtp.<región>.amazonaws.com` | `587` (`EMAIL_USE_TLS=True`) | credenciales **SMTP** creadas en SES (no las de IAM) | Hay que verificar el remitente (`DEFAULT_FROM_EMAIL`); mientras la cuenta esté en *sandbox* de SES, también hay que verificar cada destinatario. |

Ejemplo (Mailtrap):

```ini
EMAIL_HOST=sandbox.smtp.mailtrap.io
EMAIL_PORT=2525
EMAIL_USE_TLS=True
EMAIL_HOST_USER=<usuario-del-sandbox>
EMAIL_HOST_PASSWORD=<clave-del-sandbox>
DEFAULT_FROM_EMAIL=sgr@proyecto.local
```

**Cómo probarlo en AWS** (después de poner los datos en `/etc/sgr/sgr.env` y reiniciar el servicio con `sudo systemctl restart sgr`):

```bash
cd /opt/sgr/app; set -a; . /etc/sgr/sgr.env; set +a
sudo -E -u sgr /opt/sgr/venv/bin/python manage.py sendtestemail destinatario@ejemplo.cl
```

`sendtestemail` es de Django: manda un correo de prueba con la misma configuración y, si el SMTP rechaza la conexión o la clave, muestra el error real (la pantalla de recuperación nunca lo muestra, a propósito). Cuando llegue, repite el flujo completo en el navegador: pedir el enlace → abrirlo → elegir la clave → comprobar que la anterior ya no entra y que el mismo enlace ya no abre nada. El puerto 25 está bloqueado por defecto en EC2; usa 587 o 2525.

Si el correo no llega, el servidor lo anota en su registro (`journalctl -u sgr`, línea *«No se pudo enviar el enlace de recuperación a la cuenta N»*) y la persona ve la misma respuesta de siempre.

## Configuración

La configuración se lee desde el archivo `.env`, que se crea a partir de `.env.example` y **nunca se sube al repositorio** (está en `.gitignore`). Las variables principales:

| Variable | Uso |
|---|---|
| `DEBUG` | `True` en desarrollo y `False` en producción |
| `SECRET_KEY` | clave secreta propia; con `DEBUG=False` es obligatoria (el sistema no arranca con la de ejemplo) |
| `ALLOWED_HOSTS` | dominios o IP desde los que se accede, separados por coma |
| `DB_ENGINE` | `sqlite` (por defecto) o `mysql` (sirve para MariaDB) |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | conexión a MariaDB/MySQL |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` | correo del enlace de recuperación de contraseña (ver *Recuperar la contraseña*) |
| `CSRF_TRUSTED_ORIGINS`, `HTTPS`, `BEHIND_PROXY` | publicación detrás de Apache o nginx con HTTPS |
| `CACHE_BACKEND`, `REDIS_URL` | caché compartida (la usa el chequeo de `/salud/`): `locmem`, `redis` o `db` |
| `MEDIA_ROOT` | carpeta de los archivos subidos (evidencias y fotos); vacío = carpeta `media/` del proyecto |
| `BACKUP_DIR`, `BACKUP_KEEP_DAYS`, `BACKUP_MAX_AGE_HOURS` | respaldo diario (ver *Respaldo y restauración*): carpeta, días que se guardan (14) y horas tras las cuales `/salud/` lo marca atrasado (36) |

### Funciones de los cargos (descriptor 2026)

Cada cargo tiene una **descripción** y una lista de **funciones**, según el descriptor de funciones 2026 de las Delegaciones Municipales. Se ven en la **ficha personal** del funcionario (sección «Funciones del cargo») y se mantienen en Organización › Cargos y Funciones de cargos.

- `python manage.py cargar_funciones_cargos` carga los siete cargos del descriptor (Delegado, Gestor Social, Apoyo Administrativo, Organizaciones Comunitarias, Gestor de Compras y Proyectos, Gestión y Planificación y Coordinador de Servicios Comunitarios) con sus funciones. Se puede repetir sin duplicar nada y no pisa lo editado a mano.
- Los cargos de demostración (Encargado Social, Coordinador de Terreno, Jefe de Delegación y Analista de Datos) no traen funciones; se les pueden agregar desde Funciones de cargos.

### Corregir los datos de revisión (v45, completado en las v46 a v49)

- `python manage.py corregir_datos_revision` muestra qué cambiaría en los datos de revisión ya cargados (cargos, identificadores, compromisos, ausencias, cambios de trimestre y metas) para que tengan sentido entre sí. No guarda nada.
- `python manage.py corregir_datos_revision --aplicar` guarda los cambios. Se puede repetir sin problema. Después de corregir, no se debe volver a correr `cargar_datos_revision`.
- Para crear las cuentas `editor_b` y `admin_b` de la Delegación Sur se entrega la contraseña con `--password` o con la variable `SGR_REVISION_PASSWORD`. Desde la v46, las cartas, ausencias y ajustes de Sur quedan registrados por `admin_b`. Desde la v49, el paso `periodos` reparte los períodos anuales en trimestres (metas, cartas, ajustes e indicadores incluidos), así los cambios de trimestre se pueden crear por pantalla. Desde la v47, el paso `restos` repara también los registros de pruebas hechas a mano que la auditoría marca (atenciones, gestiones, compromisos, evidencias e identificadores). Desde la v55, el paso `avance` da a las metas de atenciones de 2026 un objetivo trimestral creíble (15 a 24) con las atenciones y evidencias aprobadas que explican su avance, y deja la meta de `editor_a` del trimestre en curso a una evidencia del verde (tarda unos segundos en un equipo y algunos minutos en el servidor).

### Compromisos que suman al resultado (v56, RF-020)

Los compromisos de los que un funcionario es responsable suman a su resultado del período como un **ajuste** (la misma tabla Ajuste de las felicitaciones y los reclamos). La regla es la bonificación = `SGR_PESO_COMPROMISOS` × compromisos realizados a tiempo ÷ compromisos vencidos o realizados del período. Por ejemplo, con peso 10, quien realiza a tiempo 8 de 10 suma 8 puntos.

- **Está apagado** (`SGR_PESO_COMPROMISOS=0`) hasta que la clienta fije el peso. Con 0 no se crea ningún ajuste ni cambia ningún cálculo.
- «A tiempo» es realizado en la fecha comprometida o antes, según el historial de estados. Un compromiso que todavía está en plazo no cuenta.
- Se actualiza solo al cambiar el estado, el responsable o la fecha de un compromiso. Además, cada día hábil corre `python manage.py bonificar_compromisos` (en `sgr-avisos.service`), porque un compromiso que vence sin realizarse cambia el resultado sin que nadie lo edite. Después de cambiar el peso conviene correrlo a mano.

### Avisos por correo (v56)

Cada día hábil a las 08:00, el temporizador `sgr-avisos.timer` corre `python manage.py enviar_avisos`. A cada cuenta interna activa con correo le llega un resumen de sus compromisos vencidos o por vencer (en los próximos `SGR_DIAS_POR_VENCER` días) y, si puede validar, de las evidencias de otras personas que esperan su revisión. Si no tiene nada pendiente, no se le escribe.

- Se activa con `SGR_AVISOS_CORREO=True` y un servidor de correo en el `.env` (los mismos datos que la recuperación de contraseña). `SGR_URL_BASE` (por ejemplo `https://32.198.200.215`) arma los enlaces del correo.
- `python manage.py enviar_avisos --simular` muestra a quién y qué se enviaría, sin enviar; `--usuario <cuenta>` lo limita a una cuenta.

### Alertas de monitoreo (v56)

Cada 10 minutos, el temporizador `sgr-vigilar.timer` corre `python manage.py vigilar`, que revisa que `/salud/` responda a través de Apache, la base de datos, la caché, el último respaldo (y su copia en S3, si está activa), el espacio libre en el disco y el antivirus (si está activo). Cuando un chequeo empieza a fallar escribe a `SGR_ALERTAS_CORREO`, recuerda cada `SGR_VIGILAR_REPETIR_HORAS` horas (6) si sigue mal y avisa cuando se normaliza. El resultado también queda en `journalctl -u sgr-vigilar`.

- `python manage.py vigilar --probar-correo` envía un correo de prueba a las direcciones configuradas.
- `deploy/instalar_tareas.sh` instala este temporizador y el de los avisos; `actualizar.sh` lo corre en cada despliegue.

### Respaldo y restauración

El respaldo guarda la base de datos y los archivos subidos (evidencias y fotos). Cada respaldo son tres archivos con la misma marca de fecha y hora de Santiago (`sgr-AAAAMMDD-HHMMSS`) en `BACKUP_DIR` (por defecto `respaldos/`, y en AWS `/opt/sgr/respaldos`, que no se sube a git):

| Archivo | Contenido |
|---|---|
| `sgr-AAAAMMDD-HHMMSS-base.sql.gz` | la base de datos (volcado de `mysqldump` en MariaDB/MySQL; en SQLite, una copia de la base) |
| `sgr-AAAAMMDD-HHMMSS-archivos.tar.gz` | los archivos subidos |
| `sgr-AAAAMMDD-HHMMSS.json` | el manifiesto: versión del sistema, tamaños y huellas sha256 |

- **A mano:** `python manage.py respaldar` hace un respaldo, borra los de más de 14 días (siempre deja los últimos 3) y lista lo que hay. `--listar` solo lista; `--sin-limpiar` no borra; `--dias N` cambia los días.
- **Cada día:** en AWS, `deploy/actualizar.sh` instala (con `deploy/instalar_respaldo.sh`) el temporizador `sgr-respaldo.timer`, que corre todos los días a las 03:30 hora del servidor (si estaba apagado, apenas arranca). Se ve con `systemctl list-timers sgr-respaldo.timer` y `journalctl -u sgr-respaldo`. Hace falta `mysqldump` (paquete `mariadb105` en Amazon Linux 2023; el instalador lo agrega).
- **Restaurar:** `python manage.py restaurar_respaldo sgr-AAAAMMDD-HHMMSS` solo muestra qué se haría; con `--confirmar` restaura. Antes de tocar nada comprueba las huellas y guarda una copia de seguridad del estado actual (`sgr-antes-de-restaurar-…`, que no se borra por antigüedad). `--sin-archivos` restaura solo la base. En el servidor, con el servicio detenido: `sudo systemctl stop sgr`, `sudo bash -c 'set -a; . /etc/sgr/sgr.env; set +a; sudo -E -u sgr /opt/sgr/venv/bin/python /opt/sgr/app/manage.py restaurar_respaldo <sello> --confirmar'` y `sudo systemctl start sgr`.
- **Estado:** `/salud/` agrega `respaldo` (fecha y edad del último respaldo diario). Es informativo: un respaldo atrasado no hace caer el servicio.
- La contraseña de la base nunca va en el comando: `mysqldump` y `mysql` la reciben por la variable de entorno `MYSQL_PWD`.
- **Copia fuera del servidor (v56):** con `SGR_RESPALDO_S3=s3://<bucket>/sgr` en el `.env`, `respaldar` sube además los tres archivos a Amazon S3 con la CLI de AWS (cifrados con SSE-S3). Si la copia falla, el respaldo local queda hecho pero el comando termina con error, para que el temporizador y el monitoreo lo muestren. `python manage.py respaldar --subir <sello>` reintenta la copia de un respaldo que ya existe. Las credenciales no van en el `.env`: la instancia usa un rol de IAM con la política `deploy/al2023/politica_s3_respaldo.json` (solo `s3:PutObject` sobre esa carpeta). Cuánto tiempo se guardan en S3 lo decide una regla de ciclo de vida del bucket. Vacío = solo en el servidor, como hasta la v55.

### Ejemplo de configuración sin secretos

Para desarrollo (`.env`):

```ini
DEBUG=True
SECRET_KEY=cambia-esto-por-una-clave-secreta-propia
ALLOWED_HOSTS=localhost,127.0.0.1
DB_ENGINE=sqlite
DB_NAME=db.sqlite3
EMAIL_HOST=
```

Para MariaDB/MySQL, reemplaza el bloque de base de datos:

```ini
DB_ENGINE=mysql
DB_NAME=sgr_django
DB_USER=sgr_user
DB_PASSWORD=<la-clave-de-tu-base>
DB_HOST=localhost
DB_PORT=3306
```

y descomenta `mysqlclient` en `requirements.txt`. Para enviar el correo de recuperación con Gmail (la contraseña es una *contraseña de aplicación* de la misma cuenta, no la de ingreso):

```ini
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=<tu-cuenta>@gmail.com
EMAIL_HOST_PASSWORD=<contraseña-de-aplicación>
DEFAULT_FROM_EMAIL=<tu-cuenta>@gmail.com
```

Las plantillas completas para el servidor están en `deploy/sgr.env.example` y `deploy/al2023/sgr.env.example`, siempre con los secretos en blanco.

### Archivos subidos: límites y política

El sistema recibe dos tipos de archivos. Ninguno se guarda dentro de la base de datos: la tabla guarda solo la ruta (`varchar(255)`) y el archivo queda en `MEDIA_ROOT`.

| Qué se sube | Campo | Tipos aceptados | Máximo | Carpeta dentro de `MEDIA_ROOT` |
|---|---|---|---|---|
| Archivo de una evidencia | `Evidence.file_link` (`FileField`) | PDF, PNG, JPG, Word (`.docx`) o Excel (`.xlsx`) | 10 MB | `evidencias/AAAA/` |
| Foto de perfil | `UserProfile.photo` (`ImageField`, requiere Pillow) | PNG o JPG | 2 MB | `fotos/` |

Qué se revisa en el servidor (`check_upload` en `core/uploads.py`): que la extensión esté permitida, que el archivo no pese más del máximo, que no esté vacío y que el contenido corresponda a la extensión (no basta con que el nombre termine en `.pdf`). En la foto, además, `ImageField` con Pillow comprueba que sea una imagen real, no solo que empiece con la firma de una. Desde la v56, si `SGR_ANTIVIRUS=clamd`, el archivo pasa además por el antivirus ClamAV antes de guardarse; si tiene un virus se rechaza con un mensaje (ver «Antivirus» más abajo). El atributo `accept` del navegador solo orienta; la decisión es del servidor. El archivo se guarda con un nombre propio (el código de la evidencia o el usuario, más un número al azar), nunca con el que trae el computador de quien sube; el nombre original queda anotado en los metadatos de la evidencia.

Cómo se entregan: no hay ninguna URL pública hacia `media/`. Los archivos se abren solo por `evidence_file` y `profile_photo` (`core/views.py`), que piden sesión iniciada; la evidencia, además, el permiso de ver evidencias y estar dentro de la delegación activa. La carpeta `media/` está en `.gitignore`: no se sube a Git. En el servidor queda en `/opt/sgr/app/media` (o en `MEDIA_ROOT` si se define) y hay que respaldarla junto con la base de datos.

**Antivirus (v56)**

`core/antivirus.py` envía cada archivo subido al servicio `clamd` de ClamAV (comando INSTREAM, por su socket) antes de guardarlo. Se instala en el servidor con `sudo bash deploy/al2023/instalar_antivirus.sh`, que instala los paquetes, baja las firmas, da acceso al socket al usuario `sgr` y agrega al `.env`:

```ini
SGR_ANTIVIRUS=clamd
SGR_ANTIVIRUS_SOCKET=/run/clamd.scan/clamd.sock
SGR_ANTIVIRUS_ESTRICTO=False
```

Con `SGR_ANTIVIRUS` vacío no se revisa nada, igual que hasta la v55. Si clamd no responde, con `SGR_ANTIVIRUS_ESTRICTO=False` el archivo se acepta y queda una advertencia en el registro del servidor; con `True` se rechaza hasta que el antivirus vuelva. clamd necesita alrededor de 1,5 GB de RAM.

**Qué pasa con un archivo cuando se reemplaza, se archiva o queda sin registro**

El registro y su archivo tienen ciclos de vida distintos: cambiar o archivar el registro no limpia por sí solo el archivo. Estas son las decisiones del equipo:

| Situación | Qué pasa con el archivo | Por qué |
|---|---|---|
| Cambiar la foto de perfil | Se borra la foto anterior | Una foto vieja no tiene valor para el registro y no conviene dejar fotos de personas sin uso |
| Quitar la foto de perfil | Se borra el archivo | Lo mismo |
| Reemplazar el archivo de una evidencia (Editar) | El archivo anterior **no se borra**: queda en `MEDIA_ROOT` como rastro. Los metadatos de la evidencia pasan a describir el archivo nuevo (nombre original, tipo, tamaño y huella SHA-256) y, si ya estaba revisada, vuelve a «Pendiente» para una nueva revisión | Se conserva lo que alguien pudo haber revisado antes; la edición queda en la auditoría |
| Archivar una evidencia | El archivo se conserva. Desde las pantallas del sistema las evidencias solo se archivan, no se eliminan, y un archivado se puede restaurar | Archivar no es borrar |
| Archivo que quedó sin registro (huérfano) | Sigue en el disco, pero el sistema no lo puede abrir ni mostrar, porque cada archivo se entrega solo a partir de un registro | Un archivo suelto no se expone a nadie |
| Limpieza | No hay limpieza automática. Si hace falta liberar espacio, se revisa a mano comparando la carpeta `media/evidencias/` con la columna `file_link` de `evidence_evidence` antes de borrar algo | Borrar sin revisar podría eliminar una evidencia que sigue en uso |

En resumen: las fotos se limpian solas; los archivos de evidencia se conservan hasta que el equipo decida borrarlos a mano.

## Base de datos: migraciones y scripts

El esquema se crea con las **migraciones de Django**, que vienen en el repositorio (`python manage.py migrate`):

| Aplicación | Migraciones |
|---|---|
| `core` | `0001_initial` (auditoría) |
| `accounts` | `0001_initial`, `0002_roleprofile`, `0003_create_role_profiles`, `0004_userroledelegation` |
| `organization` | `0001_initial`, `0002_delegation_color`, `0003_delegation_address_commune_item_description` |
| `planning` | `0001_initial` |
| `operations` | `0001_initial` |
| `evidence` | `0001_initial` |

Comandos de datos (`python manage.py <comando>`):

| Comando | Para qué |
|---|---|
| `seed_roles` | Crea los roles Coordinación, Jefatura, Funcionario, Verificador y Consulta con sus permisos |
| `seed_management_types` | Crea los tipos de gestión |
| `cargar_datos_revision` | Carga reproducible para la revisión: más de 3.100 registros ficticios en dos ámbitos y las seis cuentas de prueba; ejecuta antes `seed_roles` y `seed_management_types`, y no duplica al repetirse (ver [Datos y cuentas para la revisión en AWS](#datos-y-cuentas-para-la-revisión-en-aws)) |
| `cargar_volumen_estres` | Carga un volumen grande de registros marcados como prueba (`--limpiar` los borra); necesita funcionarios e ítems ya creados |
| `exportar_registro_pruebas` | Genera `docs/pruebas/registro_pruebas_funcionales.csv` y `.xlsx` |

La carpeta `sql/` tiene un solo archivo, **`sgr_django.sql`**: la estructura de la base del servidor (`sgr_django`, 41 tablas, MariaDB/MySQL, sin datos ni contraseñas), al día con las migraciones de Django. Sirve para crear la base a mano en phpMyAdmin; con `python manage.py migrate` se obtiene lo mismo.

**Zonas horarias en MariaDB:** los informes agrupan por fecha en hora de Chile y necesitan las tablas de zonas horarias del motor. Se cargan una vez con:

```bash
mysql_tzinfo_to_sql /usr/share/zoneinfo | mysql -u root -p mysql
```

## Despliegue en Amazon Linux 2023

El sistema se publica en una instancia EC2 con Amazon Linux 2023 (la AMI LAMP de AWS, con Apache, PHP, MariaDB y phpMyAdmin). La guía completa, con los comandos paso a paso, está en [`docs/aws/DESPLIEGUE_AL2023.md`](docs/aws/DESPLIEGUE_AL2023.md). La versión genérica con nginx está en `docs/aws/DESPLIEGUE_AWS.md`.

### Cómo encaja cada pieza

| Pieza | Para qué |
|---|---|
| Apache | Recibe los puertos 80 y 443, pone el certificado, sirve `/static/` y `/phpMyAdmin`, y le pasa el resto a Daphne; `/ws/` pasa por WebSocket (`deploy/al2023/apache-http.conf` y `apache-https.conf`) |
| Daphne (servicio `sgr`) | Ejecuta Django por ASGI en `127.0.0.1:8000`: atiende HTTP y WebSocket con un solo proceso (`deploy/sgr.service`). Reemplaza a gunicorn desde la v24 |
| MariaDB 10.11 | Base de datos `sgr_django` con el usuario `sgr_user`. Django 6.1 no se conecta a la 10.5 que instala el tutorial LAMP: hay que instalar `mariadb1011-server` |
| certbot (`/opt/certbot`) | Certificado de Let's Encrypt para la IP pública o un dominio, con renovación automática (`sgr-certbot.timer`) |

Rutas en el servidor: aplicación en `/opt/sgr/app`, entorno virtual en `/opt/sgr/venv`, variables en `/etc/sgr/sgr.env` (permiso 600, dueño `sgr`).

Grupo de seguridad: puerto 22 solo desde tu IP; 80 y 443 abiertos; el 3306 no se abre.

### Pasos resumidos

1. **MariaDB 10.11:** `sudo dnf install -y mariadb1011-server mariadb1011-devel`, `sudo systemctl enable --now mariadb`, `sudo mysql_secure_installation`.
2. **Base de datos** (en phpMyAdmin, pestaña SQL):
   ```sql
   CREATE DATABASE sgr_django CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'sgr_user'@'localhost' IDENTIFIED BY '<clave>';
   GRANT ALL PRIVILEGES ON sgr_django.* TO 'sgr_user'@'localhost';
   ```
3. **Instalar** (clona el repositorio, crea el usuario `sgr`, el entorno virtual, `/etc/sgr/sgr.env` con una `SECRET_KEY` nueva, el servicio y Apache):
   ```bash
   git clone -b <rama> --single-branch https://github.com/yuudhar/proyecto-sgr.git && cd proyecto-sgr
   sudo bash deploy/al2023/instalar_al2023.sh https://github.com/yuudhar/proyecto-sgr.git <rama> <ip-o-dominio>
   ```
4. **Migrar y arrancar:** `cd /opt/sgr/app && sudo bash deploy/actualizar.sh <rama>`. Hace `check --deploy`, `migrate`, `collectstatic`, carga las zonas horarias de MariaDB si faltan (`deploy/zonas_horarias.sh`, v59: sin ellas los informes muestran 0 evidencias) y reinicia el servicio.
5. **Roles, datos y cuentas:** `actualizar.sh` **no ejecuta** `seed_roles` ni `seed_management_types` ni carga datos. Para la revisión se corre `cargar_datos_revision` (ejecuta los dos primeros por su cuenta; ver [Datos y cuentas para la revisión en AWS](#datos-y-cuentas-para-la-revisión-en-aws)); si solo se quiere la base mínima, `seed_roles`, `seed_management_types` y `createsuperuser` (como root, con las variables de `/etc/sgr/sgr.env` cargadas).
6. **HTTPS:** `sudo bash deploy/al2023/https_certificado.sh <ip-o-dominio> <correo>`. Con `--prueba` ensaya contra el entorno de pruebas de Let's Encrypt sin tocar el sitio. Deja `HTTPS=True`, redirige el 80 al 443 y crea el temporizador de renovación.
7. **Comprobar:** `curl https://<ip-o-dominio>/salud/` (responde con la versión desplegada) y `systemctl list-timers sgr-certbot.timer`.

### Actualizar a una versión nueva

```bash
cd /opt/sgr/app && sudo bash deploy/actualizar.sh <rama-o-etiqueta>
```

### Producción: lo que ya está configurado

`DEBUG=False`, `SECRET_KEY` propia, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, cookies seguras y redirección a HTTPS, archivos estáticos servidos por Apache, y una sola instancia de Daphne para que la capa de canales en memoria sea válida (con más procesos haría falta `channels_redis` para el tiempo real, y Redis para la caché compartida, `CACHE_BACKEND=redis`). phpMyAdmin queda detrás del mismo HTTPS y se puede limitar a una IP en `/etc/httpd/conf.d/00-sgr.conf`.

## Datos y cuentas para la revisión en AWS

La revisión grupal se hace sobre la aplicación desplegada en AWS, con datos ficticios y seis cuentas de prueba. Esta sección dice cómo llegar a ella, cómo arrancan HTTP y WebSocket, cómo se cargan los datos y qué puede y no puede hacer cada cuenta. **Las contraseñas no están en el repositorio ni en este documento.**

Para ensayar antes los diez pasos con estas cuentas (pruebas automáticas, herramienta con navegador y guía de qué mostrar y qué resultado esperar) está [`docs/ENSAYO_REVISION.md`](docs/ENSAYO_REVISION.md).

### Dirección de acceso (AWS)

| Dato | Valor |
|---|---|
| Dirección de acceso | `https://32.198.200.215/` (IP elástica de la instancia EC2, con certificado de Let's Encrypt para la IP desde el 13-dic; `http://` redirige a `https://`) |
| Recurso AWS | Una instancia EC2 con Amazon Linux 2023 (AMI LAMP): Apache, Daphne y MariaDB 10.11 en la misma máquina |
| Commit desplegado | `/salud/` (por ejemplo `https://32.198.200.215/salud/`) muestra la etiqueta y el commit que están corriendo; se compara con el último commit de `main` |

### Cómo arrancan HTTP y WebSocket

- **Un solo servidor ASGI:** Daphne ejecuta `sgr_project.asgi:application`, que atiende el HTTP de Django y el WebSocket de Channels (rutas `/ws/crud/<módulo>/` y `/ws/live/`).
- **En AWS** lo hace el servicio `sgr` (`deploy/sgr.service`): `daphne -b 127.0.0.1 -p 8000 --proxy-headers sgr_project.asgi:application`. Apache recibe los puertos 80 y 443, pasa todo a Daphne y deja pasar `/ws/` como WebSocket (`ProxyPass /ws/ ws://127.0.0.1:8000/ws/`). Se controla con `sudo systemctl status sgr`, `sudo systemctl restart sgr` y `journalctl -u sgr -f`.
- **En tu equipo:** `python manage.py runserver` (Daphne está primero en `INSTALLED_APPS`, así que `runserver` ya atiende HTTP y WebSocket) o `daphne -b 127.0.0.1 -p 8000 sgr_project.asgi:application`.
- **Capa de canales:** `channels.layers.InMemoryChannelLayer` (`CHANNEL_LAYERS` en `sgr_project/settings.py`). Vive en la memoria de **un solo proceso**: los avisos en vivo solo llegan entre conexiones del mismo proceso. Por eso el servicio corre **un solo proceso** de Daphne (nada de varios workers ni de dos servicios). Con varios procesos haría falta una capa compartida (`channels_redis` con Redis).
- **Comprobarlo:** abre el Dashboard o un listado en dos navegadores; en *Network → WS* debe verse `101 Switching Protocols`, y al editar un registro en uno, el otro se actualiza sin F5. En el servidor también: `python3 deploy/probar_websocket.py <ip-o-dominio>`.

### Cargar los datos de la revisión

El comando `cargar_datos_revision` deja listo todo lo que pide la revisión. Se ejecuta **después de `migrate`**:

```bash
# En tu equipo
export SGR_REVISION_PASSWORD='<contraseña-segura-de-las-cuentas>'   # solo en esta terminal
python manage.py cargar_datos_revision
```

```bash
# En el servidor (la contraseña se escribe sin que quede en el historial ni en un archivo)
cd /opt/sgr/app; set -a; . /etc/sgr/sgr.env; set +a
read -rs -p "Contraseña de las cuentas de prueba: " SGR_REVISION_PASSWORD; export SGR_REVISION_PASSWORD
sudo -E -u sgr /opt/sgr/venv/bin/python manage.py cargar_datos_revision
unset SGR_REVISION_PASSWORD
```

- **Contraseñas:** se leen de `SGR_PASSWORD_<ALIAS>` (una cuenta, por ejemplo `SGR_PASSWORD_LECTOR_B`), de `--password` (queda en el historial de la terminal: es preferible la variable), de `SGR_REVISION_PASSWORD` o, en una terminal, se piden por pantalla. Tienen que cumplir los validadores de Django. Solo se asignan al **crear** la cuenta; `--reasignar-claves` las cambia también en las que ya existen. Sin contraseña, el comando se detiene antes de escribir nada.
- **No duplica:** se puede repetir todas las veces que haga falta. Cada registro tiene una clave natural (RUT, identificador de funcionario, N.º de registro de la organización, código de evidencia, o funcionario + fecha + persona de una atención, etc.) y solo se crea lo que falta. Los valores salen de `random.Random(2026)` y de una fecha base fija (30-10-2026, no la de hoy), así que dos ejecuciones generan exactamente lo mismo. No pisa lo que alguien editó o archivó después.
- **Qué prepara:** `seed_roles` y `seed_management_types` (por eso un servidor recién migrado queda con roles y tipos de gestión), las dos delegaciones, cargos, ítems, servicios, territorios, funcionarios, beneficiarios, organizaciones, atenciones, gestiones, compromisos, evidencias con archivo real y su validación, felicitaciones y reclamos (con su ajuste automático), ausencias, metas y los indicadores, que salen del mismo cálculo que usa el sistema (no son números escritos a mano).
- **Qué comprueba al terminar:** imprime el total por modelo (la tabla de abajo), verifica los mínimos (2.000 registros en total y 50 en cada CRUD evaluado, y en cada delegación cuando el CRUD se filtra por delegación) y que cada cuenta tenga exactamente los permisos que se documentan más abajo; si algo falla, termina con error.
- **`core/datos_prueba.py` no se usa:** es solo para las pruebas automáticas y nunca se carga en el servidor.
- **Organizaciones con eventos (v52):** cada organización queda con su período de actividades, una descripción y 3 eventos de ejemplo (240 en total) acordes a su tipo —por ejemplo, la junta de vecinos hace asambleas y el tesorero lidera los bingos—, dentro de sus fechas y con un responsable de su directiva; los pasados quedan «Realizado» o «Suspendido» y los futuros «Planificado». En la ficha de cada organización se ve su organigrama y el calendario.
- **Presidentes como beneficiarios (v53):** el presidente de cada organización también es beneficiario y su integrante de directiva queda vinculado por el RUT (80 beneficiarios más).
- **Cuentas del equipo:** el comando también crea `admin` (Super Usuario), `matias.cavieres` (Funcionario y Verificador, Delegación Norte) y `matias.quiroz` (Funcionario y Verificador, Delegación Sur), cada matías con su funcionario. Sus contraseñas salen igual que las demás (`SGR_PASSWORD_ADMIN`, `SGR_PASSWORD_MATIAS_CAVIERES`, `SGR_PASSWORD_MATIAS_QUIROZ` o la común).
- **Casos completos:** la carga deja también 24 validaciones «Observado» (16 evidencias que siguen pendientes y 8 que se observaron y después se aprobaron), comentarios de coordinación en atenciones y compromisos escritos por cuentas de la misma delegación, la directiva completa (presidente, secretario, tesorero y al menos un directivo, antes de crear los eventos para que cada uno lo lidere el cargo que corresponde) en cada organización y el ítem con ponderador del cargo de análisis (Gestión y Planificación tras corregir).
- **Volver a empezar (`--reiniciar`):** `python manage.py cargar_datos_revision --reiniciar` **borra toda la base** (usuarios, datos, auditoría y archivos subidos), la carga de nuevo con los datos ficticios y todas las cuentas, y termina con `corregir_datos_revision --aplicar` (trimestres y cuentas `admin_b`/`editor_b`). Pide escribir BORRAR (o `--sin-confirmar` en un script). Después de `corregir_datos_revision` no se debe correr la carga simple: para dejar la base como nueva se usa `--reiniciar`.
- **`deploy/actualizar.sh` no carga ni ejecuta nada de esto:** hace `check --deploy`, `migrate` y `collectstatic`. En un servidor nuevo, `migrate` deja la base sin roles: hay que correr `cargar_datos_revision` (o, como mínimo, `seed_roles` y `seed_management_types`).

**CRUD evaluados:** los dos CRUD que el grupo presenta son **Atenciones** (`actividades`) y **Beneficiarios**; se cambian en `CRUDS_EVALUADOS` del comando, que verifica los mínimos de los que estén ahí. Los demás módulos de negocio quedan con registros de prueba en cada delegación (decenas en cada una); el mínimo de 50 solo se exige a los CRUD evaluados.

### Dos ámbitos y distribución de los datos

El ámbito de cada cuenta es su **delegación**: **Delegación Norte = organización A** y **Delegación Sur = organización B**. Un funcionario ve y modifica solo lo de su delegación; el servidor lo valida en cada petición (el objeto de la otra delegación responde 404). Los beneficiarios y las organizaciones comunitarias son un catálogo compartido entre delegaciones: el aislamiento se ve en las atenciones, gestiones, evidencias, compromisos y demás registros que cuelgan de ellos (por ejemplo, el bloque de atenciones de un beneficiario).

Registros vigentes por módulo (los archivados no se cuentan):

| Módulo | Norte (A) | Sur (B) | Total |
|---|---|---|---|
| Atenciones (`actividades`) | 389 | 388 | 777 |
| Gestiones | 335 | 326 | 661 |
| Agenda colectiva | 58 | 54 | 112 |
| Compromisos (de terreno) | 53 | 54 | 107 |
| Cambios de trimestre | 55 | 55 | 110 |
| Evidencias | 112 | 111 | 223 |
| Validaciones | 80 | 84 | 164 |
| Cartas (felicitaciones y reclamos) | 55 | 55 | 110 |
| Ausencias | 55 | 55 | 110 |
| Territorios | 55 | 55 | 110 |
| Funcionarios | 55 | 55 | 110 |
| Beneficiarios (compartido) | — | — | 482 |
| Organizaciones comunitarias (compartido) | — | — | 80 |
| Directivas de organizaciones (compartido) | — | — | 375 |
| Eventos de organizaciones (compartido) | — | — | 240 |
| Metas, indicadores y ajustes | — | — | 107, 160 y 110 |

Los datos son variados para probar búsqueda, filtros, orden y paginación (con 30 filas por página, las atenciones de cada delegación ocupan más de diez páginas): tres estados de atención, cinco ítems (tipos de atención y sub atenciones), cuatro servicios, fechas repartidas en los 240 días anteriores a la fecha base (solo días hábiles), atenciones con y sin puntaje, compromisos en los cuatro estados, evidencias pendientes, aprobadas y rechazadas, y una fracción archivada (6 % de las atenciones y 7 % de los compromisos) para probar «Archivados» y restaurar.

### Total por modelo

Resultado de ejecutar el comando sobre una base recién migrada (la misma tabla que imprime al terminar). Solo cuentan los modelos del proyecto: no incluye sesiones, permisos, grupos ni tablas internas de Django. Sin contar catálogos, cuentas ni auditoría hay más de 3.100 registros de negocio.

| Modelo | Total | Vigentes | Archivados |
|---|---|---|---|
| `core.AuditLog` | 9 | 9 | 0 |
| `core.Comment` | 34 | 34 | 0 |
| `organization.Delegation` | 2 | 2 | 0 |
| `organization.Position` | 4 | 4 | 0 |
| `organization.PositionFunction` | 0 | 0 | 0 |
| `organization.Item` | 5 | 5 | 0 |
| `organization.Service` | 4 | 4 | 0 |
| `organization.Beneficiary` | 482 | 482 | 0 |
| `organization.Territory` | 110 | 110 | 0 |
| `organization.CommunityOrganization` | 80 | 80 | 0 |
| `organization.OrganizationLeader` | 407 | 407 | 0 |
| `organization.OrganizationEvent` | 240 | 240 | 0 |
| `organization.Officer` | 112 | 112 | 0 |
| `organization.PositionItem` | 5 | 5 | 0 |
| `operations.ManagementType` | 6 | 6 | 0 |
| `operations.Activity` | 818 | 777 | 41 |
| `operations.Followup` | 661 | 661 | 0 |
| `operations.Commitment` | 230 | 219 | 11 |
| `operations.QuarterChangeRequest` | 110 | 110 | 0 |
| `operations.TubeItem` | 110 | 110 | 0 |
| `evidence.Evidence` | 223 | 223 | 0 |
| `evidence.Validation` | 188 | 188 | 0 |
| `planning.Period` | 2 | 2 | 0 |
| `planning.Goal` | 107 | 107 | 0 |
| `planning.Indicator` | 162 | 162 | 0 |
| `planning.Adjustment` | 110 | 110 | 0 |
| `planning.Absence` | 110 | 110 | 0 |
| `planning.Feedback` | 110 | 110 | 0 |
| `accounts.UserProfile` | 9 | 9 | 0 |
| `accounts.RoleProfile` | 6 | 6 | 0 |
| `accounts.UserRoleDelegation` | 0 | 0 | 0 |
| **Total** | **4456** | **4404** | **52** |

Si la base ya tenía otros datos (por ejemplo los de una prueba anterior), los totales de la base completa son mayores: el comando solo agrega lo suyo.

### Cuentas de prueba

Las seis cuentas son **exclusivamente de prueba**. Ninguna es Super Usuario ni entra al panel `/admin/`; todas tienen un correo `…@revision.sgr.example`. Para una cuenta técnica aparte (superusuario) se usa `python manage.py createsuperuser`: no forma parte de las seis.

| Alias | Rol | Ámbito (propietario) | Responsabilidad | Permitido | Restringido | Prueba y resultado esperado |
|---|---|---|---|---|---|---|
| `admin_a` | Administrador A (Jefatura + Funcionario, con permisos propios; **no** es Super Usuario) | Delegación Norte (org. A), funcionario Delegado de Norte | Administrar los datos de la organización A y sus cuentas de usuario | Ver, crear, editar y **eliminar o archivar** (y restaurar) en los módulos operativos de Norte; ver, crear y editar usuarios | No ve ni toca Sur; no elimina usuarios (solo el Super Usuario); no define períodos, metas ni roles | En *Atención* archiva una atención de Norte: SweetAlert2 pide confirmar, al cancelar no pasa nada, al confirmar desaparece del listado y aparece en «Archivados», desde donde se restaura. La misma acción sobre una atención de Sur (por URL) responde 404 |
| `editor_a` | Editor A (rol Funcionario, más ver, crear y editar beneficiarios) | Delegación Norte (org. A), funcionario Gestor Social de Norte | Registrar y corregir atenciones, gestiones, evidencias, compromisos y beneficiarios de Norte | Ver, crear y editar, con modal y validaciones | **No elimina ni archiva nada**: no ve el botón y la petición directa (`POST /actividades/<id>/archivar/`, `…/beneficiarios/<id>/eliminar/`) responde 403 | Crea y edita una atención con modal; un dato inválido muestra el mensaje y no guarda; intenta archivar por URL: 403 y el registro sigue igual. Al guardar, `lector_a` lo ve sin F5 |
| `lector_a` | Lector A (rol Consulta, más ver beneficiarios y organizaciones) | Delegación Norte (org. A), funcionario de Gestión y Planificación de Norte | Consultar y exportar la información de Norte | Ver, buscar, filtrar, ordenar, paginar y exportar a Excel el conjunto filtrado | Crear, editar, archivar o eliminar: los botones no aparecen y las peticiones directas responden 403; Sur responde 404 | Desde el navegador: `/actividades/nuevo/` responde 403; en una petición `POST` directa también. Mantiene la pantalla abierta y ve cambiar lo que edita `editor_a` sin F5 |
| `lector_b` | Lector B (rol Consulta, más ver beneficiarios y organizaciones) | Delegación Sur (org. B), funcionario de Gestión y Planificación de Sur | Consultar y exportar la información de Sur | Igual que `lector_a`, pero solo con datos de Sur | Todo lo de Norte: una atención, evidencia o gestión de Norte responde 404; sus tablas y su Excel solo traen Sur | Abre por URL una atención de Norte: 404. Con la pantalla abierta, lo que edita `editor_a` no le llega (ni datos ni eventos) |
| `cliente1` | Cliente (portal) | Beneficiaria «Marta Villarroel Cáceres», atendida por Norte | Ver su propio portal: su perfil y sus 24 atenciones | Portal `/portal/` y `/portal/atenciones/` con solo lo suyo | Cualquier módulo de gestión responde 403; una atención de `cliente2` responde 404 | Entra, ve 24 atenciones propias; abre por URL una atención de `cliente2`: 404 |
| `cliente2` | Cliente (portal) | Beneficiario «Héctor Bravo Ibáñez», atendido por Sur | Ver su propio portal | Portal con solo lo suyo (24 atenciones distintas de las de `cliente1`) | Igual que `cliente1`; una atención de `cliente1` responde 404 | Entra, ve sus 24 atenciones; abre por URL una de `cliente1`: 404 |

Si la base ya tenía las cuentas `cliente1` y `cliente2` (las de demostración), conservan su contraseña y su beneficiario, y el comando les suma sus atenciones.

**Cómo se arma cada cuenta:** el rol sale de `seed_roles` (grupos `Jefatura`, `Funcionario`, `Consulta` y `Cliente`); como ningún rol base trae «eliminar» y archivar y eliminar exigen el permiso `delete_<modelo>`, el administrador A lo recibe como permiso propio de la cuenta, junto con ver, crear y editar usuarios (`auth.view_user`, `auth.add_user`, `auth.change_user`). El editor y los lectores no tienen ningún permiso de eliminar. El comando comprueba todo esto al terminar y falla si una cuenta quedó con más o con menos permisos. Una limitación conocida: el listado de usuarios no se filtra por delegación, así que `admin_a` ve todas las cuentas del sistema, no solo las de Norte.

**Recorrido sugerido para la revisión** (cada navegador o perfil con una cuenta distinta, para que no compartan sesión):

| Paso de la revisión | Cuenta | Resultado esperado |
|---|---|---|
| 2. Ejecutar ambos CRUD, modal, cancelar SweetAlert2 y borrado lógico | `admin_a` y `editor_a` | Crear y editar con modal en Atenciones y Beneficiarios; al archivar, cancelar no cambia nada y confirmar archiva; solo `admin_a` puede archivar |
| 5. Intentar crear o eliminar por URL o petición directa | `lector_a` | 403 y sin cambios en la base |
| 6. Acceder a un objeto o una relación de otro ámbito | `lector_a` y `lector_b` | 404 con una atención, evidencia o gestión del otro ámbito; las tablas y el Excel solo traen lo propio |
| 7. Editar con el editor y observar al lector sin F5 | `editor_a`, `lector_a` y `lector_b` | `lector_a` ve el cambio al instante; `lector_b` no recibe nada |
| 8. Portal con dos clientes y rechazo de datos ajenos | `cliente1` y `cliente2` | Cada uno ve solo sus atenciones; el objeto del otro responde 404 |

## App móvil y API

La app `movil/` (Flutter, Android) es para el Funcionario en terreno: entra con su usuario y clave del sistema, ve los compromisos a su cargo y sube una foto o un archivo como evidencia de la atención del compromiso. La Jefatura la aprueba o rechaza en la web («Validar evidencias») y la app muestra el resultado y la observación.

### API (`/api/v1/`)

| Método y ruta | Qué hace | Respuestas |
|---|---|---|
| `POST /api/v1/sesion/` | `{"usuario", "clave", "codigo"}` → `{"token", "vence_en_horas", "persona"}` | 200; 400 sin datos; 401 usuario o clave incorrectos, o falta el código o es incorrecto (`"requiere_codigo": true`); 403 cuenta que no puede usar la app, o cuenta interna que aún no activa la verificación en dos pasos (`"requiere_activacion": true`); 429 tras cinco intentos fallidos (15 minutos) |
| `GET /api/v1/yo/` | Nombre, cargo y delegación de la cuenta | 200; 401 |
| `GET /api/v1/compromisos/` | Compromisos de los que la persona es responsable, en su delegación (abiertos primero) | 200; 401; 403 |
| `GET /api/v1/novedades/?desde=<fecha ISO>` | Desde esa fecha (por omisión, el último día; como máximo 30 días): revisiones de las evidencias propias y compromisos nuevos a cargo, más cuántos están vencidos y por vencer. Devuelve `ahora` para la próxima consulta | 200; 401 |
| `GET /api/v1/compromisos/<id>/` | Detalle con su atención y sus evidencias (estado y observación de la revisión) | 200; 404 si no es suyo |
| `POST /api/v1/compromisos/<id>/evidencias/` | Multipart con `archivo`: crea la evidencia, pendiente de revisión | 201; 400 archivo inválido; 404; 409 compromiso sin atención |

**Aviso dentro de la app (v56):** la app consulta las novedades al abrirse, al volver a ella y cada minuto mientras está abierta. Muestra una campana con el número de novedades, un aviso abajo de la pantalla y una tarjeta con los compromisos vencidos o por vencer. No es una notificación push: con la app cerrada no llega nada. Para eso habría que crear un proyecto de Firebase de la municipalidad y agregar Firebase Cloud Messaging.

Las peticiones llevan `Authorization: Bearer <token>`. El token vence a las `SGR_API_TOKEN_HOURS` horas (12 por omisión) y deja de servir si se cambia la clave o se desactiva la cuenta. Subir una evidencia pasa por las mismas validaciones, permisos y auditoría que la pantalla Evidencias. Apache ya envía `/api/` a Daphne con un límite de 12 MB por petición; no hay que cambiar nada en el servidor.

### Compilar e instalar la app

Requiere Flutter (probado con 3.50) y el SDK de Android (sirve Android Studio).

```bash
cd movil
flutter pub get
flutter test                   # prueba de la pantalla de ingreso
flutter build apk --release    # build/app/outputs/flutter-apk/app-release.apk
```

El APK se copia al teléfono y se instala (hay que permitir «instalar apps desconocidas»). La app apunta por omisión al servidor de la revisión (`servidorPorDefecto` en `lib/api.dart`); otro servidor se escribe en «Cambiar servidor» en la pantalla de ingreso. Para probar contra el equipo de desarrollo con el teléfono conectado por USB: `adb reverse tcp:8000 tcp:8000` y servidor `http://localhost:8000`.

## Estado de cada módulo

Todos los módulos leen y escriben en la base de datos real, con permisos por rol y alcance por delegación.

| Módulo | Dónde está en el menú | Estado | Notas |
|---|---|---|---|
| Ingreso, login y sesión | Pantalla de ingreso | Operativo | Usuario o correo; rechaza cuentas inactivas sin decir qué dato falló |
| Recuperar contraseña | Pantalla de ingreso | Operativo | Enlace firmado de 1 hora y un solo uso; correo real por SMTP |
| Atención (ingreso y listado) | Atención | Operativo | Tipo y sub atención dependientes; solicitante persona natural (RUT o nombre) u organización con quién de su directiva viene; identificador `ATN00001`…; el listado de actividades es esta misma pantalla, con filtros y Excel |
| Directivas de organizaciones | Administración › Catálogos | Operativo | Presidente, secretario, tesorero, directivos y otros cargos de cada organización, con nombre, RUT y correo; registro propio (no es beneficiario); se ve y se agrega desde la ficha de la organización |
| Eventos de organizaciones | Administración › Catálogos | Operativo | Lo que hará cada organización: actividad, qué harán en específico, fecha de inicio y de fin (dentro de las fechas de la organización), responsable de su directiva y estado (planificado, realizado o suspendido); en la ficha de cada organización se ve su organigrama y su calendario |
| Dashboard | Dashboard | Operativo | Promedios y semáforo con las metas guardadas |
| Gestiones, Agenda colectiva | Operación | Operativo | Ligadas a la atención y a la delegación de quien las crea (las actividades se ven en Atención) |
| Compromisos | Operación | Operativo | Vista de tarjetas con cuatro columnas por estado e indicadores; una atención que requiere visita crea sola su compromiso; botones para cambiar de estado con historial; mismos permisos y alcance que la agenda |
| Cambios de trimestre | Operación | Operativo | El funcionario pide pasar una atención a otro trimestre (automático al trimestre siguiente, o manual con una fecha) y Jefatura la aprueba o rechaza con su respuesta; al aprobar, la atención toma la fecha nueva; vista de tarjetas Pendiente, Aprobada y Rechazada; el trimestre de destino tiene que estar abierto y la fecha no puede ser futura |
| Cartas (antes Felicitaciones y reclamos) | Operación | Operativo | Vista de tarjetas por tipo (felicitación o reclamo); solo el delegado las registra y el ajuste se genera solo |
| Evidencias y validación | Operación | Operativo | Se sube el archivo; el verificador (su propio funcionario, sin elegirlo) aprueba, rechaza u observa, y vuelve a la evidencia revisada. Nadie valida la evidencia que subió |
| App móvil del Funcionario | Teléfono Android (`movil/`) | Operativo | Compromisos propios, foto o archivo como evidencia, estado y observación de la revisión; la aprobación se hace en la web |
| Tablero de delegación, Informes, Indicadores | Resultados | Operativo | Informes en CSV y Excel |
| Delegaciones, Funcionarios, Territorios, Cargos, Ítems de cargo | Administración › Organización | Operativo | Ver, crear, editar y archivar en ventana modal |
| Períodos, Metas, Ajustes | Administración › Planificación | Operativo | Semáforo con los umbrales del período |
| Servicios, Ítems y metas, Tipos de atención, Sub atención, Tipos de gestión, Beneficiarios | Administración › Catálogos | Operativo | Todos con búsqueda, filtros y Excel |
| Control de usuarios y Roles | Administración › Sistema | Operativo | Matriz de permisos, alcance y delegaciones adicionales por usuario |
| Auditoría | Administración › Sistema | Operativo | Quién, cuándo y valor anterior y nuevo |
| Selector de delegaciones | Franja superior | Operativo | Solo ofrece las autorizadas; el servidor lo revalida en cada petición (403 si lo alteran) |
| Exportar a Excel | Todos los listados | Operativo | `.xlsx`, hasta 10.000 filas, queda en la auditoría |
| Despliegue en AWS | `deploy/` | Operativo en HTTP; HTTPS con script listo | Ver la sección de despliegue |

## Funciones operativas, simuladas y pendientes

### Operativas: funcionan con datos reales

Todo lo de esta tabla lee y escribe en la base de datos del proyecto; nada es una maqueta.

| Función | Qué hace de verdad | Dónde comprobarlo |
|---|---|---|
| Login y sesión | Entra con usuario o correo y contraseña; rechaza la cuenta inactiva y no dice cuál dato falló. La sesión queda en la tabla `django_session` y al salir se borra. Desde la v56 pide además el código de una app autenticadora a las cuentas que activaron la verificación en dos pasos; desde la v57, para activarla primero llega un código al correo. Opcional por ahora; `verificacion_obligatoria.sh si` la hace obligatoria para las cuentas internas. | Pantalla de ingreso; `accounts/test_backends.py`, `core/test_access_flow.py`, `core/test_mfa.py`, `core/test_mfa_correo.py` |
| Recuperar contraseña | Enlace firmado por Django que llega por correo: vale 1 hora, se usa una sola vez, la respuesta de la solicitud es siempre la misma y se mandan hasta 5 enlaces por hora a cada cuenta. El token no se guarda ni se audita; cada envío y cada cambio quedan en la auditoría. Un enlace inválido responde 400. | Tres pantallas de recuperación; `accounts/test_recovery.py` |
| Contraseñas | Las revisan los validadores de Django (largo mínimo, no común, no solo números, no parecida a los datos del usuario) al crear usuarios, al cambiarla en *Mi perfil* y al recuperarla. | *Mi perfil*, *Control de usuarios*; `core/test_users.py`, `core/test_workspace.py` |
| Roles y alcance | Cada rol trae su descripción, su alcance (su delegación o todas), su estado y su matriz de permisos. El menú, los botones y el servidor (403) siguen esa matriz. | Roles y permisos; `core/test_a1.py`, `core/test_permissions.py` |
| Selector de delegaciones | Cada usuario trabaja en la delegación de su funcionario y, si tiene filas en `Usuario_Rol_Delegacion` (se marcan en Control de usuarios), elige otras en la franja de arriba; quienes ven todas pueden elegir también «Todas». Al cambiar se actualizan listados, filtros, exportaciones y formularios. | Franja de arriba con `supervision1`; `core/test_a2.py` |
| Mantenedores | Delegaciones, Roles, Usuarios, Ítems y metas, Tipo de Atención y Sub Atención, más Funcionarios, Territorios, Cargos, Períodos, Metas, Ajustes, Servicios, Tipos de gestión y Beneficiarios: ver, crear, editar y eliminar en ventana modal. «Eliminar» archiva el registro y se puede restaurar; solo Roles se borra de verdad. | Menú Administración; `core/test_catalogs.py`, `core/test_edits.py` |
| Tabla, búsqueda y Excel | Cada listado tiene búsqueda por palabras, filtros, orden, paginador y Exportar a Excel (`.xlsx`, hasta 10.000 filas, queda en la auditoría). | Cualquier listado; `core/test_search.py`, `core/test_export.py` |
| Estado del listado en la sesión (v35) | Cada módulo guarda en la sesión su página, tamaño (5, 15 o 30), búsqueda, filtros y orden (`list_state:<módulo>`). Si se entra al listado **sin parámetros** (menú, «Volver», cancelar, guardar) se restaura lo último; con parámetros se usan y se guardan. «Limpiar» lo reinicia. Cambiar búsqueda, filtro u orden vuelve a la página 1; una página que no existe se ajusta; los parámetros inválidos se ignoran. El Excel y el WebSocket usan el mismo estado. Orden por defecto: lo más recién **creado** primero, con el id descendente de desempate. | Filtra y ordena un listado → abre un detalle → «Volver»; `core/test_listados_sesion.py` |
| Mi perfil: nombre y correo (v35) | Cada persona edita su propio nombre y correo (validados, sin repetir el de otra cuenta y auditados). El formulario solo tiene esos tres campos: no se pueden cambiar permisos, delegación ni otra cuenta. Al Cliente se le edita el nombre de su cuenta; el de su ficha de beneficiario queda de solo lectura. | *Mi perfil*; `core/test_perfil_editable.py` |
| Ingreso de atención | Solicitante por RUT o nombre, tipo y sub atención, descripción obligatoria; la delegación sale del contexto activo y el responsable es el funcionario del usuario (en otra delegación se elige uno de ella), la fecha es automática y el identificador es `ATN00001`. | Atención; `core/test_intake.py` |
| Gestiones, Agenda y Evidencias | Registros ligados a la atención y a la delegación de quien los crea. | Menú Operación; `core/test_portal.py` |
| Validar evidencias | El verificador aprueba, rechaza u observa la evidencia y puede dejar una observación; queda su decisión (con su funcionario, o «Super Usuario» si revisó el Super Usuario) y la evidencia cambia de estado. No puede revisar la evidencia que él mismo subió. | Validar evidencias; `core/test_portal.py` |
| Dashboard, Tablero e Informes | Calculan promedios y semáforos con las metas y los indicadores guardados; los informes se bajan en CSV o Excel. | Menú Resultados; `core/test_scope.py`, `core/test_portal.py` |
| Auditoría | Cada alta, edición, archivo, exportación y recuperación guarda quién, cuándo y el valor anterior y el nuevo. | Menú Sistema, Auditoría; `core/test_edits.py`, `core/test_scope.py` |
| Validaciones | Cada regla se revisa en la pantalla, con aviso de SweetAlert2, y otra vez en el servidor. | `core/test_rules.py`, `core/test_flash.py` |
| Compromisos en el resultado (v56, RF-020) | Bonificación por compromisos realizados a tiempo, como un ajuste del período; apagada hasta fijar `SGR_PESO_COMPROMISOS`. | `python manage.py bonificar_compromisos`; `core/test_compromisos_indicador.py` |
| Conservación de datos (v56, RNF-009) | Plazos por tipo de dato según la Ley 19.628; el comando informa y, con `--aplicar`, borra sesiones vencidas y archiva beneficiarios sin atenciones en el plazo (apagado hasta fijar `SGR_CONSERVAR_BENEFICIARIOS_ANIOS`). Política en [`docs/CONSERVACION_DATOS.md`](docs/CONSERVACION_DATOS.md). | `python manage.py conservar_datos`; `core/test_conservacion.py` |
| Aviso en la app móvil (v56) | Campana con las revisiones de evidencias y los compromisos nuevos, consultada cada minuto mientras la app está abierta. | `core/test_api_novedades.py` |
| Avisos por correo (v56) | Resumen diario de compromisos vencidos o por vencer y evidencias por revisar para cada cuenta interna con correo; necesita `SGR_AVISOS_CORREO=True` y un servidor de correo. | `python manage.py enviar_avisos --simular`; `core/test_avisos.py` |
| Monitoreo (v56) | Chequeo cada 10 minutos del servicio, la base, la caché, los respaldos, el disco y el antivirus, con alerta por correo a `SGR_ALERTAS_CORREO`. | `python manage.py vigilar`; `core/test_vigilancia.py` |

### Simuladas o limitadas

Estas funciones existen y se pueden mostrar, pero con menos alcance que en un sistema en producción.

| Función | Cómo funciona hoy | Para que sea real |
|---|---|---|
| Correo de recuperación | Sin `EMAIL_HOST` en el `.env` el mensaje no sale: se imprime en la consola donde corre el servidor. Con `EMAIL_HOST` (Gmail, Mailtrap, Amazon SES u otro SMTP) se envía de verdad, en HTML con los colores del portal y el enlace. Las pruebas automáticas revisan el mensaje en memoria. | Configurar el SMTP en el `.env` del servidor y probarlo con `manage.py sendtestemail` (ver *Recuperar la contraseña*) |
| Datos de la base | El sistema no trae datos ficticios por sí solo: lo que hay en la base son registros normales que se ven y editan en el portal o en phpMyAdmin. Para la revisión se cargan con `python manage.py cargar_datos_revision` (datos y seis cuentas de prueba, sin contraseñas en el repositorio). Las pruebas automáticas usan sus propios datos (`core/datos_prueba.py`) en una base temporal. | Respaldar la base con la exportación de phpMyAdmin |
| Archivos de evidencia y fotos | Se suben a la carpeta de archivos del servidor (`MEDIA_ROOT`, por defecto `media/`; en AWS `/opt/sgr/app/media`), con un nombre propio. Se aceptan PDF, PNG, JPG, Word y Excel de hasta 10 MB (fotos: PNG o JPG de hasta 2 MB) y se revisa que el contenido corresponda a la extensión. Los metadatos (nombre original, tipo, tamaño y huella SHA-256) los arma el sistema. Los archivos no tienen dirección pública: se entregan solo a quien puede ver esa evidencia. | Respaldar la carpeta de archivos junto con la base de datos |
| Indicadores | El avance, el cumplimiento, la ponderación y el semáforo se calculan solos (`planning/calculation.py`) cada vez que cambia una atención, una evidencia, una validación, una meta o un período. Solo cuentan las atenciones con evidencia aprobada. La fórmula es la misma para todos los ítems: actividades válidas ÷ meta, con tope del período. | Si la clienta pide fórmulas distintas por ítem, definirlas una por una |
| Base de datos | SQLite por defecto; MariaDB o MySQL se activa con `DB_ENGINE` en el `.env`. Las pruebas automáticas corren sobre SQLite. | Probar con el motor que use AWS (ya es MariaDB en el servidor) |
| Diseño del municipio | Estilo inspirado en la Municipalidad de La Serena, con Arial, el rojo `#920000` que declara su sitio y el escudo oficial (en el ingreso, la recuperación y la franja de arriba). El pie de página dice que no es un sitio oficial. | Confirmar el código exacto del color con el manual de normas gráficas |

### Pendientes

- **Activar en AWS lo de la v56** (cada parte queda apagada hasta configurarla en `/etc/sgr/sgr.env`): el servidor de correo para los avisos y las alertas, el bucket y el rol de IAM para la copia en S3 y ClamAV con `deploy/al2023/instalar_antivirus.sh` (necesita más memoria).
- **Entrega (A4):** HTTPS con certificado en la URL final, etiqueta Git de la entrega, evidencias (capturas o video) tomadas sobre la URL real y pruebas de estrés sobre el servidor desplegado.
- **Diagrama de la base de datos:** pasar los campos nuevos al diagrama; el script SQL en inglés v10 ya los trae, solo falta ejecutarlo en DBeaver.

| Tabla del diagrama | Campo nuevo | Tipo | En el proyecto |
|---|---|---|---|
| Delegacion (Delegation) | `direccion` (address) | `VARCHAR(200) NOT NULL DEFAULT ''` | `organization_delegation.address` |
| Delegacion (Delegation) | `comuna` (commune) | `VARCHAR(100) NOT NULL DEFAULT ''` | `organization_delegation.commune` |
| Item | `descripcion` (description) | `VARCHAR(255) NOT NULL DEFAULT ''` | `organization_item.description` |
| Rol (Role) | `descripcion` (description) | `VARCHAR(255) NOT NULL DEFAULT ''` | `accounts_roleprofile.description` |
| Rol (Role) | `alcance` (scope): `own` = su delegación, `all` = todas | `VARCHAR(10) NOT NULL DEFAULT 'own'` | `accounts_roleprofile.scope` |
| Rol (Role) | `estado` (status): `active` o `inactive` | `VARCHAR(20) NOT NULL DEFAULT 'active'` | `accounts_roleprofile.status` |
| Usuario (User) | `foto` (photo), v16: ruta del PNG o JPG subido | `VARCHAR(255) NULL` | `accounts_userprofile.photo` |
| Usuario (User) | `clave_mfa` (mfa_secret), v56: clave de la app autenticadora en base32; vacía si no está activada | `VARCHAR(64) NOT NULL DEFAULT ''` | `accounts_userprofile.mfa_secret` |
| Usuario (User) | `mfa_activada` (mfa_enabled_at), v56: fecha en que se activó la verificación en dos pasos | `DATETIME NULL` | `accounts_userprofile.mfa_enabled_at` |
| Validación (Validation) | `Funcionario_id_verificador` ahora admite vacío, v16: lo deja vacío una revisión del Super Usuario | `INT NULL` | `evidence_validation.reviewer_officer_id` |
| Evidencia (Evidence) | `file_link`, v16: sin cambio de tipo; ahora guarda la ruta del archivo subido | `VARCHAR(255) NOT NULL` | `evidence_evidence.file_link` |

El nombre del rol sigue en el grupo de Django, así que Role equivale a la suma de `auth_group` y `accounts_roleprofile`. La tabla `Usuario_Rol_Delegacion` ya estaba en el diagrama; en Django suma las columnas técnicas `id`, `created_at`, `updated_at` y `deleted_at`, igual que las otras tablas.

## Instrucciones de pruebas

### Pruebas automáticas

```bash
python manage.py test                 # toda la suite
python manage.py test --parallel 4    # más rápido
python manage.py test accounts        # una aplicación
python manage.py test core.test_rules # un archivo
python manage.py test accounts.test_recovery   # recuperación de contraseña por enlace
python manage.py test core.test_errores -v 2   # páginas 400, 403, 404 y 500 con DEBUG=False
```

Son más de 1.500 pruebas sobre SQLite en memoria, sin tocar tu base de datos. Cada prueba tiene su descripción y el requisito que cubre en `core/qa/`; una prueba sin registrar hace fallar la suite.

### Probar a mano por rol

1. Entra con una cuenta de cada rol (créalas en *Control de usuarios* si no existen; ver la tabla de cuentas).
2. Con `admin` revisa todos los menús; con `consulta1` comprueba que solo ve y no puede crear (los botones no aparecen y las rutas devuelven 403).
3. Con `supervision1` cambia de delegación en la franja de arriba y mira cómo cambian los listados.
4. Con `matias.cavieres` ingresa una atención en *Atención* y sube una evidencia con un archivo PDF. La valida otra persona (`matias.cavieres` revisa las evidencias de su delegación que subió el otro funcionario, porque nadie revisa la suya).
5. En *Funcionarios › Nuevo funcionario* llena «Acceso al sistema»: se crean el funcionario y su cuenta en un solo paso. En *Mi perfil* sube tu foto.
6. Prueba la recuperación de contraseña con una cuenta que tenga correo propio: pide el enlace, ábrelo, elige la contraseña nueva y comprueba que la anterior ya no entra y que el mismo enlace ya no abre nada.

La matriz de menús por rol está en `docs/evidencias/matriz_menus_por_rol.md`.

### Registro de pruebas, estrés y evidencias

| Qué | Cómo |
|---|---|
| Registro de pruebas funcionales | `python manage.py exportar_registro_pruebas` → `docs/pruebas/registro_pruebas_funcionales.csv` y `.xlsx` |
| Pruebas de estrés | `python tools/estres/estres.py --url <URL> --etapas 1,5,10,20 --duracion 60` (solo biblioteca estándar); opcionalmente `python manage.py cargar_volumen_estres` para tener volumen de datos. El plan y los resultados están en `docs/pruebas/estres/` |
| Capturas de evidencia | `python tools/evidencias/capturar.py --url <URL>` (requiere `pip install playwright && playwright install chromium`); salen en `docs/evidencias/capturas/` |
| Revisión de despliegue | `python manage.py check --deploy` con las variables de producción cargadas |
| Ensayo de los diez pasos de la revisión | `python manage.py test core.test_ensayo_revision` (sin navegador) y, contra un servidor local o AWS con los datos cargados, `python tools/ensayo/ensayo_revision.py --url <URL>` con `SGR_REVISION_PASSWORD` en el entorno (requiere Playwright). Guía paso a paso, cuentas y resultado esperado en [`docs/ENSAYO_REVISION.md`](docs/ENSAYO_REVISION.md) |

## Entrega y evidencias (A4)

| Dato | Valor |
|---|---|
| URL de AWS | `https://32.198.200.215/` (IP elástica de la instancia EC2, con certificado de Let's Encrypt para la IP desde el 13-dic; `http://` redirige a `https://`) |
| Versión desplegada | `https://<url>/salud/` muestra el commit y la etiqueta que está corriendo, para comprobar que es la versión entregada |
| Repositorio | `https://github.com/yuudhar/proyecto-sgr` (rama `main` y la etiqueta `entrega-2`) |
| Acceso de evaluación | Cuentas de la tabla de cuentas de prueba (el docente recibe la contraseña por el canal acordado) |
| Secretos | Ninguno en el repositorio: `.env` y `db.sqlite3` están fuera de Git; el servidor guarda sus claves en `/etc/sgr/sgr.env` |

Dónde está cada punto de la lista de verificación:

| N° | Evidencia requerida | Dónde está |
|---|---|---|
| 1 | Login y recuperación completa de contraseña | `docs/evidencias/capturas/EV1_*`; sección de recuperación |
| 2 | Seis CRUD (Delegaciones, Roles, Usuarios, Ítems y metas, Tipo de Atención, Sub Atención) | `docs/evidencias/capturas/EV2_*` |
| 3 | Ingreso de atención con catálogos dependientes y contexto de delegación | `docs/evidencias/capturas/EV3_*` |
| 4 | Tabla, paginador, búsqueda y Exportar a Excel | `docs/evidencias/capturas/EV4_*` |
| 5 | Normas gráficas, identificación de delegación, usuario y rol, alcance por perfil | `docs/evidencias/capturas/EV5_*` y `docs/evidencias/matriz_menus_por_rol.md` |
| 6 | Validaciones y mensajes SweetAlert2 | `docs/evidencias/capturas/EV6_*` |
| 7 | URL AWS, repositorio Git y versión inequívoca | Esta sección y `/salud/` |
| 8 | Resultados de pruebas funcionales y de estrés, evidencias y correcciones | `docs/pruebas/` (registro de pruebas, estrés y resultados) |
| 9 | Resumen de funciones operativas, simuladas y pendientes | La sección [Funciones operativas, simuladas y pendientes](#funciones-operativas-simuladas-y-pendientes) |

## Estructura del proyecto

```
sgr_project/    configuración de Django
core/           portal, menús, búsqueda, reglas de validación, exportación a Excel y auditoría
accounts/       ingreso, recuperación de contraseña, roles y delegaciones
organization/   delegaciones, funcionarios, cargos, territorios y beneficiarios
planning/       períodos, metas e indicadores
operations/     atenciones, actividades, compromisos y seguimientos
evidence/       evidencias y su validación
templates/      plantillas HTML (incluye el correo de recuperación)
sql/            estructura de la base de datos (sgr_django.sql)
deploy/         archivos para publicar en un servidor (nginx y Amazon Linux 2023 con Apache)
docs/           documentación del despliegue, registro de pruebas y evidencias
tools/          herramientas de pruebas de estrés, de capturas, el ensayo de la revisión (`tools/ensayo/`) y el generador del diagrama de modelos
```

El diagrama de los modelos y sus relaciones está en [`docs/DIAGRAMA_MODELOS.md`](docs/DIAGRAMA_MODELOS.md) (Mermaid `erDiagram`, generado con `python tools/diagrama_modelos.py` a partir de `apps.get_models()`; las multiplicidades se revisaron a mano).
