import unittest
from unittest.mock import patch

import seed
from app import create_app, db
from app.models.technician import Technician
from app.models.user import User
from config import Config


class AppTests(unittest.TestCase):
    def setUp(self):
        with patch.object(Config, 'SQLALCHEMY_DATABASE_URI', 'sqlite://'):
            self.app = create_app()
        self.app.config.update(TESTING=True, SECRET_KEY='test', API_KEY='k')
        with patch.object(seed, 'create_app', lambda: self.app):
            seed.seed()
        self.context = self.app.app_context()
        self.context.push()
        self.client = self.app.test_client()
        self.client.post('/login', data={'email': 'kevin@resolveiq.com', 'password': 'password123'})

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def test_every_page_loads(self):
        for url in ['/', '/tickets', '/tickets/new', '/tickets/1', '/technicians',
                    '/technicians/add', '/technicians/edit/1', '/known-issues',
                    '/known-issues/add', '/known-issues/edit/1', '/reports', '/profile']:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_delete_technician(self):
        response = self.client.post('/technicians/delete/1', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(Technician.query.filter_by(id=1).first())
        self.assertIsNone(User.query.filter_by(email='mike@resolveiq.com').first())

    def test_duplicate_email_is_rejected(self):
        response = self.client.post('/technicians/add', data={'name': 'X', 'email': 'mike@resolveiq.com'})
        self.assertIn(b'already in use', response.data)

    def test_api_needs_key(self):
        self.assertEqual(self.client.post('/api/tickets', json={}).status_code, 401)

    def test_offline_ai_keeps_chosen_priority(self):
        with patch('ollama.chat', side_effect=ConnectionError):
            response = self.client.post('/tickets/new', data={
                'client_id': 1, 'subject': 'S', 'description': 'D', 'priority': 'Critical'
            }, follow_redirects=True)
        self.assertIn(b'priority-badge critical', response.data)


if __name__ == '__main__':
    unittest.main()
