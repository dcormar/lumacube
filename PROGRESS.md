# Progreso

Versión 0.6.0 preparada en el repositorio local LumaCube como derivado de Alfa GPL-3.0 (commit `7f38b2b08128faa7e2216fd7b67e4cdeef364812`). El addon se llama LumaCube y usa `plugin.video.lumacube`; el Alfa original conserva su identificador y perfil. La versión anterior de LumaCube se conserva en `legacy-lumacube/`. La versión experimental se distribuye en el repositorio; no se ha instalado ni probado en Kodi o Fire TV.

Se han adaptado las rutas internas, añadido un menú simplificado y sustituido la espera bloqueante de búsqueda por límites y cancelación con hilos daemon. Las credenciales TMDB coincidentes con la clave local se sustituyeron por un marcador; ajustes de Kodi o ZIP privado proporcionan la clave. Los ensayos automáticos y el benchmark son simulados; no prueban Kodi, proveedores, Debrid, Fire TV ni migración de cuentas. La compatibilidad con Alfa Assistant y otras credenciales de upstream están pendientes de auditoría.

El filtro exclusivo Debrid, la fuente de enlaces de Palantir y la validación del repositorio y sus dependencias siguen pendientes. Los hilos no cooperativos pueden continuar tras cancelar; no se garantiza que Kodi no se bloquee.

Investigación de Palantir: la fuente pública `palantirsource/palantir` solo presenta un README en la rama consultada. Un ZIP 3.2.0 previamente inspeccionado en `Palantiraddon/Repo` tiene módulos ofuscados; no se ha identificado una API pública documentada ni la ubicación o autorización de una base de enlaces. No se detectó una instalación local de Palantir al comprobar Kodi. Investigación incompleta; no hay integración.
