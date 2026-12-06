# LumaCube

LumaCube es un complemento de vídeo para Kodi basado en [Alfa](https://github.com/alfa-addon/addon), commit `7f38b2b08128faa7e2216fd7b67e4cdeef364812`. Esta versión derivada conserva la licencia GPL-3.0, los avisos y la autoría correspondientes. El complemento mantiene el identificador `plugin.video.lumacube`: puede convivir con `plugin.video.alfa` y usa el perfil de LumaCube, no el de Alfa. El código de la versión anterior de LumaCube se ha guardado en `legacy-lumacube/` bajo su licencia original.

## Estado de la versión 0.6.0

Versión experimental, sin probar en Kodi o Fire TV. Incluye los canales de Alfa, un menú simplificado y una búsqueda global con límites de espera configurables. La búsqueda conserva los resultados que han terminado dentro del plazo; Kodi puede mostrarlos solo al terminar la carpeta. La cancelación deja de esperar, pero los hilos que no cooperen pueden seguir activos y no hay garantía de que Kodi cierre inmediatamente el intérprete. La interfaz de películas y series usa TMDB; la sección anime abre canales.

Todavía **no filtra exclusivamente enlaces Debrid**, no integra el catálogo de enlaces de Palantir y no ha sido validada con proveedores ni cuentas reales. Las cuentas, favoritos, ajustes e historial del LumaCube anterior no se han migrado ni probado con esta versión. Los canales y dependencias externos pueden cambiar o fallar. Utiliza únicamente contenidos a los que tengas derecho de acceso.

## Dependencias e instalación

El repositorio Kodi existente es `https://dcormar.github.io/lumacube/`, donde se distribuye esta versión experimental. Se requiere Kodi 19 o posterior. El paquete deriva de Alfa y declara dependencias adicionales; puede ser necesario tener instalado el repositorio de Alfa para resolverlas. La instalación y actualización desde el repositorio de LumaCube aún no se han verificado en Kodi. La actualización reemplazaría el LumaCube anterior, pero no el complemento Alfa.

## TMDB

La versión pública no incluye la clave de `config.local.json`; el addon permite introducir una clave v3 en sus ajustes de metadatos. El ajuste guardado en Kodi tiene prioridad. Para uso privado puede generarse un ZIP con `python3 scripts/build.py --config config.local.json`; quien tenga ese ZIP puede extraer la clave y no debe publicarse. El código derivado incluye otras credenciales públicas y referencias de terceros heredadas de Alfa, pendientes de auditoría antes de publicar. TMDB proporciona metadatos, no licencias de reproducción.

## Desarrollo y pruebas

```sh
python3 scripts/build_repository.py
python3 -m unittest discover -s tests -v
python3 benchmarks/alfa_search.py
python3 scripts/build.py --config config.local.json
```

La última orden crea un ZIP privado. No se han ejecutado pruebas de reproducción reales; los benchmarks son sintéticos. Consulte `ARCHITECTURE.md`, `ROADMAP.md` y `PROGRESS.md`.
