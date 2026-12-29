#!/usr/bin/env python3
"""Recalcula los "Más aclamados" (artistas, álbumes, canciones) leyendo los
arreglos SONGS/ALBUMS de todas las páginas de listas y reescribe las tres
líneas topArtists/topAlbums/topSongs de index.html.

Uso:  python3 tools/build_aclamados.py          (escribe index.html)
      python3 tools/build_aclamados.py --dry    (solo muestra el resultado)
Regla: cada lista cuenta UNA vez por artista / álbum / canción.
"""
import re, glob, json, sys, os, unicodedata, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOP_N = 10
SKIP_FILES = {'index.html', 'Index.html'}
# páginas cuyo render no permite detectar la columna del artista (índice dentro de la fila)
ARTIST_COL_OVERRIDE = {'rolling-stone-100-best-albums-2024.html': 2}
BILLBOARD_ANUAL = re.compile(r'billboard-(top|dance-club)-\d{4}\.html$')   # sección Billboard: suma aquí, pero no es una lista del total
NOT_ARTISTS = {'variousartists', 'varios', 'soundtrack', 'variosartistas', 'artistasvarios', 'originalcast', 'castrecording', 'originalsoundtrack'}

def strip_accents(s):
    return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()

def norm(s):
    s = strip_accents(s).lower()
    s = re.sub(r'\(.*?\)|\[.*?\]', '', s)
    s = re.sub(r'^the ', '', s.strip())
    return re.sub(r'[^a-z0-9]+', '', s)

def primary_artist(a):
    # "X feat. Y", "X featuring Y", "X ft. Y" -> X
    return re.split(r'\s+(?:feat\.?|featuring|ft\.?)\s+', a, flags=re.I)[0].strip()

def js_str(tok):
    q = tok[0]
    body = tok[1:-1]
    return re.sub(r'\\(.)', r'\1', body)

STR = r'''("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')'''

def artist_index(h):
    """0-based índice (1 ó 2) de la columna artista, leyendo el render de la fila."""
    m = re.search(r'dataset\.artist\s*=\s*encodeURIComponent\(\s*([\w\[\]]+)', h)
    if not m:
        m = re.search(r'data-artist=\\?"\\?"\s*\+\s*encodeURIComponent\(\s*([\w\[\]]+)', h)
    if not m:
        m = re.search(r'data-artist=\\?"[^+]*\+\s*encodeURIComponent\(\s*([\w\[\]]+)', h)
    if not m:
        return None
    expr = m.group(1)
    mi = re.fullmatch(r'\w+\[(\d)\]', expr)
    if mi:
        return int(mi.group(1))
    a = re.search(r'\b' + re.escape(expr) + r'\s*=\s*\w+\[(\d)\]', h)
    return int(a.group(1)) if a else None

TYPE_OVERRIDE = {'putumayo-world-music-coleccion.html': 'albumes',
                 'rolling-stone-10-best-latin-2015.html': 'albumes', 'rolling-stone-10-best-latin-2016.html': 'albumes',
                 'rolling-stone-10-best-latin-2017.html': 'albumes', 'rolling-stone-10-best-latin-2018.html': 'albumes'}
ARTIST_COL_OVERRIDE.update({'apple-music-10-years-top-500.html': 2,
                            'acroarte-100-albumes-esenciales-dominicana.html': 2})

def read_html_rows(h):
    """Páginas antiguas con las filas escritas a mano en el HTML (.track-row)."""
    rows = []
    for r in re.finditer(r'class="track-name">(.*?)</div>\s*<div class="track-artist">(.*?)</div>\s*</div>\s*<div class="track-year">(\d{4})?', h, re.S):
        import html as _h
        rows.append((_h.unescape(r.group(2)).strip(), _h.unescape(r.group(1)).strip(), int(r.group(3)) if r.group(3) else None))
    return rows

# ── Artistas acreditados (colaboraciones) ─────────────────────────────────────
# "Zayn & Taylor Swift" cuenta para Zayn y para Taylor Swift.  Reglas:
#  · marcadores explícitos (feat., ft., with, vs.) separan siempre: primer artista + invitados;
#    los invitados se parten también por & , and.
#  · separadores ambiguos (& , / + and x) separan solo si al menos una parte aparece como artista único
#    en alguna lista ("y" exige que todas lo sean);
#  · nunca se parten bandas del tipo "X and the Y" / "X & His Y" ni las de NEVER_SPLIT.
SEP_STRONG = re.compile(r'\s+(?:feat\.?|featuring|ft\.?|with|vs\.?|pres\.?|presents)\s+', re.I)
SEP_WEAK = re.compile(r'\s*(?:,|;|/|&|\band\b)\s*|\s+[xX]\s+', re.I)
SEP_Y = re.compile(r'\s+y\s+')
BANDISH = re.compile(r'^(?:the|his|her|its|su|sus|los|las|el|la)\b', re.I)
NEVER_SPLIT = {'earthwindandfire', 'crosbystillsandnash', 'crosbystillsnashandyoung', 'hallandoates', 'simonandgarfunkel',
               'hectorytito','angelykhriz','zionylennox','rodrigoygabriela','hanselyraul','juanyjunior','ivanylucia','soniayselena','juanluisguerray440','alaskaydinarama','yahritzaysuesencia','toroymoi','johnnyyjustoypapo','teganandsara', 'zionandlennox', 'wisinandyandel', 'wisinyandel', 'danshay', 'mars', 'mandsprestheigirlnextdoor'}
_SEP_ANY = re.compile(r'\s+(?:feat\.?|featuring|ft\.?|with|vs\.?)\s+|,|;|/|&|\band\b|\s+[xX]\s+|\s+y\s+', re.I)

# Dúos/grupos que se acreditan como una unidad (también existen sus miembros por separado como artistas)
DUOS = [('Zion & Lennox', r'Zion', r'Lennox'), ('Wisin & Yandel', r'Wisin', r'Yandel'), ('Héctor y Tito', r'H[eé]ctor', r'Tito'),
        ('Angel y Khriz', r'[AÁ]ngel', r'Khriz'), ('Alexis & Fido', r'Alexis', r'Fido'), ('Chino & Nacho', r'Chino', r'Nacho'),
        ('Dimitri Vegas & Like Mike', r'Dimitri Vegas', r'Like Mike'), ('Hansel y Raul', r'Hansel', r'Ra[uú]l'),
        ('Rodrigo y Gabriela', r'Rodrigo', r'Gabriela'), ('Iván y Lucía', r'Iv[aá]n', r'Luc[ií]a'), ('Sonia y Selena', r'Sonia', r'Selena'),
        ('Andy y Lucas', r'Andy', r'Lucas'), ('Cali & El Dandee', r'Cali', r'El Dandee'), ('Juan y Junior', r'Juan', r'Junior'),
        ('Tegan and Sara', r'Tegan', r'Sara'), ('Simon & Garfunkel', r'Simon', r'Garfunkel'), ('Hall & Oates', r'Hall', r'Oates'), ('Jowell & Randy', r'Jowell', r'Randy'), ('K-Ci & JoJo', r'K-Ci', r'JoJo'), ('Lisa Lisa & The Cult Jam', r'Lisa Lisa', r'(?:The\s+)?Cult Jam')]
GROUPS = [('Hall & Oates', r'Daryl Hall\s*(?:&|and)\s*John Oates'), ('Love/Hate', r'Love\s*/\s*Hate'), ('Man/Woman/Chainsaw', r'Man\s*/\s*Woman\s*/\s*Chainsaw'), ('AC/DC', r'AC\s*/\s*DC'), ('Earth, Wind & Fire', r'Earth,?\s*Wind\s*(?:&|and)\s*Fire'),
          ('Crosby, Stills, Nash & Young', r'Crosby,?\s*Stills,?\s*Nash\s*(?:(?:&|and)\s*Young)?'), ('Emerson, Lake & Palmer', r'Emerson,?\s*Lake\s*(?:&|and)\s*Palmer'),
          ('Peter, Paul and Mary', r'Peter,?\s*Paul\s*(?:&|and)\s*Mary'), ('Blood, Sweat & Tears', r'Blood,?\s*Sweat\s*(?:&|and)\s*Tears')]
DUO_RE = [(n, re.compile(r'(?<![\w])' + g + r'(?![\w])', re.I)) for n, g in GROUPS] + [(n, re.compile(r'(?<![\w])' + a + r'\s*(?:&|\by\b|\band\b)\s*' + b + r'(?![\w])', re.I)) for n, a, b in DUOS]

def known_artists(all_artist_strings):
    """Conjunto (normalizado) de nombres que aparecen como artista único (sin separadores) en alguna lista."""
    return {norm(a) for a in all_artist_strings if a and not _SEP_ANY.search(a)}

def _ysplit(part, known):
    part = part.strip()
    part = re.sub(r'\s+y\s+m[aá]s$', '', part, flags=re.I)
    if norm(part) in NEVER_SPLIT: return [part]
    sub = [x.strip() for x in SEP_Y.split(part) if x.strip()]
    if len(sub) > 1 and not any(BANDISH.match(x) for x in sub[1:]) and not any(len(norm(x)) <= 1 for x in sub) and any(norm(x) in known for x in sub):
        return sub
    return [part]

def _weak(part, known):
    part = part.strip()
    if norm(part) in NEVER_SPLIT: return [part]
    sub = [x.strip() for x in SEP_WEAK.split(part) if x.strip()]
    if len(sub) > 1:
        if any(len(norm(x)) <= 1 for x in sub) or (',' not in part and ';' not in part and any(BANDISH.match(x) for x in sub[1:])): return _ysplit(part, known)
        if any(norm(x) in known for x in sub):
            return [z for x in sub for z in _ysplit(x, known)]
        return [part]
    return _ysplit(part, known)

# Cortes manuales (clave = texto original normalizado) y alias manuales de nombres
SPLIT_OVERRIDE = {
    'gentedezonadescemerbuenomaykelosorboandelfunkyyotuelromero': ['Gente de Zona', 'Descemer Bueno', 'Maykel Osorbo', 'El Funky', 'Yotuel Romero'],
    'yotuelromerodescemerbuenomaykelosorboelfunkyandgentedezona': ['Yotuel Romero', 'Descemer Bueno', 'Maykel Osorbo', 'El Funky', 'Gente de Zona'],
    'enriqueiglesiasfeatdescemerbuenoygentedezona': ['Enrique Iglesias', 'Descemer Bueno', 'Gente de Zona'],
}
_RAW_OVR = [
    ('Moliy and Silent Addy', ['Moliy', 'Silent Addy']),
    ('Moliy and Silent Addy feat. Shenseea and Skillibeng', ['Moliy', 'Silent Addy', 'Shenseea', 'Skillibeng']),
    ('Casper Magico, Nio Garcia, Darell feat. Nicky Jam, Bad Bunny & Ozuna', ['Casper Mágico', 'Nio García', 'Darell', 'Nicky Jam', 'Bad Bunny', 'Ozuna']),
    ('Casper Mágico, Nio García, Darell, Nicky Jam, Bad Bunny & Ozuna', ['Casper Mágico', 'Nio García', 'Darell', 'Nicky Jam', 'Bad Bunny', 'Ozuna']),
    ('Ozuna, Casper Magico, Nio Garcia, Darell, Nicky Jam & Bad Bunny', ['Ozuna', 'Casper Mágico', 'Nio García', 'Darell', 'Nicky Jam', 'Bad Bunny']),
]
_RAW_OVR += [('Solardo & Paul Woolford feat. Pamela Fernandez', ['Solardo', 'Paul Woolford', 'Pamela Fernandez']), ('Solardo & Paul Woolford', ['Solardo', 'Paul Woolford'])]
_RAW_OVR += [('Steve Angello and Laidback Luke feat. Robin S.', ['Steve Angello', 'Laidback Luke', 'Robin S.'])]
_RAW_OVR += [('Anuel AA feat. Farruko, Wisin, Zion, Lennox & Daddy Yankee', ['Anuel AA', 'Farruko', 'Wisin', 'Zion & Lennox', 'Daddy Yankee'])]
_RAW_OVR += [('Milly, Jocelyn y Los Vecinos', ['Milly', 'Jocelyn', 'Los Vecinos'])]
_RAW_OVR += [(a, ['Billy Bond', 'La Pesada del Rock and Roll']) for a in ('Billy Bond y La Pesada del Rock and Roll','Billy Bond; La Pesada','Billy Bond y La Pesada','Billy Bond & La Pesada del Rock and Roll')]
_RAW_OVR += [(a, ['Rosalía', 'J Balvin', 'El Guincho']) for a in ('Rosalia and J Balvin feat. El Guincho','Rosalía and J Balvin feat. El Guincho','Rosalía feat. J Balvin & El Guincho','Rosalía & J Balvin feat. El Guincho','Rosalia, J Balvin & El Guincho')]
_RAW_OVR += [('Animals, The', ['The Animals']), ('Purple Disco Machine, Moss Kena, The Knocks', ['Purple Disco Machine', 'Moss Kena', 'The Knocks'])]
SPLIT_OVERRIDE.update({norm(k): v for k, v in _RAW_OVR})
import json as _json
try:
    _DEC = _json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'decisiones_artistas.json')))
    for _a, _p in _DEC['sep'].items(): SPLIT_OVERRIDE.setdefault(norm(_a), _p)
    NEVER_SPLIT.update(norm(_a) for _a in _DEC['no'])
except Exception as _e:
    print('decisiones_artistas.json:', _e)
ALIASES = [('Charles Wright & The Watts 103rd Street Rhythm Band', ['Charles Wright & The 103rd Street Watts Rhythm Band','Charles Wright & The Watts 103rd St Rhythm Band','Charles Wright & The Watts 103rd Street Rhythm Band','Charles Wright and The Watts 103rd Street Rhythm Band']), ('Gente de Zona', ["Gente D'Zona", 'Gente De Zona', 'Gente de Zona']), ('Tyler, the Creator', ['Tyler, the Creator', 'Tyler, The Creator', 'Tyler the Creator', 'Tyler The Creator'])]

PAREN_CREDIT = re.compile(r'\s*[\(\[]\s*((?:feat\.?|featuring|ft\.?|with|vs\.?|pres\.?|presents?)\s+.*?)[\)\]]', re.I)

def credited_raw(artist, known):
    """Lista de artistas acreditados (únicos, en orden) para un campo de artista."""
    artist = PAREN_CREDIT.sub(lambda m: ' ' + m.group(1), (artist or '').strip()).strip()
    ov = SPLIT_OVERRIDE.get(norm(artist))
    if ov: return list(ov)
    holders = {}
    for n, rx in DUO_RE:
        if rx.search(artist):
            tok = 'DUO%dX' % len(holders)
            holders[tok] = n
            artist = rx.sub(tok, artist)
    if holders:
        res0 = credited_raw(artist, known)
        return [holders.get(x, x) for x in res0]
    if not artist: return []
    parts = SEP_STRONG.split(artist)
    out = []
    for i, part in enumerate(parts):
        part = part.strip()
        if not part: continue
        if i == 0: out += _weak(part, known)
        else:
            sub = [x.strip() for x in SEP_WEAK.split(part) if x.strip()] if norm(part) not in NEVER_SPLIT else [part]
            sub = sub if len(sub) > 1 and (',' in part or ';' in part or not any(BANDISH.match(x) for x in sub[1:])) else [part]
            out += [z for x in sub for z in _ysplit(x, known)]
    seen, res = set(), []
    for x in out:
        k = norm(x)
        if k and k not in seen:
            seen.add(k); res.append(x)
    return res

CANON = {}
def _ckey(x):
    x = re.sub(r'^(.*),\s*the$', r'the \1', x.strip(), flags=re.I)
    x = unicodedata.normalize('NFD', x.replace('&', ' and ')).encode('ascii', 'ignore').decode().lower()
    toks = ['and' if t == 'y' else t for t in re.split(r'[^a-z0-9]+', x) if t and t != 'the']
    return ''.join(toks)

def build_canon(all_artist_strings, known):
    """Unifica variantes de escritura de un mismo artista (&/and, The, espacios, errores de 1 letra en nombres largos)."""
    import difflib
    freq = collections.Counter()
    for a in all_artist_strings:
        for c in credited_raw(a, known):
            if norm(c): freq[c] += 1
    groups = collections.defaultdict(list)
    for name in freq: groups[_ckey(name)].append(name)
    keys = sorted(groups, key=len)
    parent = {k: k for k in keys}
    def find(k):
        while parent[k] != k: parent[k] = parent[parent[k]]; k = parent[k]
        return k
    for i, a in enumerate(keys):
        if len(a) < 16: continue
        for b in keys[i+1:]:
            if abs(len(a) - len(b)) > 2 or a[:5] != b[:5]: continue
            if difflib.SequenceMatcher(None, a, b).ratio() >= 0.94: parent[find(b)] = find(a)
    clusters = collections.defaultdict(list)
    for k in keys: clusters[find(k)] += groups[k]
    CANON.clear()
    for names in clusters.values():
        best = max(names, key=lambda n: (freq[n], n.count(' and ') + n.count('&') == 0, -len(n)))
        for n in names: CANON[n] = best
    for canon, variants in ALIASES:
        for v in variants: CANON[v] = canon

def credited(artist, known):
    res = credited_raw(artist, known)
    seen, out = set(), []
    for x in res:
        c = CANON.get(x, x); k = norm(c)
        if k and k not in seen: seen.add(k); out.append(c)
    return out

def dedupe(rows):
    seen, out = set(), []
    for r in rows:
        k = (norm(r[0]), norm(r[1]))
        if k in seen: continue
        seen.add(k); out.append(r)
    return out

def read_list(path):
    h = open(path, encoding='utf-8').read()
    name = os.path.basename(path)
    t = re.search(r'LIST_TYPE\s*=\s*["\'](\w+)', h)
    m = re.search(r'\b(?:var|const|let)\s+(SONGS|ALBUMS|songs|albums)\s*=\s*\[(.*?)\n?\]\s*;', h, re.S)
    if m and not re.search(r'\[\s*\d+\s*,\s*' + STR + r'\s*,\s*' + STR, m.group(2)):
        m = None
    if not m:
        rows = read_html_rows(h)
        if len(rows) < 5:
            return None
        typ = t.group(1) if t else ('albumes' if re.search(r'album', name) else 'canciones')
        return TYPE_OVERRIDE.get(name, typ), dedupe(rows)
    var = m.group(1)
    typ = t.group(1) if t else ('albumes' if var.lower() == 'albums' else 'canciones')
    typ = TYPE_OVERRIDE.get(name, typ)
    ai = ARTIST_COL_OVERRIDE.get(name) or artist_index(h)
    if ai not in (1, 2):
        ai = 1 if var == 'ALBUMS' else 2   # convención por defecto
    ti = 3 - ai
    rows = []
    for r in re.finditer(r'\[\s*\d+\s*,\s*' + STR + r'\s*,\s*' + STR + r'(?:\s*,\s*(\d{4}))?', m.group(2)):
        cols = {1: js_str(r.group(1)), 2: js_str(r.group(2))}
        rows.append((cols[ai], cols[ti], int(r.group(3)) if r.group(3) else None))
    return typ, dedupe(rows)

def main():
    dry = '--dry' in sys.argv
    art, alb, sng = (collections.defaultdict(set) for _ in range(3))
    disp = {}
    variants = collections.defaultdict(collections.Counter)
    counted, skipped = [], []
    loaded = []
    for f in sorted(glob.glob(os.path.join(ROOT, '*.html'))):
        name = os.path.basename(f)
        if name in SKIP_FILES:
            continue
        res = read_list(f)
        if not res or not res[1]:
            skipped.append(name); continue
        loaded.append((name, res[0], res[1]))
    known = known_artists([r[0] for _n, _t, rows in loaded for r in rows])
    build_canon([r[0] for _n, _t, rows in loaded for r in rows], known)
    for name, typ, rows in loaded:
        counted.append(name)
        for artist, title, _year in rows:
            cr = [c for c in credited(artist, known) if norm(c) and norm(c) not in NOT_ARTISTS]
            if not cr:
                continue
            for c in cr:                      # cada artista acreditado suma una vez por lista
                kc = norm(c)
                art[kc].add(name); variants[('a', kc)][c] += 1
            artist = cr[0]                     # la canción/álbum se identifica con el artista principal
            ka = norm(artist)
            kt = (ka, norm(title))
            (alb if typ == 'albumes' else sng)[kt].add(name)
            variants[('t', kt)][(title, artist)] += 1
    for k, c in variants.items():
        # variante más frecuente; en empate, la que conserva acentos/mayúsculas originales
        disp[k] = sorted(c.items(), key=lambda x: (str(x[0]) == strip_accents(str(x[0])), -x[1], str(x[0])))[0][0]
    def rank(d):
        return sorted(d.items(), key=lambda x: (-len(x[1]), str(x[0])))[:TOP_N]
    def cuenta(v):   # total, y cuántas son conteos anuales de Billboard
        b = sum(1 for f in v if BILLBOARD_ANUAL.match(f))
        return f"{len(v)} listas" + (f" ({b} de Billboard)" if b else "")
    top_art = [{"name": disp[('a', k)], "sub": cuenta(v)} for k, v in rank(art)]
    def tracks(d):
        out = []
        for k, v in rank(d):
            title, artist = disp[('t', k)]
            out.append({"name": title, "artist": artist, "sub": f"{artist} \u00b7 {cuenta(v)}"})
        return out
    lines = {
        'topArtists': top_art,
        'topAlbums': tracks(alb),
        'topSongs': tracks(sng),
    }
    print('omitidas:', ', '.join(skipped))
    print(f"listas leídas: {len(counted)} · omitidas (sin arreglo SONGS/ALBUMS): {len(skipped)}")
    for k, v in lines.items():
        print(k, [(x['name'], x['sub']) for x in v[:5]])
    if dry:
        return
    p = os.path.join(ROOT, 'index.html')
    h = open(p, encoding='utf-8').read()
    for k, v in lines.items():
        new = 'var %s=%s;' % (k, json.dumps(v, ensure_ascii=True, separators=(',', ':')))
        h, n = re.subn(r'var ' + k + r'=\[.*?\];', lambda _m: new, h, count=1, flags=re.S)
        if n != 1:
            sys.exit('No encontré var %s en index.html' % k)
    open(p, 'w', encoding='utf-8').write(h)
    print('index.html actualizado')

if __name__ == '__main__':
    main()
