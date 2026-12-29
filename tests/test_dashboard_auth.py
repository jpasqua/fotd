import base64
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import app
import dashboard_auth_v1 as auth
from dashboard_auth_v1.__main__ import replace_password


def authorization(password):
    return 'Basic ' + base64.b64encode(('user:' + password).encode()).decode()


class DashboardAuthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = auth.make_hash('test-password')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / 'password'
        self.path.write_text(self.record + '\n')
        env = patch.dict(os.environ, {'DASHBOARD_PASSWORD_FILE': str(self.path),
                                      'FOTD_STATS_DIR': str(self.root / 'stats')})
        env.start()
        self.addCleanup(env.stop)

    def request(self, query='', credential=None, path='/', errors=None):
        result = []
        environ = {'PATH_INFO': path, 'QUERY_STRING': query, 'wsgi.errors': errors or io.StringIO()}
        if credential is not None:
            environ['HTTP_AUTHORIZATION'] = credential
        body = b''.join(app.application(environ, lambda status, headers: result.append((status, dict(headers)))))
        return result[0][0], result[0][1], body

    def test_dashboard_and_sections_require_auth(self):
        for query in ('view=stats', 'view=stats&period=30', 'view=stats&section=facts',
                      'view=stats&period=30&section=facts', 'view=stats&view=other',
                      'view=stats&period=bogus', 'view=stats&section=bad', 'view=stats&section=&section=facts', 'view=%73tats'):
            with self.subTest(query=query):
                status, headers, _ = self.request(query)
                self.assertEqual(status, '401 Unauthorized')
                self.assertIn('Basic', headers['WWW-Authenticate'])
                self.assertEqual(headers['Cache-Control'], 'no-store')
                self.assertEqual(self.request(query, authorization('wrong'))[0], '401 Unauthorized')
        for query in ('view=stats', 'view=stats&period=30', 'view=stats&section=facts',
                      'view=stats&period=30&section=facts', 'view=stats&view=other',
                      'view=stats&period=30&period=bad', 'view=stats&section=facts&section=bad'):
            status, headers, _ = self.request(query, authorization('test-password'))
            self.assertEqual(status, '200 OK')
            self.assertEqual(headers['Cache-Control'], 'no-store')
        for query in ('view=stats&period=bad', 'view=stats&section=bad'):
            status, headers, _ = self.request(query, authorization('test-password'))
            self.assertEqual(status, '400 Bad Request')
            self.assertEqual(headers['Cache-Control'], 'no-store')
        for query in ('view=other&view=stats', 'view=&view=stats', 'view=stats%00', 'view=%ZZ'):
            self.assertEqual(self.request(query)[0], '200 OK')

    def test_invalid_headers_and_public_routes(self):
        for header in ('Basic !!', 'Bearer abc', 'Basic Og==', 'Basic', 'Basic ' + 'A' * 5000):
            self.assertEqual(self.request('view=stats', header)[0], '401 Unauthorized')
        for path in ('/', '/api/categories', '/api/fact', '/static/style.css', '/image-view'):
            self.assertEqual(self.request(path=path)[0], '200 OK')

    def test_configuration_failure_and_default(self):
        for value in ('', 'relative', str(self.root / 'missing'), str(self.root)):
            with patch.dict(os.environ, {'DASHBOARD_PASSWORD_FILE': value}):
                status, headers, _ = self.request('view=stats', authorization('test-password'))
                self.assertEqual(status, '503 Service Unavailable')
                self.assertEqual(headers['Cache-Control'], 'no-store')
                self.assertEqual(self.request(path='/api/categories')[0], '200 OK')
        for content in ('', 'broken', 'pbkdf2-sha256-v1$9999999$' + '00' * 16 + '$' + '00' * 32):
            self.path.write_text(content)
            self.assertEqual(self.request('view=stats')[0], '503 Service Unavailable')
        self.path.write_text(self.record)
        with patch('dashboard_auth_v1.Path.open', side_effect=PermissionError('denied')):
            self.assertEqual(self.request('view=stats')[0], '503 Service Unavailable')
        (self.root / '.dashboard_password').write_text(self.record)
        with patch.dict(os.environ, {'HOME': str(self.root)}):
            del os.environ['DASHBOARD_PASSWORD_FILE']
            self.assertEqual(self.request('view=stats', authorization('test-password'))[0], '200 OK')

    def test_unavailable_or_broken_component(self):
        for component in (None,):
            with patch.object(app, 'dashboard_auth', component):
                self.assertEqual(self.request('view=stats')[0], '503 Service Unavailable')
                self.assertEqual(self.request()[0], '200 OK')
        with patch.object(app.dashboard_auth, 'check', side_effect=RuntimeError('secret')):
            errors = io.StringIO()
            status, headers, body = self.request('view=stats', authorization('test-password'), errors=errors)
            self.assertEqual(status, '503 Service Unavailable')
            self.assertEqual(headers['Cache-Control'], 'no-store')
            self.assertNotIn(b'secret', body)
            self.assertEqual(errors.getvalue(), '')
        code = "import sys; sys.modules['dashboard_auth_v1']=None; import app; r=[]; app.application({'PATH_INFO':'/','QUERY_STRING':'view=stats'},lambda s,h:r.append(s)); assert r==['503 Service Unavailable']; r=[]; app.application({'PATH_INFO':'/'},lambda s,h:r.append(s)); assert r==['200 OK']"
        result = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_rotation_and_interrupted_replacement(self):
        with patch('dashboard_auth_v1.__main__.os.replace', side_effect=OSError('failure')):
            with self.assertRaises(OSError):
                replace_password(self.path, 'new-password')
        self.assertEqual(self.request('view=stats', authorization('test-password'))[0], '200 OK')
        replace_password(self.path, 'new-password')
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.request('view=stats', authorization('test-password'))[0], '401 Unauthorized')
        self.assertEqual(self.request('view=stats', authorization('new-password'))[0], '200 OK')


if __name__ == '__main__':
    unittest.main()
