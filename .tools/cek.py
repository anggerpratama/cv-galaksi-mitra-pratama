"""Periksa semua halaman GMP, lalu tulis ulang sitemap.xml.

Jalankan dari mana saja: python .tools/cek.py   (keluar 1 bila ada masalah)
lastmod = hari ini untuk berkas yang belum di-commit, selain itu tanggal commit terakhir.
"""
import datetime, html, json, pathlib, re, subprocess, sys
from urllib.parse import unquote

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = 'https://galaksimitrapratama.com/'
sys.stdout.reconfigure(encoding='utf-8')


def git(*a):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


files = [f for f in sorted(ROOT.rglob('*.html'))
         if f.relative_to(ROOT).parts[0] not in ('website-template-galeri', '.tools', 'workdocs')]
url_of = {f: BASE + f.relative_to(ROOT).as_posix().removesuffix('index.html') for f in files}
masalah, masuk, keluar, judul, baris = [], {u: set() for u in url_of.values()}, {}, {}, []

for f, url in url_of.items():
    s = f.read_text(encoding='utf-8')
    rel = f.relative_to(ROOT).as_posix()
    err = lambda m: masalah.append(f'{rel}: {m}')
    t = [html.unescape(x) for x in re.findall(r'<title>(.*?)</title>', s)]
    d = [html.unescape(x) for x in re.findall(r'<meta name="description" content="([^"]*)"', s)]
    if len(t) != 1 or len(d) != 1:
        err('title/meta harus tepat satu'); continue
    if not 49 <= len(t[0]) <= 60: err(f'title {len(t[0])} karakter')
    if not 140 <= len(d[0]) <= 160: err(f'meta {len(d[0])} karakter')
    for x in (t[0], d[0]):
        if x in judul: err(f'title/meta sama dengan {judul[x]}')
        judul[x] = rel
    if len(re.findall(r'<h1[ >]', s)) != 1: err('H1 harus tepat satu')
    if re.findall(r'rel="canonical" href="([^"]*)"', s) != [url]: err('canonical salah')
    if 'noindex' in s: err('ada noindex')
    if 'TODO-KONFIRMASI' in s or '{{' in s: err('ada TODO/placeholder')
    if s.count("'GTM-PG36WP34'") != 1 or s.count('ns.html?id=GTM-PG36WP34') != 1: err('snippet GTM harus tepat satu')
    for img in re.findall(r'<img\b[^>]*>', s):
        if not re.search(r'alt="[^"]+"', img): err('gambar tanpa alt')
    for a in re.findall(r'<a\b[^>]*wa\.me/[^>]*>', s):
        if 'data-posisi=' not in a: err('tautan WhatsApp tanpa data-posisi')
    for ld in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
        try: json.loads(ld)
        except ValueError as e: err(f'JSON-LD rusak: {e}')
    ids = set(re.findall(r'\bid="([^"]+)"', s))
    keluar[url] = set()
    for h in re.findall(r'(?:href|src)="([^"]+)"', s):
        if re.match(r'https?:|mailto:|tel:|data:|//', h): continue
        path, _, frag = unquote(h).partition('#')
        if not path:
            if frag not in ids: err(f'anchor #{frag} tidak ada')
            continue
        target = (f.parent / path).resolve()
        if target.is_dir(): target /= 'index.html'
        if not target.is_file(): err(f'tautan putus: {h}'); continue
        if frag and f'id="{frag}"' not in target.read_text(encoding='utf-8'): err(f'anchor putus: {h}')
        if target in url_of and target != f:
            keluar[url].add(url_of[target]); masuk[url_of[target]].add(url)
    kotor = git('status', '--porcelain', '--', rel)
    tgl = datetime.date.today().isoformat() if kotor else git('log', '-1', '--format=%cs', '--', rel)
    baris.append((url, tgl, len(t[0]), len(d[0])))

for u in masuk:
    if not masuk[u]: masalah.append(f'{u}: tidak ada tautan masuk')
    if not keluar.get(u): masalah.append(f'{u}: tidak ada tautan keluar')

for u, tgl, a, b in baris:
    print(f'{a:3} {b:4} masuk {len(masuk[u]):2} keluar {len(keluar[u]):2}  {u}')
if masalah:
    print('\nMASALAH:', *masalah, sep='\n- '); sys.exit(1)

baris.sort(key=lambda b: (b[0].count('/'), b[0]))
(ROOT / 'sitemap.xml').write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + ''.join(f'  <url>\n    <loc>{u}</loc>\n    <lastmod>{t}</lastmod>\n  </url>\n' for u, t, *_ in baris)
    + '</urlset>\n', encoding='utf-8', newline='\n')
print(f'\nOK, sitemap.xml ditulis: {len(baris)} URL')
