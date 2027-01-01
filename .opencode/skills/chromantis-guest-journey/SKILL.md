---
name: Chromantis Guest Journey
description: Improve or verify the Chromantis journey from private owner link creation to a signed-out guest opening, paging and saving photos from one shared album.
---

# Revisar un álbum compartido desde el mensaje

1. Consulta `PLANNING.md`, `DESIGN.md` y `EMPEZAR.md`. Usa un álbum sintético con más de una página, una foto ilegible y títulos de distinta longitud. Las comprobaciones en producción requieren autorización.
2. Desde el álbum elegido, comprueba que el propietario ve el nombre del álbum, el destinatario, quién puede abrir el enlace y su caducidad antes de crearlo. La etiqueta de destinatario ayuda a revocarlo. Cualquiera que reciba una copia del enlace público puede utilizarla mientras siga activo.
3. Abre el mensaje en un navegador limpio, sin cuenta, aplicación ni VPN. La primera pantalla muestra el álbum y sus fotos. Prueba una copia ampliada, avance y retroceso, un archivo que no carga y la descarga de un JPEG sin metadatos. Revisa teclado, foco, gestos y botones en móvil y escritorio, con ambos temas.
4. Mantén separados el visor público y la administración privada. No envíes credenciales familiares o de propietario al visor. El secreto viaja en el fragmento y en la cabecera prevista. Evita telemetría, recursos externos y capturas que incluyan enlaces reales.
5. Verifica que el visor rechaza otras rutas y que el propietario puede ver la actividad. Revoca el acceso temporal incluso si falla un paso. Solicita otra vez el álbum y la misma foto para comprobar la denegación. Recuerda que las copias ya descargadas permanecen en el dispositivo.
6. Resume el recorrido comprobado, el entorno y los fallos pendientes. Omite direcciones privadas, nombres familiares, secretos y rutas del archivo.

Referencias: [Tailscale Funnel](https://tailscale.com/kb/1223/funnel) y [acciones principales en Android](https://developer.android.com/develop/ui/compose/components/app-bars).
