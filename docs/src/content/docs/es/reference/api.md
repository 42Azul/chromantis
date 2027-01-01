---
title: API local
description: Rutas para autenticar, buscar, revisar álbumes y etiquetar fotos.
---

El navegador, el bot y el cliente Android comparten el servicio de aplicación. Usa esta API HTTP desde un cliente local de confianza.

Rutas de solo lectura:

- `GET /api/v1/health`
- `GET /api/v1/stats`
- `GET /api/v1/years?from=2019&to=2021`
- `GET /api/v1/folders?q=city&limit=10`
- `GET /api/v1/images?q=city&limit=10`
- `GET /api/v1/album-images?path=<indexed-album-path>&limit=30&offset=0`
- `GET /api/v1/random?q=city&count=3`
- `GET /api/v1/people`

Para paginar el directorio, usa `GET /api/v1/people?name=Anita&limit=20&offset=0`. El filtro opcional `name` busca por parte del nombre o de un alias, sin distinguir mayúsculas ni tildes. La respuesta añade `next_offset`. Cada resultado incluye el identificador, el nombre y el recuento de alias y álbumes. Las sesiones familiares pueden consultar esta lista. El detalle y la edición siguen requiriendo sus credenciales de API.

Usa `Authorization: Bearer <token>` o `X-API-Token: <token>` en la API privada. `/api/v1/health` es público. Las sesiones familiares y los enlaces de álbum tienen sus propias reglas de acceso. `API_TOKEN` permite búsquedas en modo lectura. Los tokens por chat respetan el rol actual de Telegram y dejan de funcionar si el chat pierde el acceso.

Las sesiones familiares pueden explorar el índice mediante `/api/v1/years`, `/api/v1/folders` y `/api/v1/album-images`. Esta última ruta recibe la ruta exacta del álbum, codificada para URL, y devuelve `{"items": [...], "next_offset": ...}` ordenado por ruta de archivo. El máximo es de 50 elementos por página. `next_offset` vale `null` en la última. La consulta solo lee SQLite. El cliente puede solicitar las miniaturas por separado.

## Directorio de lugares y mapa

- `GET /api/v1/places` devuelve `items` con `id`, `name`, `latitude`, `longitude` y `album_count`. Sin marcador, las coordenadas son `null`. Requiere una credencial de la API o una sesión familiar activa.
- `GET /api/v1/places?bbox=-5,39,-2,42` limita los marcadores al rectángulo oeste, sur, este y norte, en grados. Si el oeste es mayor que el este, cruza el antimeridiano. Usa `limit` (1–100) y pasa `next_after` como `after` para paginar.
- `GET /api/v1/folders?place_id=1&sort=timeline` busca por lugar exacto y admite filtros de fecha y paginación. `place=Madrid` busca por texto, incluidos los lugares sin vínculo. Los enlaces de álbum no dan acceso al directorio ni devuelven marcadores.

Confirma las coordenadas con el [comando de lugares](../operate/maintenance.md#registra-lugares-y-marcadores). Estas consultas no leen el archivo de fotos ni consultan proveedores de mapas.

### Buscar fotos y recorrer lugares

Se necesita una sesión familiar activa o una credencial de lectura de la API. Un enlace de álbum solo permite abrir el álbum compartido.

- `GET /api/v1/years?covers=1` añade `cover_path` y `cover_identity` si hay miniaturas y un álbum con fotos en ese año. Pide la imagen por `/api/v1/thumbnail?path=…` solo cuando vaya a mostrarse.
- `GET /api/v1/album-places?name=malaga&limit=30&offset=0` busca nombres sin distinguir tildes ni mayúsculas. Cada lugar incluye `name`, `place_id`, `album_count`, `photo_count`, `cover_path` (ruta de álbum), `first_year` y `last_year`. Devuelve `items` y `next_offset`. Sin `name`, empieza por los lugares con los álbumes más recientes.
- Para abrir un lugar, solicita `/api/v1/folders?place_id=1&sort=timeline`. Cuando `place_id` sea nulo usa `place_label` con el **nombre exacto** codificado en la URL. Cada opción devuelve el filtro aplicado. No las combines. El directorio mantiene separados los nombres sin vincular y los lugares registrados, aunque compartan nombre. `/api/v1/places` sigue disponible para lugares registrados y sus coordenadas opcionales.
- `GET /api/v1/photo-search?q=barcos%20en%20M%C3%A1laga` devuelve `items`, `filters` y `next_offset`. Admite `limit` (30 por defecto, máximo 50) y `offset`. La consulta admite hasta 32 palabras y personas. Reconoce tildes, plurales habituales, fechas, estaciones, alias y lugares. Las palabras que no aporta el álbum tienen que coincidir en la misma foto. Los resultados con coincidencias propias de la foto aparecen primero.
- `match_sources` distingue `album` (contexto del álbum), `person` (persona confirmada en la foto), `manual` (etiqueta manual), `visual` (sugerencia automática vigente y habilitada) y `filename` (nombre del archivo). La búsqueda familiar excluye pies de foto automáticos y OCR. Para consultar solo personas confirmadas usa `/api/v1/confirmed-images`.

Los resultados de fotos también incluyen una `identity` opaca de la versión indexada. Usa `(path, identity)` para reutilizar miniaturas privadas dentro de la sesión; nunca equivale a una autorización. Una foto sustituida recibe otra identidad al indexar. Si un servidor antiguo no envía el campo, vuelve a solicitar la miniatura. Consulta [la configuración y los límites de caché](../operate/configuration.md#no-aparecen-las-miniaturas).

Pon el ID del propietario en `TELEGRAM_ADMIN_CHAT_ALLOWLIST` y añade su token individual a `API_CHAT_TOKENS`. Genera un token por chat con `python -c 'import secrets; print(secrets.token_urlsafe(32))'` y reinicia la API tras cambiar la configuración.

```dotenv
TELEGRAM_ADMIN_CHAT_ALLOWLIST=123456789
API_CHAT_TOKENS={"123456789":"replace-with-generated-token"}
```

| Método y ruta | Entrada JSON | Respuesta correcta | Acceso |
| --- | --- | --- | --- |
| `GET /api/v1/auth/me` | | `{"item": principal}` | Token de chat autorizado |
| `GET /api/v1/admin/chats` | | `{"items": [principal]}` | Administrador o propietario |
| `PATCH /api/v1/admin/chats/{chat_id}` | `{"role":"viewer"}` | `{"item": principal}` | Propietario, para chats dinámicos |
| `DELETE /api/v1/admin/chats/{chat_id}` | | `{"revoked":true}` | Administrador para lectores, propietario para todos los chats dinámicos |
| `GET /api/v1/admin/invites` | | `{"items": [invite]}` | Administrador para invitaciones activas de lector, propietario para todas |
| `POST /api/v1/admin/invites` | `{"role":"viewer","ttl_days":7}` | `201 {"item": invite}` | Administrador para lectores, propietario para administradores |
| `POST /api/v1/admin/invites/revoke` | `{"code":"…"}` | `{"revoked":true}` | Administrador para lectores, propietario para administradores |

La identidad incluye `chat_id`, `role`, `username`, `first_name` y `auth_mode` (`static_owner`, `static_viewer` o `dynamic`). Una invitación incluye `code`, `role`, `created_by_chat_id`, `max_uses`, `used_count`, `expires_at`, `revoked_at` y `created_at`. Es de un solo uso y caduca a los siete días por defecto. Se admiten de uno a 30 días. Los errores incluyen `error` y un `code` para errores de rol o estado. Los cambios de rol, las revocaciones y los cambios de invitación se registran con el ID del chat que los realiza.

## Búsqueda y navegación

| Método y ruta | Solicitud | Respuesta correcta |
| --- | --- | --- |
| `GET /api/v1/people/{id}` | ID numérico del directorio | `{"item": person}` |
| `POST /api/v1/interpret` | `{"text":"show me 3 beach photos from 2021"}` | `{"item":{"action":"images","query":"beach 2021","count":3,"needs_clarification":false}}` |
| `GET /api/v1/image` | `?path=<indexed-image-path>` codificado para URL | Bytes del original, hasta 32 MiB. Si supera el límite, devuelve 413. |
| `GET /api/v1/browse` | Token de chat | Lote de navegación activo |
| `POST /api/v1/browse` | Token de chat y `{"action":"search","q":"beach 2021","count":3}` | Lote actualizado |
| `GET /api/v1/searches` | Token de chat con `pinned=true`, `limit` y `offset` opcionales | `{"items": [search]}` |
| `PATCH /api/v1/searches/{id}` | Token de chat y `{"pinned":true}` | `{"item": search}` |

Una persona contiene `id`, `display_name`, `aliases` y `folder_paths`. Un lote incluye `items`, `scope`, `q`, `count`, `folders`, `years` y `can_go_back`. Cada imagen incluye su ruta indexada, título, año, carpeta y motivo de coincidencia. Las estadísticas incluyen un objeto `item` además de sus campos originales. Los listados devuelven un array `items`.

Acciones de navegación: `search`, `random`, `more`, `open_folder`, `open_year`, `same_folder`, `same_year`, `related` y `back`. `q` es opcional para `search` y `random`. `count` admite de 1 a 50. Si el lote abarca varias carpetas o años, indica `folder` o `year` para acotar `same_folder`, `same_year` o `related`. Si falta el contexto, se devuelve 409. `open_folder` con `folder` y `open_year` con `year` empiezan un lote nuevo. Si no quedan resultados, `items` queda vacío y se conserva el último lote disponible. Las sesiones persisten por chat en SQLite y son independientes de la navegación de Telegram. La API y Telegram comparten las búsquedas recientes y fijadas del mismo chat. Cada búsqueda contiene `id`, `kind`, `query`, `count`, `searched_at` y `pinned`.

Los administradores y propietarios pueden editar personas. Cada escritura correcta devuelve `{"item": person}` con la persona actualizada.

| Método y ruta | Datos |
| --- | --- |
| `POST /api/v1/admin/people` | `{"display_name":"Ana"}` |
| `PATCH /api/v1/admin/people/{id}` | `{"display_name":"Anita"}` |
| `POST /api/v1/admin/people/{id}/aliases` | `{"alias":"Anni"}` |
| `PATCH /api/v1/admin/people/{id}/aliases` | `{"alias":"Anni","replacement":"Anita"}` |
| `DELETE /api/v1/admin/people/{id}/aliases?alias=Anni` | Solo administración, retirada idempotente |
| `POST /api/v1/admin/people/{id}/folders` | `{"path":"2021/2021-08-15_city_trip"}` |
| `DELETE /api/v1/admin/people/{id}/folders` | `?path=<folder-path>` codificado para URL |

## Etiquetado manual por foto

| Método y ruta | Solicitud | Acceso |
| --- | --- | --- |
| `GET /api/v1/photo-tags` | Repite `path` codificado para URL para entre 1 y 50 fotos indexadas | Con permiso de etiquetado |
| `PATCH /api/v1/photo-tags` | Identidades de las fotos y cambios que se aplican a todas | Con permiso de etiquetado |
| `GET /api/v1/confirmed-images` | `person` (nombre o alias) o `person_id`, y/o `tag` (etiqueta manual exacta de foto), con `year` (año efectivo del álbum), `limit` y `offset` opcionales | Lectores y sesiones familiares activas |
| `GET /api/v1/visual-tags` | `name`, `limit` y `offset` opcionales. Devuelve etiquetas automáticas en español con el número de fotos. | Lectores autenticados y sesiones familiares con búsqueda visual activada |
| `GET /api/v1/visual-images` | Una etiqueta exacta en `tag`, con `limit` y `offset` opcionales. | Igual que las etiquetas automáticas |

Las rutas de etiquetado devuelven `{"items": [...]}` en el orden de la selección. Cada elemento tiene `path`, `identity`, entradas `people` con `person_id` y `origin`, y entradas `manual_tags` con `tag` y `origin`. Usa los IDs de `GET /api/v1/album-review/people`, la ruta de cada foto de la galería y su `identity` en la respuesta de etiquetado.

```json
{
  "photos": [
    {"path": "2024/2024-03-16_picnic/synthetic.jpg", "identity": "0123456789abcdef0123456789abcdef"}
  ],
  "add_people": [7],
  "remove_people": [],
  "manual_add": ["family"],
  "manual_remove": []
}
```

Los cambios se aplican a toda la selección de forma atómica y se pueden reintentar. Si el cuerpo supera 16 KiB, la API devuelve 413. Divide las selecciones largas en solicitudes más pequeñas, cada una atómica. Una foto ausente o cambiada produce 409 para que el cliente recargue la selección. Las etiquetas tienen una palabra de hasta 40 letras. El registro de auditoría conserva el origen manual y el chat o la sesión familiar que hizo cada cambio. Los lectores pueden buscar. Consultar o guardar la selección de etiquetado requiere el permiso correspondiente. Las escrituras de sesiones familiares usan JSON y el mismo origen que la revisión de álbumes.

La búsqueda confirmada devuelve `{"items": [...], "next_offset": ...}` para vínculos explícitos a fotos o etiquetas manuales de foto. Por defecto muestra 30 elementos y admite hasta 50. Si no encuentra a la persona o la etiqueta, devuelve una lista vacía. `tag` usa la misma regla de una sola palabra y la misma normalización que el etiquetado manual de fotos. El filtro se limita a esas etiquetas manuales. `/api/v1/folders` y `/api/v1/images` conservan las coincidencias por álbum y por texto. Las etiquetas manuales de foto también se pueden buscar como palabras clave en `/api/v1/images`.

Combina `person=Ana&tag=romeria` para exigir la persona confirmada y la etiqueta manual en la misma foto. Un vínculo de Ana al álbum por sí solo no cumple esa consulta.

Una foto conserva su identidad y sus decisiones si no cambian su ruta, raíz, tamaño ni fecha de modificación. Si el listado omite tamaño o fecha, el índice retiene el último valor conocido. Eliminar la foto, cambiar la raíz o detectar un valor comparable distinto borra las decisiones activas. Un reemplazo con los mismos metadatos observados conserva la identidad. El etiquetado y la búsqueda leen SQLite, y el escaneo no abre los originales para esta función.

Ejecuta las pruebas sintéticas con `python -m unittest tests.test_photo_tags -v`.

Activa `ENRICHMENT_SEARCH=true` para que la familia pueda buscar sugerencias del clasificador local. Los catálogos de etiquetas indicarán `visual_tags: true`. Las dos rutas visuales devuelven `items` y `next_offset` (20 por defecto, hasta 50). Por ejemplo, `/api/v1/visual-tags?name=rio` encuentra `río` y `/api/v1/visual-images?tag=rio` devuelve sus fotos. Solo se incluyen etiquetas del clasificador actual que coincidan con la versión indexada de la foto. Se excluyen fotos aplazadas, descripciones, OCR y personas confirmadas. El visor de invitados carece de rutas de búsqueda.

## Panel privado y enlaces para invitados

Guarda los ajustes de cada servidor en `.env.local` con permisos `0600`. Las variables del proceso tienen prioridad sobre `.env.local` y después se lee `.env`. La API privada debe escuchar en `127.0.0.1`. Con Tailscale Serve, configura `API_TRUST_LOCAL_PROXY=true`, la dirección HTTPS privada en `OWNER_PRIVATE_ORIGIN`, la cuenta del propietario en `OWNER_VPN_LOGIN` y, si quieres limitar el acceso al móvil, sus direcciones de Tailscale separadas por comas en `OWNER_VPN_IPS`. Serve debe sustituir las cabeceras de identidad y de reenvío. Estas restricciones se aplican a las credenciales de API del servicio privado.

Después de migrar SQLite con la API privada, ejecuta `python scripts/run_guest.py --check` y luego `python scripts/run_guest.py`. Usa otro origen HTTPS que conserve Host y envíe `X-Forwarded-Proto: https`. Puedes dejar Serve en 443 y habilitar `tailscale funnel --bg --https=8443 http://127.0.0.1:8790` solo para el visor de invitados, previa activación de Funnel en el nodo. En `PUBLIC_SHARE_ORIGIN` indica la dirección HTTPS asignada por el proveedor con su puerto. No necesitas comprar un dominio. Para cerrar solo esta ruta, usa `tailscale funnel --https=8443 off`. Comprueba la conexión sin credenciales con `GET /api/v1/guest/status`. El visor muestra copias JPEG de hasta 1920 píxeles sin metadatos de cámara. No permite consultar originales, la biblioteca familiar ni el panel.

Usa un token de chat de propietario o configura `OWNER_MOBILE_TOKEN` en el `.env.local` privado del servidor y reinicia la API privada. Genera un valor independiente con `python -c 'import secrets; print(secrets.token_urlsafe(32))'`. El token móvil requiere que `API_TOKEN` o `API_CHAT_TOKENS` protejan el archivo. Funciona sin Telegram y solo autoriza las siguientes operaciones. El servicio exclusivo para familias rechaza la autenticación por token.

- `GET /api/v1/owner/dashboard` devuelve `item` con `health`, `indexed_at`, `sync_status`, `thumbnails`, `photo_count`, `album_count`, `public_origin`, `private_enrollment`, `grants`, `access` y `shares`. Cada dispositivo inscrito mediante un acceso por persona incluye `grant_id` y `grant_label`.
- `POST /api/v1/owner/grants` con `{"label":"Ana","max_devices":3}` devuelve un acceso y su código una sola vez. Requiere el origen HTTPS privado configurado en `OWNER_PRIVATE_ORIGIN`. Envía `{"version":2,"server":"https://familia.example.org","grant":"…"}` por un canal privado. Durante 24 horas admite de 1 a 10 registros en total. Cada dispositivo envía `{"code":"…","device_label":"Tableta"}` a `POST /api/v1/family/session` con `Origin` del mismo servidor y recibe su propia sesión renovable de 90 días. El servicio exclusivo para familias rechaza estos accesos.
- `DELETE /api/v1/owner/access/{id}` revoca un dispositivo y cierra las altas de su acceso, conservando las demás sesiones. `DELETE /api/v1/owner/grants/{id}` revoca todas las sesiones de ese acceso.
- `GET /api/v1/owner/activity?limit=50` devuelve eventos recientes. Continúa con `before` igual a `next_before`. Solo el propietario puede consultar el historial. Se conservan hasta 1.000 entradas por grupo; las miniaturas se agrupan por minuto. Las consultas y denegaciones pueden omitirse si hay mucha carga. La atribución de credenciales retiradas usa resúmenes separados durante un máximo de siete días.
- Para gestionar lugares usa `GET /api/v1/owner/places`, `POST /api/v1/owner/places` con `name`, `latitude` y `longitude`, o `PATCH /api/v1/owner/places/{id}` con ambas coordenadas. Dos valores `null` quitan el marcador. `POST /api/v1/owner/album-place` con `path` y `place_id` asigna un lugar, o lo desvincula si `place_id` es `null`. Solo introduce coordenadas confirmadas.
- `GET /api/v1/owner/albums?name=playa&offset=0` busca títulos y rutas del índice, con 20 resultados por página. Continúa con `next_offset`. Desde el panel también puedes pedir un escaneo incremental con `POST /api/v1/sync/runs`.
- `POST /api/v1/owner/invitations` con `{"label":"Móvil de Ana"}` devuelve `201` con `item.id`, `item.code` e `item.expires_at`. El código sirve una vez durante 15 minutos. `DELETE /api/v1/owner/access/{id}` retira una invitación o revoca el dispositivo vinculado.
- `POST /api/v1/album-shares` con `{"path":"2021/viaje","recipient":"Ana","ttl_days":7,"public":true,"link_version":2}` crea un enlace para invitados. Usa una ruta indexada exacta, una etiqueta de 1 a 80 caracteres y de 1 a 90 días. El propietario móvil debe enviar los cinco campos. Actualiza la app a 0.5.0 antes de crear enlaces. Configura `PUBLIC_SHARE_ORIGIN` y el visor independiente antes de emitir enlaces públicos.
- La respuesta `201` incluye `item.url` (`/share/#{secret}` para invitados o `/share/private/#{secret}` en la red privada). Envía a los invitados `item.public_url` (`https://invitados.example.org/share/#{secret}`). El navegador elimina el fragmento y usa la cabecera `X-Chromantis-Share` sin cookies. Quien reciba una copia puede usarla hasta la caducidad o revocación. La etiqueta del destinatario es privada y no verifica su identidad.
- Los enlaces privados permiten abrir originales con metadatos y tienen `public_url: null`. `GET /api/v1/album-shares` y `shares` del panel muestran los enlaces activos del propietario que los creó, con `id`, `path`, `title`, `recipient`, `public`, `created_at`, `expires_at` y `last_seen_at`. El propietario móvil gestiona sus propios enlaces por separado de cada chat. `DELETE /api/v1/album-shares/{id}` revoca un enlace.

Las listas nunca vuelven a mostrar códigos ni enlaces secretos. El último uso se aproxima en intervalos de 15 minutos y puede faltar o retrasarse si SQLite está ocupado. Las visitas nunca prolongan la vigencia del enlace.

## Revisión, enlaces y mantenimiento

| Método y ruta | Propósito |
| --- | --- |
| `GET /api/v1/album-review` | Siguiente álbum pendiente tras el ID `after`, o álbum de la ruta `path` |
| `GET /api/v1/album-review/people` | Directorio de personas y alias para etiquetar |
| `GET /api/v1/album-review/photos` | Hasta tres fotos indexadas para una ruta de álbum exacta |
| `POST /api/v1/album-review` | Guarda cambios con la revisión actual del álbum |
| `GET/POST /api/v1/album-review/batch` | Revisa sugerencias repetidas y guarda hasta 50 decisiones de forma atómica |
| `GET/POST /api/v1/album-shares` | Lista o crea permisos como propietario |
| `DELETE /api/v1/album-shares/{id}` | Revoca un permiso como propietario |
| `GET /api/v1/shared` | Enlace privado en `X-Chromantis-Share`. Usa la misma cabecera en `/api/v1/shared/image?id=…` y `/api/v1/shared/thumbnail?id=…` con la `identity` devuelta por el álbum. |
| `GET /api/v1/sync/runs?limit=10` | Escaneos recientes y recuentos |
| `POST /api/v1/sync/runs` | Inicia un escaneo incremental en segundo plano como propietario |
| `GET /api/v1/archive-status` | Último índice correcto y estado de miniaturas. `sync_failure` vale `empty_archive` si falló el último escaneo porque el listado estaba vacío. En los demás casos vale `null`. |
| `GET /api/v1/image-dates?path=<indexed-image-path>` | Fechas de álbum, cámara y archivo por separado |

Para iniciar un escaneo, envía una solicitud sin cuerpo o con `{}` y un token de propietario. La respuesta `202` devuelve el identificador en `item.id`. Consulta su estado en el historial. Si hay un escaneo en curso, la API devuelve `409`. El origen y la ubicación del índice se toman de la configuración del servidor.

`GET /api/v1/folders` admite `sort=timeline`, `place`, `date_from` y `date_to`, además de `q`, `offset` y `limit`. El intervalo incluye ambas fechas. Usa `month_day=06-30` para encontrar álbumes fechados en ese día y mes de distintos años. El filtro usa la fecha efectiva del álbum y conserva `event_date_source`. Los álbumes sin fecha quedan fuera. `POST /api/v1/refine` acepta `{"q":"playa","text":"antes de 2020"}` y devuelve una consulta acotada u opciones si hay ambigüedad.

Usa `name` para filtrar por un fragmento literal del título visible o indexado del álbum. Ignora mayúsculas, tildes y diferencias entre espacios, guiones y guiones bajos. Se aplica antes de paginar, puede combinarse con el año en `q` y la respuesta incluye `name`.

Para ordenar alfabéticamente todas las páginas, usa `sort=name`. La comparación ignora mayúsculas, tildes y la fecha inicial que Android muestra por separado. Para ver primero los álbumes más recientes, usa `sort=timeline` con la fecha efectiva. Ambos órdenes desempatan por ruta indexada y devuelven el valor de `sort`.

Para combinar filtros en español, usa `fotos de la playa con Ana antes de 2020` como `q`. El año indicado se excluye y la persona debe estar vinculada al álbum. Usa la `q` original para acotar los resultados. Si el nombre o alias no existe, se devuelve 400 con `code: person`. Las listas como `Ana y Luis` o `Ana, Luis` resuelven todos los nombres o rechazan la petición con `code: person`; todas las personas deben tener vínculo al álbum. Un alias completo guardado tiene prioridad sobre los separadores. La misma sintaxis funciona al acotar con `con` o `with`.

Añade `filters=1` a `GET /api/v1/folders` para recibir `filters.q` (consulta para seguir acotando), `filters.text` (texto de búsqueda) y `filters.active`. Cada filtro incluye `kind`, `label` y la siguiente consulta `q` al retirarlo (`without`). Se muestran los filtros explícitos y los de persona y año de una consulta combinada.

Las colecciones de propietario usan `GET/POST /api/v1/collections`, `GET/DELETE /api/v1/collections/{id}`, `POST /api/v1/collections/{id}/entries` y `DELETE /api/v1/collections/{id}/entries/{entry-id}`. Para crear usa `name` y opcionalmente `entry`. Una entrada indica su `kind` (`folder` o `image`) y su `path` exacta.

Para cambiar el nombre de una colección, envía `PATCH /api/v1/collections/{id}` con el campo `name`. Se conservan el identificador y las entradas. El nombre debe ser único para ese propietario al comparar sin distinguir mayúsculas ni tildes.

Para guardar una selección en una sola petición, envía un array `entries` de 1 a 30 objetos al crear la colección o al añadir entradas. Usa el lote o el formato individual. Si alguna entrada es inválida, se revierte toda la petición. Si vuelves a añadir el mismo elemento indexado, se conserva su entrada.

Envía `POST /api/v1/photo-export` con un cuerpo JSON como `{"paths":["album/foto.jpg"]}` para descargar un ZIP con los originales seleccionados. Usa las mismas credenciales que para los originales o una sesión familiar del mismo origen. El servidor elimina duplicados, admite hasta 20 entradas y aplica un límite de 16 MiB de originales. Atiende una exportación a la vez, sin escribir archivos temporales. Las selecciones demasiado grandes reciben un 413. Si falta un archivo o el archivo fotográfico está inaccesible, devuelve un error en lugar de un ZIP parcial.

Añade `"format":"multipart"` a una petición con rutas para recibir los originales en partes de archivo `photo` de una respuesta `multipart/form-data`. Las partes siguen el orden de las rutas sin duplicados. El cliente puede recuperar los nombres a partir de esas rutas. Se aplican los mismos permisos y límites, y cualquier fallo cancela toda la respuesta de archivos.

Para exportar un álbum entero, envía su ruta indexada como `album` en lugar de `paths`. Se mantienen los límites habituales de 20 fotos y 16 MiB. Tras una confirmación explícita, añade `"large":true` para admitir hasta 100 fotos indexadas, 64 MiB de originales en total y 16 MiB por foto. El servidor prepara un ZIP en su directorio temporal, transmite el ZIP terminado y cierra el archivo temporal tanto al terminar como al fallar. Reserva espacio para los originales y la sobrecarga del ZIP. Al cancelar desde el navegador se interrumpe la petición, y es posible que el servidor termine la preparación acotada antes de detectar la desconexión.
