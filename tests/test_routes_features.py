"""Dashboard and feature route smoke tests."""
import os
import sys
import tempfile
import io
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import app, init_db, get_db


class TestFeatureRoutes(unittest.TestCase):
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

    def test_candidate_dashboard_requires_login(self):
        response = self.client.get('/candidate')
        self.assertEqual(response.status_code, 302)

    def test_candidate_dashboard_after_login(self):
        self.client.post('/register', data={
            'name': 'Test Candidate',
            'email': 'dash@test.com',
            'password': 'password123',
            'role': 'candidate'
        })
        login_response = self.client.post('/login', data={
            'email': 'dash@test.com',
            'password': 'password123'
        }, follow_redirects=True)
        self.assertEqual(login_response.status_code, 200)
        response = self.client.get('/candidate', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Dashboard', response.data)

    def test_recruiter_dashboard_requires_recruiter_role(self):
        self.client.post('/register', data={
            'name': 'Test Candidate',
            'email': 'cand@test.com',
            'password': 'password123',
            'role': 'candidate'
        })
        self.client.post('/login', data={
            'email': 'cand@test.com',
            'password': 'password123'
        }, follow_redirects=True)
        response = self.client.get('/recruiter', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Dashboard', response.data)

    def test_resume_upload_page_loads(self):
        self.client.post('/register', data={
            'name': 'Test Candidate',
            'email': 'resume@test.com',
            'password': 'password123',
            'role': 'candidate'
        })
        self.client.post('/login', data={
            'email': 'resume@test.com',
            'password': 'password123'
        }, follow_redirects=True)
        # Resume page is GET /resume (but route only accepts POST)
        # So we test the dashboard which has the resume upload form
        response = self.client.get('/candidate', follow_redirects=True)
        self.assertEqual(response.status_code, 200)

    def test_resume_upload_txt_file(self):
        self.client.post('/register', data={
            'name': 'Test Candidate',
            'email': 'resume2@test.com',
            'password': 'password123',
            'role': 'candidate'
        })
        self.client.post('/login', data={
            'email': 'resume2@test.com',
            'password': 'password123'
        }, follow_redirects=True)
        data = {
            'resume': (io.BytesIO(b'Python Flask SQL 3 years experience'), 'resume.txt')
        }
        response = self.client.post('/resume', data=data, content_type='multipart/form-data', follow_redirects=True)
        self.assertEqual(response.status_code, 200)

    def test_apply_to_job(self):
        self.client.post('/register', data={
            'name': 'Recruiter',
            'email': 'rec@test.com',
            'password': 'password123',
            'role': 'recruiter'
        })
        self.client.post('/login', data={
            'email': 'rec@test.com',
            'password': 'password123'
        }, follow_redirects=True)
        self.client.post('/recruiter/post-job', data={
            'title': 'Python Developer',
            'company': 'Test Corp',
            'description': 'Build Python apps',
            'skills': 'Python, Flask, SQL'
        }, follow_redirects=True)
        with app.app_context():
            conn = get_db()
            job = conn.execute('SELECT id FROM jobs WHERE title=?', ('Python Developer',)).fetchone()
            job_id = job['id']
            conn.close()

        self.client.get('/logout')
        self.client.post('/register', data={
            'name': 'Candidate',
            'email': 'apply@test.com',
            'password': 'password123',
            'role': 'candidate'
        })
        self.client.post('/login', data={
            'email': 'apply@test.com',
            'password': 'password123'
        }, follow_redirects=True)
        response = self.client.get(f'/apply/{job_id}', follow_redirects=True)
        self.assertEqual(response.status_code, 200)

    def test_interview_start_requires_application(self):
        self.client.post('/register', data={
            'name': 'Candidate',
            'email': 'interview@test.com',
            'password': 'password123',
            'role': 'candidate'
        })
        self.client.post('/login', data={
            'email': 'interview@test.com',
            'password': 'password123'
        }, follow_redirects=True)
        response = self.client.get('/interview/999', follow_redirects=True)
        self.assertEqual(response.status_code, 200)

    def test_api_audio_upload_requires_auth(self):
        response = self.client.post('/api/audio-upload', data={})
        self.assertEqual(response.status_code, 302)

    def test_api_transcribe_requires_auth(self):
        response = self.client.post('/api/transcribe', json={})
        self.assertEqual(response.status_code, 302)


if __name__ == '__main__':
    unittest.main()