#!/usr/bin/env python3
"""Fun facts de la página de inicio y del widget.
 · tools/fun-facts.txt: datos escritos a mano, uno por línea: «top-1968 1|texto» (conteo de Billboard, puesto, dato).
   Solo datos ya verificados; el título y el artista salen de billboard-datos.json.
 · tools/fun-facts-listas.txt: datos sacados de las reseñas de las demás listas: «página.html|Título|Artista|texto» (96 letras o menos).
 Cada dato habla de la canción o del álbum: nada sobre la colección ni sobre la vida del artista.
Escribe fun-facts.js (página) y FACTS() lo usa build_widget.py. Correr con tools/todo.sh."""
import json, re, os, sys, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_aclamados as B
T = os.path.dirname(os.path.abspath(__file__))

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
    out.sort(key=lambda x: hashlib.md5((x[0] + x[1]).encode()).hexdigest())   # mezclados, pero estables
    return out

if __name__ == '__main__':
    F = FACTS(); js = 'var FUN_FACTS=' + json.dumps(F, ensure_ascii=False, separators=(',', ':')) + ';\n'
    open(os.path.join(B.ROOT, 'fun-facts.js'), 'w', encoding='utf-8').write(js)
    p = os.path.join(B.ROOT, 'index.html'); h = open(p, encoding='utf-8').read()
    h2 = re.sub(r'fun-facts\.js\?v=\w*', 'fun-facts.js?v=' + hashlib.md5(js.encode()).hexdigest()[:8], h)
    if h2 != h: open(p, 'w', encoding='utf-8').write(h2)
    print('fun facts:', len(F), '· el más largo:', max(len(x[0]) for x in F), 'letras')
