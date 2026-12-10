"""Appends to the libya-law repository the amendments made to the Constitutional Declaration of 3 August 2011 after the
consolidated text of 6 August 2014 in الإعلان-الدستوري/ (append-only: new commits on top of the current branch head).

    python -X utf8 tools/constitution/append.py --repo DIR [--fetch DIR] [--dry-run]
    python -X utf8 tools/constitution/append.py --repo DIR --check [--base REV]

The base is the text DCAF consolidated "مع تعديلاته" up to the Eighth Amendment (commit In-force 2014-08-06). The House
of Representatives made four amendments after it, and one correcting law; all are applied, oldest first, one commit
each, from their official texts (SOURCES; the House of Representatives' scans of the signed 2018 amendments, and the
Official Gazette (الجريدة الرسمية) issues it publishes at parliament.ly):

1. amendment-10-2018.txt   Tenth Amendment, 26 Nov 2018: paragraph 12 of Article 30 (referendum in three regions).
2. amendment-11-2018.txt   Eleventh Amendment, 26 Nov 2018: incorporates the amended Political Agreement. It names no
                           article or place, so its two articles are kept as ملحق-التعديل-الدستوري-11.md.
3. amendment-12-2022.txt   Twelfth Amendment, 21 Mar 2022 (Gazette issue 2/2023): paragraph 12 of Article 30 again.
4. amendment-13-2023.txt   Thirteenth Amendment, 21 Feb 2023 (Gazette issue 4/2023): Articles 17 to 30 are replaced by
                           its Articles 2 to 32, kept with their own numbers in مادة-017-030-نظام-الحكم/مادة-NNN.md;
                           the heading printed before its Article 2 ("نظام الحكم") ends مادة-016.md.
5. correction-2023-03-19.txt  Law of 19 Mar 2023 (Gazette issue 5/2023): the replacement does not include Article 28,
                           so مادة-028.md is restored as it was.

Amendment No. 9 of 2015 (General National Congress) is not applied: Law No. 1 of 2020 annulled the laws and decisions
the Congress issued after its mandate ended.

The .txt files are the instruments transcribed in reading order, one paragraph per line, checked against the page
images word by word: kashida (tatweel) that justifies lines is dropped; letters, digits and punctuation are as printed
(including the misprints "الوراد", "رود", "وأهدف", "قرارتها"). Text the Declaration takes from an instrument is
copied from these files by the rules above; nothing else in the Declaration's files changes, except ديباجة.md's front
matter (النفاذ, آخر تعديل, مصدر آخر تعديل). The paragraph notes DCAF wrote (e.g. in مادة-030.md) are left as DCAF wrote
them.

Each commit's author is the body that made the text (the repo's address for مجلس النواب الليبي), its author date noon
Tripoli time (UTC+2) on the in-force day; the committer is Lexifina <libya-law@lexifina.com> at the time of the run,
never before the head's committer date. A last commit (author Lexifina) adds this tool, the transcriptions and
الإعلان-الدستوري/README.md. --fetch DIR downloads the sources and checks their SHA-256. --dry-run builds the versions
and prints what each commit would change. --check rebuilds every version from --base (default: the parent of the
Tenth Amendment's commit) and compares it, file by file, with the commit on HEAD: "N/N match".
"""
import argparse
import datetime as dt
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ACT = 'الإعلان-الدستوري'
ACT_NAME = 'الإعلان الدستوري لسنة 2011- مع تعديلاته'
PART3 = 'مادة-017-030-نظام-الحكم'
ANNEX11 = 'ملحق-التعديل-الدستوري-11.md'
PART4 = 'الباب الرابع\n\nالضمانات القضائية\n'
RETRIEVED = '2026-12-10'
HOR = ('مجلس النواب الليبي', 'body-996dce2b@libya-law.invalid')
COMMITTER = ('Lexifina', 'libya-law@lexifina.com')
TZ = dt.timezone(dt.timedelta(hours=2))  # Africa/Tripoli, UTC+2 all year


def u(s):
    return urllib.parse.quote(s, safe=':/')


POST_1011 = 'https://parliament.ly/?p=8302'
SOURCES = {
    'a10': (u('https://parliament.ly/wp-content/uploads/2018/11/التعديل-الدستوري-العاشر.jpg'),
            '446adef176aed8a3f59957e5a64d281848993af30143782a1334d998a91013db',
            'the signed and sealed Tenth Amendment, one page (House of Representatives post 8302, 28 Nov 2018)'),
    'a11': (u('https://parliament.ly/wp-content/uploads/2018/11/التعديل-الدستوري-الحادي-عشر.jpg'),
            '8c9a91db2d3ac8de6ebb48f931f97bdc585ce007d3db938e486b7875ce2b3330',
            'the signed and sealed Eleventh Amendment, one page (same post)'),
    'g2': (u('https://parliament.ly/wp-content/uploads/2023/02/الجريدة-الرسمية-دولة-ليبيا-ديوان-مجلس-النواب-العدد-الثاني.pdf'),
           '206ae4541617044fdcd49091b6a51232c237eb31771e0c2573c0a3dd909b3f62',
           'Official Gazette, year 1, issue 2 (23 Jan 2023), pp. 59-61'),
    'g4': (u('https://parliament.ly/wp-content/uploads/2023/02/العدد-الرابع-.pdf'),
           'ef48d7b659cd447ff74da982e4ced95edd6dd634a29f42ddde4726633e81bcef',
           'Official Gazette, year 1, issue 4 (23 Feb 2023), pp. 125-138'),
    'g5': (u('https://parliament.ly/wp-content/uploads/2023/05/العدد-الخامس-_-ابريل-_-2023.pdf'),
           'ba1a109247a670578497b1ea2aed2b0924f04920df4fe205abaa12ca626852ac',
           'Official Gazette, year 1, issue 5 (6 Apr 2023), p. 139'),
}

STATUS_SCAN = ('official text: the signed and sealed amendment as the House of Representatives published it '
               '(parliament.ly), transcribed and checked against the image word by word')
STATUS_GAZ = ('official text: the Official Gazette (الجريدة الرسمية) as the House of Representatives publishes it '
              '(parliament.ly), transcribed and checked against the page images word by word')

STEPS = [
    dict(key='a10', file='amendment-10-2018.txt', src='a10', day='2018-11-26', name='التعديل الدستوري العاشر',
         status=STATUS_SCAN,
         basis='Article 3 "يعمل بهذا التعديل الدستوري من تاريخ صدوره" (in force from its issue); issued in Tobruk on '
               '18 Rabi al-Awwal 1440, 26 November 2018',
         body='Constitutional Amendment No. 10, made by the House of Representatives in Tobruk on 26 November 2018: '
              'paragraph 12 of Article 30 (the referendum on the draft constitution: three historical regions, two '
              'thirds of valid votes and 50% + 1 in each region) now reads as the amendment gives it, without the '
              'parentheses that enclose the new text. Its Article 2 (the draft loses the people\'s confidence if it '
              'fails any of these conditions) and Article 3 (in force from issue) are not text of the Declaration.'),
    dict(key='a11', file='amendment-11-2018.txt', src='a11', day='2018-11-26', name='التعديل الدستوري الحادي عشر',
         status=STATUS_SCAN,
         basis='Article 2 "يعمل بهذا التعديل الدستوري من تاريخ صدوره" (in force from its issue); issued in Tobruk on '
               '18 Rabi al-Awwal 1440, 26 November 2018',
         body='Constitutional Amendment No. 11, made by the House of Representatives in Tobruk on 26 November 2018: '
              'the Political Agreement, as amended by what the dialogue committees of the House of Representatives '
              'and the High Council of State agreed (a Presidential Council of a president and two deputies, and a '
              'separate head of government), is incorporated into the Declaration. The amendment names no article '
              'or place and does not reproduce the Agreement, so its two articles are kept as written in '
              f'{ANNEX11}.'),
    dict(key='a12', file='amendment-12-2022.txt', src='g2', day='2022-03-21', name='التعديل الدستوري الثاني عشر',
         status=STATUS_GAZ,
         basis='Article 2 "يعمل بهذا التعديل من تاريخ صدوره" (in force from its issue); voted on 10 February 2022, '
               'issued in Tobruk on 18 Shaaban 1443, 21 March 2022; published in the Official Gazette, year 1, '
               'issue 2, 23 January 2023',
         body='Constitutional Amendment No. 12, made by the House of Representatives (voted on 10 February 2022, '
              'issued in Tobruk on 21 March 2022; Official Gazette, year 1, issue 2, 23 January 2023, pp. 59-61): '
              'paragraph 12 of Article 30 is replaced by eleven numbered items (a committee of 24 experts to review '
              'the disputed articles of the draft constitution, the referendum, the electoral laws and the '
              'elections). Its Article 2 (in force from issue) is not text of the Declaration.'),
    dict(key='a13', file='amendment-13-2023.txt', src='g4', day='2023-02-21', name='التعديل الدستوري الثالث عشر',
         status=STATUS_GAZ,
         basis='Article 33 "يعمل بهذا التعديل الدستوري من تاريخ صدوره" (in force from its issue); decided in '
               'Benghazi on 7 February 2023, issued on 1 Shaaban 1444, 21 February 2023; published in the Official '
               'Gazette, year 1, issue 4, 23 February 2023',
         body='Constitutional Amendment No. 13, made by the House of Representatives after consulting the High '
              'Council of State (decided on 7 February 2023, issued in Benghazi on 21 February 2023; Official '
              'Gazette, year 1, issue 4, 23 February 2023, pp. 125-138). Its Article 1 replaces Articles 17 to 30 '
              '(Part Three, the system of government) with the texts of its Articles 2 to 32: a two-chamber '
              'Majlis al-Umma (House of Representatives and Senate), a directly elected head of state, the '
              'government, a transitional rule for the elections, seats for women and declarations of assets. The '
              'new texts carry the amendment\'s own numbers, so they are kept as '
              f'{PART3}/مادة-002.md ... مادة-032.md; مادة-017.md ... مادة-030.md are removed and the heading of '
              'Part Four ends the last of them. The heading printed before its Article 2 ("نظام الحكم") ends '
              'مادة-016.md. Article 33 (in force from issue) is not text of the Declaration.'),
    dict(key='c13', file='correction-2023-03-19.txt', src='g5', day='2023-03-19',
         name='تصويب الخطأ المادي الواقع بالتعديل الدستوري الثالث عشر', status=STATUS_GAZ,
         basis='no commencement article: dated by its issue day (the repo\'s rule for texts), issued in Benghazi on '
               '27 Shaaban 1444, 19 March 2023; published in the Official Gazette, year 1, issue 5, 6 April 2023',
         body='Law of the House of Representatives of 19 March 2023 correcting a material error in the Thirteenth '
              'Amendment (Official Gazette, year 1, issue 5, 6 April 2023, p. 139): the replacement made by Article 1 '
              'of the Thirteenth Amendment does not include Article 28 of the Declaration. مادة-028.md (the Audit '
              'Bureau) is restored as it stood before; the heading of Part Four moves to its end.'),
]


def git(repo, *args, env=None, inp=None):
    r = subprocess.run(['git', '-c', 'core.quotepath=off', *args], cwd=repo, env=env, input=inp,
                       capture_output=True, check=True)
    return r.stdout


def read_act(repo, rev):
    out = git(repo, 'ls-tree', '-r', '-z', '--full-tree', rev, '--', f'{ACT}/').decode('utf-8')
    files = {}
    for rec in filter(None, out.split('\0')):
        meta, path = rec.split('\t', 1)
        rel = path[len(ACT) + 1:]
        if rel != 'README.md':
            files[rel] = git(repo, 'cat-file', 'blob', meta.split()[2]).decode('utf-8')
    return files


def lines(name):
    return [ln.strip() for ln in (HERE / name).read_text(encoding='utf-8').splitlines() if ln.strip()]


def between(ls, start, end):
    i = next(k for k, x in enumerate(ls) if x.startswith(start))
    j = next(k for k, x in enumerate(ls) if k > i and x.startswith(end))
    return ls[i + 1:j]


def md(paras):
    return '\n\n'.join(paras) + '\n'


def set_para12(text, new):
    i = text.index('\n12-')
    j = text.index('\n\n' + PART4)
    return text[:i + 1] + new.rstrip('\n') + text[j:]


def front(files, step, url):
    t = files['ديباجة.md']
    head, sep, rest = t[4:].partition('\n---\n')
    keep = [ln for ln in head.split('\n') if not ln.startswith(('آخر تعديل:', 'مصدر آخر تعديل:'))]
    keep = [f'النفاذ: "{step["day"]}"' if ln.startswith('النفاذ:') else ln for ln in keep]
    keep += [f'آخر تعديل: "{step["name"]} ({step["day"]})"', f'مصدر آخر تعديل: "{url}"']
    files['ديباجة.md'] = '---\n' + '\n'.join(keep) + sep + rest


def apply(files, step, base):
    f = dict(files)
    ls = lines(step['file'])
    if step['key'] == 'a10':
        quoted = between(ls, 'تعدل الفقرة 12', 'المادة الثانية')
        quoted[0] = re.sub(r'^\(\s*', '', quoted[0])
        quoted[-1] = re.sub(r'\s*\)\s*\.$', ' .', quoted[-1])
        f['مادة-030.md'] = set_para12(f['مادة-030.md'], md(['12- ' + quoted[0]] + quoted[1:]))
    elif step['key'] == 'a11':
        arts = between(ls, 'صدر التعديل الدستوري الآتي', 'مجلس النواب')
        f[ANNEX11] = md([ls[0]] + arts)
    elif step['key'] == 'a12':
        items = between(ls, 'تعدل الفقرة (12)', 'المادة ( 2 )')
        f['مادة-030.md'] = set_para12(f['مادة-030.md'], md(['12-'] + items))
    elif step['key'] == 'a13':
        body = between(ls, 'صدر التعديل الآتي', 'المادة (33)')
        segs, cur = [], None
        for x in body:
            if re.fullmatch(r'المادة \(\d+\)', x):
                cur = [x]
                segs.append(cur)
            else:
                cur.append(x)
        assert segs[0][0] == 'المادة (1)' and segs[0][-1] == 'نظام الحكم', segs[0]
        for n in range(17, 31):
            del f[f'مادة-{n:03d}.md']
        f['مادة-016.md'] = f['مادة-016.md'].rstrip('\n') + '\n\nنظام الحكم\n'
        for seg in segs[1:]:
            n = int(re.search(r'\d+', seg[0]).group())
            f[f'{PART3}/مادة-{n:03d}.md'] = md(seg)
        last = f'{PART3}/مادة-{int(re.search(r"[0-9]+", segs[-1][0]).group()):03d}.md'
        f[last] = f[last].rstrip('\n') + '\n\n' + PART4
    elif step['key'] == 'c13':
        assert 'المادة (28)' in ' '.join(ls)
        last = max(k for k in f if k.startswith(PART3 + '/'))
        assert f[last].endswith('\n\n' + PART4)
        f[last] = f[last][:-len('\n\n' + PART4)] + '\n'
        f['مادة-028.md'] = base['مادة-028.md'].rstrip('\n') + '\n\n' + PART4
    front(f, step, SOURCES[step['src']][0])
    return f


def message(step):
    url, sha, what = SOURCES[step['src']]
    return (f'{ACT_NAME}: {step["name"]}، {step["day"]}\n\n{step["body"]}\n\n'
            f'Official text from {what}; SHA-256 {sha}. Transcription: tools/constitution/{step["file"]}.\n\n'
            f'Kind: constitution\nIn-force: {step["day"]}\nIn-force-basis: {step["basis"]}\nAct: {ACT_NAME}\n'
            f'Act-type: القانون الدستوري\nAmended-by: {step["name"]}\nPath: {ACT}\nSource: {url}\n'
            f'Source-status: {step["status"]}\n')


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def readme():
    rows = '\n'.join(f'| {what} | <{url}> | `{sha}` |' for url, sha, what in SOURCES.values())
    tr = '\n'.join(f'| `tools/constitution/{s["file"]}` | `{sha_file(HERE / s["file"])}` |' for s in STEPS)
    return f"""# الإعلان الدستوري المؤقت لسنة 2011 مع تعديلاته

الإعلان الدستوري الصادر عن المجلس الوطني الانتقالي المؤقت في 3 أغسطس 2011، بالنص الموحد الذي نشرته DCAF مع
تعديلاته حتى التعديل الدستوري الثامن (2014)، ثم التعديلات العاشر والحادي عشر (2018) والثاني عشر (2022) والثالث
عشر (2023) وقانون تصويب الخطأ المادي الواقع به (2023)، من نصوصها الرسمية التي نشرها مجلس النواب. لم يُعثر على
تعديل بعد ذلك حتى {RETRIEVED}.

The Constitutional Declaration of 3 August 2011, Libya's interim constitution, as in force on {RETRIEVED}. Version:
the text DCAF consolidated up to the Eighth Amendment (in force 2014-08-06), then, one commit each, the Tenth and
Eleventh Amendments (2018-11-26), the Twelfth (2022-03-21), the Thirteenth (2023-02-21) and the law of 2023-03-19
correcting the Thirteenth. No later amendment was found up to {RETRIEVED}.

- **Layout.** The Thirteenth Amendment replaced Articles 17 to 30 (Part Three, the system of government) with the
  texts of its own Articles 2 to 32, which keep the amendment's numbers: `{PART3}/مادة-002.md` ...
  `مادة-032.md`. The correcting law of 2023 excluded Article 28 from the replacement, so `مادة-028.md` stays. The
  Eleventh Amendment incorporates the Libyan Political Agreement as amended (a Presidential Council of a president
  and two deputies, and a separate head of government) without naming an article or reproducing the Agreement; its
  two articles are in `{ANNEX11}`. The notes DCAF wrote into its consolidated text are kept as DCAF wrote them.
- **Not applied.** Amendment No. 9 of 2015, issued by the General National Congress on 24 May 2015 (on Article 1):
  Law No. 1 of 2020 annulled all laws and decisions the Congress issued after its mandate ended.
- **Disputes.** Since 2014 Libya has had rival legislative and executive bodies, and the validity of some
  amendments, and of the bodies they set up, has been disputed between them and before the courts (for example
  the Supreme Court's Decision No. 17 of 2014 on paragraph 11 of Article 30 as amended by the Seventh Amendment,
  which the House of Representatives did not accept). The amendments from the Tenth on were made by the House of
  Representatives, the Eleventh to Thirteenth after work with the High Council of State. This folder records the
  texts as issued and published and takes no position on these disputes.
- **Transcription.** The official texts below were transcribed in reading order and checked against the page
  images word by word. Kashida (tatweel) that justifies lines is dropped; letters, digits and punctuation are as
  printed, misprints included.
- Rebuilt by [`tools/constitution/append.py`](../tools/constitution/append.py). Sources retrieved {RETRIEVED}.

| Official text | Source | SHA-256 |
| --- | --- | --- |
{rows}

| Transcription | SHA-256 |
| --- | --- |
{tr}
"""


def commit(repo, parent, old, new, msg, author, adate, cdate, extra=None):
    with tempfile.TemporaryDirectory() as td:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(td) / 'index'))
        git(repo, 'read-tree', parent, env=env)
        for k in sorted(set(old) | set(new)):
            path = f'{ACT}/{k}'
            if k not in new:
                git(repo, 'update-index', '--force-remove', '--', path, env=env)
            elif old.get(k) != new[k]:
                blob = git(repo, 'hash-object', '-w', '--stdin', inp=new[k].encode('utf-8')).decode().strip()
                git(repo, 'update-index', '--add', '--cacheinfo', f'100644,{blob},{path}', env=env)
        for path, data in (extra or {}).items():
            blob = git(repo, 'hash-object', '-w', '--stdin', inp=data).decode().strip()
            git(repo, 'update-index', '--add', '--cacheinfo', f'100644,{blob},{path}', env=env)
        tree = git(repo, 'write-tree', env=env).decode().strip()
        cenv = dict(os.environ, GIT_AUTHOR_NAME=author[0], GIT_AUTHOR_EMAIL=author[1], GIT_AUTHOR_DATE=adate,
                    GIT_COMMITTER_NAME=COMMITTER[0], GIT_COMMITTER_EMAIL=COMMITTER[1], GIT_COMMITTER_DATE=cdate)
        return git(repo, 'commit-tree', tree, '-p', parent, env=cenv, inp=msg.encode('utf-8')).decode().strip()


def noon(day):
    d = dt.datetime.fromisoformat(day + 'T12:00:00').replace(tzinfo=TZ)
    return f'@{int(d.timestamp())} +0200'


def versions(base):
    out, cur = [], base
    for s in STEPS:
        cur = apply(cur, s, base)
        out.append(cur)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    ap.add_argument('--fetch')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--base')
    a = ap.parse_args()
    repo = a.repo
    if a.fetch:
        d = Path(a.fetch)
        d.mkdir(parents=True, exist_ok=True)
        for k, (url, sha, _) in SOURCES.items():
            p = d / f'{k}{Path(urllib.parse.urlparse(url).path).suffix}'
            if not p.exists():
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                p.write_bytes(urllib.request.urlopen(req, timeout=300).read())
            print(k, 'ok' if sha_file(p) == sha else 'SHA-256 MISMATCH', p.name)
    if a.check:
        log = git(repo, 'log', '--format=%H%x09%s', 'HEAD', '--', f'{ACT}/').decode('utf-8').splitlines()
        found = {}
        for s in STEPS:
            subj = f'{ACT_NAME}: {s["name"]}، {s["day"]}'
            found[s['key']] = next(h for h, t in (x.split('\t', 1) for x in log) if t == subj)
        base_rev = a.base or found['a10'] + '^'
        ok = total = 0
        for s, v in zip(STEPS, versions(read_act(repo, base_rev))):
            got = read_act(repo, found[s['key']])
            keys = set(got) | set(v)
            good = sum(1 for k in keys if got.get(k) == v.get(k))
            ok, total = ok + good, total + len(keys)
            print(f'{s["key"]} {found[s["key"]][:7]}: {good}/{len(keys)} files match')
        arts = [x for x in lines('amendment-13-2023.txt') if re.fullmatch(r'المادة \(\d+\)', x)]
        n13 = sum(1 for k in read_act(repo, 'HEAD') if k.startswith(PART3 + '/'))
        print(f'Thirteenth Amendment: {len(arts)} articles printed, {len(arts) - 2} replacement texts, {n13} files')
        print(f'{ok}/{total} match')
        return 0 if ok == total else 1
    head = git(repo, 'rev-parse', 'HEAD').decode().strip()
    base = read_act(repo, head)
    if 'مادة-030.md' not in base or ANNEX11 in base or any(k.startswith(PART3) for k in base):
        sys.exit('HEAD is not the 2014 consolidated text: nothing to append')
    vs = versions(base)
    if a.dry_run:
        prev = base
        for s, v in zip(STEPS, vs):
            ch = sorted(k for k in set(prev) | set(v) if prev.get(k) != v.get(k))
            print(s['key'], s['day'], len(ch), 'files:', ', '.join(ch[:6]), '...' if len(ch) > 6 else '')
            prev = v
        return 0
    ct = max(int(time.time()), int(git(repo, 'log', '-1', '--format=%ct', head).decode()))
    parent, prev = head, base
    for i, (s, v) in enumerate(zip(STEPS, vs)):
        parent = commit(repo, parent, prev, v, message(s), HOR, noon(s['day']), f'@{ct + i} +0000')
        prev = v
        print(s['key'], parent)
    extra = {f'tools/constitution/{p.name}': p.read_bytes() for p in sorted(HERE.iterdir()) if p.is_file()}
    new = dict(prev, **{'README.md': readme()})
    msg = ('tools/constitution/append.py: rebuilds the amendments of 2018-2023 to الإعلان-الدستوري/ from the official '
           'texts\n\nThe tool, the five transcriptions it reads and الإعلان-الدستوري/README.md (version, sources, '
           'SHA-256). No text of the Declaration changes.\n\nKind: documentation\n')
    now = f'@{ct + len(STEPS)} +0000'
    parent = commit(repo, parent, prev, new, msg, COMMITTER, now, now, extra)
    print('tool', parent)
    git(repo, 'update-ref', 'refs/heads/main', parent, head)
    return 0


if __name__ == '__main__':
    sys.exit(main())
