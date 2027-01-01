# Chromantis · Guía para el móvil y el servidor

## Instalar o actualizar en Android

1. [Descarga Chromantis.apk](https://github.com/42Azul/chromantis/releases/latest/download/Chromantis.apk) en Android 8 o posterior. Si ya tienes la app, **instala encima sin desinstalar ni borrar datos** para conservar tu sesión. Actualiza a 0.5.0 o posterior antes de crear enlaces con el servidor nuevo.
2. Abre la descarga y acepta **Instalar** o **Actualizar**. Si Android lo pide, permite instalar desde ese navegador y retira el permiso después. Si rechaza la firma, detente y comprueba la publicación.
3. Para la biblioteca familiar, activa Tailscale y abre Chromantis. Si ves tus álbumes, ya has terminado. Si solo te enviaron un álbum público, basta con abrir el enlace en el navegador.

## Me han enviado algo

- **Un álbum por WhatsApp:** toca el enlace **Navegador sin VPN**. Se abre en el navegador sin Tailscale, app ni cuenta. Puedes ver ese álbum y descargar copias. Un mismo enlace sirve para varias personas: quien lo reciba reenviado también puede abrirlo hasta que caduque o el propietario lo revoque. Las copias ya guardadas no se borran.
- **Acceso a toda la biblioteca:** pide primero acceso a la red privada familiar. Con Tailscale conectado, copia el mensaje completo y pulsa **Pegar y continuar**. Confirma la dirección con el propietario. Escribe **Nombre de este dispositivo** y pulsa **Registrar dispositivo**. En cada dispositivo usa un nombre distinto. También puedes abrir la web privada y pegar el mensaje en **Acceso familiar** con un nombre para ese navegador.
- **Código de un solo uso:** es la opción para un único dispositivo. Tras pegarlo, comprueba la dirección y pulsa **Entrar** en los 15 minutos siguientes.
- **Si falla la conexión:** revisa la VPN y pulsa **Reintentar**. Si la sesión ha caducado o fue revocada, pide un acceso nuevo. Si el registro se interrumpió, pide que comprueben los dispositivos activos antes de volver a intentarlo.

## Buscar y ver fotos

- En el visor, junta o separa dos dedos para ajustar el zoom; también puedes tocar dos veces. Con zoom, arrastra para recorrer la imagen. A tamaño normal, desliza a la izquierda para avanzar o a la derecha para volver. El navegador de invitados también admite la rueda del ratón y **Descargar foto**.
- En **Buscar**, escribe una frase como `playa 2024`, alterna entre **Fotos** y **Álbumes** y usa **Afinar** para añadir o quitar filtros.
- **Buscar → Lugares → Mapa** muestra solo marcadores confirmados. Toca uno o usa **Elegir marcador → Ver álbumes vinculados**. Los contornos vienen con la app; la biblioteca requiere conexión privada. Las etiquetas sin coordenadas siguen en **Lista** y en las búsquedas.

## Soy quien administra la biblioteca

En el móvil autorizado activa Tailscale. Abre **Ajustes → Administrar biblioteca** o **Otras opciones → Administrar biblioteca** en la bienvenida. Introduce la dirección HTTPS privada y la clave del propietario, confirma la dirección y pulsa **Verificar acceso**. La app borra la clave al salir del panel o cambiar de aplicación. Guarda la clave en tu gestor de contraseñas.

### Enviar un álbum por WhatsApp

1. Pulsa **Crear enlace de álbum**, busca por nombre y elige el álbum. Revisa el título: será visible para los invitados.
2. Selecciona **Navegador sin VPN**, escribe una etiqueta en **Para quién** y elige 1, 7 o 30 días. El enlace da acceso a copias JPEG sin metadatos de cámara. **Solo red privada** requiere acceso a la red y permite abrir los originales, con sus metadatos.
3. Pulsa **Crear enlace sin VPN → Compartir enlace → WhatsApp**. Puedes enviarlo a varias personas a la vez. Se muestra una sola vez. Si necesitas poder retirar el acceso a alguien por separado, crea un enlace distinto para esa persona.
4. En **Compartir un álbum**, localiza la etiqueta, comprueba el álbum y pulsa **Revocar**. Quedará cerrado para todos los que usaban ese enlace.

### Invitar a la biblioteca completa

1. En **Biblioteca completa → Crear acceso para una persona**, indica el nombre y el máximo de dispositivos (de 1 a 10; por defecto 3). Pulsa **Crear acceso para una persona → Compartir código**. Envía un acceso distinto a cada persona por un canal privado. Quien tenga el código y la conexión privada puede ocupar una plaza.
2. Hay **24 horas** para registrar dispositivos. Cada registro consume una plaza y crea una sesión de **90 días** que se renueva con el uso. Cerrar sesión no devuelve la plaza. Si termina el plazo, las sesiones registradas siguen funcionando.
3. En **Dispositivos y códigos pendientes → Revocar dispositivo** puedes retirar solo uno. También se cerrarán las altas de ese acceso. **Revocar acceso completo** retira todos los dispositivos de esa persona. Para dar acceso de nuevo, crea otro código.
4. En **Historial de accesos** revisa la hora, la operación, el resultado y el dispositivo o enlace que se pudo identificar. Las miniaturas se agrupan por minuto. El historial es limitado y la etiqueta del destinatario no demuestra quién abrió un enlace reenviado.

### Añadir un marcador

Con la biblioteca familiar abierta, entra en el panel de propietario de esa misma dirección. En **Administrar lugares → Registrar lugar**, indica el nombre y las dos coordenadas confirmadas, o deja ambas vacías. Usa **Cambiar lugar de un álbum** para elegir el álbum y vincularlo. **Editar un marcador → Quitar marcador** conserva el lugar y sus vínculos. La familia verá las coordenadas que guardes. Chromantis no busca posiciones a partir de nombres ni envía ubicaciones a proveedores de mapas.

## Preparar otro servidor

1. En el NAS ejecuta `bash scripts/setup_nas.sh --guided`. Revisa la vista previa, prepara el archivo, completa el primer índice e inicia la API y el panel privado. Usa **Comprobar la instalación** en el menú.
2. En el `.env.local` privado configura `OWNER_PRIVATE_ORIGIN`, `OWNER_MOBILE_TOKEN` y las restricciones por cuenta y dispositivo (`OWNER_VPN_LOGIN`, `OWNER_VPN_IPS`). Usa **Tailscale Serve** para la biblioteca y la administración. Comparte con cada familiar solo lo necesario para acceder a la biblioteca.
3. Para enlaces públicos, configura `PUBLIC_SHARE_ORIGIN` y publica mediante **Funnel** únicamente el servicio de invitados en un puerto independiente. Tailscale proporciona el nombre HTTPS. Sigue los [pasos de configuración](docs/src/content/docs/es/reference/api.md#panel-privado-y-enlaces-para-invitados). Mantén los secretos y los datos de tu servidor fuera de esta guía.

## Versiones y APK firmado

- **0.2.0:** biblioteca familiar Android con invitación HTTPS, carpetas, búsqueda y clasificación.
- **0.3.0 / 0.3.1:** panel del propietario y distribución firmada en 0.3.0; entrada por texto pegado, visor de álbum invitado y búsqueda visual en español en 0.3.1. Consulta GitHub para confirmar qué compilación está publicada.
- **0.4.0:** etapa de desarrollo sin APK publicado. Las portadas por año, **Tal día como hoy**, la búsqueda por texto y los lugares pasan a 0.5.0.
- **0.5.0:** incorpora esas mejoras, los gestos en ambos visores, el acceso por persona y dispositivo, el historial y el mapa privado. Actualiza también el servicio del NAS.

En [GitHub Releases](https://github.com/42Azul/chromantis/releases), abre la publicación concreta y descarga `Chromantis.apk` y `SHA256SUMS.txt` de la misma página. Guarda ambos juntos y verifica en un ordenador:

```bash
sha256sum --check SHA256SUMS.txt
apksigner verify --verbose --print-certs Chromantis.apk
```

El primer comando debe indicar que el archivo coincide. El segundo, de Android SDK Build Tools, debe validar la firma: comprueba que hay un firmante y compara el SHA-256 del certificado con la huella de confianza del propietario. El enlace de compilación y pruebas de la publicación identifica el commit comprobado en GitHub. Si algo no coincide, no instales el APK. Ábrelo en Android para instalar o actualizar sobre la versión anterior si usa la misma firma.

## Seguimiento del propietario

Copia esta ficha en una nota privada para cada actualización. El enlace a [la última publicación](https://github.com/42Azul/chromantis/releases/latest) cambia al publicar otra versión.

| Fecha y versión | Publicación, commit y SHA-256 | Android | Conserva sesión | Álbum sin VPN y revocación | Dispositivos e historial |
| --- | --- | --- | --- | --- | --- |
| — | — | — | — | — | — |

[Primeros pasos](EMPEZAR.md) · [Instalación NAS](docs/src/content/docs/es/start/install.md#configura-el-acceso-familiar-en-un-nas) · [Acceso privado y visor de invitados](docs/src/content/docs/es/reference/api.md#panel-privado-y-enlaces-para-invitados) · [Pruebas en teléfono físico](docs/src/content/docs/es/use/android.md#comprobaciones-en-un-teléfono-físico) · [Hoja de ruta](PLANNING.md)
