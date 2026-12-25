#!/usr/bin/env python3
"""publish.py: puts the newest signed description ($DESCRIPTIONS, from the other repository) next to the pack it names and makes that release the newest one. Runs every few hours.
WATCH=yes, once a day: is anybody approving, and has the approving computer troubles? That publishes nothing. $SINCE: when the newest description came. It fails, which GitHub writes a mail about, when something needs a person.
REPLACE=yes: what is public is damaged, put ours there."""
import datetime, hashlib, json, os, pathlib, re, subprocess, sys, time, urllib.error, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import description
REPO = os.environ['GITHUB_REPOSITORY']; LIVE = f'https://github.com/{REPO}/releases/latest/download/pack-manifest.json'; now = lambda: datetime.datetime.now(datetime.timezone.utc)
def stop(text): raise SystemExit('STOP: ' + text)
def gh(*a): return subprocess.run(['gh', *a, '-R', REPO], check=True, capture_output=True, text=True, timeout=600).stdout
def get(url):
    """The bytes there; None only when there is nothing for certain. Anything else is an error."""
    try:
        with urllib.request.urlopen(url, timeout=120) as r: return r.read()
    except urllib.error.HTTPError as reason:
        if reason.code == 404: return None
        raise
def check_pack(pack):
    there = get(pack['url'])
    if there is None or len(there) != pack['size'] or hashlib.sha256(there).hexdigest() != pack['sha256']: stop(f"the pack at {pack['url']} is not the one that was approved")
def newest():
    key = description.pinned('description-key.txt'); folder = pathlib.Path(os.environ.get('DESCRIPTIONS', 'descriptions')); names = sorted(p.name for p in folder.iterdir() if p.name != '.gitkeep')
    if names != [f'{i:06d}.json' for i in range(1, len(names) + 1)]: stop('the numbers are not in order')
    if not names: return key, None, None, None
    data = (folder / names[-1]).read_bytes(); payload, manifest = description.read(data, *key)
    if manifest['sequence'] != len(names): stop('the last one has another number')
    return key, data, payload, manifest
def waiting(manifest, key=None):
    """Is anybody approving?"""
    if os.environ.get('WATCH') != 'yes': return
    folder = pathlib.Path(os.environ.get('DESCRIPTIONS', 'descriptions')); troubles = folder.parent / 'troubles.txt'
    # the words it may use, and no others: this text goes into a mail
    told = [w for w in (troubles.read_text(errors='replace').split() if troubles.exists() else []) if re.fullmatch('[a-z-]{1,20}', w)]
    if told: stop(f'the approving computer says: {", ".join(told[:10])}. See the log there')
    old = lambda r, days: now() - datetime.datetime.fromisoformat(r['createdAt'].replace('Z', '+00:00')) > datetime.timedelta(days=days)
    releases = json.loads(gh('release', 'list', '--limit', '30', '--json', 'tagName,isPrerelease,createdAt,isLatest')); version = lambda r: [int(x) for x in r['tagName'].lstrip('v').split('.')]
    # Browsers without a pack are no reason not to ask: "none" may have been meant for a day, and the approving computer may be off since. A pause that is meant gets a mail a day after two weeks.
    known = [description.read(f.read_bytes(), *key)[1]['pack'] for f in folder.glob('*.json')] if manifest else []; done = max([[int(x) for x in k['version'].split('.')] for k in known if k], default=[0])
    late = [r['tagName'] for r in releases if r['isPrerelease'] and version(r) > done and old(r, 8 if not manifest or manifest['pack'] else 14)]
    if late: stop(f'{late[-1]} has waited for more than a week: is the approving computer on, or still paused?')
def main():
    key, data, payload, manifest = newest()
    if not manifest: print('nothing is approved yet'); waiting(None); return
    n = manifest['sequence']; pack = manifest['pack']; live = get(LIVE); there = None
    if pack: check_pack(pack)
    if live is not None:
        try: there = description.read(live, *key)
        except description.NotOne as reason:
            if os.environ.get('REPLACE') != 'yes': stop(f'what is public is no description of ours ({reason}). Run this by hand with "replace" if ours is to go there')
    if there and there[1]['sequence'] > n: stop(f"number {there[1]['sequence']} is public, and the newest here is {n}")
    if there and there[1]['sequence'] == n and there[0] != payload: stop(f'another number {n} is public')
    if live == data: print('public already: description', n); waiting(manifest, key); return
    if os.environ.get('WATCH') == 'yes':
        waiting(manifest, key); hours = (time.time() - int(os.environ.get('SINCE') or 0)) / 3600
        if hours > 30: stop(        # GitHub starts a frequent schedule when it likes, often hours late
            f'description {n} was signed {hours:.0f} hours ago and is not public. See "Publish"')
        print('not public yet: description', n); return
    tag = f"v{pack['version']}" if pack else json.loads(gh('release', 'view', '--json', 'tagName'))['tagName']
    pathlib.Path('pack-manifest.json').write_bytes(data); gh('release', 'upload', tag, 'pack-manifest.json', '--clobber'); gh('release', 'edit', tag, '--prerelease=false', '--latest')
    for _ in range(20):          # GitHub needs a moment until it says so itself
        if get(LIVE) == data: print('published description', n, 'at', tag); return
        time.sleep(15)
    stop('put there, but not public after five minutes')
if __name__ == '__main__': main()
