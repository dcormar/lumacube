"""Curated catalog navigation. IDs and filters are independent of Kodi UI."""

CATEGORIES = {
    'movies': {'label': 'Películas', 'kind': 'movie', 'path': 'movie/popular', 'params': {}},
    'series': {'label': 'Series', 'kind': 'tv', 'path': 'tv/popular', 'params': {}},
    'cartoons': {'label': 'Dibujos y animación', 'kind': 'tv', 'path': 'discover/tv', 'params': {'with_genres':'16', 'sort_by':'popularity.desc'}},
    'anime': {'label': 'Anime', 'kind': 'tv', 'path': 'discover/tv', 'params': {'with_genres':'16', 'with_origin_country':'JP', 'sort_by':'popularity.desc'}},
}

def category(id_):
    if id_ not in CATEGORIES: raise ValueError('Categoría desconocida')
    return CATEGORIES[id_]

def parameters(id_, page):
    item = category(id_)
    return dict(item['params'], page=max(1, min(500, int(page))))
