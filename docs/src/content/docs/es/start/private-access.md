---
title: Acceso privado
description: Abre la web del NAS, invita a tu familia y comparte un solo álbum.
---

## Abre la web del NAS desde tu ordenador

Ejecuta el comando en el ordenador donde quieras abrir el navegador:

```bash
ssh -N -L 8787:127.0.0.1:8787 user@nas
```

Abre [http://127.0.0.1:8787/](http://127.0.0.1:8787/) y deja esa terminal abierta. Añade `-p PUERTO` si SSH usa un puerto personalizado. Si el puerto local 8787 está ocupado, cambia el primero del comando y el de la dirección del navegador.

Para entrar habitualmente desde la Wi-Fi de casa, usa un proxy inverso HTTPS local con un certificado de confianza para tus dispositivos. Chromantis admite HTTP sin cifrar solo desde la interfaz de bucle local y con un nombre local, como en el túnel SSH de arriba. El acceso por red requiere HTTPS y [autenticación de la API](#configura-un-token-de-propietario).

Si un proxy inverso en la misma máquina termina HTTPS, conserva `API_BIND_HOST=127.0.0.1` y añade `API_TRUST_LOCAL_PROXY=true` en `.env`. Reinicia la API. Configura el proxy para servir HTTPS en la red privada, conservar la cabecera `Host` original con su puerto y sobrescribir `X-Forwarded-Proto` con el protocolo real. Redirige HTTP en el propio proxy. La API solo confía en esa cabecera desde la interfaz de bucle local y con esta opción activada. Si ya usabas un proxy HTTPS, aplica estos ajustes al actualizar.

## Configura un token de propietario

El instalador del NAS crea un token de propietario. Para configurar el acceso manualmente, pon el ID del chat propietario en `TELEGRAM_ADMIN_CHAT_ALLOWLIST` y un token generado para ese ID en `API_CHAT_TOKENS`.

```dotenv
TELEGRAM_ADMIN_CHAT_ALLOWLIST=123456789
API_CHAT_TOKENS={"123456789":"replace-with-generated-token"}
```

Reinicia la API e introduce ese token en el navegador. El propietario puede gestionar el acceso y compartir álbumes. El token compartido `API_TOKEN` solo permite leer. Para que un lector autorizado pueda etiquetar desde el navegador con su propio token, añade su ID a `API_CURATOR_CHAT_IDS` y reinicia la API.

## Invita a un familiar sin Telegram

En Android usa **Administrar biblioteca → Biblioteca completa → Crear acceso para una persona**. Elige un límite de 1 a 10 dispositivos. Envía el código completo solo a esa persona. Tiene 24 horas para registrar cada dispositivo en la dirección HTTPS privada con Tailscale: **Pegar y continuar → Registrar dispositivo**. En la web, abre **Acceso familiar**, pega el mensaje completo e indica un nombre para ese navegador. Cada dispositivo tiene una sesión renovable de 90 días. [Cómo revocar y consultar el historial](../use/android.md#panel-del-propietario).

Como alternativa, con la autenticación de la API activada puedes crear un código de un solo uso desde el NAS:

```bash
.venv/bin/python scripts/family_access.py invite "Family tablet"
.venv/bin/python scripts/family_access.py list
.venv/bin/python scripts/family_access.py revoke 1
```

Envía el código en privado. El familiar abre la dirección local de Chromantis, elige **Acceso familiar** e introduce el código en las 24 horas siguientes. La sesión permite buscar y etiquetar álbumes sin permisos de administrador. Usa el ID que muestra `list` para revocar la sesión. Genera un código nuevo si cambia de navegador o cierra sesión.

Para una invitación breve, ejecuta `python scripts/family_access.py invite "Móvil familiar" --minutes 10` en el equipo del propietario. El código funciona con el acceso manual actual de Android, caduca a los diez minutos y solo se puede canjear una vez. Por defecto sigue durando 24 horas. Trata el código mostrado como un secreto.

Añade `--server https://photos.example` al comando de invitación para generar una invitación de emparejado para Android. Contiene el código de un solo uso, así que envíala en privado. Android también permite comprobar una dirección desde la pantalla de acceso antes de emitir la invitación. Usa un origen HTTPS sin credenciales ni ruta. Consulta los [pasos de emparejado en Android](../../use/android/).

### Recupera el acceso tras perder un dispositivo

Usa `list` en el NAS para identificar la invitación o sesión de ese dispositivo y revoca su ID. La revocación bloquea las siguientes solicitudes protegidas. Después, genera un código de un solo uso para el dispositivo nuevo. Usa etiquetas distintas si una persona accede desde varios dispositivos.

Chromantis guarda en SQLite los hashes de los secretos de invitación y sesión. Al canjear el código se sustituye por un secreto de sesión nuevo. Trátalo como una contraseña hasta que caduque o se revoque. El navegador usa una cookie limitada al host con `HttpOnly`, `SameSite=Strict` y `Secure` en HTTPS, y el servidor verifica el origen exacto de las escrituras familiares. Android conserva la sesión localmente con cifrado de Android Keystore. El acceso familiar permite buscar y etiquetar en el archivo. Usa un enlace de álbum si el destinatario solo debe ver un álbum.

Android solicita la renovación al navegar por HTTPS con una sesión vigente. Si usas un proxy inverso, reenvía `X-Chromantis-Session-Renewal` a la API familiar junto con la cookie de sesión. El panel del propietario muestra la caducidad actualizada. La web familiar también renueva la sesión activa cuando navegas por HTTPS. Ambos clientes conservan el acceso hasta 90 días desde la última renovación. El acceso desde el navegador por HTTP local conserva la caducidad original de 90 días. Si caduca o se revoca, vuelve a entrar con una invitación nueva.

Si la web familiar dice que el servidor está ocupado al canjear una invitación, espera unos instantes, pega el mismo código y pulsa **Entrar** de nuevo. El código conserva su caducidad original.

Si el servidor no está disponible por el momento al salir desde Android o la web familiar, espera unos instantes y pulsa **Cerrar sesión** de nuevo. Cuando se completa el cierre, el servidor da por terminada la sesión de ese dispositivo.

## Comparte un solo álbum

1. Entra como propietario y abre el álbum en **Archivo** (*Archive*).
2. Pulsa **Share album**. Indica el destinatario, la duración y quién puede abrirlo. Si has configurado el [visor de invitados](../reference/api.md#panel-privado-y-enlaces-para-invitados), elige **Navegador sin VPN** para compartir copias sin metadatos de cámara. **Solo red privada** permite acceder a originales con sus metadatos.
3. Pulsa **Crear enlace → Copiar enlace**. Envíalo desde WhatsApp a una o varias personas. El nombre del destinatario solo sirve para identificar el enlace en tu panel.

El enlace se puede reenviar y abrir varias veces hasta que caduque. Pulsa **Revocar** en ese panel para bloquear nuevas solicitudes de todos los que usaban ese enlace. Las copias ya descargadas se conservan.

## Prueba de acceso desde el móvil

El prototipo local comprueba el canje de una invitación, la apertura de una foto, la pausa y reanudación con la misma sesión, la revocación y la retirada del proxy. Usa datos sintéticos y conserva el panel de propietario en su puerto separado. Ejecuta la prueba desde el repositorio con Python y OpenSSL.

```bash
python -m unittest discover -s tests -p test_family_relay.py -v
```

La verificación de Android en CI usa el cliente HTTPS de la app a través de la instancia familiar y el proxy local. Una escritura concurrente en SQLite retrasa el emparejado. Android reintenta con el mismo código, abre una foto sintética y usa la sesión guardada para volver a abrirla después de una pausa temporal. Estas comprobaciones se hacen en el emulador. Para comprobar el cambio entre Wi-Fi y datos móviles hace falta un teléfono físico y un punto de acceso de prueba autorizado.

Para ensayarlo manualmente, sigue la [preparación del emulador con fotos sintéticas](../../use/android/#prueba-con-un-archivo-sintético) y añade `--relay` al comando de prueba. Usa la misma dirección del emulador y el nuevo código de un solo uso. El proxy local arranca en pausa.

1. Escribe `resume` en la terminal de prueba. Vincula Android y abre una foto.
2. Escribe `pause` y abre otra foto. Android debería indicar que el servidor no está disponible por el momento. Escribe `resume` y pulsa **Reintentar** para abrir esa foto con la misma sesión.
3. Escribe `revoke` y solicita otra foto. Android debería pedir una invitación nueva. Escribe `quit` para cerrar el ensayo y borrar el archivo temporal y su índice.

En una máquina desechable para un ensayo autorizado, arranca una segunda instancia de la API para la ruta HTTPS familiar. Conserva en `.env` `API_BIND_HOST=127.0.0.1`, la autenticación de la API y la configuración del archivo sintético y de SQLite. Si el puerto 8789 está ocupado, define un puerto libre con `FAMILY_API_PORT` en `.env`. En el menú guiado, elige **Iniciar la instancia familiar para un proxy**, o ejecuta:

```bash
bash scripts/setup_nas.sh --start-family-api
```

El comando requiere un índice SQLite existente y al menos un escaneo correcto. Si el primer escaneo está pendiente, elige **Reanudar la indexación** en el menú guiado. Si falló un escaneo posterior, la instancia puede arrancar con el último índice correcto. La instancia confía en las peticiones HTTPS que reenvía un proxy del mismo equipo y se queda en primer plano. Pulsa Ctrl+C para detener la instancia y vuelve a ejecutar el comando para reiniciarla. La API privada puede seguir funcionando en su puerto. Elige un puerto distinto también del que usa el panel privado.

En otra terminal, elige **Comprobar la instancia familiar para un proxy** en el menú, o ejecuta este comando antes de conectar el proxy HTTPS:

```bash
.venv/bin/python scripts/check_setup.py --family-port
```

La comprobación se ejecuta en la interfaz de bucle local. Simula una petición HTTPS del proxy y comprueba que la instancia rechaza las consultas anónimas al archivo y la autenticación por token de API. Si indica un problema, corrige el puerto, el modo de la instancia o el ajuste de confianza en el proxy y vuelve a ejecutarla. Una vez conectado el proxy, usa **Comprobar dirección** en Android para probar la dirección HTTPS que usará la familia.

Apunta el proxy HTTPS a esta instancia. Vincula Android o la web familiar con una invitación del panel privado. La instancia familiar admite estas sesiones y los enlaces existentes a álbumes individuales. Los tokens de API siguen funcionando en la instancia privada. Si las miniaturas están habilitadas, cada instancia usa su propia caché con el límite configurado.

Documentación de los proveedores consultada el 8 de diciembre de 2026.

| Ruta | Configuración y coste | HTTPS y controles del propietario |
| --- | --- | --- |
| Tailscale Serve | Referencia privada. El propietario y los dispositivos participantes usan una tailnet con HTTPS habilitado. El plan Personal admite hasta seis usuarios. [Serve](https://tailscale.com/docs/features/tailscale-serve) · [Plan Personal](https://tailscale.com/pricing) | El nodo sirve HTTPS a los clientes autorizados en la tailnet. La configuración de Serve se consulta, desactiva o retira desde el nodo. [CLI](https://tailscale.com/docs/reference/tailscale-cli/serve) |
| Tailscale Funnel | Primera opción para una prueba. El propietario usa una tailnet con MagicDNS, HTTPS y permiso de Funnel. La familia abre la dirección `ts.net` sin cuenta del proveedor. Funnel está en beta, disponible en todos los planes y sujeto a límites de ancho de banda. [Funnel](https://tailscale.com/docs/features/tailscale-funnel) | TLS termina en el nodo que sirve la aplicación. Los relés transportan tráfico cifrado. Consulta la ruta concreta con `status` y desactívala con `off`. [CLI](https://tailscale.com/docs/reference/tailscale-cli/funnel) |
| Cloudflare Tunnel | Alternativa con dominio propio. El propietario necesita una cuenta, un dominio en Cloudflare y un conector saliente `cloudflared`. Tunnel está disponible en todos los planes. El registro del dominio y las condiciones para transferir archivos grandes pueden afectar al coste. [Configuración](https://developers.cloudflare.com/tunnel/get-started/) · [Enrutamiento](https://developers.cloudflare.com/tunnel/concepts/routing/) | HTTPS termina en Cloudflare cuando el dominio usa su proxy. Comprueba que las reglas elegidas dejan la API familiar fuera de caché. Para revertir, retira la ruta publicada y su entrada DNS, y detén el conector si está dedicado a ella. [TLS](https://developers.cloudflare.com/ssl/origin-configuration/ssl-modes/full/) · [Caché](https://developers.cloudflare.com/cache/concepts/default-cache-behavior/) |

La ruta privada sigue siendo la opción por defecto. La prueba local cubre la API compartida desde un cliente HTTPS. Quedan por comprobar el proveedor elegido, la recuperación Android al cambiar de red y los controles en el panel. Una prueba pública requiere autorización aparte y un servicio desechable con datos sintéticos.
