---
title: Instalar Chromantis
description: Prueba el ejemplo, configura un NAS o conecta un archivo local o FTP.
---

Necesitas Python 3.10 o posterior, un archivo de fotos y una ubicación con permiso de escritura para el índice SQLite. Chromantis lee las fotos del archivo y guarda por separado los metadatos y las correcciones.

## Prueba con las carpetas de ejemplo

Con Git y Python instalados, clona el repositorio y arranca el servicio en tu ordenador:

```bash
git clone https://github.com/42Azul/chromantis.git
cd chromantis
export SOURCE_TYPE=local
export SOURCE_ROOT=tests/fixtures/ftp_tree/server_root/photos/archive
export SQLITE_PATH=./data/chromantis-demo.db
python3 scripts/reindex_source.py
python3 scripts/run_api.py
```

Abre [http://127.0.0.1:8787/](http://127.0.0.1:8787/) y busca `city 2021`. El ejemplo usa nombres de archivo para probar el índice. Usa tus propias fotos para probar las vistas previas. Pulsa Ctrl+C para detener la API. Este ejemplo sin autenticación se limita a la interfaz local.

## Configura el acceso familiar en un NAS

Desde el repositorio, abre el menú de la terminal:

```bash
bash scripts/setup_nas.sh --guided
```

Usa las flechas y Enter para elegir una acción, o pulsa su número. En terminales básicas puedes elegir por número. La cabecera indica si ya existe SQLite y si tiene un índice correcto. Si el índice está listo, ve directamente al paso 2.

1. Elige **Preparar el archivo de fotos**. Revisa la vista previa y confirma con `s`. Si se te pide, indica la carpeta que contiene las carpetas por año. La instalación prepara Python, indexa el archivo en SQLite y configura una caché de miniaturas de 16 MiB por defecto. Al repetirla conserva el archivo configurado y las credenciales.
2. Elige **Iniciar la API y el panel privado** y acepta el puerto local propuesto. Deja abierta la terminal mientras estén en marcha. Si la API ya está arrancada, elige **Iniciar solo el panel**.
3. Abre la dirección que aparece en la terminal y entra como `propietario` con la contraseña guardada en `OWNER_DASHBOARD_PASSWORD` en el archivo privado `.env`. Si accedes desde otro equipo, sigue la [guía del panel privado](../operate/maintenance.md#abre-el-panel-privado-de-propietario).

Desde el panel puedes crear invitaciones de un solo uso y revocar dispositivos individuales. [Comprueba la dirección HTTPS desde Android](../use/android.md) antes de compartir una invitación. El menú también permite comprobar la instalación, reanudar el índice y arrancar una instancia local separada para un [ensayo autorizado con proxy](./private-access.md).

## Configura un NAS con Telegram

1. Clona el repositorio en el NAS y entra en su directorio.
2. Ejecuta `bash scripts/setup_nas.sh`.
3. Indica el directorio que contiene las carpetas de cada año e introduce el token del bot cuando se te pida. El token queda oculto al escribirlo.
4. Abre el enlace de Telegram que aparece en la terminal para registrar tu chat como propietario. Envía `/start` y prueba `/years`.

El instalador crea un entorno virtual, escribe un `.env` privado con un token independiente para el navegador, indexa los cambios y arranca la API y el bot. En un NAS antiguo puede usar `uv` para instalar Python 3.12 en tu cuenta. Si ya sabes el ID de tu chat, define `CHROMANTIS_OWNER_CHAT_ID` antes de ejecutar el instalador.

| Para | Ejecuta desde el repositorio |
| --- | --- |
| Revisar qué conservará o pedirá el instalador | `bash scripts/setup_nas.sh --preview` |
| Arrancar la API y el bot de Telegram ya configurados | `bash scripts/setup_nas.sh --start-only` |
| Arrancar el servicio familiar sin depender de Telegram | `bash scripts/setup_nas.sh --start-api-only` |
| Configurar, indexar y terminar | `bash scripts/setup_nas.sh --setup-only` |
| Reanudar el índice tras un fallo de instalación | `bash scripts/setup_nas.sh --resume-index` |
| Sustituir el token del bot | `bash scripts/setup_nas.sh --rotate-token` |

La vista previa usa un Python 3.10 o posterior que ya esté instalado. Lee la configuración local, comprueba el directorio de fotos si está configurado y enumera los cambios sin mostrar las credenciales. Cuando hayas revisado la vista previa, ejecuta el comando habitual de instalación para aplicar los cambios.

Si el instalador guardó `.env` y luego falló al indexar, corrige el error indicado y ejecuta `--resume-index`. Reutiliza la configuración guardada y el entorno de Python preparado, inicializa SQLite si hace falta y ejecuta un escaneo incremental. Si la API y el bot estaban parados, arráncalos con `--start-only` cuando termine el escaneo.

Si la API o el bot ya están funcionando, puedes dejarlos en marcha al reindexar. Si hay una instalación u otro escaneo en curso, espera a que termine antes de reintentar.

Usa `--start-api-only` si tu familia entra desde Android o la web y prescindes del bot de Telegram o este no está disponible. El comando mantiene la API en primer plano con la dirección y el índice SQLite guardados. Detenla con Ctrl+C. Tras reiniciar el servicio, la familia puede volver a abrir la aplicación con sus sesiones vigentes.

Abre la web desde tu ordenador con un [túnel SSH](./private-access.md#abre-la-web-del-nas-desde-tu-ordenador).

## Configura el navegador manualmente

Usa esta opción para una instalación solo web, una fuente FTP o un entorno Python existente.

```bash
git clone https://github.com/42Azul/chromantis.git
cd chromantis
python3 -m venv .venv
cp .env.example .env
chmod 600 .env
```

Configura la fuente y la base de datos en `.env`. Para un archivo local:

```dotenv
SOURCE_TYPE=local
SOURCE_ROOT=/mnt/photos
SQLITE_PATH=./data/chromantis.db
```

Para FTP, usa `SOURCE_TYPE=ftp`, una ruta FTP absoluta en `SOURCE_ROOT` y las opciones `FTP_HOST`, `FTP_PORT`, `FTP_USER` y `FTP_PASSWORD`. Emplea una cuenta de solo lectura. El escáner espera una estructura de `año/álbum/foto` bajo la raíz y omite directorios más profundos.

Mantén `API_BIND_HOST=127.0.0.1`. Genera un token con `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'` y guárdalo en `API_TOKEN` para acceder en modo lectura desde el navegador. Para administrar el archivo, [configura un token de propietario](./private-access.md#configura-un-token-de-propietario).

```bash
.venv/bin/python scripts/init_db.py
.venv/bin/python scripts/reindex_source.py --progress-every 500
.venv/bin/python scripts/run_api.py
```

Abre el navegador y comprueba que aparecen los años. Si también quieres usar Telegram, instala `'.[telegram]'` con `.venv/bin/python -m pip install`, rellena `TELEGRAM_TOKEN` y ejecuta `.venv/bin/python scripts/run_bot.py` en otra terminal.

## Si algo falla al empezar

| Síntoma | Qué comprobar |
| --- | --- |
| No se indexa ninguna foto | Usa como raíz el directorio que contiene los años. Prueba `--verbose --show-skipped` con un archivo pequeño. |
| No abre la web | Ábrela en el equipo que ejecuta la API o reenvía el puerto local mediante SSH. |
| Falla el acceso | Comprueba el token o genera otro código familiar. Reinicia la API después de editar `.env`. |
| No carga una foto | Comprueba que el disco está montado o que FTP responde. Las listas y la revisión de álbumes siguen disponibles desde SQLite. |
