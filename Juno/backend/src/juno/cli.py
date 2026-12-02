"""Explicit HTTP client for an already running Juno; never starts services."""
import argparse
from datetime import date
import ipaddress
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import stat
import sys
import tomllib
from urllib import error, parse, request
from uuid import UUID
from .cli_bridge import BridgeError, exchange


class CLIError(Exception):
    pass


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise CLIError('Redirect refused; review the configured Juno address.')


def connection(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise CLIError('Connection file must be an owner-only regular file (chmod 600).')
            raw = stream.read(16385)
        if len(raw) > 16384:
            raise CLIError('Connection file is too large.')
        value = json.loads(raw)
        url, token = value['url'], value['token']
        if not isinstance(url, str) or not isinstance(token, str) or not 1 <= len(token) <= 256:
            raise ValueError()
        if any(ord(c) < 33 or ord(c) > 126 for c in token):
            raise ValueError()
        parts = parse.urlsplit(url)
        loopback = parts.hostname == 'localhost'
        if not loopback:
            try:
                loopback = ipaddress.ip_address(parts.hostname).is_loopback
            except ValueError:
                pass
        if (parts.scheme not in ('http', 'https') or not parts.hostname or parts.username is not None
                or parts.password is not None or parts.path not in ('', '/') or parts.query or parts.fragment
                or (parts.scheme == 'http' and not loopback)):
            raise ValueError()
        _ = parts.port
        return url.rstrip('/'), token
    except CLIError:
        raise
    except (OSError, ValueError, KeyError, TypeError):
        raise CLIError('Cannot read a valid private connection file. Expected url and token; HTTPS is required off localhost.') from None


def identifier(value):
    try:
        return str(UUID(value))
    except ValueError:
        raise argparse.ArgumentTypeError('Use a UUID.') from None


def day(value):
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError('Use YYYY-MM-DD.') from None


def call(url, token, method, path, body, timeout):
    opener = request.build_opener(request.ProxyHandler({}), NoRedirect())
    req = request.Request(url + path, method=method,
                          data=json.dumps(body).encode() if body is not None else None,
                          headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
    try:
        with opener.open(req, timeout=timeout) as response:
            if response.headers.get_content_type() != 'application/json':
                raise CLIError('Juno returned a non-JSON response.')
            raw = response.read(8 * 1024 * 1024 + 1)
            if len(raw) > 8 * 1024 * 1024:
                raise CLIError('Juno response exceeds the CLI limit; use a narrower command.')
            return json.loads(raw)
    except error.HTTPError as exc:
        # Response bodies can contain sensitive data; report only the status.
        raise CLIError(f'Juno returned HTTP {exc.code}. No automatic retry was made.') from None
    except (error.URLError, OSError, ValueError):
        raise CLIError('Juno could not be reached securely or returned invalid JSON. No automatic retry was made.') from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    manifest = Path(__file__).resolve().parents[2] / 'pyproject.toml'
    try:
        if manifest.is_file():
            release = 'source ' + tomllib.loads(manifest.read_text())['project']['version']
        else:
            release = version('juno-backend')
    except (PackageNotFoundError, OSError, ValueError, KeyError):
        release = 'development (version unavailable)'
    parser.add_argument('--version', action='version', version='Juno CLI ' + release)
    parser.add_argument('--connection', type=Path, help='Private JSON file containing url and token; credentials are never discovered.')
    parser.add_argument('--timeout', type=int, default=30, choices=range(1, 121), metavar='1..120')
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('status', 'sources', 'tasks', 'routines', 'conversations'):
        sub.add_parser(name)
    reports = sub.add_parser('report', help='Read a saved report; does not generate or send it.')
    reports.add_argument('audience', choices=('dean', 'chairs'))
    reports.add_argument('week', type=day)
    messages = sub.add_parser('messages')
    messages.add_argument('conversation', type=identifier)
    send = sub.add_parser('send', help='Explicitly submit stdin to an existing chat; can save memories, absences or sent confirmations.')
    send.add_argument('conversation', type=identifier)
    send.add_argument('--request-id', type=identifier, required=True, help='Keep the same UUID and text for a retry.')
    send.add_argument('--allow-write', action='store_true', help='Required acknowledgment that chat may change saved state.')
    send.add_argument('--meeting-mode', action='store_true')
    args = parser.parse_args(argv)
    method, body = 'GET', None
    paths = {'status': '/health', 'sources': '/v1/integrations', 'tasks': '/v1/taskdock',
             'routines': '/v1/recurring', 'conversations': '/v1/conversations'}
    if args.command == 'report':
        prefix = 'weekly-draft' if args.audience == 'dean' else 'chairs-draft'
        path = f'/v1/planning/{prefix}/{args.week}'
    elif args.command in ('messages', 'send'):
        path = f'/v1/conversations/{args.conversation}/messages'
        if args.command == 'send':
            if not args.allow_write:
                parser.error('send requires --allow-write; chat may change saved state.')
            raw = sys.stdin.read(6001)
            text = raw.strip()
            if not text or len(raw) > 6000:
                parser.error('Provide 1–6000 characters on stdin.')
            method = 'POST'
            body = {'text': text, 'request_id': args.request_id, 'meeting_mode': args.meeting_mode}
    else:
        path = paths[args.command]
    try:
        if args.connection:
            url, token = connection(args.connection)
            result = call(url, token, method, path, body, args.timeout)
        else:
            result = exchange(Path.home() / 'Library/Application Support/Juno/cli/socket', method, path, body, args.timeout)
        # Escaping prevents terminal control sequences in untrusted source text.
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 0
    except (CLIError, BridgeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
