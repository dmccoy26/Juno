"""Same-user CLI transport. The native service credential never leaves the host."""
import ctypes
import errno
import http.client
import json
import os
from pathlib import Path
import re
import socket
import socketserver
import stat
import struct
import sys
import threading
from uuid import UUID

MAX_REQUEST = 65536
MAX_RESPONSE = 8 * 1024 * 1024


class BridgeError(Exception):
    pass


def peer_uid(sock):
    if sys.platform == 'darwin':
        uid, gid = ctypes.c_uint(), ctypes.c_uint()
        library = ctypes.CDLL(None, use_errno=True)
        getpeereid = library.getpeereid
        getpeereid.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint)]
        getpeereid.restype = ctypes.c_int
        if getpeereid(sock.fileno(), ctypes.byref(uid), ctypes.byref(gid)):
            raise BridgeError('Cannot verify local peer.')
        return uid.value
    if hasattr(socket, 'SO_PEERCRED'):
        return struct.unpack('3i', sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1]
    raise BridgeError('Same-user verification is unavailable on this platform.')


def private_directory(path):
    value = path.lstat()
    if not stat.S_ISDIR(value.st_mode) or value.st_uid != os.getuid() or value.st_mode & 0o077:
        raise BridgeError('CLI directory must be private and owned by this user.')


def validate(value):
    if not isinstance(value, dict) or set(value) != {'method', 'path', 'body', 'timeout', 'allow_write'}:
        raise BridgeError('Invalid CLI request.')
    method, path, body = value['method'], value['path'], value['body']
    if type(value['timeout']) is not int or not 1 <= value['timeout'] <= 120:
        raise BridgeError('Invalid CLI timeout.')
    if type(value['allow_write']) is not bool or not isinstance(path, str):
        raise BridgeError('Invalid CLI request.')
    reads = {'/health', '/v1/integrations', '/v1/taskdock', '/v1/recurring', '/v1/conversations'}
    report = re.fullmatch(r'/v1/planning/(?:weekly-draft|chairs-draft)/\d{4}-\d{2}-\d{2}', path)
    chat = re.fullmatch(r'/v1/conversations/([a-f0-9-]{36})/messages', path)
    if chat:
        try:
            if str(UUID(chat[1])) != chat[1]:raise ValueError()
        except ValueError:raise BridgeError('Invalid conversation ID.') from None
    if method == 'GET' and body is None and (path in reads or report or chat):
        return value
    if method == 'POST' and chat and value['allow_write'] and isinstance(body, dict):
        if set(body) == {'text', 'request_id', 'meeting_mode'} and isinstance(body['text'], str) and 1 <= len(body['text']) <= 6000 and type(body['meeting_mode']) is bool:
            try:
                if str(UUID(body['request_id'])) != body['request_id']:raise ValueError()
            except (ValueError, TypeError, AttributeError):raise BridgeError('Invalid retry ID.') from None
            return value
    raise BridgeError('This operation is outside CLI access.')


def exchange(path, method, target, body, timeout):
    """Client side: no credentials, proxies, redirects or network discovery."""
    try:
        path = Path(path)
        private_directory(path.parent)
        info = path.lstat()
        if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise BridgeError('Invalid private CLI socket.')
        value = validate({'method': method, 'path': target, 'body': body, 'timeout': timeout, 'allow_write': method == 'POST'})
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(timeout + 2)
            sock.connect(str(path))
            if peer_uid(sock) != os.getuid():raise BridgeError('CLI host belongs to a different user.')
            sock.sendall(json.dumps(value).encode() + b'\n')
            with sock.makefile('rb') as stream:
                raw = stream.readline(MAX_RESPONSE + 65537)
            if len(raw) > MAX_RESPONSE + 65536 or not raw.endswith(b'\n'):
                raise BridgeError('Invalid CLI response size.')
            result = json.loads(raw)
            if not isinstance(result, dict):raise BridgeError('Invalid CLI response.')
            if type(result.get('status')) is not int or not 200 <= result['status'] < 300:
                raise BridgeError('Juno could not complete the CLI request (HTTP ' + str(result.get('status', 'unavailable')) + '). No automatic retry was made.')
            return result['body']
    except BridgeError:
        raise
    except (OSError, ValueError, KeyError, TypeError):
        raise BridgeError('Juno CLI connection is unavailable. Open the updated Juno app on this Mac; no service was started and no request was retried.') from None


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    block_on_close = False
    def process_request(self, sock, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(sock)
            return
        try:super().process_request(sock, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, sock, address):
        try:super().process_request_thread(sock, address)
        finally:self.slots.release()

    def handle_error(self, request, client_address):
        # Never log payloads or credentials from unexpected transport failures.
        pass


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        connection = None
        try:
            self.request.settimeout(5)
            if peer_uid(self.request) != os.getuid():raise BridgeError('Peer rejected.')
            raw = self.rfile.readline(MAX_REQUEST + 1)
            if len(raw) > MAX_REQUEST or not raw.endswith(b'\n'):raise BridgeError('Request too large.')
            value = validate(json.loads(raw))
            connection = http.client.HTTPConnection('127.0.0.1', self.server.port, timeout=value['timeout'])
            connection.request(value['method'], value['path'],
                body=json.dumps(value['body']) if value['body'] is not None else None,
                headers={'Authorization': 'Bearer ' + self.server.credential, 'Content-Type': 'application/json'})
            response = connection.getresponse()
            # Only successful JSON bodies go back to the caller; errors stay sanitized.
            if not 200 <= response.status < 300:
                result = {'status': response.status}
            else:
                data = response.read(MAX_RESPONSE + 1)
                if len(data) > MAX_RESPONSE:raise BridgeError('Response too large.')
                result = {'status': response.status, 'body': json.loads(data)}
        except (BridgeError, OSError, ValueError, http.client.HTTPException):
            result = {'status': 503}
        finally:
            if connection:connection.close()
        self.wfile.write(json.dumps(result, ensure_ascii=True).encode() + b'\n')


class Bridge:
    def __init__(self, state, port, credential):
        folder = Path(state) / 'cli'
        folder.mkdir(mode=0o700, exist_ok=True)
        private_directory(folder)
        self.path = folder / 'socket'
        if self.path.exists() or self.path.is_symlink():
            info = self.path.lstat()
            if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
                raise BridgeError('Existing CLI socket needs review.')
            with socket.socket(socket.AF_UNIX) as probe:
                probe.settimeout(1)
                try:probe.connect(str(self.path))
                except OSError as exc:
                    if exc.errno not in (errno.ECONNREFUSED, errno.ENOENT):raise BridgeError('Existing CLI socket needs review.') from None
                else:raise BridgeError('Another CLI host is already active.')
            self.path.unlink()
        self.server = Server(str(self.path), Handler)
        self.server.port, self.server.credential = port, credential
        self.server.slots = threading.BoundedSemaphore(8)
        os.chmod(self.path, 0o600)
        self.identity = self.path.stat().st_ino
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        try:
            if self.path.lstat().st_ino == self.identity:self.path.unlink()
        except FileNotFoundError:pass
