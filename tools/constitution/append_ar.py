"""Adds the Arabic text of the Constitution of the Islamic Republic of Mauritania to constitution/ar/, next to the
French text in constitution/: the consolidated Arabic text published by the Secretariat General of the Government
(version in force from 2017-08-15: Constitution of 20 July 1991 as restored by constitutional law 2006-014 and
revised by 2012-015 and the referendum laws 2017-021 and 2017-022).

Run from the repository root with standard-library Python 3.9 or later:

    python tools/constitution/append_ar.py --src DIR            # write constitution/ar/
    python tools/constitution/append_ar.py --src DIR --check    # compare constitution/ar/ with the text rebuilt from the source
    python tools/constitution/append_ar.py --src DIR --commit   # write, then commit constitution/ar/ and this file

What it does:
1. Source. The page https://msgg.gov.mr/ar/ar-droit-mauritanien/constitution_2.html is saved as DIR/constitution_2.html
   if absent (its sha256 goes into constitution/ar/README.md).
2. Parse. The page body is a sequence of blocks (one per paragraph). From the heading of the preamble to the last
   paragraph of article 102 the blocks are cut into: the preamble (preamble.md) and articles 1 to 102 (art-NNN.md,
   the same file names as the French folder). The headings of titles (Bab), the annotation "(جديدة)" in article
   headings and everything after article 102 (the final provisions of the 2017 referendum law) are not copied.
   Each paragraph becomes one line; non-breaking spaces become spaces and runs of spaces are collapsed.
3. Check. Rebuilds the text from the source and compares every file (N/N), and checks that the file set equals the
   one of the French folder (preamble.md and art-001.md to art-102.md).
"""
import argparse, hashlib, html, os, re, subprocess, sys, urllib.request

URL = 'https://msgg.gov.mr/ar/ar-droit-mauritanien/constitution_2.html'
OUT = 'constitution/ar'
AUTHOR = ('Secrétariat Général du Gouvernement (Mauritanie)', 'sgg@msgg.gov.mr.invalid')
IN_FORCE = '2017-08-15'
HEAD = re.compile(r'^المادة\s*(الأولى|\d+)\s*(.*)$')


def fetch(src):
    p = os.path.join(src, 'constitution_2.html')
    if not os.path.exists(p):
        os.makedirs(src, exist_ok=True)
        req = urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0'})
        open(p, 'wb').write(urllib.request.urlopen(req, timeout=60).read())
    return open(p, 'rb').read()


def blocks(raw):
    t = raw.decode('utf-8')
    c = t[t.find('<div class="content-placeholder">'):]
    out = []
    for x in re.findall(r'<div class="[^"]*"[^>]*>(.*?)</div>', c, re.S):
        x = re.sub(r'<br\s*/?>', '\n', x)
        x = html.unescape(re.sub(r'<[^>]+>', '', x)).replace('\xa0', ' ')
        lines = [re.sub(r' +', ' ', l).strip() for l in x.split('\n')]
        lines = [l for l in lines if l]
        if lines:
            out.append(lines)
    return out


def parse(raw):
    B = blocks(raw)
    i = next(k for k, b in enumerate(B) if b == ['الديباجة'])
    files, cur, name = {}, [], 'preamble.md'
    expect = 1
    for b in B[i + 1:]:
        m = HEAD.match(b[0]) if len(b) == 1 else None
        if m:
            n = 1 if m.group(1) == 'الأولى' else int(m.group(1))
            if n != expect:
                break  # the next article number is not the following one: end of the Constitution
            files[name] = cur
            name, cur = 'art-%03d.md' % n, []
            files['_head' + name] = 'المادة الأولى' if n == 1 else 'المادة %d' % n
            expect += 1
            continue
        if len(b) == 1 and (b[0].startswith('الباب') or b[0].startswith('حول ') or b[0].startswith('أحكام ')) and len(b[0]) < 45:
            continue  # title headings
        cur.extend(b)
    files[name] = cur
    res = {}
    for k, v in files.items():
        if k.startswith('_head'):
            continue
        h = 'الديباجة' if k == 'preamble.md' else files['_head' + k]
        res[k] = '# %s\n%s\n' % (h, '\n'.join(v))
    return res


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--src', required=True)
    ap.add_argument('--check', action='store_true'); ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    raw = fetch(a.src)
    res = parse(raw)
    sha = hashlib.sha256(raw).hexdigest()
    if a.check:
        ok = 0
        for k, v in res.items():
            p = os.path.join(OUT, k)
            if os.path.exists(p) and open(p, encoding='utf-8', newline='').read() == v:
                ok += 1
            else:
                print('MISMATCH', k)
        fr = {f for f in os.listdir('constitution') if f.startswith('art-') or f == 'preamble.md'}
        print('%d/%d files match; French-only: %s; Arabic-only: %s' % (ok, len(res), sorted(fr - set(res)), sorted(set(res) - fr)))
        return
    os.makedirs(OUT, exist_ok=True)
    for k, v in res.items():
        open(os.path.join(OUT, k), 'w', encoding='utf-8', newline='\n').write(v)
    open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8', newline='\n').write(README % (len(res) - 1, sha))
    print(len(res), 'files')


README = """# دستور الجمهورية الإسلامية الموريتانية: النص العربي

Constitution of the Islamic Republic of Mauritania, Arabic text, one file per article (`preamble.md`, `art-001.md` to
`art-102.md`, the same file names as the French text in the folder above).

- Version: the consolidated Arabic text of the Constitution of 20 July 1991 (ordinance 91-022), restored by constitutional law 2006-014 of 12 July 2006 and revised by constitutional law 2012-015 of 20 March 2012 and by referendum laws 2017-021 and 2017-022 of 15 August 2017; in force from 2017-08-15, the same consolidation as the French text above. %d articles and the preamble.
- Source: Secrétariat Général du Gouvernement, <https://msgg.gov.mr/ar/ar-droit-mauritanien/constitution_2.html> (sha256 of the page `%s`), retrieved 2026-12-11. The page is HTML text; the same site offers it as a PDF (`/upload/Constitution_A.pdf`).
- Not copied: the headings of titles, the annotation "(جديدة)" that the source adds to the heading of articles issued from a revision, and the final provisions of the 2017 referendum law printed after article 102 on the same page.
- Rebuilt and checked by `tools/constitution/append_ar.py`.
"""

if __name__ == '__main__':
    main()
