"""Database migration tests."""
import os
import sys
import tempfile
import sqlite3
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import app, init_db


class TestDBMigration(unittest.TestCase):
    """Test database migration from old schema."""

    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp()
        import app as app_module
        self.original_db = app_module.DB
        app_module.DB = self.db_path
        app.config['TESTING'] = True
        app.config['SECRET_KEY'] = 'test-secret-key'
        self.client = app.test_client()

    def tearDown(self):
        os.close(self.db_fd)
        os.unlink(self.db_path)
        import app as app_module
        app_module.DB = self.original_db

    def test_old_candidates_table_migration(self):
        """Test that old candidates table without resume column gets migrated."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.executescript("""
            CREATE TABLE users(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('candidate','recruiter'))
            );
            CREATE TABLE candidates(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE NOT NULL,
                skills TEXT DEFAULT '',
                education TEXT DEFAULT '',
                experience TEXT DEFAULT '',
                FOREIGN KEY(user_id) REFERENCES users(id)
            );
        """)
        conn.commit()
        conn.close()

        with app.app_context():
            from app import init_db
            init_db()

        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.execute("PRAGMA table_info(candidates)")
        columns = [row['name'] for row in cursor.fetchall()]
        conn.close()
        self.assertIn('resume', columns)

    def test_interview_audio_columns_exist(self):
        """Test that interview table has all audio/emotion columns."""
        with app.app_context():
            init_db()
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.execute("PRAGMA table_info(interviews)")
        columns = [row['name'] for row in cursor.fetchall()]
        conn.close()
        required_columns = [
            'audio_score', 'audio_duration', 'audio_rms', 'audio_silence',
            'audio_path', 'emotion_score', 'emotion_tone',
            'facial_presence', 'facial_expressiveness'
        ]
        for col in required_columns:
            self.assertIn(col, columns, f"Missing column: {col}")


if __name__ == '__main__':
    unittest.main()