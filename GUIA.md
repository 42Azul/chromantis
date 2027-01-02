# Chromantis · Guía para el móvil y el servidor

## Instalar o actualizar en Android

1. [Descarga Chromantis.apk](https://github.com/42Azul/chromantis/releases/latest/download/Chromantis.apk) en Android 8 o posterior. Si quieres comprobar la descarga antes de abrirla, sigue los [pasos de verificación](#comprobar-el-apk).
2. Abre el APK y pulsa **Instalar** o **Actualizar**. Si Android te pide permiso para instalar desde el navegador, concédelo durante la instalación y retíralo después. **Actualiza sin desinstalar ni borrar datos** para conservar tu sesión. Si Android rechaza la firma, comprueba la publicación antes de intentar instalar de nuevo.
3. Activa Tailscale y abre Chromantis. Si ya ves tus álbumes, puedes seguir usando la misma sesión.

## Me han enviado algo

- **Un álbum:** toca el enlace. Si se creó para **Navegador sin VPN**, se abre sin Tailscale, app ni cuenta. **Descargar foto** guarda una copia. Si ya tienes Chromantis, puedes copiar el enlace y pulsar **Pegar y continuar → Ver álbum**. Un enlace de **Solo red privada** sí requiere acceso a la red familiar.
- **Acceso a toda la biblioteca:** conecta Tailscale a la red familiar, copia el mensaje completo y pulsa **Pegar y continuar**. Confirma la dirección con el propietario, rellena **Nombre de este dispositivo** y pulsa **Registrar dispositivo**. Elige un nombre distinto para cada móvil o navegador. En la web privada, pega el mensaje en **Acceso familiar**.
- **Código de un solo uso:** sirve para un dispositivo y caduca a los 15 minutos de su creación. Después de pegar el mensaje, comprueba la dirección y pulsa **Entrar**. Si recibiste la dirección y el código por separado, ve a **Otras opciones → Tengo una dirección y un código**.
- **Si falla la conexión:** revisa la VPN y pulsa **Reintentar**. Si la sesión caducó o fue revocada, pide un acceso nuevo. Si se interrumpió **Registrar dispositivo**, pide al propietario que compruebe si el móvil ya aparece en el panel. Si un código de un solo uso aparece como utilizado y no puedes entrar, pide otro.

## Buscar y ver fotos

- En **Carpetas**, toca la portada de un año y elige un álbum. **Continuar en…** te devuelve al último que abriste desde un año. Toca la fecha junto a la mantis para ver **Tal día como hoy**. Con **Cambiar fecha** puedes buscar otro día en todos los años.
- Pulsa la lupa junto a **Tu biblioteca** y escribe, por ejemplo, `playa 2024`. Alterna entre **Fotos** y **Álbumes** y usa **Afinar** para añadir o quitar filtros.
- En **Buscar**, pulsa una sugerencia de **Etiquetas automáticas** o **Ver todas** para explorar objetos y escenas. Aparecen si el servidor las habilita y pueden contener errores. **Etiquetas → Álbumes** y **Manuales** separan las etiquetas de álbum de las que la familia añade a las fotos.
- En **Buscar → Mapa**, separa dos dedos para acercarte y arrastra para desplazarte. Toca un número para separar marcadores cercanos, o usa **Elegir marcador → Ver álbumes vinculados**. **Ver todos** encuadra los marcadores. **Lista** incluye también lugares sin coordenadas.
- Para revisar álbumes pendientes, abre **Ajustes → Clasificar álbumes**. Para revisar el álbum abierto, usa **Más opciones del álbum → Etiquetar este álbum**.
- En el visor, junta o separa dos dedos para ajustar el zoom; también puedes tocar dos veces. Con zoom, arrastra para recorrer la imagen. A tamaño normal, desliza a la izquierda para avanzar o a la derecha para volver. El navegador de invitados también admite la rueda del ratón y **Descargar foto**.

## Soy quien administra la biblioteca

En el móvil autorizado, activa Tailscale. Abre **Ajustes → Administrar biblioteca** o, en la bienvenida, **Otras opciones → Administrar biblioteca**. Rellena **Dirección HTTPS privada** y **Clave del propietario**, marca **Esta es mi dirección privada de administración** y pulsa **Verificar acceso**. Verás **Servidor conectado** si todo está bien.

**Dónde encontrar los datos:** desde una sesión local de confianza en el servidor, consulta `OWNER_PRIVATE_ORIGIN` y `OWNER_MOBILE_TOKEN` en el `.env.local` privado de la instalación (permisos `0600`). Guarda esos datos en tu gestor de contraseñas. La clave móvil es distinta de la contraseña del panel web privado. La app borra la clave al cerrar el panel o cambiar de aplicación. No envíes el archivo ni la clave por mensaje ni los subas a Git.

### Enviar un álbum por WhatsApp

1. Pulsa **Crear enlace de álbum**, busca por nombre y elige el álbum. Revisa el título: será visible para los invitados.
2. Selecciona **Navegador sin VPN**, escribe una etiqueta en **Para quién** y elige 1, 7 o 30 días. El enlace da acceso a copias JPEG sin metadatos de cámara. **Solo red privada** requiere acceso a la red y permite abrir los originales, con sus metadatos.
3. Pulsa **Crear enlace sin VPN → Compartir enlace** y elige la app de mensajería. El enlace se muestra una sola vez. Cualquiera que lo reciba reenviado puede usarlo mientras siga activo. Si quieres poder retirar un acceso por separado, crea un enlace distinto para esa persona.
4. En **Compartir un álbum**, localiza la etiqueta, comprueba el álbum y pulsa **Revocar**. El enlace dejará de funcionar para todos; las copias ya guardadas seguirán en sus dispositivos.

### Invitar a la biblioteca completa

1. En **Biblioteca completa → Crear acceso para una persona**, indica el nombre y el máximo de dispositivos (de 1 a 10; por defecto 3). Pulsa **Crear acceso para una persona → Compartir código**. Envía un acceso distinto a cada persona por un canal privado. Quien tenga el código y la conexión privada puede ocupar una plaza.
2. Hay **24 horas** para registrar dispositivos. Cada registro consume una plaza y crea una sesión de **90 días** que se renueva con el uso. Cerrar sesión no devuelve la plaza. Si termina el plazo, las sesiones registradas siguen funcionando.
3. En **Dispositivos y códigos pendientes**, **Revocar dispositivo** desconecta ese dispositivo y cierra las nuevas altas de ese acceso. Los demás dispositivos del mismo acceso siguen conectados. **Revocar acceso completo** cierra las altas y desconecta todos los dispositivos de ese acceso. Para volver a dar acceso, crea otro código.
4. En **Historial de accesos** revisa la hora, la operación, el resultado y el dispositivo o enlace que se pudo identificar. Las miniaturas se agrupan por minuto. El historial es limitado y la etiqueta del destinatario no demuestra quién abrió un enlace reenviado.

### Añadir un marcador

Con la biblioteca familiar abierta, entra en el panel de propietario de esa misma dirección. En **Administrar lugares → Registrar lugar**, indica el nombre. Si quieres mostrarlo en el mapa, añade las dos coordenadas confirmadas; si no, déjalas vacías. Usa **Cambiar lugar de un álbum** para elegir el álbum y vincularlo. **Editar un marcador → Quitar marcador** conserva el lugar y sus vínculos. La familia verá las coordenadas que guardes. Chromantis no busca posiciones a partir de nombres ni envía ubicaciones a proveedores de mapas.

## Preparar otro servidor

1. En el NAS ejecuta `bash scripts/setup_nas.sh --guided`. Elige **Preparar el archivo de fotos**, revisa la vista previa y completa el primer índice. Después elige **Iniciar la API y el panel privado**. Usa **Comprobar la instalación** en el menú.
2. En el `.env.local` privado configura `OWNER_PRIVATE_ORIGIN`, `OWNER_MOBILE_TOKEN` y las restricciones por cuenta y dispositivo (`OWNER_VPN_LOGIN`, `OWNER_VPN_IPS`). Usa **Tailscale Serve** para la biblioteca y la administración. Comparte con cada familiar solo lo necesario para acceder a la biblioteca.
3. Para enlaces públicos, configura `PUBLIC_SHARE_ORIGIN` y publica mediante **Funnel** únicamente el servicio de invitados en un puerto independiente. Tailscale proporciona el nombre HTTPS. Sigue los [pasos de configuración](docs/src/content/docs/es/reference/api.md#panel-privado-y-enlaces-para-invitados). Mantén los secretos y los datos de tu servidor fuera de esta guía.

<a name="versiones-y-apk-firmado"></a>

## Comprobar el APK

En [GitHub Releases](https://github.com/42Azul/chromantis/releases), abre la publicación concreta y descarga `Chromantis.apk` y `SHA256SUMS.txt` de la misma página. Guarda ambos juntos y verifica en un ordenador:

```bash
sha256sum --check SHA256SUMS.txt
apksigner verify --verbose --print-certs Chromantis.apk
```

El primer comando debe confirmar que el archivo coincide. El segundo, de Android SDK Build Tools, debe validar la firma: comprueba que hay un solo firmante y compara el SHA-256 de su certificado con la huella que el propietario te haya dado por un canal de confianza. El enlace de compilación y pruebas de la publicación identifica el commit comprobado en GitHub. Si ambas comprobaciones coinciden, abre el APK en Android e instala sobre la versión anterior.

## Seguimiento del propietario

En un teléfono físico, comprueba el primer acceso, la reapertura tras actualizar, la recuperación tras un corte de red y que puedes ver y guardar fotos. Prueba también un álbum de ejemplo con la VPN apagada: revoca el enlace y comprueba que ya no abre la misma foto. Registra el resultado en una nota privada.

| Fecha y versión | Publicación, commit y SHA-256 | Android | Conserva sesión | Álbum sin VPN y revocación | Dispositivos e historial |
| --- | --- | --- | --- | --- | --- |
| — | — | — | — | — | — |

[Instalación NAS](docs/src/content/docs/es/start/install.md) · [Hoja de ruta](PLANNING.md)
