"""The signed description of a pack, read as strictly as the browser reads it (native/core/blocking_pack/manifest.cc in the browser's repository). Used by publish.py and approve.py."""
import base64, json, pathlib, re, subprocess, tempfile


class NotOne(Exception): """These bytes are no description of ours."""


class CannotTell(Exception): """The check itself did not work."""


def _object(pairs):
    names = [n for n, _ in pairs]
    if len(names) != len(set(names)): raise NotOne('a name is there twice')
    return dict(pairs)


def _json(data):
    def no(_): raise NotOne('not a number')
    try: return json.loads(data.decode('utf-8'), object_pairs_hook=_object, parse_constant=no)
    except (ValueError, RecursionError) as reason: raise NotOne(str(reason)) from None


def _base64(text):
    if not isinstance(text, str) or not text: raise NotOne('base64')
    try: data = base64.b64decode(text, validate=True)
    except ValueError as reason: raise NotOne(str(reason)) from None
    if base64.b64encode(data).decode() != text: raise NotOne('base64 in another spelling')
    return data


def _openssl(d, key, payload, signature):
    (d / 'k').write_bytes(bytes.fromhex('302a300506032b6570032100') + key); (d / 's').write_bytes(signature); (d / 'p').write_bytes(payload)
    return subprocess.run(['openssl', 'pkeyutl', '-verify', '-pubin', '-keyform', 'DER', '-inkey', d / 'k', '-rawin', '-in', d / 'p', '-sigfile', d / 's'], capture_output=True, timeout=60)


# RFC 8032, 7.1, test 1: says whether this openssl can be asked at all
_KNOWN = (bytes.fromhex('d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a'), b'\0',
          bytes.fromhex('3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c'), b'\x72',
          bytes.fromhex('92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00'))


def signed(key, payload, signature):
    if len(signature) != 64: return False
    try:
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            if _openssl(d, _KNOWN[2], _KNOWN[3], _KNOWN[4]).returncode != 0: raise CannotTell('this openssl cannot check Ed25519')
            code = _openssl(d, key, payload, signature).returncode
            if code not in (0, 1): raise CannotTell(f'openssl ended with {code}')
            return code == 0
    except (OSError, subprocess.SubprocessError) as reason: raise CannotTell(str(reason)) from None


def read(data, key_id, key):
    """(the manifest's bytes, the manifest). `key`: the 32 bytes of the public key."""
    if len(data) > 64 * 1024: raise NotOne('too large')
    envelope = _json(data)
    if not isinstance(envelope, dict) or set(envelope) != {'payload', 'signatures'} or not isinstance(envelope['signatures'], list) or len(envelope['signatures']) != 1: raise NotOne('the envelope')
    entry = envelope['signatures'][0]
    if not isinstance(entry, dict) or set(entry) != {'keyId', 'signature'} or entry['keyId'] != key_id: raise NotOne('the signature')
    payload = _base64(envelope['payload'])
    if not signed(key, payload, _base64(entry['signature'])): raise NotOne('the signature is wrong')
    m = _json(payload); whole = lambda v: type(v) is int and 1 <= v < 2 ** 53
    if not isinstance(m, dict) or set(m) != {'type', 'schemaVersion', 'sequence', 'packId', 'minAppVersion', 'pack'} or m['type'] != 'crescent-blocking-pack' or m['schemaVersion'] != 1 or type(m['schemaVersion']) is not int: raise NotOne('the manifest')
    if not whole(m['sequence']) or not isinstance(m['packId'], str) or not re.fullmatch('[a-p]{32}', m['packId']) or not isinstance(m['minAppVersion'], str) or not re.fullmatch(r'(0|[1-9][0-9]{0,4})(\.(0|[1-9][0-9]{0,4})){2}', m['minAppVersion']): raise NotOne('the manifest')
    p = m['pack']
    if p is not None:
        if not isinstance(p, dict) or set(p) != {'version', 'url', 'size', 'sha256'} or not whole(p['size']) or p['size'] > 64 * 1024 * 1024 or not all(isinstance(p[n], str) for n in ('version', 'url', 'sha256')): raise NotOne('the pack')
        if not re.fullmatch('[0-9a-f]{64}', p['sha256']) or p['url'] != f"https://github.com/Crescent-Browser/crescent-blocking-pack/releases/download/v{p['version']}/crescent-blocking-pack-{p['version']}.crx" or not re.fullmatch(r'20[0-9]{2}\.[1-9][0-9]{2,3}\.(0|[1-9][0-9]{0,3})', p['version']): raise NotOne('the pack')
    return payload, m


def pinned(path):
    key_id, key = pathlib.Path(path).read_text().split(); key = base64.b64decode(key, validate=True)
    if len(key) != 32: raise CannotTell('the pinned key')
    return key_id, key
