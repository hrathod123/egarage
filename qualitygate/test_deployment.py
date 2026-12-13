"""Health endpoint tests; no real gateway, Redis or production DB calls."""
from unittest.mock import patch
from django.test import SimpleTestCase, RequestFactory, override_settings
from config.deployment_health import health


@override_settings(CHANNEL_LAYERS={'default': {'CONFIG': {'hosts': ['redis://redis:6379/0']}}})
class DeploymentHealthTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    @patch('config.deployment_health.Redis.from_url')
    @patch('config.deployment_health.connection')
    def test_healthy(self, db, redis):
        redis.return_value.ping.return_value = True
        response = health(self.factory.get('/healthz/'))
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {'status': 'ok'})
        self.assertEqual(response['Cache-Control'], 'no-store')
        redis.return_value.close.assert_called_once()
        db.cursor.return_value.__enter__.return_value.execute.assert_called_once_with('SELECT 1')

    @patch('config.deployment_health.connection')
    def test_database_failure_does_not_leak(self, db):
        db.cursor.side_effect = RuntimeError('private diagnostic')
        response = health(self.factory.get('/healthz/'))
        self.assertEqual(response.status_code, 503)
        self.assertJSONEqual(response.content, {'status': 'unavailable'})
        self.assertNotIn(b'private diagnostic', response.content)

    @patch('config.deployment_health.Redis.from_url')
    @patch('config.deployment_health.connection')
    def test_redis_failure(self, db, redis):
        redis.return_value.ping.side_effect = RuntimeError('private Redis diagnostic')
        response = health(self.factory.get('/healthz/'))
        self.assertEqual(response.status_code, 503)
        self.assertJSONEqual(response.content, {'status': 'unavailable'})
        redis.return_value.close.assert_called_once()

    def test_post_not_allowed(self):
        self.assertEqual(health(self.factory.post('/healthz/')).status_code, 405)


class DeploymentMediaTests(SimpleTestCase):
    def setUp(self):
        from django.contrib.auth.models import AnonymousUser
        self.request = RequestFactory().get('/media/example.png')
        self.request.user = AnonymousUser()

    @patch('config.deployment_media.image_allowed', return_value=False)
    def test_unapproved_or_unknown_image_denied(self, allowed):
        from django.http import Http404
        from config.deployment_media import media_image
        with self.assertRaises(Http404):
            media_image(self.request, 'garage/private.png')
        allowed.assert_called_once()

    @patch('config.deployment_media.image_allowed')
    def test_traversal_and_active_content_rejected(self, allowed):
        from django.http import Http404
        from config.deployment_media import media_image
        for name in ('../private.png', 'garage\\private.png', 'invoice.pdf', 'active.svg'):
            with self.subTest(name=name), self.assertRaises(Http404):
                media_image(self.request, name)
        allowed.assert_not_called()

    @patch('config.deployment_media.image_allowed', return_value=True)
    def test_valid_png_served_with_safe_headers(self, allowed):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from PIL import Image
        from config.deployment_media import media_image
        with TemporaryDirectory() as directory, override_settings(MEDIA_ROOT=directory):
            Image.new('RGB', (2, 2)).save(Path(directory) / 'example.png')
            response = media_image(self.request, 'example.png')
            try:
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response['Content-Type'], 'image/png')
                self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
                self.assertIn('no-store', response['Cache-Control'])
                self.assertTrue(b''.join(response.streaming_content).startswith(b'\x89PNG'))
            finally:
                response.close()

    @patch('config.deployment_media.image_allowed', return_value=True)
    def test_disguised_non_image_denied(self, allowed):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from django.http import Http404
        from config.deployment_media import media_image
        with TemporaryDirectory() as directory, override_settings(MEDIA_ROOT=directory):
            (Path(directory) / 'example.png').write_text('<html>not an image</html>')
            with self.assertRaises(Http404):
                media_image(self.request, 'example.png')
