---
title: Índice, miniaturas y copias de seguridad
description: Actualiza el catálogo, limita el coste de las miniaturas y recupera SQLite.
---

## Abre el panel privado de propietario

El panel indica si responde la API familiar en el servidor, si se puede leer SQLite, cuál fue el último índice correcto y cómo terminó el escaneo más reciente. Muestra las invitaciones y sesiones vigentes con su nombre y caducidad. Una sesión vigente puede volver a usarse hasta que caduque o se revoque. Tras un cierre inesperado, el último escaneo puede figurar en curso hasta el siguiente.

La instalación familiar guarda `OWNER_DASHBOARD_PASSWORD` en el archivo privado `.env`. Si instalaste manualmente, genera una contraseña exclusiva en un equipo de confianza con `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'` y define esa variable. Desde el repositorio, inicia el panel:

```bash
.venv/bin/python scripts/run_owner_dashboard.py
```

Abre [http://127.0.0.1:8788/](http://127.0.0.1:8788/) en el servidor y entra como `propietario` con esa contraseña. Para abrirlo desde tu equipo, usa tu acceso SSH privado:

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8788:127.0.0.1:8788 usuario@nas
```

Abre la misma dirección en tu equipo mientras SSH esté conectado. Si el puerto 8788 está ocupado, inicia el panel con `--port` y usa el mismo puerto nuevo en los dos lugares del comando SSH y en la URL. Mantén el proxy familiar apuntando a la API familiar. El panel comprueba el estado local. Verifica el acceso familiar remoto desde un dispositivo en la red prevista.

En **Acceso familiar**, escribe el nombre del dispositivo y la dirección HTTPS que usará tu familiar. Pulsa **Crear invitación de 15 minutos** y copia el texto de emparejado. Envíalo en privado a una persona. Puede pegarlo en el [campo de invitación de Android](../use/android.md) y revisar el servidor antes de entrar. El panel muestra el texto justo después de crearlo. Si lo pierdes, retira esa invitación y crea otra.

Si el formulario de invitación no está disponible, el panel indica si debes iniciar la API local, revisar su configuración de autenticación o comprobar SQLite. Tras corregir el problema indicado, pulsa **Actualizar estado**.

Para un ensayo con proxy, **Instancia familiar para proxy** indica si el servicio local está listo para recibir peticiones HTTPS reenviadas. El panel comprueba el puerto 8789 por defecto. Si necesitas otro, define `FAMILY_API_PORT` en `.env` y reinicia el panel y la instancia familiar. Puedes indicar un puerto puntual con `scripts/run_owner_dashboard.py --family-port PUERTO`. Si la comprobación local pasa, usa **Comprobar dirección** en Android para verificar la dirección HTTPS desde la red que usará la familia. Si el puerto configurado no es válido, el panel indica qué ajuste corregir y puedes seguir revocando accesos.

En **Sesiones vigentes**, **Último acceso** muestra la última petición registrada con esa sesión desde Android o la web familiar, redondeada al inicio de un intervalo de 15 minutos. Usa **Actualizar estado** para refrescar el panel. Un dispositivo puede conservar la sesión aunque esté desconectado. El servidor guarda una sola marca de tiempo por sesión, sin historial de fotos, búsquedas ni direcciones IP para esta función.

Para retirar una invitación o desconectar un dispositivo, pulsa **Retirar acceso** en su fila y confirma. El dispositivo necesitará una nueva invitación en su siguiente petición protegida. Los demás conservan su sesión. El comando `scripts/family_access.py` sigue disponible.

## Comprueba la instalación local

Después de instalar o cambiar la configuración, ejecuta desde el repositorio:

```bash
.venv/bin/python scripts/check_setup.py
```

El comando comprueba la API local, SQLite, el primer índice correcto y si el servicio en ejecución rechaza las consultas sin credenciales al estado del índice. Para un archivo local, comprueba que el directorio se pueda leer y contenga una carpeta por año como `2024` o `2024(2)`. Si faltan las carpetas por año tras reiniciar, comprueba el montaje del volumen de fotos y `SOURCE_ROOT` antes de reindexar. El comando devuelve 1 si falta alguna comprobación y deja intactos los archivos y los ajustes. Comprueba la dirección HTTPS por separado desde el móvil de un familiar.

## Incorpora las carpetas nuevas

En la web, entra con un token de propietario y abre **Admin → Recent indexing runs**. Pulsa **Find new folders** para iniciar un escaneo incremental y **Refresh status** para consultar su número, resultado y recuentos. El escaneo usa el archivo configurado y se ejecuta en segundo plano. Solo el propietario puede iniciarlo.

Después de añadir fotos al archivo, ejecuta desde el repositorio:

```bash
.venv/bin/python scripts/reindex_source.py --incremental --progress-every 500
```

El modo incremental lista el subárbol configurado, aplica los cambios y retira entradas ausentes solo si pudo completar el listado. La API y la línea de comandos comparten un archivo de bloqueo junto al índice SQLite local para los escaneos completos e incrementales. Si hay un escaneo en curso, la siguiente solicitud termina sin iniciar otro. Conserva el archivo de bloqueo. Tras un cierre inesperado, el siguiente escaneo marca la ejecución interrumpida como fallida. Ejecuta sin `--incremental` si cambias las reglas de interpretación y quieres actualizar los metadatos derivados.

Si el origen devuelve un listado vacío y el índice ya contiene fotos, el escaneo falla con `EmptyArchiveListing` y conserva el índice y la clasificación anteriores. El panel privado lo explica en **Último escaneo**. Comprueba el montaje o la configuración del origen, repite el escaneo cuando el archivo esté disponible y pulsa **Actualizar estado** para ver el resultado.

El índice reconoce una fecha inicial con el formato `AAAAMMDD - Título` o un nombre que solo contenga `AAAAMMDD`, si la fecha es válida y su año coincide con el de la carpeta. Ejecuta un escaneo completo para actualizar las fechas derivadas en un índice existente. Se conservan las correcciones manuales y los originales se mantienen en solo lectura.

La web muestra la fecha del último índice correcto. `GET /api/v1/sync/runs?limit=10` incluye el inicio y el fin de cada ejecución, los recuentos y los errores. Para escanear cada día a las 03:20, en la zona horaria del NAS, adapta las rutas del repositorio y del registro en esta entrada de cron:

```text
20 3 * * * cd /path/to/chromantis && .venv/bin/python scripts/reindex_source.py --incremental >> /path/to/chromantis-sync.log 2>&1
```

## Carga miniaturas solo cuando hagan falta

Instala el extra opcional de Pillow en el entorno de la API:

```bash
.venv/bin/python -m pip install '.[thumbnails]'
```

Pon `THUMBNAIL_CACHE_MIB=64` en `.env` y reinicia la API. La caché se guarda junto a SQLite y admite hasta 2.048 miniaturas JPEG dentro del límite configurado. Genera imágenes de hasta 480 px bajo demanda y elimina primero las entradas más antiguas. El límite es de 32 MiB por archivo y 30 megapíxeles al decodificar. Los JPEG RGB no progresivos de hasta 60 megapíxeles se admiten si el decodificador puede reducirlos antes de abrirlos en memoria.

Puedes abrir las miniaturas guardadas con la fuente desconectada. Si el índice detecta que cambió el tamaño o la fecha de modificación de una foto, invalida su miniatura. Define el límite en `0` para desactivarlas.

## Lee la fecha de captura de la cámara

Con el mismo extra de Pillow, procesa un lote pequeño de JPEG indexados:

```bash
.venv/bin/python scripts/index_capture_dates.py --limit 25 --album "2024/2024-08-04_beach"
```

Omite `--album` para tomar el siguiente lote de todo el índice. El lector examina hasta 512 KiB por JPEG, guarda el día que indicó la cámara si es válido y omite los archivos sin cambios en las siguientes ejecuciones. No lee las coordenadas GPS ni decodifica los píxeles. Los errores de lectura se pueden reintentar.

## Registra lugares y marcadores

Varios álbumes pueden enlazar al mismo lugar y compartir su nombre y marcador opcional. Los lugares de texto siguen siendo buscables y no se fusionan por nombre. Si vas a actualizar MCP en un NAS existente, [haz una copia de SQLite](#haz-una-copia-de-sqlite) y migra el esquema sin escanear:

```bash
.venv/bin/python scripts/init_db.py
.venv/bin/python scripts/places.py --database data/chromantis.db \
  create "Madrid" --latitude 40.4168 --longitude -3.7038
.venv/bin/python scripts/places.py --database data/chromantis.db list
.venv/bin/python scripts/places.py --database data/chromantis.db \
  link 1 '2003(2)/Viaje a Madrid'
```

Usa el ID devuelto por `create` y la ruta exacta del álbum. Indica solo coordenadas confirmadas y públicas (por ejemplo, el centro de una localidad); omite las dos si no quieres un marcador. Distingue los homónimos con nombres como `Valencia, España` y `Valencia, Venezuela`. `pin ID LATITUD LONGITUD` cambia el punto; `unpin ID` conserva los vínculos; `unlink 'año/álbum'` retira un vínculo y recupera su lugar de texto anterior, si lo tenía. Estos comandos no leen fotos ni extraen GPS. También puedes [proponer vínculos con MCP](../reference/mcp.md#clasificación-antes-de-guardar).

## Haz una copia de SQLite

```bash
mkdir -p backups
.venv/bin/python scripts/database_backup.py create backups/chromantis.sqlite
.venv/bin/python scripts/database_backup.py verify backups/chromantis.sqlite
```

La copia en línea incluye los cambios confirmados del registro WAL y muestra el tamaño y el resumen SHA-256. Contiene datos privados del índice y del etiquetado, incluidos los registros de acceso. Guarda una copia privada fuera del NAS. Haz por separado las copias de las fotos originales y de la configuración local.

Si dos operaciones eligen el mismo destino, el primer archivo completo conserva ese nombre y el otro comando indica que ya está ocupado. Crea y restaura en un sistema de archivos local que admita enlaces duros. Si hace falta, copia después el archivo verificado a tu unidad de copias.

## Restaura en un archivo nuevo

```bash
.venv/bin/python scripts/database_backup.py \
  --database data/restored-chromantis.db restore backups/chromantis.sqlite
```

La restauración aplica las migraciones de esquema actuales y evita sobrescribir bases de datos existentes. Detén la API y el bot antes de cambiar `SQLITE_PATH`, conserva la base de datos anterior y reinicia con la restaurada. Comprueba un álbum que hayas corregido y una colección privada. Reindexa si cambió la ubicación o el contenido del archivo de fotos. Para hacer, verificar o restaurar la copia basta con SQLite.

La base restaurada empieza sin invitaciones, sesiones familiares ni enlaces de álbum. Emite invitaciones nuevas para Android y la web familiar, y vuelve a crear los enlaces de álbum que necesites. Así la copia restaurada no reactiva accesos retirados desde la copia de seguridad.

## Falta una carpeta de un año

La vista por años agrupa los álbumes indexados bajo el año de cuatro cifras. Si el año está dividido en `2003(1)` y `2003(2)`, recorre todas las páginas y compara las rutas. Dos álbumes con el mismo título pueden tener rutas distintas. Los clientes muestran 30 álbumes por página.

Si la carpeta no aparece en ninguna página, revisa el último escaneo en **Estado del archivo**. En el NAS, compara el nombre exacto de la carpeta y la profundidad que ve el origen configurado con la estructura `año/álbum/foto.jpg`. Si usas FTP, comprueba si el escaneo empleó MLSD o recurrió a NLST y si el listado del origen incluye ambas carpetas. Para aparecer en la vista por años, un álbum necesita al menos una imagen indexada. Mantén las rutas y los registros de escaneo en el entorno local.

Desde el repositorio en el NAS, comprueba una ruta exacta en el índice existente:

```bash
.venv/bin/python scripts/diagnose_album.py '2003(2)/album_de_ejemplo'
```

El comando abre SQLite en solo lectura e indica cuántas fotos hay indexadas en esa ruta. Si la ruta no figura, aplica las comprobaciones del origen y del escaneo descritas arriba para investigar la causa.

Añade `--check-source` para comparar con el archivo configurado. Solo lista las entradas directas del álbum y no abre fotos. Si encuentra subcarpetas y ninguna foto directa compatible, las fotos dentro de esas subcarpetas quedan fuera de la estructura indexada. Si falla el listado, la presencia del álbum queda sin confirmar.
