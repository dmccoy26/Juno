import contextlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import shutil
import socket
import threading
import unittest
from unittest.mock import patch
from uuid import uuid4
from juno import cli
from juno.cli_bridge import Bridge, BridgeError, exchange, validate


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[2] / 'tmp' / ('ipc-' + uuid4().hex[:10])
        self.root.mkdir(parents=True, mode=0o700)
        self.requests = []
        records = self.requests
        credential = '-'.join(('synthetic', 'host', 'credential'))
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                records.append((self.command, self.path, self.headers.get('Authorization')))
                self.send_response(200);self.send_header('Content-Type', 'application/json');self.end_headers()
                self.wfile.write(json.dumps({'saved': True}).encode())
            def do_POST(self):
                self.rfile.read(int(self.headers['Content-Length']))
                self.do_GET()
            def log_message(self, *args):pass
        self.http = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True);self.thread.start()
        self.bridge = Bridge(self.root, self.http.server_port, credential)
        self.credential = credential

    def tearDown(self):
        self.bridge.close();self.http.shutdown();self.http.server_close();self.thread.join(timeout=2)
        shutil.rmtree(self.root)

    def test_existing_credential_stays_on_host_and_only_socket_is_written(self):
        self.assertEqual(exchange(self.bridge.path, 'GET', '/v1/taskdock', None, 2), {'saved': True})
        self.assertEqual(self.requests, [('GET', '/v1/taskdock', 'Bearer ' + self.credential)])
        self.assertEqual(list((self.root/'cli').iterdir()), [self.bridge.path])
        self.assertEqual(self.bridge.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.bridge.path.parent.stat().st_mode & 0o777, 0o700)

    def test_no_cli_connection_file_needed_and_no_keychain_or_provisioning(self):
        out = io.StringIO()
        with patch.object(cli, 'exchange', return_value={'saved': True}) as proxy, patch.object(cli, 'connection') as credentials, contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(['tasks']), 0)
            credentials.assert_not_called()
            self.assertEqual(proxy.call_args.args[1:4], ('GET', '/v1/taskdock', None))

    def test_transport_refuses_other_uid_before_forwarding(self):
        with patch('juno.cli_bridge.peer_uid', return_value=os.getuid()+1):
            with self.assertRaises(BridgeError):exchange(self.bridge.path, 'GET', '/health', None, 2)
        self.assertEqual(self.requests, [])

    def test_private_path_and_existing_active_socket_are_protected(self):
        with self.assertRaises(BridgeError):Bridge(self.root, self.http.server_port, self.credential)
        self.bridge.path.chmod(0o666)
        with self.assertRaises(BridgeError):exchange(self.bridge.path, 'GET', '/health', None, 2)
        self.bridge.path.chmod(0o600)
        self.bridge.path.parent.chmod(0o755)
        with self.assertRaises(BridgeError):exchange(self.bridge.path, 'GET', '/health', None, 2)
        self.bridge.path.parent.chmod(0o700)

    def test_scope_and_explicit_write_checks(self):
        for target in ['/v1/recurring/tick', '/v1/providers/state', '/v1/conversations?token=x', 'https://example.test', '/v1/taskdock/../private']:
            with self.assertRaises(BridgeError):exchange(self.bridge.path, 'GET', target, None, 2)
        path='/v1/conversations/'+str(uuid4())+'/messages'
        body={'text':'Synthetic message', 'request_id':str(uuid4()), 'meeting_mode':False}
        with self.assertRaises(BridgeError):validate({'method':'POST','path':path,'body':body,'timeout':2,'allow_write':False})
        self.assertEqual(exchange(self.bridge.path,'POST',path,body,2),{'saved':True})
        self.assertEqual(len(self.requests),1)

    def test_malformed_and_oversized_raw_requests_do_not_reach_api(self):
        for data in [b'not json\n', b'a'*65537+b'\n', b'[]\n']:
            with socket.socket(socket.AF_UNIX) as sock:
                sock.settimeout(2);sock.connect(str(self.bridge.path))
                try:sock.sendall(data);result=sock.recv(1000)
                except (ConnectionResetError, BrokenPipeError):continue
                self.assertNotIn(self.credential.encode(),result)
        self.assertEqual(self.requests,[])

    def test_closed_socket_is_unavailable_without_starting_any_service(self):
        self.bridge.close()
        with self.assertRaises(BridgeError):exchange(self.bridge.path,'GET','/health',None,1)
        # Do not close the same server twice in teardown.
        self.bridge.close=lambda:None


if __name__=='__main__':unittest.main()
