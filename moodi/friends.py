"""MOODI friends: a friend code for every MOODI, and "hi" or hearts sent between friends.

Uses the free Firebase project "moodi-friends" over plain HTTPS with only the Python
standard library. Nothing from the journal is ever sent. The server only learns:
  * a random account id and a six-letter friend code for this MOODI,
  * the name you choose to show your friends,
  * which friend codes you added, and the hi or hearts you send.

The account details live in friends.json next to the journal. Friends stay off
until you turn them on in the Friends window.
"""
from __future__ import annotations

import json
import os
import queue
import re
import secrets
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# Public identifiers of the Firebase project (they are not secrets: the database
# rules in firebase/database.rules.json decide what each MOODI may read or write).
API_KEY = 'AIzaSyD409EJK8Iz4QKF0DP4VN4RpFBSgWanSHE'
DATABASE = 'https://moodi-friends-default-rtdb.firebaseio.com'
SIGN_UP = 'https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=' + API_KEY
REFRESH = 'https://securetoken.googleapis.com/v1/token?key=' + API_KEY

CODE_LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'    # no 0/O or 1/I mix-ups
CODE_PATTERN = re.compile(r'^[A-HJ-NP-Z2-9]{6}$')
KINDS = ('hi', 'hearts')
POLL_SECONDS = 20
NAME_LIMIT = 30
TIMESTAMP = {'.sv': 'timestamp'}


class FriendsError(Exception):
    """Something the person should read: no connection, unknown code, and so on."""


def make_code():
    return ''.join(secrets.choice(CODE_LETTERS) for _ in range(6))


def clean_code(text):
    """'k7q-3px' -> 'K7Q3PX' (spaces, dashes and lower case are fine to type)."""
    return re.sub(r'[\s\-]', '', str(text or '')).upper()


def clean_name(text):
    name = ' '.join(str(text or '').split())[:NAME_LIMIT]
    return name


def pretty_code(code):
    return f'{code[:3]}-{code[3:]}' if code and len(code) == 6 else (code or '')


def parse_command(text):
    """Read "send hi to Maya" or "send hearts to Maya" typed in the quick update box.

    Returns (kind, friend name) or None."""
    match = re.match(r'^\s*(?:moodi[,:]?\s+)?(?:please\s+)?(?:send|say)\s+(hi|hello|hey|hearts?|love)\s+to\s+(.+?)\s*[.!]*\s*$',
                     str(text or ''), re.IGNORECASE)
    if not match:
        return None
    word = match.group(1).lower()
    kind = 'hi' if word in ('hi', 'hello', 'hey') else 'hearts'
    return kind, match.group(2).strip()


def ssl_context():
    try:
        import certifi                                  # present in many Python installs, not required
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def http_transport(method, url, body=None, form=False, timeout=15):
    """Send one HTTPS request. Returns (status, parsed JSON or None)."""
    headers = {'User-Agent': 'MOODI-desktop'}
    data = None
    if body is not None:
        if form:
            data = urllib.parse.urlencode(body).encode()
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        else:
            data = json.dumps(body).encode()
            headers['Content-Type'] = 'application/json'
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=ssl_context()) as response:
            text = response.read().decode('utf-8')
            return response.status, (json.loads(text) if text else None)
    except urllib.error.HTTPError as error:
        try:
            payload = json.loads(error.read().decode('utf-8') or 'null')
        except (ValueError, OSError):
            payload = None
        return error.code, payload
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise FriendsError('MOODI could not reach the friends server. Check your internet connection.') from error


class FriendsClient:
    """Talks to the friends server for one MOODI. Every method may block: call them
    from FriendsService's worker thread, never from the Tk main loop."""

    def __init__(self, folder, transport=http_transport):
        self.path = Path(folder) / 'friends.json'
        self.transport = transport
        self.lock = threading.RLock()
        self.state = self.load()
        self.token = None
        self.token_expires = 0.0

    # ---- the small local file ----
    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def save(self):
        temporary = self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps(self.state, indent=2), encoding='utf-8')
        if os.name != 'nt':
            temporary.chmod(0o600)
        os.replace(temporary, self.path)

    @property
    def enabled(self):
        return bool(self.state.get('enabled') and self.state.get('uid'))

    @property
    def code(self):
        return self.state.get('code', '')

    @property
    def name(self):
        return self.state.get('name', '')

    def known_friends(self):
        """Friends remembered from the last sync: [{'uid':..., 'name':...}], sorted by name."""
        friends = self.state.get('friends') or {}
        return sorted(({'uid': uid, 'name': name} for uid, name in friends.items()),
                      key=lambda friend: friend['name'].lower())

    # ---- signing in ----
    def id_token(self):
        with self.lock:
            if self.token and time.time() < self.token_expires - 120:
                return self.token
            refresh = self.state.get('refresh_token')
            if not refresh:
                raise FriendsError('Friends are not set up yet.')
            status, data = self.transport('POST', REFRESH, {'grant_type': 'refresh_token', 'refresh_token': refresh}, form=True)
            if status != 200 or not data or 'id_token' not in data:
                raise FriendsError('The friends server did not accept this MOODI. Try turning friends off and on again.')
            self.token = data['id_token']
            self.token_expires = time.time() + float(data.get('expires_in', 3600))
            if data.get('refresh_token') and data['refresh_token'] != refresh:
                self.state['refresh_token'] = data['refresh_token']
                self.save()
            return self.token

    def db(self, method, path, body=None):
        url = f'{DATABASE}/{path}.json?auth={urllib.parse.quote(self.id_token())}'
        status, data = self.transport(method, url, body)
        if status == 200:
            return data
        if status in (401, 403):
            raise PermissionError(path)
        raise FriendsError(f'The friends server answered with an error ({status}).')

    def turn_on(self, name):
        """Create this MOODI's account and friend code (first time) and show the chosen name."""
        name = clean_name(name)
        if not name:
            raise FriendsError('Choose a name your friends will see.')
        with self.lock:
            if not self.state.get('uid'):
                status, data = self.transport('POST', SIGN_UP, {'returnSecureToken': True})
                if status != 200 or not data or 'localId' not in data:
                    raise FriendsError('The friends server could not create an account for this MOODI.')
                self.state.update(uid=data['localId'], refresh_token=data['refreshToken'], friends={})
                self.token = data['idToken']
                self.token_expires = time.time() + float(data.get('expiresIn', 3600))
                self.save()
            uid = self.state['uid']
            code = self.state.get('code')
            for _ in range(8):
                if code:
                    try:
                        self.db('PATCH', '', {f'codes/{code}': uid, f'users/{uid}': {'code': code, 'name': name}})
                        break
                    except PermissionError:
                        owner = self.db('GET', f'codes/{code}')
                        if owner == uid:                       # code already ours: only the name changes
                            self.db('PUT', f'users/{uid}', {'code': code, 'name': name})
                            break
                code = make_code()                             # taken by someone else: draw another
            else:
                raise FriendsError('Could not reserve a friend code. Please try again.')
            self.state.update(code=code, name=name, enabled=True)
            self.save()
            return code

    def turn_off(self):
        with self.lock:
            self.state['enabled'] = False
            self.save()

    # ---- friends ----
    def lookup(self, code):
        code = clean_code(code)
        if not CODE_PATTERN.match(code):
            raise FriendsError('A friend code has six letters and numbers, like K7Q-3PX.')
        if code == self.code:
            raise FriendsError('That is your own friend code. Share it with a friend instead.')
        try:
            uid = self.db('GET', f'codes/{code}')
        except PermissionError:
            uid = None
        if not uid:
            raise FriendsError(f'No MOODI has the code {pretty_code(code)}. Check it with your friend.')
        user = self.db('GET', f'users/{uid}') or {}
        return uid, user.get('name') or 'Your friend'

    def add(self, code):
        """Add a friend by code: they see a request and their MOODI asks them to accept."""
        uid, name = self.lookup(code)
        me = self.state['uid']
        incoming = self.db('GET', f'requests/{me}') or {}
        updates = {f'friends/{me}/{uid}': True}
        if uid in incoming:                      # they asked first: adding them back accepts it
            updates[f'requests/{me}/{uid}'] = None
        self.db('PATCH', '', updates)
        if uid not in incoming:
            self.db('PUT', f'requests/{uid}/{me}', {'name': self.name, 'at': TIMESTAMP})
        self.remember(uid, name)
        return name, uid in incoming

    def accept(self, uid, name):
        me = self.state['uid']
        self.db('PATCH', '', {f'friends/{me}/{uid}': True, f'requests/{me}/{uid}': None})
        self.remember(uid, name)

    def decline(self, uid):
        me = self.state['uid']
        self.db('PATCH', '', {f'requests/{me}/{uid}': None})

    def remove(self, uid):
        me = self.state['uid']
        self.db('PATCH', '', {f'friends/{me}/{uid}': None, f'friends/{uid}/{me}': None})
        with self.lock:
            (self.state.get('friends') or {}).pop(uid, None)
            self.save()

    def remember(self, uid, name):
        with self.lock:
            self.state.setdefault('friends', {})[uid] = clean_name(name) or 'Your friend'
            self.save()

    def find_friend(self, name):
        """Match a typed name to a friend: exact first, then the start of a name."""
        wanted = clean_name(name).lower()
        friends = self.known_friends()
        for test in (lambda n: n == wanted, lambda n: n.startswith(wanted), lambda n: wanted in n):
            found = [friend for friend in friends if test(friend['name'].lower())]
            if len(found) == 1:
                return found[0]
            if len(found) > 1:
                raise FriendsError(f'More than one friend matches "{name}". Use the Friends window to choose.')
        raise FriendsError(f'"{name}" is not in your friends yet. Add them with their friend code.')

    def send(self, uid, kind):
        if kind not in KINDS:
            raise FriendsError('MOODI can send hi or hearts.')
        me = self.state['uid']
        try:
            self.db('POST', f'inbox/{uid}', {'from': me, 'name': self.name, 'kind': kind, 'at': TIMESTAMP})
        except PermissionError:
            friend = (self.state.get('friends') or {}).get(uid, 'Your friend')
            raise FriendsError(f'{friend} has not accepted your friend request yet.') from None

    def sync(self):
        """Fetch new hi/hearts and friend requests, and refresh friends' names.

        Returns (messages, requests); messages are removed from the server once read."""
        me = self.state['uid']
        inbox = self.db('GET', f'inbox/{me}') or {}
        messages = sorted((m for m in inbox.values() if isinstance(m, dict) and m.get('kind') in KINDS),
                          key=lambda m: m.get('at', 0))
        if inbox:
            self.db('PATCH', f'inbox/{me}', {key: None for key in inbox})
        incoming = self.db('GET', f'requests/{me}') or {}
        requests = [{'uid': uid, 'name': clean_name(r.get('name')) or 'Someone'}
                    for uid, r in incoming.items() if isinstance(r, dict)]
        mine = self.db('GET', f'friends/{me}') or {}
        names = {}
        for uid in mine:
            try:
                user = self.db('GET', f'users/{uid}') or {}
            except PermissionError:
                user = {}
            names[uid] = clean_name(user.get('name')) or (self.state.get('friends') or {}).get(uid) or 'Your friend'
        with self.lock:
            self.state['friends'] = names
            self.save()
        return messages, requests


class FriendsService:
    """Runs FriendsClient calls on a worker thread and hands results back to Tk.

    `pump()` runs in the Tk main loop every 400 ms: it hands results back and starts
    a sync every POLL_SECONDS while friends are on."""

    def __init__(self, root, folder, *, on_message, on_requests, on_change=None, transport=http_transport,
                 poll_seconds=POLL_SECONDS):
        self.root = root
        self.client = FriendsClient(folder, transport)
        self.on_message = on_message
        self.on_requests = on_requests
        self.on_change = on_change
        self.poll_seconds = poll_seconds
        self.jobs = queue.Queue()
        self.results = queue.Queue()
        self.requests = []
        self.error = ''
        self.closed = False
        self.next_sync = 0.0
        self.thread = threading.Thread(target=self.work, name='moodi-friends', daemon=True)
        self.thread.start()
        self.pump_id = root.after(400, self.pump)

    @property
    def enabled(self):
        return self.client.enabled

    def run(self, task, on_done=None, on_error=None):
        """Queue `task()` for the worker; on_done(result) / on_error(message) run in Tk."""
        self.jobs.put((task, on_done, on_error))

    def work(self):
        while True:
            job = self.jobs.get()
            if job is None:
                return
            task, on_done, on_error = job
            try:
                result = task()
            except FriendsError as error:
                self.results.put((on_error, str(error)))
            except PermissionError:
                self.results.put((on_error, 'The friends server did not allow that.'))
            except Exception as error:                          # never let the worker die
                self.results.put((on_error, f'Something went wrong with friends: {error}'))
            else:
                self.results.put((on_done, result))

    def pump(self):
        if self.closed:
            return
        try:
            while True:
                callback, value = self.results.get_nowait()
                if callback:
                    try:
                        callback(value)
                    except Exception:
                        pass
        except queue.Empty:
            pass
        if self.client.enabled and time.monotonic() >= self.next_sync:
            self.next_sync = time.monotonic() + self.poll_seconds
            self.sync_now()
        self.pump_id = self.root.after(400, self.pump)

    def sync_now(self):
        def done(result):
            messages, requests = result
            self.error = ''
            known = {r['uid'] for r in self.requests}
            self.requests = requests
            if any(r['uid'] not in known for r in requests):
                self.on_requests(requests)
            for message in messages:
                self.on_message(clean_name(message.get('name')) or 'A friend', message['kind'], message.get('from'))
            if self.on_change:
                self.on_change()
        def failed(message):
            self.error = message
            if self.on_change:
                self.on_change()
        self.run(self.client.sync, done, failed)

    def close(self):
        self.closed = True
        try:
            self.root.after_cancel(self.pump_id)
        except Exception:
            pass
        self.jobs.put(None)
