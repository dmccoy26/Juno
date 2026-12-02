import contextlib
import io
import json
from pathlib import Path
import shutil
import unittest
from unittest.mock import patch
from uuid import uuid4
from juno import cli


class CLITests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[2] / 'tmp' / ('cli-test-' + uuid4().hex)
        self.root.mkdir(parents=True)
        self.path = self.root / 'connection.json'
        self.write()

    def tearDown(self):
        shutil.rmtree(self.root)

    def write(self, url='http://127.0.0.1:18765'):
        self.path.write_text(json.dumps({'url': url, 'token': '-'.join(('fictional', 'credential'))}))
        self.path.chmod(0o600)

    def run_cli(self, *args, text=''):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), patch('sys.stdin', io.StringIO(text)):
            result = cli.main(['--connection', str(self.path), *args])
        return result, out.getvalue(), err.getvalue()

    def test_reads_use_only_selected_get_endpoints(self):
        cases = [('status', '/health'), ('sources', '/v1/integrations'), ('tasks', '/v1/taskdock'),
                 ('routines', '/v1/recurring'), ('conversations', '/v1/conversations')]
        with patch.object(cli, 'call', return_value={'saved': True}) as call:
            for command, path in cases:
                self.assertEqual(self.run_cli(command)[0], 0)
                self.assertEqual(call.call_args.args[2:5], ('GET', path, None))

    def test_report_reads_saved_version_without_preparing(self):
        with patch.object(cli, 'call', return_value={}) as call:
            self.run_cli('report', 'dean', '2030-01-07')
            self.assertEqual(call.call_args.args[3], '/v1/planning/weekly-draft/2030-01-07')
            self.run_cli('report', 'chairs', '2030-01-07')
            self.assertEqual(call.call_args.args[3], '/v1/planning/chairs-draft/2030-01-07')

    def test_send_requires_write_flag_and_retains_retry_identity(self):
        ident, retry = str(uuid4()), str(uuid4())
        with patch.object(cli, 'call', return_value={'text': 'saved'}) as call:
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.run_cli('send', ident, '--request-id', retry, text='Chair emails were sent')
            call.assert_not_called()
            for _ in range(2):
                self.assertEqual(self.run_cli('send', ident, '--request-id', retry, '--allow-write', text='Chair emails were sent')[0], 0)
                self.assertEqual(call.call_args.args[4], {'text': 'Chair emails were sent', 'request_id': retry, 'meeting_mode': False})

    def test_insecure_urls_and_invalid_tokens_fail_without_network(self):
        with patch.object(cli, 'call') as call:
            for url in ['http://192.0.2.10', 'https://user:password@example.test', 'https://example.test/?token=hidden',
                        'https://example.test/path', 'file:///tmp/test', 'https://example.test:bad']:
                self.write(url)
                rc, _, err = self.run_cli('status')
                self.assertEqual(rc, 1)
                self.assertNotIn('hidden', err)
            call.assert_not_called()
        self.write('https://example.test')
        self.assertEqual(cli.connection(self.path)[0], 'https://example.test')

    def test_public_file_symlink_and_directory_refused(self):
        self.path.chmod(0o644)
        with self.assertRaises(cli.CLIError): cli.connection(self.path)
        self.path.chmod(0o600)
        link = self.root / 'link';link.symlink_to(self.path)
        with self.assertRaises(cli.CLIError): cli.connection(link)
        with self.assertRaises(cli.CLIError): cli.connection(self.root)

    def test_oversized_message_is_not_silently_truncated(self):
        with patch.object(cli, 'call') as call:
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.run_cli('send', str(uuid4()), '--request-id', str(uuid4()), '--allow-write', text='a' * 6000 + ' ' * 20 + 'different action')
            call.assert_not_called()

    def test_errors_and_terminal_escape_are_sanitized(self):
        with patch.object(cli, 'call', return_value={'text': '\x1b[31mtext'}):
            self.assertNotIn('\x1b', self.run_cli('tasks')[1])
        with patch('urllib.request.OpenerDirector.open', side_effect=cli.error.URLError('fictional-credential')):
            rc, out, err = self.run_cli('status')
            self.assertEqual(rc, 1);self.assertEqual(out, '');self.assertNotIn('fictional-credential', err)

    def test_transport_disables_proxy_redirects_and_bounds_timeout(self):
        response = io.BytesIO(b'{"ok": true}')
        from email.message import Message
        response.headers = Message();response.headers['Content-Type'] = 'application/json'
        with patch.object(cli.request, 'build_opener') as build:
            build.return_value.open.return_value = response
            self.assertEqual(self.run_cli('status')[0], 0)
            self.assertIsInstance(build.call_args.args[0], cli.request.ProxyHandler)
            self.assertEqual(build.call_args.args[0].proxies, {})
            self.assertIsInstance(build.call_args.args[1], cli.NoRedirect)
            self.assertEqual(build.return_value.open.call_args.kwargs['timeout'], 30)
        with self.assertRaises(cli.CLIError):
            cli.NoRedirect().redirect_request(None, None, 302, '', {}, 'https://example.test')


if __name__ == '__main__':
    unittest.main()
