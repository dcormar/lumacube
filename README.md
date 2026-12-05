# LumaCube 0.2.0 — MVP experimental

Complemento Python original para Kodi, diseñado para el mando y fuentes autorizadas. Busca en la biblioteca de vídeo indexada por Kodi y en el catálogo de TMDB. Permite reproducir archivos de la biblioteca, guardar favoritos, consultar el historial local de intentos y la lista pendiente de Trakt. Las cuentas AllDebrid y Real-Debrid pueden vincularse por PIN y consultar su estado; **todavía no se usan para resolver ni reproducir enlaces**.

## Instalar mediante repositorio en Kodi

1. En Kodi abre **Ajustes → Sistema → Complementos** y permite **Orígenes desconocidos** para instalar repositorios externos.
2. En **Ajustes → Gestor de archivos → Añadir fuente**, escribe `https://dcormar.github.io/lumacube/` y ponle el nombre `LumaCube`.
3. Vuelve a **Complementos → Instalar desde archivo ZIP**, entra en `LumaCube` y elige `repository.lumacube-0.2.0.zip`.
4. Ve a **Instalar desde repositorio → LumaCube Repository → Complementos de vídeo → LumaCube → Instalar**. El repositorio permite que Kodi encuentre actualizaciones cuando se publiquen versiones posteriores.
5. Abre LumaCube desde **Complementos de vídeo** y entra en **Cuentas y servicios** para vincular cada cuenta. Aparecerá una web y un código; autorízalo desde otro dispositivo. El proceso se cancela con Atrás.

La ubicación y nombres pueden variar ligeramente según la versión y el idioma de Kodi. Alternativa: copiar el ZIP del repositorio directamente al dispositivo e instalarlo mediante el paso 3. No se ha comprobado todavía con Kodi real o Fire TV Cube.

### Cuentas

- **AllDebrid:** PIN de corta duración. **Real-Debrid:** autorización de dispositivo con el ID oficial para aplicaciones abiertas, que genera credenciales particulares para cada usuario.
- **Trakt:** el propietario debe registrar su propia aplicación en <https://app.trakt.tv/oauth/applications> registrando `https://dcormar.github.io/lumacube/` como Redirect URI, e introducir su **Client ID** en LumaCube → Ajustes → Cuentas. Después se muestra el código de dispositivo. El ID de otra aplicación no se reutiliza. No se incluye ningún secreto de aplicación en el repositorio. La API y el flujo de dispositivo necesitan validación con una aplicación y cuenta reales; si el servicio impone requisitos adicionales, deberán adaptarse.
- Los tokens y credenciales se guardan en `accounts.json` dentro del perfil privado del addon, con permisos `0600` cuando los permite el sistema. No se cifran y no van en los logs ni en GitHub. **Desconectar de este dispositivo** elimina las credenciales locales, no revoca la autorización en la web del servicio.
- La lista pendiente de Trakt es de solo lectura; aún no hay sincronización del historial, scrobbling ni marcación de vistos.

### Catálogo y biblioteca

Para la biblioteca, indexa primero películas y series en Kodi. Las rutas de red son reproducibles si Kodi tiene acceso a ellas. Los resultados TMDB buscan el título en la biblioteca, sin resolver por ID ni navegar temporadas. TMDB proporciona metadatos, no licencias de reproducción. Para activar el catálogo introduce tu propia clave API v3 en Ajustes; permanece en el perfil de Kodi sin cifrar. Revisa las condiciones de TMDB, especialmente si el uso es comercial.

El aviso y el logo oficial aprobado de TMDB se encuentran en **Acerca de y créditos**. El logo es marca de TMDB y no forma parte de la licencia MIT del código.

## Desarrollo

```sh
python3 scripts/build_repository.py
python3 -m unittest discover -s tests -v
```

`scripts/build_repository.py` genera el ZIP del addon, `addons.xml`, su checksum y el ZIP del repositorio. Al publicar una versión, incrementar la versión del addon y mantener sincronizado `scripts/build.py`. `./scripts/adb-install.sh` copia el ZIP del addon a Download mediante ADB; `./scripts/adb-debug.sh` muestra el log de Kodi. No se incluyen credenciales. Consulte [arquitectura](ARCHITECTURE.md), [plan](ROADMAP.md) y [progreso](PROGRESS.md).

Objetivo de compatibilidad: Kodi 20/21 y Fire TV Cube, sin certificación ni pruebas físicas todavía. Una cancelación no puede terminar a la fuerza un hilo Python no cooperativo; Kodi y cada skin determinan cuándo se muestran resultados progresivos.

This product uses the TMDB API but is not endorsed or certified by TMDB. <https://www.themoviedb.org>
