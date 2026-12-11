import io
import unittest
from unittest.mock import patch, Mock
from omega_updates import check_update, package_version, version_tuple, LIMIT, URL, NoRedirect


class UpdateTests(unittest.TestCase):
    def test_manifest(self):
        self.assertEqual(package_version(b'[package]\nversion = "0.37.0"\n[dependencies]\nversion = "9.0.0"\n'),'0.37.0')

    def test_invalid(self):
        for raw in (b'',b'[package]\nversion="x"',b'[package]\nversion="1.0.0"\nversion="2.0.0"',b'x'*(LIMIT+1)):
            with self.assertRaises(ValueError): package_version(raw)
        for s in ('01.2.3','1.2','1.2.3-dev','1.2.9999999'):
            with self.assertRaises(ValueError): version_tuple(s)

    def test_compare(self):
        for remote,state in [('0.40.0','newer_version'),('0.37.0','same_version'),('0.9.0','older_version')]:
            opener=Mock(); opener.open.return_value=io.BytesIO(('[package]\nversion="'+remote+'"').encode())
            with patch('omega_updates.build_opener',return_value=opener):
                self.assertEqual(check_update('0.37.0'),dict(running_version='0.37.0',main_version=remote,status=state))
                req=opener.open.call_args.args[0]
                self.assertEqual(req.full_url,URL)
                self.assertEqual(opener.open.call_args.kwargs['timeout'],4)

    def test_release_candidate_order(self):
        self.assertLess(version_tuple('0.66.0'),version_tuple('1.0.0-rc.1'))
        self.assertLess(version_tuple('1.0.0-rc.2'),version_tuple('1.0.0-rc.10'))
        self.assertLess(version_tuple('1.0.0-rc.10'),version_tuple('1.0.0'))
        self.assertEqual(package_version(b'[package]\nversion="1.0.0-rc.1"'),'1.0.0-rc.1')
    def test_network_failure(self):
        opener=Mock(); opener.open.side_effect=TimeoutError()
        with patch('omega_updates.build_opener',return_value=opener):
            with self.assertRaises(TimeoutError): check_update('0.37.0')

    def test_redirect_refused(self):
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,'',{},'https://example.com'))
