"""Adds the Universal Declaration of Human Rights (1948), in French, to
international/declaration-universelle-des-droits-de-l-homme/, as a reference text: the Preamble of the Constitution
of 20 July 1991 proclaims the Mauritanian people's attachment to the principles of the Universal Declaration of
Human Rights of 10 December 1948 and of the African Charter on Human and Peoples' Rights of 28 June 1981.

With --part notes it writes constitution/notes.json instead (Kind: documentation): the notes of the consolidated
text published by the Secrétariat Général du Gouvernement (NOTES_URL, saved as DIR/msgg-constitution.pdf; text
layer read with `pdftotext -enc UTF-8`): its heading listing the ordinance that promulgated the Constitution and
the four constitutional laws that revised it, and each article it marks "(nouveau)" (text issued from a revision)
or "(abrogé)".

Run from the repository root with standard-library Python 3.9 or later:

    python tools/constitution/append.py --src DIR            # write the folder
    python tools/constitution/append.py --src DIR --check    # compare the folder in HEAD with the rebuilt text
    python tools/constitution/append.py --src DIR --commit   # write, then commit the folder and this file

What it does:

1. Source. The French text on the United Nations website (PAGE_URL), saved as DIR/udhr-fr.html if absent and checked
   against PAGE_SHA256.
2. Text. The page's <h2> headings "Préambule", "Article premier" and "Article 2" to "Article 30" open the parts;
   every <p> under them up to the next <h2> (or the end of the text block, </div>) is split at <br> into
   paragraphs. Markup is removed and non-breaking spaces become spaces.
3. Files: preambule.md and art-NNN.md ("# Article premier" / "# Article N" then the paragraphs, as the repository's
   constitution/ files),
   and README.md. The build stops unless it finds 30 articles in order.
4. --commit: author the General Assembly, with an address that cannot exist; the Declaration was adopted on
   1948-12-10 (resolution 217 A (III)), before 1970, so the commit is dated 1970-01-01 noon (+00:00) and the true
   date is in the In-force trailer; committer Lexifina, dated now (never before HEAD's committer date).
"""
import argparse
import hashlib
import html
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

PAGE_URL = 'https://www.un.org/fr/about-us/universal-declaration-of-human-rights'
PAGE_SHA256 = 'd5f96751655dcf45c4e684383a29d03e0a6568cd37981a5a15beb0c04983efc0'
OUT = Path('international/declaration-universelle-des-droits-de-l-homme')
README = """# Déclaration universelle des droits de l'homme, 1948

Reference text named by the Constitution: in its Preamble the Mauritanian people proclaims its attachment to the
principles of the Universal Declaration of Human Rights of 10 December 1948.

- Adopted and proclaimed by the United Nations General Assembly in resolution 217 A (III) at Paris on
  10 December 1948.
- Text: French, from the United Nations website, <{url}> (sha256 `{sha}`), retrieved 2026-12-10.
- Files: `preambule.md` and `art-NNN.md` (Articles 1 to 30).

Rebuilt by `tools/constitution/append.py`.
"""


def clean(fragment):
    t = html.unescape(re.sub(r'<[^>]+>', '', fragment)).replace('\xa0', ' ')
    return re.sub(r'\s+', ' ', t).strip()


def build(src):
    page = Path(src) / 'udhr-fr.html'
    if not page.exists():
        req = urllib.request.Request(PAGE_URL, headers={'User-Agent': 'Mozilla/5.0'})
        page.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    raw = page.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PAGE_SHA256:
        sys.exit('unexpected source file: sha256 ' + hashlib.sha256(raw).hexdigest())
    text = raw.decode('utf-8')
    parts = re.split(r'(<h2[^>]*>.*?</h2>)', text, flags=re.S)
    files, expected = {}, 1
    for i in range(1, len(parts) - 1, 2):
        head = clean(parts[i])
        if head == 'Préambule':
            name, title = 'preambule.md', '# Préambule'
        elif re.fullmatch(r'Article (\d+|premier)', head):
            n = 1 if head.endswith('premier') else int(head.split()[1])
            if n != expected:
                sys.exit('article %d found where %d expected' % (n, expected))
            expected += 1
            name, title = 'art-%03d.md' % n, '# ' + head
        else:
            continue
        body = parts[i + 1].split('</div>')[0]  # the text block ends at its </div>; the sidebar follows
        paras = []
        for m in re.finditer(r'<p\b[^>]*>(.*?)</p>', body, re.S):
            paras += [clean(x) for x in re.split(r'<br\s*/?>', m.group(1)) if clean(x)]
        if re.search(r'<(ol|ul)\b', body):
            sys.exit('unexpected list in ' + head)
        if not paras:
            sys.exit('empty part: ' + head)
        files[name] = '\n'.join([title] + paras) + '\n'
    if expected != 31 or 'preambule.md' not in files:
        sys.exit('expected the preamble and 30 articles')
    files['README.md'] = README.format(url=PAGE_URL, sha=PAGE_SHA256)
    return files


NOTES_URL = 'https://msgg.gov.mr/upload/Constitution.pdf'
NOTES_SHA256 = '2a3b6c0864f53bdaf6d80abca96896000f43787305ce2645749d16e18083b900'
NOTES_OUT = Path('constitution/notes.json')
NOTES_README = Path('constitution/README.md')
NOTES_LINE = ("Notes de la version consolidée du Secrétariat Général du Gouvernement (textes de révision, articles "
              "marqués « nouveau » ou « abrogé ») : [notes.json](notes.json).")


def notes_build(src):
    import json
    pdf = Path(src) / 'msgg-constitution.pdf'
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != NOTES_SHA256:
        sys.exit('unexpected source file: ' + pdf.name)
    text = subprocess.run(['pdftotext', '-enc', 'UTF-8', str(pdf), '-'], capture_output=True,
                          check=True).stdout.decode('utf-8').replace('\r\n', '\n')
    lines = [re.sub(r'\s+', ' ', l).strip() for l in text.split('\n')]
    start = next(i for i, l in enumerate(lines)
                 if l.startswith('Constitution de la République Islamique de Mauritanie promulguée'))
    end = next(i for i, l in enumerate(lines) if l.startswith('PREAMBULE'))
    header = [re.sub(r'^[\ue000-\uf8ff\s]+', '', l) for l in lines[start:end] if l]  # list bullets dropped
    notes = [{'provision': 'Constitution', 'note': '\n'.join(header), 'source': NOTES_URL}]
    for l in lines[end:]:
        m = re.match(r'^(Article \d+(?: \w+)?) ?(?:\((nouveau)\)|: \((abrogé)\))', l)
        if m:
            notes.append({'provision': m.group(1), 'note': '(%s)' % (m.group(2) or m.group(3)), 'source': NOTES_URL})
    if len(header) != 5 or len(notes) < 40:
        sys.exit('unexpected layout: %d header lines, %d notes' % (len(header), len(notes)))
    return json.dumps({'status': [], 'notes': notes}, ensure_ascii=False, indent=1) + '\n'


def notes_main(args):
    text = notes_build(args.src)
    if args.check:
        held = subprocess.run(['git', 'show', 'HEAD:' + NOTES_OUT.as_posix()], capture_output=True).stdout
        print('notes.json matches HEAD' if held.decode('utf-8') == text else 'notes.json differs from HEAD')
        return
    NOTES_OUT.write_bytes(text.encode('utf-8'))
    readme = NOTES_README.read_bytes().decode('utf-8')
    if NOTES_LINE not in readme:
        NOTES_README.write_bytes((readme.rstrip('\n') + '\n\n' + NOTES_LINE + '\n').encode('utf-8'))
    print('notes.json written')
    if args.commit:
        head = int(subprocess.run(['git', 'log', '-1', '--format=%ct'], capture_output=True, text=True).stdout)
        now = '@%d +0000' % max(int(time.time()), head + 1)
        env = dict(os.environ, GIT_AUTHOR_NAME='Lexifina', GIT_AUTHOR_EMAIL='mauritania-law@lexifina.com',
                   GIT_AUTHOR_DATE=now, GIT_COMMITTER_DATE=now)
        subprocess.run(['git', 'add', '--sparse', '--', NOTES_OUT.as_posix(), NOTES_README.as_posix(),
                        'tools/constitution/append.py'], check=True)
        msg = ('constitution/notes.json: notes of the consolidated text published by the Secrétariat Général du '
               'Gouvernement\n\nIn-force: %s\nSource: %s\nKind: documentation\n') % (
            time.strftime('%Y-%m-%d', time.gmtime()), NOTES_URL)
        subprocess.run(['git', '-c', 'user.name=Lexifina', '-c', 'user.email=mauritania-law@lexifina.com',
                        'commit', '-q', '-m', msg], check=True, env=env)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--commit', action='store_true')
    ap.add_argument('--part', choices=['udhr', 'notes'], default='udhr')
    args = ap.parse_args()
    if args.part == 'notes':
        return notes_main(args)
    files = build(args.src)
    if args.check:
        ok = sum(subprocess.run(['git', 'show', 'HEAD:%s/%s' % (OUT.as_posix(), name)],
                                capture_output=True).stdout.decode('utf-8') == text for name, text in files.items())
        print('%d/%d files match HEAD' % (ok, len(files)))
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (OUT / name).write_bytes(text.encode('utf-8'))
    print(len(files), 'files written')
    if args.commit:
        head = int(subprocess.run(['git', 'log', '-1', '--format=%ct'], capture_output=True, text=True).stdout)
        env = dict(os.environ, GIT_AUTHOR_NAME='United Nations General Assembly',
                   GIT_AUTHOR_EMAIL='udhr-1948@un.invalid', GIT_AUTHOR_DATE='1970-01-01T12:00:00+00:00',
                   GIT_COMMITTER_DATE='@%d +0000' % max(int(time.time()), head + 1))
        subprocess.run(['git', 'add', '--sparse', '--', OUT.as_posix(), 'tools/constitution/append.py'], check=True)
        msg = ("Déclaration universelle des droits de l'homme, adopted 1948-12-10: reference text named by the "
               'Preamble of the Constitution\n\nFrench text from the United Nations website. Adopted before 1970, so dated '
               '1970-01-01; the true date is in the In-force trailer.\n\n'
               'In-force: 1948-12-10\nSource: %s\nKind: reference\n') % PAGE_URL
        subprocess.run(['git', '-c', 'user.name=Lexifina', '-c', 'user.email=mauritania-law@lexifina.com',
                        'commit', '-q', '-m', msg], check=True, env=env)


if __name__ == '__main__':
    main()
