"""Curated catalog navigation. IDs and filters are independent of Kodi UI."""
from datetime import date

CATEGORIES = {
    'movies': {'label': 'Películas', 'kind': 'movie', 'path': 'movie/popular', 'params': {}},
    'series': {'label': 'Series', 'kind': 'tv', 'path': 'tv/popular', 'params': {}},
    'cartoons': {'label': 'Series de animación', 'kind': 'tv', 'path': 'discover/tv', 'params': {'with_genres':'16', 'sort_by':'popularity.desc'}},
    'anime': {'label': 'Series de anime', 'kind': 'tv', 'path': 'discover/tv', 'params': {'with_genres':'16', 'with_origin_country':'JP', 'sort_by':'popularity.desc'}},
    'cartoon_movies': {'label':'Películas de animación', 'kind':'movie', 'path':'discover/movie', 'params':{'with_genres':'16','sort_by':'popularity.desc'}},
    'anime_movies': {'label':'Películas de anime', 'kind':'movie', 'path':'discover/movie', 'params':{'with_genres':'16','with_origin_country':'JP','sort_by':'popularity.desc'}},
}
GROUPS = {'movies':'Películas','series':'Series','cartoons':'Dibujos y animación','anime':'Anime'}

def category(id_):
    if id_ not in CATEGORIES: raise ValueError('Categoría desconocida')
    return CATEGORIES[id_]

def parameters(id_, page):
    item = category(id_)
    return dict(item['params'], page=max(1, min(500, int(page))))

def catalog_request(id_,page,view='popular'):
    spec=category(id_); params=parameters(id_,page)
    if view == 'popular': return spec['path'],params
    if view not in ('top','new'): raise ValueError('Lista desconocida')
    if view=='top': params.update({'sort_by':'vote_average.desc','vote_count.gte':200})
    else:
        field='primary_release_date' if spec['kind']=='movie' else 'first_air_date'
        params.update({'sort_by':field+'.desc',field+'.lte':date.today().isoformat()})
    return 'discover/'+spec['kind'],params
