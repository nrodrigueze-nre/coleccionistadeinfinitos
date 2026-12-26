#!/usr/bin/env python3
"""Genera widget-data.json, el archivo que lee el widget de iPhone.
Correr después de build_search.py cada vez que se agregue o cambie una lista:  python3 tools/build_widget.py"""
import json, re, os, sys, hashlib, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_aclamados as B
import build_search as S

clean = lambda s: re.sub(r'\s+', ' ', html.unescape(str(s))).strip()

def short(t):
    if len(t) <= 38: return t
    for sep in (' — ', ' · ', ': '):
        if sep in t and len(t.split(sep)[0]) >= 8: return t.split(sep)[0]
    t = re.sub(r' (de Todos los Tiempos|of All Time|\(Rolling Stone\))$', '', t)
    return t

def main():
    meta, lists = S.lists_meta(), []
    for f, title, _src, kind, _count, _d in meta:
        p = os.path.join(B.ROOT, f)
        if kind == 'cronologia' or not os.path.exists(p): continue
        res = B.read_list(p)
        if not res or not res[1]: print('sin datos:', f); continue
        t, n = clean(title), int(re.sub(r'\D', '', str(_count)) or len(res[1]))
        lists.append({'f': f, 't': t, 's': short(t), 'y': 'a' if res[0] == 'albumes' else 'c', 'n': n,
                      'top': [[clean(r[1]), clean(r[0])] for r in res[1][:5]]})
    lists.sort(key=lambda x: hashlib.md5(x['f'].encode()).hexdigest())   # orden mezclado pero estable
    by = {x['f']: x for x in lists}
    idx = open(os.path.join(B.ROOT, 'index.html'), encoding='utf-8').read()
    last = re.findall(r'"([^"]+)"', re.search(r'var LAST5 = \[(.*?)\];', idx, re.S).group(1))
    items = len(json.load(open(os.path.join(B.ROOT, 'search-index.json'), encoding='utf-8'))['i'])
    out = {'songs': sum(x['y'] == 'c' for x in lists), 'albums': sum(x['y'] == 'a' for x in lists), 'total': len(meta), 'items': items,
           'new': [{k: by[f][k] for k in ('f', 't', 's', 'y', 'n')} for f in last if f in by], 'lists': lists}
    path = os.path.join(B.ROOT, 'widget-data.json')
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('widget-data.json:', len(lists), 'listas,', items, 'ítems,', os.path.getsize(path), 'bytes')

if __name__ == '__main__':
    main()
