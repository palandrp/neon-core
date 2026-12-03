"""Validate Compose output, with a real Compose parser when available."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

CORE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('compose_validator', CORE / 'scripts/validate-compose.py')
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)


class ComposeConfigTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='neon product ')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.origin = 'https://node.example.ts.net'
        self.config = {'services': {
            'app': {'environment': {'LOCAL_URL': 'http://localhost:8888', 'PORT': '8080',
                                    'PUBLIC_PROXY_PORT': '8081', 'PUBLIC_URL': self.origin,
                                    'GOOGLE_CLIENT_ID': 'synthetic-id', 'GOOGLE_CLIENT_SECRET': 'synthetic-secret'},
                    'ports': [{'host_ip': '127.0.0.1', 'published': '8888', 'target': 8080}]},
            'tailscale': {'volumes': [{'type': 'bind', 'source': str(self.root / 'private/tailscale-config'),
                                       'target': '/config', 'read_only': True}]}}}

    def test_valid_config_and_local_mode(self):
        validator.check(self.config, self.root, 8888, True, self.origin)
        for k in ('PUBLIC_URL', 'GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET'):
            del self.config['services']['app']['environment'][k]
        validator.check(self.config, self.root, 8888)
        with self.assertRaisesRegex(ValueError, 'PUBLIC_URL missing'):
            validator.check(self.config, self.root, 8888, True)

    def test_reject_wrong_path_port_or_credentials(self):
        for key in ('LOCAL_URL', 'PUBLIC_URL', 'GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET'):
            cfg = copy.deepcopy(self.config)
            del cfg['services']['app']['environment'][key]
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                validator.check(cfg, self.root, 8888, True, self.origin)
        cfg = copy.deepcopy(self.config)
        cfg['services']['tailscale']['volumes'][0]['source'] = str(self.root / 'core/deploy/private/tailscale-config')
        with self.assertRaisesRegex(ValueError, 'configuration mount'):
            validator.check(cfg, self.root, 8888)
        cfg = copy.deepcopy(self.config)
        cfg['services']['app']['ports'][0]['published'] = '8080'
        with self.assertRaisesRegex(ValueError, 'port binding'):
            validator.check(cfg, self.root, 8888)
        with self.assertRaisesRegex(ValueError, 'enrolled Tailscale origin'):
            validator.check(self.config, self.root, 8888, True, 'https://other.example.ts.net')

    def test_real_compose_extends(self):
        if not shutil.which('docker') or subprocess.run(['docker', 'compose', 'version'], capture_output=True).returncode:
            self.skipTest('Docker Compose unavailable')
        (self.root / 'core/deploy').mkdir(parents=True)
        shutil.copy(CORE / 'deploy/compose.yaml', self.root / 'core/deploy')
        shutil.copy(CORE / 'examples/workspace/compose.yaml', self.root)
        private = self.root / 'private'
        (private / 'tailscale-config').mkdir(parents=True)
        (private / 'settings.env').write_text('LOCAL_URL=http://localhost:8888\nPUBLIC_URL='+self.origin+'\nGOOGLE_CLIENT_ID=synthetic-id\nGOOGLE_CLIENT_SECRET=synthetic-secret\n')
        (private / 'tailscale.env').write_text('TS_HOSTNAME=synthetic-node\n')
        env = {**os.environ, 'NEON_ROOT': str(self.root), 'NEON_PORT': '8888'}
        command = ['docker', 'compose', '--profile', 'publication', 'config', '--format', 'json']
        result = subprocess.run(command, cwd=self.root, env=env, check=True, capture_output=True, text=True)
        config = json.loads(result.stdout)
        validator.check(config, self.root, 8888, True, self.origin)
        self.assertEqual(config['services']['tailscale']['environment']['TS_HOSTNAME'], 'synthetic-node')
        (private / 'settings.env').unlink()
        result = subprocess.run(command, cwd=self.root, env=env, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
