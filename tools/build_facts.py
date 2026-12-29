#!/usr/bin/env python3
"""Fun facts de la página de inicio y del widget.
 · tools/fun-facts.txt: datos escritos a mano, uno por línea: «top-1968 1|texto» (conteo de Billboard, puesto, dato).
   Solo datos ya verificados; el título y el artista salen de billboard-datos.json.
 · tools/fun-facts-listas.txt: datos sacados de las reseñas de las demás listas: «página.html|Título|Artista|texto» (96 letras o menos).
 · Los de la colección se calculan aquí con las listas de hoy.
Escribe fun-facts.js (página) y FACTS() lo usa build_widget.py. Correr con tools/todo.sh."""
import json, re, os, sys, hashlib, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_aclamados as B
T = os.path.dirname(os.path.abspath(__file__))
miles = lambda n: f'{n:,}'.replace(',', '.') if n > 9999 else str(n)

def FACTS():
    d = json.load(open(os.path.join(T, 'billboard-datos.json'), encoding='utf-8')); out = []
    for i, l in enumerate(open(os.path.join(T, 'fun-facts.txt'), encoding='utf-8'), 1):
        if not l.strip(): continue
        m = re.fullmatch(r'(top|dance)-(\d{4}) (\d+)\|(.+)', l.strip()); assert m, f'fun-facts.txt línea {i}: {l}'
        r = next(x for x in d[m[1] + '-' + m[2]] if x[0] == int(m[3]))
        out.append([m[4], re.sub(r' \((?:Remix|Bayside Boys Mix)\)$', '', r[1]), r[2], f"billboard-{'dance-club' if m[1] == 'dance' else 'top'}-{m[2]}.html"])
    for i, l in enumerate(open(os.path.join(T, 'fun-facts-listas.txt'), encoding='utf-8'), 1):
        if not l.strip(): continue
        f, t, a, x = l.strip().split('|'); assert os.path.exists(os.path.join(B.ROOT, f)) and len(x) <= 96, f'fun-facts-listas.txt línea {i} ({len(x)} letras): {l}'
        out.append([x, t, a, f])
    idx = open(os.path.join(B.ROOT, 'index.html'), encoding='utf-8').read()
    top = {v: json.loads(re.search(r'var %s=(\[.*?\]);' % v, idx).group(1))[0] for v in ('topArtists', 'topAlbums', 'topSongs')}
    n = lambda r: re.search(r'(\d+) listas', r['sub']).group(1)
    a, al, s = top['topArtists'], top['topAlbums'], top['topSongs']; C = 'Coleccionista de Infinitos'
    out += [[f"Es el nombre que más se repite en la colección: aparece en {n(a)} listas.", a['name'], C, 'index.html#aclamados'],
            [f"Es el álbum que está en más listas de la colección: {n(al)}.", al['name'], al['artist'], 'index.html#aclamados'],
            [f"Es la canción que está en más listas de la colección: {n(s)}.", s['name'], s['artist'], 'index.html#aclamados']]
    tops = {k: v for k, v in d.items() if k.startswith('top-')}
    known = B.known_artists(r[2] for v in d.values() for r in v)
    years, songs = collections.defaultdict(set), collections.defaultdict(set); art = {}
    for k, v in tops.items():
        for r in v:
            songs[B.norm(r[1]), B.norm(r[2])].add(k[4:]); art[B.norm(r[1]), B.norm(r[2])] = r
    s0 = max(songs, key=lambda x: len(songs[x])); r = art[s0]
    out += [[f"Es la canción que más veces vuelve en los conteos anuales de Billboard: está en {len(songs[s0])} años distintos.", r[1], r[2], f'billboard-top-{max(songs[s0])}.html'],
            [f"De {min(tops)[4:]} a {max(tops)[4:]}, los conteos anuales de esta página suman {miles(sum(map(len, d.values())))} canciones.", 'Billboard, año por año', C, 'index.html#billboard']]
    out.sort(key=lambda x: hashlib.md5((x[0] + x[1]).encode()).hexdigest())   # mezclados, pero estables
    return out

if __name__ == '__main__':
    F = FACTS(); js = 'var FUN_FACTS=' + json.dumps(F, ensure_ascii=False, separators=(',', ':')) + ';\n'
    open(os.path.join(B.ROOT, 'fun-facts.js'), 'w', encoding='utf-8').write(js)
    p = os.path.join(B.ROOT, 'index.html'); h = open(p, encoding='utf-8').read()
    h2 = re.sub(r'fun-facts\.js\?v=\w*', 'fun-facts.js?v=' + hashlib.md5(js.encode()).hexdigest()[:8], h)
    if h2 != h: open(p, 'w', encoding='utf-8').write(h2)
    print('fun facts:', len(F), '· el más largo:', max(len(x[0]) for x in F), 'letras')
