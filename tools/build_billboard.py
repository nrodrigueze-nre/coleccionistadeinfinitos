#!/usr/bin/env python3
"""Sección especial Billboard: una página por conteo anual (Top 30/Top 100 y Top 10 Dance Club).

Datos:    tools/billboard-datos.json     {"top-1977": [[puesto, canción, artista, año], ...], "dance-1977": [...]}
Reseñas:  tools/billboard-resenas.json   {"top-1977": {"1": "texto", ...}}
NO se agregan a LISTS: no suman en el total de listas.  build_aclamados.py sí las cuenta (lee todas las páginas).
Para agregar un año: ponerlo en los datos y correr
  python3 tools/build_billboard.py && python3 tools/build_aclamados.py && python3 tools/build_stats.py && \
  python3 tools/build_menu.py && python3 tools/build_search.py && python3 tools/build_widget.py && cp index.html Index.html
"""
import os, re, json, html, collections, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_aclamados as B
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = B.ROOT
BASE = os.path.join(ROOT, 'rolling-stone-100-best-songs-2026.html')   # plantilla: misma cabecera, estilos y scripts
SIN_ORDEN = {'top-1940'}   # el conteo viene por orden de artista, no por posición
esc = html.escape

def load():
    D = json.load(open(os.path.join(HERE, 'billboard-datos.json'), encoding='utf-8'))
    p = os.path.join(HERE, 'billboard-resenas.json')
    return D, (json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {})

def fname(k):
    kind, y = k.split('-')
    return ('billboard-top-%s.html' if kind == 'top' else 'billboard-dance-club-%s.html') % y

def titulo(k, n):
    kind, y = k.split('-')
    return ('Billboard Top %d de %s' if kind == 'top' else 'Billboard Dance Club: Top %d de %s') % (n, y)

def y_lista(xs):
    xs = list(xs); 
    if len(xs) < 2: return ''.join(xs)
    return ', '.join(xs[:-1]) + ' y ' + xs[-1]

def resena(k, L, D, known, sitio):
    kind, y = k.split('-'); n = len(L); q = lambda r: '«%s», de %s' % (r[1], r[2])
    if k in SIN_ORDEN:
        p1 = 'Las %d canciones del conteo de Billboard de %s, el primero de la colección. Aquí van en orden de artista, no de posición.' % (n, y)
    elif kind == 'top':
        p1 = 'El conteo de fin de año de Billboard de %s lo encabeza %s. Le siguen %s y %s.' % (y, q(L[0]), q(L[1]), q(L[2]))
    else:
        p1 = 'Las %d canciones que mandaron en las discotecas en %s según Billboard. Abre %s, seguida de %s y de %s.' % (n, y, q(L[0]), q(L[1]), q(L[2]))
    c = collections.Counter(); nm = {}
    for r in L:
        for a in B.credited(r[2], known):
            c[B.norm(a)] += 1; nm.setdefault(B.norm(a), a)
    top = [(a, v) for a, v in c.most_common() if v >= 2]
    s = []
    if top:
        m = top[0][1]; w = [nm[a] for a, v in top if v == m]
        if len(w) == 1:
            s.append('%s es quien más canciones tiene: %d.' % (w[0], m))
            m2 = [nm[a] for a, v in top if v == top[1][1]] if len(top) > 1 else []
            if 1 <= len(m2) <= 4: s.append('Detrás %s %s, con %d.' % ('está' if len(m2) == 1 else 'están', y_lista(m2), top[1][1]))
        elif len(w) <= 6: s.append('Quienes más canciones tienen son %s, con %d cada uno.' % (y_lista(w), m))
        else: s.append('%d artistas repiten con %d canciones cada uno, entre ellos %s.' % (len(w), m, y_lista(w[:3])))
    prev, sig = '%s-%d' % (kind, int(y) - 1), '%s-%d' % (kind, int(y) + 1)
    key = lambda r: (B.norm(B.primary_artist(r[2])), B.norm(r[1]))
    for o, txt in ((prev, 'ya venían del conteo de %d' % (int(y) - 1)), (sig, 'volvieron a entrar en el de %d' % (int(y) + 1))):
        if o in D:
            ko = {key(r) for r in D[o]}; rep = [r for r in L if key(r) in ko]
            if len(rep) == 1: s.append('«%s» también está en el conteo de %s.' % (rep[0][1], o[-4:]))
            elif rep: s.append('%d canciones %s, como «%s».' % (len(rep), txt, rep[0][1]))
    enl = [r for r in L if key(r) in sitio]
    if len(enl) > 1: s.append('%d de estas canciones aparecen además en otras listas de la página.' % len(enl))
    elif enl: s.append('«%s» aparece además en otras listas de la página.' % enl[0][1])
    return p1, ' '.join(s)

def feat_html(k, L, rev):
    it = []
    for r in L:
        t = rev.get(str(r[0]))
        if not t: continue
        it.append('''  <div class="feat-item">
    <div class="feat-pos">%d</div>
    <img class="feat-cover" id="fc-%d" src="" alt="%s">
    <div class="feat-info">
      <div class="feat-title">%s</div>
      <div class="feat-artist">%s</div>
      <div class="feat-meta"><span class="feat-pill">%s</span></div>
      <p class="feat-rev">%s</p>
    </div>
  </div>''' % (r[0], r[0], esc(r[1]), esc(r[1]), esc(r[2]), k[-4:], esc(t, quote=False)))
    if not it: return ''
    return '<section class="feat-section">\n  <div class="sec-label" style="margin-bottom:1rem">%d reseñas destacadas</div>\n\n%s\n</section>\n\n' % (len(it), '\n\n'.join(it))

NAV_CSS = '''<style>.bb-nav{display:flex;gap:10px;flex-wrap:wrap;padding:14px 48px;border-bottom:1px solid #262040;background:#100c1c}
.bb-nav a{flex:0 1 auto;font-size:13px;font-weight:600;color:#2ff0d8;border:1px solid #262040;border-radius:99px;padding:9px 16px;text-decoration:none}
.bb-nav a:hover{border-color:#2ff0d8}
.track-name{white-space:normal!important}
@media(max-width:640px){.bb-nav{padding:12px 18px}.bb-nav a{padding:10px 14px}}</style>
'''

def main():
    D, REV = load()
    base = open(BASE, encoding='utf-8').read()
    # artistas conocidos en todo el sitio, para separar colaboraciones igual que en los más aclamados
    import glob
    loaded = [(os.path.basename(f), B.read_list(f)) for f in glob.glob(os.path.join(ROOT, '*.html')) if os.path.basename(f) not in B.SKIP_FILES and not B.BILLBOARD_ANUAL.match(os.path.basename(f))]
    allart = [r[0] for _n, x in loaded if x and x[1] for r in x[1]] + [r[2] for L in D.values() for r in L]
    known = B.known_artists(allart); B.build_canon(allart, known)
    sitio = {(B.norm(B.primary_artist(r[0])), B.norm(r[1])) for _n, x in loaded if x and x[1] and x[0] == 'canciones' for r in x[1]}
    i_head = base.index('<header class="page-header">'); i_song = base.index('<script>var BAKED_DATA'); i_type = base.index('var LIST_TYPE=')
    pre = base[:i_head]; post = base[i_type:]
    fetchto = re.search(r'function fetchTO\(.*?\n\}\n', base, re.S).group(0)
    years = {kd: sorted(int(k[-4:]) for k in D if k.startswith(kd)) for kd in ('top', 'dance')}
    hub = {'top': [], 'dance': []}
    for k, L in D.items():
        kind, y = k.split('-'); y = int(y); n = len(L); t = titulo(k, n)
        p1, p2 = resena(k, L, D, known, sitio)
        h = re.sub(r'<title>.*?</title>', '<title>%s</title>' % esc(t), pre, count=1)
        h = h.replace('</head>', NAV_CSS + '</head>', 1)
        h = h.replace('<a class="si-back" href="index.html">&larr; Volver al Coleccionista de Infinitos</a>', '<a class="si-back" href="index.html#billboard">&larr; Volver a Billboard</a>')
        nav = []
        if y - 1 in years[kind]: nav.append('<a href="%s">&larr; %d</a>' % (fname('%s-%d' % (kind, y - 1)), y - 1))
        if y + 1 in years[kind]: nav.append('<a href="%s">%d &rarr;</a>' % (fname('%s-%d' % (kind, y + 1)), y + 1))
        ot = 'dance' if kind == 'top' else 'top'
        if y in years[ot]: nav.append('<a href="%s">%s de %d</a>' % (fname('%s-%d' % (ot, y)), 'Dance Club' if ot == 'dance' else 'Top %d' % len(D['%s-%d' % (ot, y)]), y))
        nav = '<nav class="bb-nav">' + ''.join(nav) + '</nav>\n\n'
        arts = []
        for r in L:
            if r[2] not in arts: arts.append(r[2])
        src = 'BILLBOARD' if kind == 'top' else 'BILLBOARD · DANCE CLUB'
        body = '''<header class="page-header">
  <div class="source-row">
    <span class="badge">%s</span>
    <span class="badge-year">%d</span>
  </div>
  <span class="page-title">%s</span>
  <p class="page-sub">%s y más · %d canciones</p>
</header>

%s<section class="hero">
  <div class="cover-wrap">
    <img id="hero-cover" class="cover-img" src="" alt="%s – %s">
    <p class="cover-cap">BILLBOARD · %d</p>
  </div>
  <div class="hero-text">
    <div class="sec-label">Reseña de la lista</div>
    <p class="rtext">%s</p>
%s    <p class="rtext">La columna de scrobbles muestra tus reproducciones de Last.fm por canción.</p>
  </div>
</section>

''' % (src, y, esc(t).upper(), esc(', '.join(arts[:4])), n, nav, esc(L[0][1]), esc(L[0][2]), y, esc(p1, quote=False), '    <p class="rtext">%s</p>\n' % esc(p2, quote=False) if p2 else '')
        rev = REV.get(k, {})
        f = feat_html(k, L, rev)
        tracks = '''<section class="track-section">
  <div class="sec-label" style="padding-top:1.5rem">Las %d canciones</div>
''' % n + base[base.index('  <div class="track-header">'):base.index('<footer class="page-footer">')]
        foot = '''<footer class="page-footer">
  <span class="foot-left">%s · %d CANCIONES · %d</span>
  <a href="index.html#billboard" class="foot-link">Ver todos los años de Billboard</a>
</footer>

''' % (src, n, y)
        J = lambda x: json.dumps(x, ensure_ascii=False).replace('</', '<\\/')
        feat = [['fc-%d' % r[0], r[2], r[1]] for r in L if rev.get(str(r[0]))]
        script = '<script>var BAKED_DATA={};\n\n' + fetchto + '\nvar SONGS = ' + J(L) + ';\n\nvar FEAT = ' + J(feat) + ';\n\n'
        tail = re.sub(r'loadArt\(document\.getElementById\("hero-cover"\),.*?\);\n', lambda m: 'loadArt(document.getElementById("hero-cover"), %s, %s);\n' % (J(L[0][2]), J(L[0][1])), post, count=1)
        old = os.path.join(ROOT, fname(k))
        st = ''
        if os.path.exists(old):
            m = re.search(r'<!--STATS3-->.*?<!--/STATS3-->\n?', open(old, encoding='utf-8').read(), re.S); st = m.group(0) if m else ''
        st = st or '<!--STATS3--><!--/STATS3-->\n'
        open(old, 'w', encoding='utf-8').write(h + body + st + f + tracks + foot + script + tail)
        hub[kind].append([y, n, 'Los %d éxitos del año' % n if k in SIN_ORDEN else L[0][1], 'en orden de artista' if k in SIN_ORDEN else L[0][2]])
    p = os.path.join(ROOT, 'index.html'); h = open(p, encoding='utf-8').read()
    for kd in hub: hub[kd].sort()
    line = 'const BILLBOARD=' + json.dumps(hub, ensure_ascii=False, separators=(',', ':')) + ';'
    h, c = re.subn(r'const BILLBOARD=\{.*?\};', lambda m: line, h, count=1, flags=re.S)
    if c != 1: sys.exit('Falta const BILLBOARD en index.html')
    open(p, 'w', encoding='utf-8').write(h)
    print('páginas Billboard:', len(D), '· canciones:', sum(map(len, D.values())), '· con reseñas:', sum(1 for k in D if REV.get(k)))

if __name__ == '__main__':
    main()
