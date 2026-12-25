#!/usr/bin/env python3
"""test_publish.py: publish.py against a made-up GitHub, with a key made here."""
import base64, hashlib, json, os, pathlib, shutil, subprocess, sys, tempfile
here = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(here)); os.environ['GITHUB_REPOSITORY'] = 'Crescent-Browser/crescent-blocking-pack'; import description, publish
bad = 0; os.chdir(tempfile.mkdtemp()); os.mkdir('descriptions'); sh = lambda *a, **k: subprocess.run(['openssl', *a], check=True, capture_output=True, **k).stdout
sh('genpkey', '-algorithm', 'ED25519', '-out', 'k'); key = sh('pkey', '-in', 'k', '-pubout', '-outform', 'DER')[-32:]; pathlib.Path('description-key.txt').write_text('blocking-pack-1 ' + base64.b64encode(key).decode()); PACK = b'pack'
def make(n, pack='2026.1224.900', change=lambda e, m: None, after=lambda e: None):
    v = pack; m = {'type': 'crescent-blocking-pack', 'schemaVersion': 1, 'sequence': n, 'packId': 'a' * 32, 'minAppVersion': '0.2.0', 'pack': v and {'version': v, 'url': f'https://github.com/Crescent-Browser/crescent-blocking-pack/releases/download/v{v}/crescent-blocking-pack-{v}.crx', 'size': 4, 'sha256': hashlib.sha256(PACK).hexdigest()}}
    change(None, m); p = json.dumps(m).encode(); pathlib.Path('p').write_bytes(p); sh('pkeyutl', '-sign', '-inkey', 'k', '-rawin', '-in', 'p', '-out', 's'); e = {'payload': base64.b64encode(p).decode(), 'signatures': [{'keyId': 'blocking-pack-1', 'signature': base64.b64encode(pathlib.Path('s').read_bytes()).decode()}]}; after(e); return json.dumps(e, indent=1).encode()
def go(name, wanted, files, live, pack=PACK, replace='', releases=(), event='', troubles='', watch=''):
    global bad
    for p in pathlib.Path('descriptions').iterdir(): p.unlink()
    for n, d in files.items(): pathlib.Path('descriptions', n).write_bytes(d)
    state = {'live': live}; done = []; os.environ['REPLACE'] = replace; os.environ['WATCH'] = watch or 'yes' * bool(releases or troubles); pathlib.Path('troubles.txt').write_text(troubles); os.environ['GITHUB_EVENT_NAME'] = event
    def gh(*a):
        done.append(' '.join(a[:3]))
        if a[1] == 'view': return '{"tagName": "v2026.1220.1"}'
        if a[1] == 'list': return json.dumps(list(releases))
        if a[1] == 'edit': state['live'] = pathlib.Path('pack-manifest.json').read_bytes()
        return ''
    publish.gh = gh; publish.get = lambda u: state['live'] if u == publish.LIVE else pack
    try: publish.main(); out = 'ok'
    except (SystemExit, description.NotOne, description.CannotTell) as reason: out = f'{type(reason).__name__}: {reason}'
    changed = [d for d in done if 'list' not in d and 'view' not in d]; good = out.startswith('ok') == (wanted != 'stop') and bool(changed) == (wanted == 'publish'); bad += not good; print('PASS' if good else 'FAIL', name, '|', out[:110], '|', '; '.join(changed))
one, two, three = make(1), make(2, '2026.1226.900'), make(3, None); F = {'000001.json': one}; F2 = {**F, '000002.json': two}; F3 = {**F2, '000003.json': three}
go('nothing yet', 'nothing', {}, None); go('the first', 'publish', F, None); go('the next', 'publish', F2, one); go('no pack', 'publish', F3, two); go('public already', 'nothing', F2, two)
go('public already, but its pack is gone', 'stop', F2, two, pack=None); go('another pack is there', 'stop', F2, one, pack=b'kcap'); go('a higher number is public', 'stop', F, two); go('the same one in another spelling: ours again', 'publish', F, json.dumps(json.loads(one)).encode())
go('another number 2 is public', 'stop', F2, make(2, '2026.1225.900')); go('damaged there', 'stop', F2, two[:200]); go('damaged there, by hand', 'publish', F2, two[:200], replace='yes'); go('a number is missing', 'stop', {'000001.json': one, '000003.json': three}, None); go('one too many', 'stop', {'000000.json': one, **F}, None)
go('cut off here', 'stop', {'000001.json': one[:200]}, None); go('one more field', 'stop', {'000001.json': make(1, after=lambda e: e['signatures'][0].update(x=1))}, None); go('changed after signing', 'stop', {'000001.json': make(1, after=lambda e: e.update(payload=base64.b64encode(base64.b64decode(e['payload']).replace(b'900', b'901')).decode()))}, None)
go('a name twice', 'stop', {'000001.json': one.replace(b'"payload"', b'"payload": "x", "payload"', 1)}, None); go('an address elsewhere', 'stop', {'000001.json': make(1, change=lambda e, m: m['pack'].update(url='https://github.com/x/y.crx'))}, None); go('too large', 'stop', {'000001.json': one + b' ' * 70000}, None)
real = description._openssl; description._openssl = lambda *a: subprocess.CompletedProcess(a, 1); go('openssl does not work: that is no "damaged"', 'stop', F2, one, replace='yes'); description._openssl = real
old = {'tagName': 'v2026.1230.1', 'isPrerelease': True, 'isLatest': False, 'createdAt': '2026-01-01T00:00:00Z'}; go('nobody approves', 'stop', F2, two, releases=[old]); go('what waits is older than ours', 'nothing', F2, two, releases=[{**old, 'tagName': 'v2026.1201.1'}])
go('no pack, and nobody approves since', 'stop', F3, three, releases=[old]); go('no pack since a while, nothing newer waits', 'nothing', F3, three, releases=[{**old, 'tagName': 'v2026.1201.1'}])
description._openssl = lambda d, k, p, s: subprocess.CompletedProcess((), -9) if p != b'\x72' else real(d, k, p, s); go('openssl dies on the real one: that is no "damaged" either', 'stop', F2, one, replace='yes'); description._openssl = real
go('the approving computer has troubles', 'stop', F2, two, troubles='refused\nstop\n'); go('not every twenty minutes', 'nothing', F2, two, troubles='refused\n', watch='no'); go('trouble, and something waits to be published: said, not published', 'stop', F2, one, troubles='refused\n'); os.environ['SINCE'] = str(int(__import__('time').time())); go('the watch publishes nothing', 'nothing', F2, one, watch='yes'); os.environ['SINCE'] = '1700000000'; go('no pack is signed since long and not public', 'stop', F3, two, watch='yes'); go('public, and signed long ago', 'nothing', F3, three, watch='yes'); del os.environ['SINCE']; go('words that are none of its own', 'nothing', F2, two, troubles='<b>x</b> $(id)\n')
os.environ['DESCRIPTIONS'] = 'elsewhere/descriptions'; shutil.copytree('descriptions', 'elsewhere/descriptions'); go('from the other repository', 'nothing', {}, two); del os.environ['DESCRIPTIONS']
make1 = make(1, change=lambda e, m: m.update(minAppVersion='0.2.\u0661')); go('digits of another script', 'stop', {'000001.json': make1}, None)
sys.path.insert(0, str(here)); import datetime, due; at = lambda *a: datetime.datetime(*a, tzinfo=datetime.timezone.utc)
for name, good in {'no pack yet: build': due.due([], at(2026, 1, 1)), 'two days old: not yet': not due.due(['v2026.1225.527', 'v2026.1220.1'], at(2026, 12, 27, 17, 0)), 'older: build': due.due(['v2026.1225.527'], at(2026, 12, 27, 17, 30)), 'over the new year': not due.due(['v2025.1231.2359'], at(2026, 1, 2)), 'another tag is none': due.due(['x'], at(2026, 1, 1))}.items():
    print('PASS' if good else 'FAIL', name); bad += not good
print(bad, 'bad'); sys.exit(1 if bad else 0)
