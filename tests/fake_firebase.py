"""An in-memory stand-in for the MOODI friends server, used by the tests.

It follows firebase/database.rules.json closely enough to catch a MOODI asking for
something the real server would refuse."""
import copy
import itertools
import re
import time
import urllib.parse

from moodi import friends


class FakeFirebase:
    def __init__(self):
        self.data = {}
        self.ids = itertools.count(1)
        self.calls = []
        self.offline = False

    # ---- helpers ----
    def get(self, parts):
        node = self.data
        for part in parts:
            if not isinstance(node, dict) or part not in node:
                return None
            node = node[part]
        return node

    def set(self, parts, value):
        if value is None:
            node = self.data
            trail = []
            for part in parts[:-1]:
                if not isinstance(node, dict) or part not in node:
                    return
                trail.append((node, part))
                node = node[part]
            if isinstance(node, dict):
                node.pop(parts[-1], None)
            for parent, key in reversed(trail):       # tidy empty branches like the real server
                if parent[key] == {}:
                    parent.pop(key)
            return
        node = self.data
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value

    @staticmethod
    def stamp(value):
        if value == {'.sv': 'timestamp'}:
            return int(time.time() * 1000)
        if isinstance(value, dict):
            return {key: FakeFirebase.stamp(item) for key, item in value.items()}
        return value

    # ---- rules (the subset MOODI uses) ----
    def allowed(self, uid, parts, value, after):
        name_ok = lambda v: isinstance(v, str) and 1 <= len(v) <= 30
        if not uid or not parts:
            return False
        top = parts[0]
        if top == 'codes' and len(parts) == 2:
            return (self.get(parts) is None and value == uid and re.fullmatch(r'[A-HJ-NP-Z2-9]{6}', parts[1]) is not None)
        if top == 'users' and len(parts) == 2:
            if parts[1] != uid:
                return False
            if value is None:
                return True
            return (isinstance(value, dict) and set(value) == {'code', 'name'} and name_ok(value['name'])
                    and after(['codes', value['code']]) == uid)
        if top == 'requests' and len(parts) == 3:
            to, frm = parts[1], parts[2]
            if not (uid == frm or (uid == to and value is None)):
                return False
            if value is None:
                return True
            return (frm != to and isinstance(value, dict) and set(value) == {'name', 'at'} and name_ok(value['name'])
                    and self.get(['users', to]) is not None)
        if top == 'friends' and len(parts) == 3:
            owner, other = parts[1], parts[2]
            if not (uid == owner or (uid == other and value is None)):
                return False
            return value is None or (owner != other and value is True)
        if top == 'inbox' and len(parts) == 3:
            to = parts[1]
            if uid == to and value is None:
                return True
            if self.get(parts) is not None or self.get(['friends', to, uid]) is not True:
                return False
            return (isinstance(value, dict) and set(value) == {'from', 'name', 'kind', 'at'} and value['from'] == uid
                    and name_ok(value['name']) and value['kind'] in ('hi', 'hearts'))
        return False

    def readable(self, uid, parts):
        if not uid or len(parts) < 2:
            return False
        if parts[0] in ('codes', 'users'):
            return True
        return parts[0] in ('requests', 'friends', 'inbox') and parts[1] == uid

    # ---- the transport MOODI calls ----
    def transport(self, method, url, body=None, form=False, timeout=15):
        if self.offline:
            raise friends.FriendsError('MOODI could not reach the friends server. Check your internet connection.')
        self.calls.append((method, url.split('?')[0]))
        if url == friends.SIGN_UP:
            uid = f'user{next(self.ids)}'
            return 200, {'localId': uid, 'idToken': 'tok-' + uid, 'refreshToken': 'ref-' + uid, 'expiresIn': '3600'}
        if url == friends.REFRESH:
            refresh = body.get('refresh_token', '')
            if not refresh.startswith('ref-'):
                return 400, {'error': 'INVALID_REFRESH_TOKEN'}
            uid = refresh[4:]
            return 200, {'id_token': 'tok-' + uid, 'refresh_token': refresh, 'user_id': uid, 'expires_in': '3600'}
        assert url.startswith(friends.DATABASE + '/'), url
        address, _, query = url[len(friends.DATABASE) + 1:].partition('?')
        token = urllib.parse.parse_qs(query).get('auth', [''])[0]
        uid = token[4:] if token.startswith('tok-') else None
        path = address[:-len('.json')]
        parts = [part for part in path.split('/') if part]
        if method == 'GET':
            if not self.readable(uid, parts):
                return 401, {'error': 'Permission denied'}
            return 200, copy.deepcopy(self.get(parts))
        if method == 'POST':
            key = f'-m{next(self.ids):06d}'
            value = self.stamp(body)
            if not self.allowed(uid, parts + [key], value, lambda p: self.get(p)):
                return 401, {'error': 'Permission denied'}
            self.set(parts + [key], value)
            return 200, {'name': key}
        if method == 'PUT':
            value = self.stamp(body)
            if not self.allowed(uid, parts, value, lambda p: self.get(p)):
                return 401, {'error': 'Permission denied'}
            self.set(parts, value)
            return 200, value
        if method == 'PATCH':
            updates = {tuple(parts + [p for p in key.split('/') if p]): self.stamp(value) for key, value in body.items()}
            def after(p):
                p = tuple(p)
                return updates[p] if p in updates else self.get(list(p))
            for target, value in updates.items():
                if not self.allowed(uid, list(target), value, after):
                    return 401, {'error': 'Permission denied'}
            for target, value in updates.items():
                self.set(list(target), value)
            return 200, body
        if method == 'DELETE':
            return 401, {'error': 'Permission denied'}
        raise AssertionError(method)
