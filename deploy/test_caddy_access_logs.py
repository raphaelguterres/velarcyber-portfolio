"""Offline regression checks for the private access-log change boundary."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
spec = importlib.util.spec_from_file_location('caddy_access_logs', Path(__file__).with_name('caddy_access_logs.py'))
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)
CHANGE_ID = '20261117T020900Z-1234abcd'
ORIGINAL = 'velarcyber.com, www.velarcyber.com {\n    reverse_proxy 127.0.0.1:8091\n}\n'


class AccessLogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.base_patch = patch.object(app, 'BASE', self.root)
        self.base_patch.start()
        (self.root / CHANGE_ID).mkdir()

    def tearDown(self):
        self.base_patch.stop()
        self.temp.cleanup()

    def test_configuration_preserves_existing_routes_and_bounds_retention(self):
        result = app.config_text(ORIGINAL)
        self.assertIn('reverse_proxy 127.0.0.1:8091', result)
        for expected in ('request delete', 'resp_headers delete', 'user_id delete', 'err_trace delete',
                         'roll_size 2MiB', 'roll_keep 3', 'roll_keep_for 72h', 'roll_interval 24h', 'mode 0640'):
            self.assertIn(expected, result)
        self.assertEqual(result.count('log velar_access'), 1)
        self.assertNotIn('velar-log-path-marker-failure', result)

    def test_duplicate_or_unreviewed_config_is_rejected(self):
        for content in (app.config_text(ORIGINAL), ORIGINAL + ORIGINAL, 'unreviewed.example { }'):
            with self.assertRaises(RuntimeError):
                app.config_text(content)

    def test_existing_directory_is_never_repurposed(self):
        path = self.root / 'existing'
        path.mkdir()
        marker = path / 'preserve.txt'
        marker.write_text('existing content')
        with self.assertRaisesRegex(RuntimeError, 'existing log directory'):
            app.provision_directory(path)
        self.assertEqual(marker.read_text(), 'existing content')

    def test_drift_is_refused_before_host_group_or_directory_mutation(self):
        evidence = {'previous_container_id': 'approved-container', 'image_id': 'approved-image'}
        (self.root / CHANGE_ID / 'stage-result.json').write_text(json.dumps(evidence))
        with patch.object(app.common, 'inspect', return_value={'Id': 'unreviewed-container', 'Image': 'other'}), \
                patch.object(app.common, 'expected_topology'), \
                patch.object(app, 'provision_directory') as directory, \
                patch.object(app.common, 'run') as command:
            with self.assertRaisesRegex(RuntimeError, 'Drift'):
                app.apply_locked(CHANGE_ID)
            directory.assert_not_called()
            command.assert_not_called()

    def test_success_disarms_automatic_rollback(self):
        (self.root / CHANGE_ID / 'promotion.json').write_text(json.dumps({'state': 'healthy'}))
        with patch.object(app.common, 'run') as command:
            app.rollback(CHANGE_ID, automatic=True)
            command.assert_not_called()

    def test_invalid_id_cannot_escape_private_state(self):
        with self.assertRaises(ValueError):
            app.directory('../../certificates')

    def test_private_field_cannot_pass_schema_check(self):
        path = self.root / 'logs'
        path.mkdir()
        event = {'ts': 1, 'logger': app.LOGGER, 'level': 'info', 'msg': 'handled request',
                 'http_status': 200, 'duration': 0.1, 'size': 1, 'request': {'remote_ip': '192.0.2.1'}}
        (path / 'access.jsonl').write_text(json.dumps(event) + '\n')
        real_stat = Path.stat
        def fake_stat(current, *args, **kwargs):
            original = real_stat(current, *args, **kwargs)
            if current.name != 'access.jsonl':
                return original
            from types import SimpleNamespace
            return SimpleNamespace(st_mode=0o100640, st_uid=0, st_gid=app.GID)
        with patch.object(Path, 'stat', fake_stat):
            with self.assertRaisesRegex(RuntimeError, 'unreviewed fields'):
                app.validate_logs(path)

    def test_marker_in_any_field_is_rejected(self):
        path = self.root / 'logs'
        path.mkdir()
        (path / 'access.jsonl').write_text('{"msg":"velar-log-auth-marker"}\n')
        real_stat = Path.stat
        def fake_stat(current, *args, **kwargs):
            original = real_stat(current, *args, **kwargs)
            if current.name != 'access.jsonl':
                return original
            from types import SimpleNamespace
            return SimpleNamespace(st_mode=0o100640, st_uid=0, st_gid=app.GID)
        with patch.object(Path, 'stat', fake_stat):
            with self.assertRaisesRegex(RuntimeError, 'private value leaked'):
                app.validate_logs(path)


if __name__ == '__main__':
    unittest.main()
