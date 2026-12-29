#!/usr/bin/env python3
"""Genera widget-data.json, el archivo que lee el widget de iPhone.
Correr después de build_search.py cada vez que se agregue o cambie una lista:  python3 tools/build_widget.py"""
import json, re, os, sys, hashlib, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_aclamados as B
import build_search as S
import datetime
import build_facts as F

clean = lambda s: re.sub(r'\s+', ' ', html.unescape(str(s))).strip()

solo = lambda a: re.sub(r'\s*[(\[]?\s*\b(feat|ft|featuring)\b\.?.*$', '', clean(a), flags=re.I) or clean(a)   # artista principal

# Nombres cortos para que quepan en el widget (el sitio conserva el título completo)
CORTO = {
  'colombia-cancion-mas-escuchada-por-ano.html': 'Lo más Oído de Cada Año en Colombia',
  'rolling-stone-esp-200-mejores-canciones-pop-rock-espanol.html': 'Canciones del Pop-Rock Español',
  'shock-50-mejores-canciones-colombianas-2023.html': 'Canciones Colombianas de 2023',
  'rolling-stone-esp-25-discos-rock-psicodelico.html': 'Discos del Rock Psicodélico',
  'las-4-fiestas-navidad-barranquilla.html': 'Las 4 Fiestas',
  'foromusicos-50-mejores-discos-electronica-siglo-xxi.html': 'Electrónica del Siglo XXI',
  'rolling-stone-15-canciones-futbol-espanol.html': 'Canciones Futboleras en Español',
  'rolling-stone-59-hits-pop-espanol-siglo-xxi.html': 'Hits del Pop Español del Siglo XXI',
  'rolling-stone-50-reggaeton-1990-2019.html': 'Canciones Icónicas del Reggaetón',
  'acroarte-100-albumes-esenciales-dominicana.html': 'Álbumes Esenciales Dominicanos',
  'rolling-stone-arg-300-canciones-rock-argentino-siglo-xxi.html': 'Rock Argentino del Siglo XXI',
  'rolling-stone-20-grandes-discos-salsa.html': 'Grandes Discos de la Salsa',
  'nelson-rodriguez-500-mejores-canciones-salsa.html': 'Mejores Canciones de Salsa',
  'rolling-stone-esp-20-albumes-espanoles-voz-mujer.html': 'Álbumes Españoles en Voz de Mujer',
  'rolling-stone-col-50-grandes-albumes-siglo-xxi.html': 'Álbumes Colombianos del Siglo XXI',
  'rolling-stone-56-mejores-discos-iberoamerica-2023.html': 'Discos Iberoamericanos de 2023',
  'canalviva-100-canciones-colombianas.html': 'Canciones Colombianas más Importantes',
  'rolling-stone-esp-20-discos-tributos-covers-iberoamerica.html': 'Tributos y Covers Iberoamericanos',
  'youtube-1000-rock-colombiano.html': 'Canciones del Rock Colombiano',
  'youtube-100-canciones-espanol-90s.html': 'Canciones en Español de los 90s',
  'youtube-100-canciones-espanol-80s.html': 'Canciones en Español de los 80s',
  'rolling-stone-best-spanish-albums-2021.html': 'Best Spanish-Language Albums of 2021',
  'rolling-stone-50-best-latin-albums-2025.html': 'Best Latin Albums of 2025',
  'semana-25-mejores-discos-colombianos-2007.html': 'Mejores Discos Colombianos en 25 Años',
  'rolling-stone-esp-25-discos-rock-progresivo.html': 'Rock Progresivo Británico',
  'libro-666-songs-bang-your-head.html': 'Songs to Make You Bang Your Head',
  'rolling-stone-25-debuts-mujeres-hispanohablantes.html': 'Debuts de Mujeres Hispanohablantes',
  'rolling-stone-esp-50-mejores-discos-rock-espanol.html': 'Mejores Discos del Rock Español',
  'billboard-25-obras-maestras-rock-espanol-2020.html': 'Obras Maestras del Rock en Español',
  'billboard-50-essential-latin-albums.html': 'Most Essential Latin Albums',
  'headphonesty-50-audiophile-albums.html': 'Albums Everyone Should Listen to',
  'digitaldreamdoor-100-edm-2000s-songs.html': 'Electronic Dance Songs of the 2000s',
  'mediamonkey-100-canciones-electropop.html': 'Canciones Icónicas del Electropop',
  'rolling-stone-mtv-100-rock-argentino.html': 'Canciones del Rock Argentino',
}

def short(t):
    for sep in (' — ', ' · ', ': '):
        if len(t) > 38 and sep in t and len(t.split(sep)[0]) >= 8: t = t.split(sep)[0]
    t = re.sub(r' (de Todos los Tiempos|of All Time|\(Rolling Stone\))$', '', t)
    t = re.sub(r' So Far$', '', t)
    c = re.sub(r'^(VH1 · )?(Las |Los |The )?\d+ (?=\w)', '', t)   # el disco ya dice cuántas son
    return c if len(c) >= 20 else t

# Autor o fuente de la lista, como se lee en el widget
FUENTE = {'las4fiestas.com · Andrés Rodríguez': 'Andrés Rodríguez', 'Herencia Latina / Nelson Rodríguez': 'Herencia Latina',
  'Pablito Wilson · Ediciones B': 'Pablito Wilson', 'VivaMusicColombia': 'Viva Music Colombia', 'DigitalDreamDoor': 'Digital Dream Door',
  'Colección Nelson Rodríguez': 'Nelson Rodríguez', 'Coleccion Personal': 'Colección Personal', 'Rolling Stone Argentina + MTV': 'Rolling Stone y MTV'}

def fuente(s):
    s = FUENTE.get(clean(s), clean(s)).replace('Espanol', 'Español').replace('Espana', 'España')
    return re.sub(r'^Libro · (?!Edición)', '', s)

def breve(t):
    return re.sub(r'^(Greatest|Best|Mejores|Grandes) (?!of)', '', t) if len(t) > 28 else t

def corta(o):
    return re.sub(r'^(Rolling Stone|Shock) .*', r'\1', o).replace('Rock and Roll Hall', 'Rock Hall')

def main():
    meta, lists = S.lists_meta(), []
    for f, title, src, kind, _count, _d in meta:
        p = os.path.join(B.ROOT, f)
        if kind == 'cronologia' or not os.path.exists(p): continue
        res = B.read_list(p)
        if not res or not res[1]: print('sin datos:', f); continue
        t, n = clean(title), int(re.sub(r'\D', '', str(_count)) or len(res[1]))
        lists.append({'f': f, 't': t, 's': CORTO.get(f) or short(t), 'o': fuente(src), 'y': 'a' if res[0] == 'albumes' else 'c', 'n': n,
                      'top': [[solo(r[1]), solo(r[0])] for r in res[1][:5]]})
    for x in lists: x['b'], x['h'] = breve(x['s']), corta(x['o'])   # versión del tamaño pequeño
    lists.sort(key=lambda x: hashlib.md5(x['f'].encode()).hexdigest())   # orden mezclado pero estable
    by = {x['f']: x for x in lists}
    idx = open(os.path.join(B.ROOT, 'index.html'), encoding='utf-8').read()
    last = re.findall(r'"([^"]+)"', re.search(r'var LAST5 = \[(.*?)\];', idx, re.S).group(1))
    items = len(json.load(open(os.path.join(B.ROOT, 'search-index.json'), encoding='utf-8'))['i'])
    def acl(var):   # Más aclamados, tal como los calcula build_aclamados.py
        rows = json.loads(re.search(r'var %s=(\[.*?\]);' % var, idx).group(1))[:10]
        return [[solo(r['name']) if var != 'topArtists' else r['name'], r.get('artist', ''), int(re.search(r'(\d+) listas', r['sub']).group(1))] for r in rows]
    # Fun facts: [dato, título, artista, página]; los más largos no caben en el mediano y ese tamaño los salta
    # El widget guarda como mucho 64 KB, así que lleva 120; cada recálculo empieza en otro punto para que roten todos.
    facts = F.FACTS(); k = datetime.date.today().toordinal() * 17 % len(facts); facts = (facts[k:] + facts[:k])[:120]
    out = {'facts': facts, 'acl': [acl('topArtists'), acl('topAlbums'), acl('topSongs')], 'songs': sum(x['y'] == 'c' for x in lists), 'albums': sum(x['y'] == 'a' for x in lists), 'total': len(meta), 'items': items,
           'new': [{k: by[f][k] for k in ('f', 't', 's', 'o', 'y', 'n')} for f in last if f in by], 'lists': lists}
    path = os.path.join(B.ROOT, 'widget-data.json')
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('widget-data.json:', len(lists), 'listas,', items, 'ítems,', os.path.getsize(path), 'bytes')

if __name__ == '__main__':
    main()
