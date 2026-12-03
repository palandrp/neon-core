"""Validate resolved Compose configuration without displaying environment values."""
import argparse
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit


def check(config, root, port, oauth=False, origin=None):
    services = config['services']
    app, sidecar = services['app'], services['tailscale']
    env = app['environment']
    local = urlsplit(env.get('LOCAL_URL') or '')
    if (local.scheme != 'http' or local.hostname not in ('localhost', '127.0.0.1', '::1')
            or (local.port if local.port is not None else 80) != port
            or local.path not in ('', '/') or local.query or local.fragment or local.username or local.password):
        raise ValueError('LOCAL_URL missing or inconsistent with the configured host port.')
    ports = app.get('ports', [])
    if len(ports) != 1 or not any(p.get('host_ip') == '127.0.0.1' and str(p.get('published')) == str(port)
                                  and str(p.get('target')) == '8080' and p.get('protocol', 'tcp') == 'tcp' for p in ports):
        raise ValueError('App port binding does not match LOCAL_URL.')
    if str(env.get('PORT')) != '8080' or str(env.get('PUBLIC_PROXY_PORT')) != '8081':
        raise ValueError('Unexpected application listener ports.')
    mount = [v for v in sidecar.get('volumes', []) if v.get('target') == '/config']
    if (len(mount) != 1 or mount[0].get('type') != 'bind' or not mount[0].get('read_only')
            or not Path(mount[0].get('source', '')).is_absolute()
            or Path(mount[0]['source']).resolve() != (root / 'private/tailscale-config').resolve()):
        raise ValueError('Tailscale configuration mount does not point to the product private directory.')
    public = (env.get('PUBLIC_URL') or '').rstrip('/')
    if oauth or public:
        for key in ('PUBLIC_URL', 'GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET'):
            if not env.get(key):
                raise ValueError(f'{key} missing from resolved app environment.')
        parsed = urlsplit(public)
        if (parsed.scheme != 'https' or not parsed.hostname or parsed.path or parsed.query or parsed.fragment
                or parsed.username or parsed.password):
            raise ValueError('PUBLIC_URL must be an HTTPS origin.')
        if origin and public != origin:
            raise ValueError('PUBLIC_URL does not match the enrolled Tailscale origin.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--oauth', action='store_true')
    parser.add_argument('--origin')
    args = parser.parse_args()
    try:
        check(json.load(sys.stdin), Path(os.environ['NEON_ROOT']), int(os.environ['NEON_PORT']), args.oauth, args.origin)
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError):
        raise SystemExit('Compose preflight failed: incomplete or invalid resolved configuration.') from None
    except ValueError as exc:
        # urllib's error strings may include configuration values; report only our own fixed messages.
        message = str(exc)
        if not message.startswith(('LOCAL_URL ', 'App port ', 'Unexpected application ', 'Tailscale configuration ',
                                   'PUBLIC_URL ', 'GOOGLE_CLIENT_ID ', 'GOOGLE_CLIENT_SECRET ')):
            message = 'Invalid configuration value.'
        raise SystemExit('Compose preflight failed: ' + message) from None
    print('Compose preflight OK.')


if __name__ == '__main__':
    main()
