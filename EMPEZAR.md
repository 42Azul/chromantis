# Chromantis · Primeros pasos

## Me han enviado un álbum

**Toca el enlace del mensaje.** Si te han enviado un enlace para navegador sin VPN, se abre desde cualquier red. No necesitas instalar nada, usar Tailscale ni crear una cuenta.

Toca una foto para ampliarla. Desliza para cambiar de foto o usa **Anterior** y **Siguiente**. Pulsa **Descargar foto** para guardar una copia. Si se ha cerrado la página, vuelve a tocar el enlace del mensaje. Si ha caducado, pide otro.

Si ya tienes la app, en la pantalla de bienvenida puedes pegar el enlace completo con **Pegar y continuar → Ver álbum**. En Android 10 o posterior puedes **Guardar copia**.

## Me han invitado a la biblioteca familiar

1. [Descarga Chromantis.apk](https://github.com/42Azul/chromantis/releases/latest/download/Chromantis.apk) y ábrelo en Android 8 o posterior. Si Android lo pide, permite la instalación desde ese navegador solo durante la instalación. Para actualizar, instala encima de la versión anterior.
2. Conéctate a la red privada de la familia si te lo han indicado. Copia la invitación completa. Es de un solo uso y dura **15 minutos**.
3. Pulsa **Pegar y continuar**. Comprueba la dirección con quien te invitó y pulsa **Entrar**. A partir de ahora, abre la app directamente.

Si recibiste la dirección y el código por separado, ve a **Otras opciones → Tengo una dirección y un código**.

## Quiero encontrar una foto

- **Buscar:** prueba `playa 2024`, `barcos en Málaga`, `cumple de Ana` o `16 de marzo`. Cambia entre **Fotos** y **Álbumes**. Puedes editar la frase o pulsar **Afinar** para añadir un filtro.
- **Lugares, Personas y Etiquetas** están dentro de **Buscar**. Las etiquetas **Automáticas** son sugerencias y pueden contener errores.
- **Carpetas:** toca un año y un álbum. En **Tal día como hoy → Cambiar fecha** puedes buscar un día concreto en todos los años.
- **Dentro de una foto:** desliza para pasar a otra, toca dos veces para ampliarla y vuelve con la flecha. Para guardar o compartir varias, mantén pulsada una miniatura.
- **Clasificar:** añade personas y etiquetas. También puedes abrir **Más opciones del álbum** (···) al entrar desde un año.

## Soy quien administra la biblioteca

1. Activa Tailscale en el móvil autorizado. Abre **Otras opciones → Administrar biblioteca**. Si ya estás dentro de la biblioteca, ve a **Ajustes → Administrar biblioteca**.
2. Introduce la dirección privada y la clave del propietario. Pulsa **Verificar acceso**. Debes ver **Servidor conectado** y los recuentos de fotos y álbumes.
3. Para enseñar **un solo álbum**, pulsa **Crear enlace de álbum**. Busca y elige el álbum. Selecciona **Navegador sin VPN**, escribe un nombre en **Para quién** y elige la duración. Pulsa **Crear enlace sin VPN → Compartir enlace**. Si eliges **Solo red privada**, la otra persona necesitará acceso a esa red.
4. Para quitar el acceso, busca el nombre en **Enlaces de álbumes**, pulsa **Revocar** y confirma.

El nombre te ayuda a localizar el enlace. Cualquiera que reciba una copia puede usarlo hasta que caduque o lo revoques. Revocar impide nuevas descargas; las copias ya guardadas siguen en el dispositivo.

Para dar acceso a **toda la biblioteca**, pulsa **Invitar a un dispositivo**, escribe un nombre y comprueba la dirección privada. Pulsa **Crear invitación → Compartir**. El dispositivo debe poder conectarse a esa red. Puedes retirarle el acceso en **Dispositivos e invitaciones**.

**Dónde conseguir la clave:** abre una sesión SSH privada en el NAS. En la carpeta de Chromantis, consulta solo los valores `OWNER_PRIVATE_ORIGIN` y `OWNER_MOBILE_TOKEN` de `.env.local` y guárdalos en tu gestor de contraseñas. La app recuerda la dirección y descarta la clave al cerrar el panel. Nunca envíes el archivo ni la clave por mensaje.

## Si vas a montar otro servidor

1. En el NAS ejecuta `bash scripts/setup_nas.sh --guided`. Elige **Preparar el archivo de fotos** y después **Iniciar la API y el panel privado**. [Instalación paso a paso](docs/src/content/docs/es/start/install.md#configura-el-acceso-familiar-en-un-nas).
2. Configura [el acceso privado y el visor de invitados](docs/src/content/docs/es/reference/api.md#panel-privado-y-enlaces-para-invitados). Tailscale proporciona la dirección HTTPS: no hace falta comprar un dominio ni gestionar DNS. Usa **Serve** para la administración y publica con **Funnel** únicamente el visor de invitados.
3. Prueba un enlace de un álbum de ejemplo con la VPN apagada. Revócalo y vuelve a abrir el enlace original para comprobar que ha dejado de funcionar.
