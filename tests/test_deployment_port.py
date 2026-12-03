"""Host lifecycle regression tests; Docker commands are simulated."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'


class DeploymentPortTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.scripts = self.root / 'scripts'
        self.scripts.mkdir()
        for name in ('common.sh', 'bootstrap.sh', 'publish.sh', 'update.sh', 'validate-compose.py'):
            shutil.copy(SCRIPTS / name, self.scripts)
        for helper in ('bootstrap.sh', 'publish.sh', 'update.sh'):
            (self.scripts / helper).chmod(0o755)
        self.private = self.root / 'private'
        self.private.mkdir()
        self.settings = self.private / 'settings.env'
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ('NEON_ROOT', 'NEON_PORT', 'NEON_OPERATIONS_PORT')}
        self.env['NEON_ROOT'] = str(self.root)

    def run_shell(self, *args, **env):
        return subprocess.run(['bash', *args], cwd=self.root,
                              env={**self.env, **env}, text=True,
                              capture_output=True, timeout=5)

    def port(self, **env):
        return self.run_shell('-c', 'set -eu; source scripts/common.sh; printf "%s" "$NEON_PORT"', **env)

    def test_port_saved_across_independent_shells(self):
        self.assertEqual(self.port(NEON_OPERATIONS_PORT='8888').stdout, '8888')
        self.assertEqual(self.run_shell('scripts/bootstrap.sh', NEON_PORT='8888').returncode, 0)
        self.assertEqual(self.port().stdout, '8888')
        self.assertEqual(self.port(NEON_PORT='8080').stdout, '8888')
        self.assertIn('LOCAL_URL=http://localhost:8888', self.settings.read_text())

    def test_literal_origin_formats_and_untrusted_values(self):
        for value in ('http://localhost:8888', '"http://127.0.0.1:8888" # note',
                      "'http://localhost:8888/'", 'http://localhost:8888   '):
            self.settings.write_text(f'ORG_NAME=Example Organization\nLOCAL_URL={value}\nGOOGLE_CLIENT_SECRET=$(touch injected)\n')
            result = self.port()
            self.assertEqual((result.returncode, result.stdout), (0, '8888'), result.stderr)
        self.assertFalse((self.root / 'injected').exists())
        for value in ('http://localhost:65536', 'http://localhost:0', 'http://remote.example:8888',
                      'https://localhost:8888', '$(touch injected)', 'http://localhost:8888/path'):
            self.settings.write_text(f'LOCAL_URL={value}\n')
            self.assertNotEqual(self.port().returncode, 0, value)
        self.settings.write_text('LOCAL_URL=http://localhost:8080\nLOCAL_URL=http://localhost:8888\n')
        self.assertNotEqual(self.port().returncode, 0)
        self.assertFalse((self.root / 'injected').exists())

    def test_publication_does_not_recreate_running_app(self):
        self.settings.write_text('LOCAL_URL=http://localhost:8888\n')
        docker = self.root / 'docker'
        docker.write_text('''#!/bin/bash
printf '%s port=%s\\n' "$*" "$NEON_PORT" >> "$CALL_LOG"
case "$*" in
  'compose --profile publication config --format json') python3 -c 'import json,os; print(json.dumps({"services":{"app":{"environment":{"LOCAL_URL":"http://localhost:8888","PORT":"8080","PUBLIC_PROXY_PORT":"8081"},"ports":[{"host_ip":"127.0.0.1","published":"8888","target":8080}]},"tailscale":{"volumes":[{"type":"bind","source":os.environ["NEON_ROOT"]+"/private/tailscale-config","target":"/config","read_only":True}]}}}))';;
  'compose ps --status running -q app') echo app-id;;
  'compose port app 8080') echo "127.0.0.1:${BINDING:-8888}";;
  'compose --profile publication exec -T tailscale tailscale status --json') echo '{}';;
  'compose --profile publication exec -T tailscale tailscale serve status --json') echo '{}';;
  'compose --profile publication exec -T tailscale tailscale debug prefs') echo '{}';;
  'compose exec -T app python -m neon_core.publication origin') cat >/dev/null; echo https://node.example.ts.net;;
  'compose exec -T app python -m neon_core.publication empty'|'compose exec -T app python -m neon_core.publication prefs') cat >/dev/null;;
  *) true;;
esac
''')
        docker.chmod(0o755)
        log = self.root / 'calls'
        env = {'PATH': str(self.root) + ':' + self.env['PATH'], 'CALL_LOG': str(log)}
        result = self.run_shell('scripts/publish.sh', 'init', **env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('compose up -d --no-recreate --wait app port=8888', log.read_text())
        self.assertNotIn('compose up -d --wait app', log.read_text())
        log.write_text('')
        result = self.run_shell('scripts/publish.sh', 'init', **env, BINDING='8080')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('differs from app binding', result.stderr)
        self.assertNotIn('compose up -d', log.read_text())
