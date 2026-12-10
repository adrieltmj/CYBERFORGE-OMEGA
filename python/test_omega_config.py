import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import patch

from omega_config import CONFIG_LIMIT, read_config, resolve_config
from omega_control import main


class ConfigurationTests(unittest.TestCase):
    def test_legacy_defaults(self):
        c = resolve_config()
        self.assertEqual((c.profile, c.port, c.next_port, c.db, c.plan_budget),
                         ('standard', 8765, False, 'omega-studio.sqlite3', 128))

    def test_profiles(self):
        for profile, credits in (('mobile', 32), ('balanced', 64), ('standard', 128)):
            self.assertEqual(resolve_config({'profile': profile}).plan_budget, credits)

    def test_explicit_precedence(self):
        c = resolve_config({'profile': 'mobile', 'port': 8765, 'next_port': True,
                            'db': 'sample.db', 'plan_budget': 20},
                           {'profile': 'balanced', 'port': 0, 'next_port': False})
        self.assertEqual((c.profile, c.port, c.next_port, c.db, c.plan_budget),
                         ('balanced', 0, False, 'sample.db', 20))
        self.assertEqual(resolve_config({'plan_budget': 20}, {'plan_budget': 40}).plan_budget, 40)

    def test_invalid_values(self):
        for options in ([], {'host': '0.0.0.0'}, {'port': True}, {'port': -1},
                        {'port': 65536}, {'next_port': 1}, {'profile': []},
                        {'profile': 'unknown'}, {'db': ''}, {'db': 'bad\0path'},
                        {'plan_budget': 0}, {'plan_budget': 129}, {'plan_budget': True}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                resolve_config(options)

    def test_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            resolve_config().port = 0

    def test_file_read_and_limits(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'configuration échantillon.json'
            path.write_text('{"profile":"mobile","port":0}', encoding='utf-8')
            self.assertEqual(resolve_config(read_config(path)).port, 0)
            for raw in (b'{"port":0,"port":1}', b'{"port":NaN}', b'{"profile":',
                        b'{"extra":1}', b' ' * (CONFIG_LIMIT + 1), b'\xff'):
                path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    read_config(path)

    def test_preview_does_not_start_server(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / 'new.db'
            args = ['omega_control', '--check-config', '--profile', 'mobile',
                    '--port', '0', '--db', str(db)]
            with patch('sys.argv', args), patch('omega_control.open_server') as server:
                with redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(main(), 0)
                server.assert_not_called()
            self.assertEqual(json.loads(output.getvalue())['plan_budget'], 32)
            self.assertFalse(db.exists())

    def test_invalid_config_rejected_before_start(self):
        with patch('sys.argv', ['omega_control', '--port', '-1']), \
                patch('omega_control.open_server') as server:
            with self.assertRaises(SystemExit) as ctx:
                main()
            self.assertEqual(ctx.exception.code, 1)
            server.assert_not_called()
