"""Tests for the Home Assistant integration's pure logic and its read-only guarantees. Home Assistant itself is not installed here,
so the platform code is checked statically (it parses, exposes only sensor and binary_sensor, and has no write path)."""
import ast, importlib.util, io, json, unittest, zipfile
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent / 'custom_components' / 'napoleon_prestige'
spec = importlib.util.spec_from_file_location('np_parsing', PKG / 'parsing.py'); P = importlib.util.module_from_spec(spec); spec.loader.exec_module(P)
NOW = 1_800_000_000.0


def row(name, value, age=5, ts=True):
    return {'property': {'name': name, 'value': value, 'data_updated_at': (None if not ts else
            __import__('datetime').datetime.fromtimestamp(NOW - age, __import__('datetime').timezone.utc).isoformat())}}


class Rules(unittest.TestCase):
    def test_only_reads_and_the_one_login_post_are_allowed(self):
        self.assertTrue(P.allowed_request('POST', P.LOGIN_URL)); self.assertTrue(P.allowed_request('GET', P.DATA_URL + 'devices.json'))
        for m in ('PUT', 'DELETE', 'PATCH'):
            self.assertFalse(P.allowed_request(m, P.DATA_URL + 'dsns/X/properties.json'), m)
        self.assertFalse(P.allowed_request('POST', P.DATA_URL + 'dsns/X/properties/PWR_CNTRL/datapoints.json'))   # a write is a POST elsewhere
        self.assertFalse(P.allowed_request('POST', P.DATA_URL + 'dsns/X/commands.json')); self.assertFalse(P.allowed_request('GET', 'https://example.com/'))

    def test_platforms_are_read_only_and_no_write_code_exists(self):
        const = ast.parse((PKG / 'const.py').read_text())
        plats = [ast.literal_eval(n.value) for n in const.body if isinstance(n, ast.Assign) and n.targets[0].id == 'PLATFORMS'][0]
        self.assertEqual(plats, ['sensor', 'binary_sensor'])
        self.assertEqual({p.name for p in PKG.glob('*.py')} & {'switch.py', 'light.py', 'number.py', 'button.py', 'select.py', 'climate.py', 'fan.py', 'valve.py'}, set())
        for f in PKG.glob('*.py'):
            ast.parse(f.read_text())                                                    # every file at least parses
            src = f.read_text()
            for bad in ('async_turn_on', 'async_turn_off', 'async_set_native_value', 'async_press', 'datapoint', '"PUT"', "'PUT'", '.put(', '.delete('):
                self.assertNotIn(bad, src, f'{f.name}: {bad}')
        api = (PKG / 'api.py').read_text()
        self.assertEqual(sorted(set(__import__('re').findall(r'_call\("(\w+)"', api))), ['GET', 'POST'])

    def test_response_body_is_read_completely(self):
        src = (PKG / 'api.py').read_text()
        self.assertIn('iter_chunked', src); self.assertNotIn('content.read(', src)      # content.read(n) can return a partial body

    def test_steady_grill_stays_available_for_fifteen_minutes(self):
        c = ast.parse((PKG / 'const.py').read_text())
        stale = [ast.literal_eval(n.value) for n in c.body if isinstance(n, ast.Assign) and n.targets[0].id == 'STALE_SECONDS'][0]
        self.assertEqual(stale, 900)        # the real grill sends nothing for 5-10 minutes while the temperature holds steady

    def test_manifest(self):
        m = json.loads((PKG / 'manifest.json').read_text())
        self.assertEqual((m['domain'], m['iot_class'], m['config_flow'], m['requirements']), ('napoleon_prestige', 'cloud_polling', True, []))
        json.loads((PKG / 'strings.json').read_text()); json.loads((PKG / 'translations' / 'en.json').read_text())


class Parsing(unittest.TestCase):
    def props(self, *rows): return P.props_of(list(rows))

    def test_real_grill_shapes(self):
        p = self.props(row('PRB_TMP_MAIN', 175), row('PRB_TMP_ONE', None), row('PRB_TMP_FOUR', '{"w1":[9,9,0,0,0]}'), row('TNK_WGHT', 8700), row('CBNT_L', 0), row('TRGT_TMP_MAIN', '{"ptr":[4095]}'))
        self.assertEqual(P.reading(p, 'PRB_TMP_MAIN', NOW, -40, 450, True), (175.0, 5.0))
        self.assertEqual(P.reading(p, 'PRB_TMP_ONE', NOW, -40, 350), (None, 5.0))
        self.assertEqual(P.raw(p, 'PRB_TMP_FOUR'), {'w1': [9, 9, 0, 0, 0]}); self.assertIs(P.flag(p, 'CBNT_L'), False); self.assertIsNone(P.flag(p, 'KNOB_LGHT'))

    def test_zero_from_the_grill_is_no_reading_but_zero_on_a_probe_is_real(self):
        p = self.props(row('PRB_TMP_MAIN', 0), row('PRB_TMP_ONE', 0))
        self.assertIsNone(P.reading(p, 'PRB_TMP_MAIN', NOW, -40, 450, True)[0]); self.assertEqual(P.reading(p, 'PRB_TMP_ONE', NOW, -40, 350)[0], 0.0)

    def test_bad_values_rejected(self):
        for v in (True, float('nan'), float('inf'), '175', 4095, 900, -80, None, [1]):
            self.assertIsNone(P.temp_c(v, -40, 450), v)

    def test_missing_timestamp_has_no_age_and_duplicates_dropped(self):
        p = self.props(row('PRB_TMP_MAIN', 100, ts=False)); self.assertEqual(P.reading(p, 'PRB_TMP_MAIN', NOW, -40, 450), (100.0, None))
        self.assertNotIn('RSSI', self.props(row('RSSI', -60), row('RSSI', -70)))
        self.assertEqual(P.props_of('nope'), {}); self.assertEqual(P.props_of([1, {'x': 1}]), {})

    def test_age_never_negative_and_namespaced_names(self):
        p = self.props(row('dsn:PRB_TMP_MAIN', 100, age=-30)); self.assertEqual(P.reading(p, 'PRB_TMP_MAIN', NOW, -40, 450)[1], 0.0)

    def test_extract_defaults_reads_literals_without_running_code(self):
        def wheel(src):
            b = io.BytesIO()
            with zipfile.ZipFile(b, 'w') as z: z.writestr('pynapoleon/const.py', src)
            return b.getvalue()
        d = P.extract_defaults(wheel('import os\nos.system("boom")\nUS_APP_ID = "id-aaaaaaaa"\nUS_APP_SECRET = "secret-bbbbbbbb"\nEU_APP_ID = "id-eu-cccccc"\nEU_APP_SECRET = "sec-eu-dddddd"\n'))
        self.assertEqual(d, {'app_id': 'id-aaaaaaaa', 'app_secret': 'secret-bbbbbbbb'})
        with self.assertRaises(ValueError): P.extract_defaults(wheel('X = 1\n'))


if __name__ == '__main__':
    unittest.main()
