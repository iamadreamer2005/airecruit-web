"""Auth flow route smoke tests."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import app, init_db


class TestAuthRoutes(unittest.TestCase):
    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp()
        app.config['DATABASE'] = self.db_path
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        app.config['SECRET_KEY'] = 'test-secret-key'
        self.client = app.test_client()
        import app as app_module
        self.original_db = app_module.DB
        app_module.DB = self.db_path
        with app.app_context():
            init_db()

    def tearDown(self):
        os.close(self.db_fd)
        os.unlink(self.db_path)
        import app as app_module
        app_module.DB = self.original_db

    def test_register_candidate_success(self):
        # Register redirects to login page
        response = self.client.post('/register', data={
            'name': 'Test Candidate',
            'email': 'candidate@test.com',
            'password': 'password123',
            'role': 'candidate'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Login', response.data)

    def test_register_recruiter_success(self):
        response = self.client.post('/register', data={
            'name': 'Test Recruiter',
            'email': 'recruiter@test.com',
            'password': 'password123',
            'role': 'recruiter'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Login', response.data)

    def test_register_missing_required_fields(self):
        response = self.client.post('/register', data={
            'name': '',
            'email': 'invalid-email',
            'password': 'short',
            'role': 'candidate'
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Please fill in all fields', response.data)

    def test_register_duplicate_email(self):
        self.client.post('/register', data={
            'name': 'User One',
            'email': 'duplicate@test.com',
            'password': 'password123',
            'role': 'candidate'
        })
        response = self.client.post('/register', data={
            'name': 'User Two',
            'email': 'duplicate@test.com',
            'password': 'password123',
            'role': 'candidate'
        })
        self.assertIn(b'Email already registered', response.data)

    def test_login_success(self):
        self.client.post('/register', data={
            'name': 'Test User',
            'email': 'login@test.com',
            'password': 'password123',
            'role': 'candidate'
        })
        response = self.client.post('/login', data={
            'email': 'login@test.com',
            'password': 'password123'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Dashboard', response.data)

    def test_login_wrong_password(self):
        self.client.post('/register', data={
            'name': 'Test User',
            'email': 'wrongpass@test.com',
            'password': 'password123',
            'role': 'candidate'
        })
        response = self.client.post('/login', data={
            'email': 'wrongpass@test.com',
            'password': 'wrongpassword'
        })
        self.assertIn(b'Invalid email or password', response.data)

    def test_logout(self):
        self.client.post('/register', data={
            'name': 'Test User',
            'email': 'logout@test.com',
            'password': 'password123',
            'role': 'candidate'
        })
        self.client.post('/login', data={
            'email': 'logout@test.com',
            'password': 'password123'
        })
        response = self.client.get('/logout', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'AIRecruit', response.data)


if __name__ == '__main__':
    unittest.main()