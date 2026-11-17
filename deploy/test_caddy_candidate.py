"""Regression tests for fail-closed image promotion and recovery boundaries."""
import argparse
import hashlib
import io
import importlib.util
import json
from pathlib import Path
import tempfile
import tarfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('caddy_candidate', Path(__file__).with_name('caddy_candidate.py'))
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)
TOKEN = '20261117T010000Z-1234abcd'
OLD_ID = 'sha256:' + 'a' * 64
NEW_ID = 'sha256:' + 'b' * 64


class CaddyChangeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.patch = patch.object(app, 'BASE', self.root)
        self.patch.start()
        (self.root / TOKEN).mkdir()

    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()

    def test_archive_mismatch_cannot_invoke_docker(self):
        archive = self.root / 'image.tar'
        archive.write_bytes(b'not-the-reviewed-archive')
        args = argparse.Namespace(image_id=NEW_ID, archive=str(archive), archive_sha256='c' * 64)
        with patch.object(app, 'run') as command:
            with self.assertRaisesRegex(RuntimeError, 'checksum mismatch'):
                app.import_image(args)
            command.assert_not_called()

    def test_baseline_rehearsal_cannot_promote(self):
        (self.root / TOKEN / 'stage-result.json').write_text(json.dumps({'eligible_for_promotion': False}))
        with patch.object(app, 'run') as command, patch.object(app, 'inspect') as inspect:
            with self.assertRaisesRegex(RuntimeError, 'Baseline-only'):
                app.promote_locked(argparse.Namespace(change_id=TOKEN))
            command.assert_not_called()
            inspect.assert_not_called()

    def test_production_drift_cannot_stop_container(self):
        record = {'eligible_for_promotion': True, 'previous_image_id': OLD_ID, 'config_sha256': 'c' * 64}
        (self.root / TOKEN / 'stage-result.json').write_text(json.dumps(record))
        with patch.object(app, 'inspect', return_value={'Image': NEW_ID}), \
                patch.object(app, 'expected_topology', return_value={}), \
                patch.object(app, 'run') as command:
            with self.assertRaisesRegex(RuntimeError, 'drift'):
                app.promote_locked(argparse.Namespace(change_id=TOKEN))
            command.assert_not_called()

    def test_interruption_before_rename_recovers_original_container(self):
        record = {'state': 'prepared', 'previous_container': 'velar-caddy-previous-' + TOKEN.lower(),
                  'previous_container_id': 'original-container-id', 'candidate_image_id': NEW_ID,
                  'baseline': {}}
        (self.root / TOKEN / 'promotion.json').write_text(json.dumps(record))
        output = argparse.Namespace(returncode=0, stdout=json.dumps([
            {'Id': 'original-container-id', 'State': {'Running': False}}]))
        with patch.object(app.subprocess, 'run', return_value=output), \
                patch.object(app, 'run') as command, \
                patch.object(app, 'wait_healthy', return_value={}), \
                patch.object(app, 'compare_health'):
            app.rollback(TOKEN, automatic=True)
            command.assert_called_once_with(['docker', 'start', app.LIVE])
        saved = json.loads((self.root / TOKEN / 'promotion.json').read_text())
        self.assertEqual(saved['state'], 'rolled_back')

    def test_rollback_refuses_unrelated_active_container(self):
        record = {'state': 'prepared', 'previous_container': 'velar-caddy-previous-' + TOKEN.lower(),
                  'previous_container_id': 'original-container-id', 'candidate_image_id': NEW_ID}
        (self.root / TOKEN / 'promotion.json').write_text(json.dumps(record))
        output = argparse.Namespace(returncode=0, stdout=json.dumps([
            {'Id': 'unrelated-container-id', 'Image': 'sha256:' + 'c' * 64}]))
        with patch.object(app.subprocess, 'run', return_value=output), \
                patch.object(app, 'inspect', return_value={'Id': 'original-container-id'}), \
                patch.object(app, 'run') as command:
            with self.assertRaisesRegex(RuntimeError, 'Unexpected active proxy'):
                app.rollback(TOKEN)
            command.assert_not_called()

    def test_successful_health_marker_disarms_deadman(self):
        (self.root / TOKEN / 'promotion.json').write_text(json.dumps({'state': 'healthy'}))
        with patch.object(app, 'run') as command, patch.object(app, 'inspect') as inspect:
            app.rollback(TOKEN, automatic=True)
            command.assert_not_called()
            inspect.assert_not_called()

    def test_invalid_change_id_cannot_escape_state_directory(self):
        with self.assertRaises(ValueError):
            app.state_dir('../../production')

    def test_timeout_does_not_disclose_arguments(self):
        argv = ['docker', 'run', '--env', 'EXAMPLE_SECRET=sensitive-marker']
        with patch.object(app.subprocess, 'run', side_effect=app.subprocess.TimeoutExpired(argv, 1)):
            with self.assertRaises(RuntimeError) as caught:
                app.run(argv)
        self.assertNotIn('sensitive-marker', str(caught.exception))

    def test_failed_atomic_replace_preserves_previous_recovery_record(self):
        target = self.root / TOKEN / 'promotion.json'
        target.write_text('{"state":"prepared"}')
        with patch.object(app.os, 'replace', side_effect=OSError('injected failure')):
            with self.assertRaises(OSError):
                app.write_json(target, {'state': 'healthy'})
        self.assertEqual(json.loads(target.read_text()), {'state': 'prepared'})

    def test_deadman_is_armed_before_stop_and_start_failure_rolls_back(self):
        config = self.root / 'Caddyfile'
        config.write_text('reviewed configuration')
        for directory in ('data', 'config'):
            (self.root / directory).mkdir()
        record = {'eligible_for_promotion': True, 'previous_image_id': OLD_ID,
                  'candidate_image_id': NEW_ID, 'config_sha256': app.file_hash(config), 'baseline': {}}
        (self.root / TOKEN / 'stage-result.json').write_text(json.dumps(record))
        live = {'Id': 'old-container', 'Image': OLD_ID, 'Config': {'Env': [], 'Cmd': []},
                'HostConfig': {'LogConfig': {}}}
        mounts = {dest: {'Source': str(self.root / dest.lstrip('/'))} for dest in ('/data', '/config')}
        events = []
        def command(argv, **kwargs):
            events.append(argv[:2])
            if argv[:2] == ['docker', 'run']:
                raise RuntimeError('injected launch failure')
            return ''
        with patch.object(app, 'CONFIG', config), \
                patch.object(app, 'inspect', side_effect=[live, {'Config': {'Env': []}}]), \
                patch.object(app, 'expected_topology', return_value=mounts), \
                patch.object(app, 'healthy', return_value={}), \
                patch.object(app, 'compare_health'), \
                patch.object(app, 'private_dir', side_effect=lambda path: path.mkdir(parents=True, exist_ok=True)), \
                patch.object(app, 'arm_guard', side_effect=lambda *_: events.append(['guard', 'armed'])), \
                patch.object(app, 'run', side_effect=command), \
                patch.object(app, 'rollback') as rollback:
            with self.assertRaisesRegex(RuntimeError, 'injected launch failure'):
                app.promote_locked(argparse.Namespace(change_id=TOKEN))
            rollback.assert_called_once_with(TOKEN)
        self.assertLess(events.index(['guard', 'armed']), events.index(['docker', 'stop']))

    def test_deadman_uses_independent_systemd_timer_and_automatic_recovery(self):
        metadata = argparse.Namespace(st_uid=0, st_mode=0o100700)
        with patch.object(app.Path, 'stat', return_value=metadata), \
                patch.object(app, 'run') as command:
            app.arm_guard(TOKEN, 'reviewed-guard-unit')
        argv = command.call_args.args[0]
        self.assertEqual(argv[0], 'systemd-run')
        self.assertIn('--on-active=180s', argv)
        self.assertEqual(argv[-4:], ['rollback', '--change-id', TOKEN, '--automatic'])

    def archive_fixture(self, *, corrupt_layer=False, corrupt_config=False, corrupt_manifest=False):
        layer = b'synthetic-layer-content'
        layer_digest = hashlib.sha256(layer).hexdigest()
        config = json.dumps({'rootfs': {'diff_ids': ['sha256:' + layer_digest]}, 'config': {}}).encode()
        config_digest = hashlib.sha256(config).hexdigest()
        manifest = json.dumps({'schemaVersion': 2,
                              'config': {'digest': 'sha256:' + config_digest, 'size': len(config)},
                              'layers': [{'digest': 'sha256:' + layer_digest, 'size': len(layer),
                                          'mediaType': 'application/vnd.oci.image.layer.v1.tar'}]}).encode()
        manifest_digest = hashlib.sha256(manifest).hexdigest()
        members = {
            'manifest.json': json.dumps([{'Config': 'blobs/sha256/' + config_digest,
                                         'Layers': ['blobs/sha256/' + layer_digest]}]).encode(),
            'index.json': json.dumps({'manifests': [{'digest': 'sha256:' + manifest_digest,
                                                    'size': len(manifest)}]}).encode(),
            'blobs/sha256/' + config_digest: config + (b' ' if corrupt_config else b''),
            'blobs/sha256/' + manifest_digest: manifest + (b' ' if corrupt_manifest else b''),
            'blobs/sha256/' + layer_digest: layer + (b' ' if corrupt_layer else b''),
        }
        archive = self.root / 'synthetic.tar'
        with tarfile.open(archive, 'w') as output:
            for name, body in members.items():
                info = tarfile.TarInfo(name)
                info.size = len(body)
                output.addfile(info, io.BytesIO(body))
        return archive, 'sha256:' + config_digest, 'sha256:' + manifest_digest

    def test_archive_maps_verified_config_to_distinct_containerd_manifest(self):
        archive, config, manifest = self.archive_fixture()
        result = app.archive_identity(archive, config)
        self.assertEqual(result['config_digest'], config)
        self.assertEqual(result['manifest_digest'], manifest)
        self.assertNotEqual(config, manifest)

    def test_modified_layer_is_rejected(self):
        archive, config, _ = self.archive_fixture(corrupt_layer=True)
        with self.assertRaisesRegex(RuntimeError, 'layer content hash mismatch'):
            app.archive_identity(archive, config)

    def test_modified_config_is_rejected(self):
        archive, config, _ = self.archive_fixture(corrupt_config=True)
        with self.assertRaisesRegex(RuntimeError, 'config content hash mismatch'):
            app.archive_identity(archive, config)

    def test_modified_oci_manifest_is_rejected(self):
        archive, config, _ = self.archive_fixture(corrupt_manifest=True)
        with self.assertRaisesRegex(RuntimeError, 'manifest content hash mismatch'):
            app.archive_identity(archive, config)


if __name__ == '__main__':
    unittest.main()
