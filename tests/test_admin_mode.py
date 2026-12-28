import asyncio
import base64
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

from src import app as activities_app
from src.admin_auth import hash_password, load_teacher_accounts


class AdminModeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password = "correct-horse-battery"
        cls.salt = bytes(range(16))
        cls.account = {
            "teacher": (cls.salt, hash_password(cls.password, cls.salt))
        }

    def setUp(self):
        self.accounts_patch = patch.object(
            activities_app, "teacher_accounts", self.account
        )
        self.accounts_patch.start()
        self.activities_patch = patch.object(
            activities_app, "activities", copy.deepcopy(activities_app.activities)
        )
        self.activities_patch.start()

    def tearDown(self):
        self.activities_patch.stop()
        self.accounts_patch.stop()

    def request(self, method, url, auth=None):
        parsed_url = urlsplit(url)
        headers = [(b"host", b"testserver")]
        if auth is not None:
            username, password = auth
            credentials = base64.b64encode(
                f"{username}:{password}".encode("utf-8")
            )
            headers.append((b"authorization", b"Basic " + credentials))

        async def send_request():
            messages = []
            request_sent = False

            async def receive():
                nonlocal request_sent
                if not request_sent:
                    request_sent = True
                    return {
                        "type": "http.request",
                        "body": b"",
                        "more_body": False,
                    }
                return {"type": "http.disconnect"}

            async def send(message):
                messages.append(message)

            scope = {
                "type": "http",
                "asgi": {"version": "3.0", "spec_version": "2.3"},
                "http_version": "1.1",
                "method": method,
                "scheme": "http",
                "path": unquote(parsed_url.path),
                "raw_path": parsed_url.path.encode("ascii"),
                "query_string": parsed_url.query.encode("ascii"),
                "headers": headers,
                "client": ("testclient", 50000),
                "server": ("testserver", 80),
            }
            await activities_app.app(scope, receive, send)
            response = next(
                message for message in messages
                if message["type"] == "http.response.start"
            )
            body = b"".join(
                message.get("body", b"")
                for message in messages
                if message["type"] == "http.response.body"
            )
            return response["status"], json.loads(body)

        return asyncio.run(send_request())

    def test_students_can_view_activities_without_logging_in(self):
        status, body = self.request("GET", "/activities")

        self.assertEqual(status, 200)
        self.assertIn("Chess Club", body)

    def test_only_authenticated_teachers_can_change_registrations(self):
        signup_status, _ = self.request(
            "POST",
            "/activities/Chess%20Club/signup?email=student%40mergington.edu"
        )
        unregister_status, _ = self.request(
            "DELETE",
            "/activities/Chess%20Club/unregister?email=michael%40mergington.edu"
        )

        self.assertEqual(signup_status, 401)
        self.assertEqual(unregister_status, 401)

    def test_teacher_can_log_in_and_manage_registrations(self):
        login_status, login_body = self.request(
            "POST", "/admin/login", auth=("teacher", self.password)
        )
        signup_status, _ = self.request(
            "POST",
            "/activities/Chess%20Club/signup?email=student%40mergington.edu",
            auth=("teacher", self.password)
        )
        unregister_status, _ = self.request(
            "DELETE",
            "/activities/Chess%20Club/unregister?email=michael%40mergington.edu",
            auth=("teacher", self.password)
        )

        self.assertEqual(login_status, 200)
        self.assertEqual(login_body, {"username": "teacher"})
        self.assertEqual(signup_status, 200)
        self.assertEqual(unregister_status, 200)

    def test_invalid_teacher_credentials_are_rejected(self):
        status, _ = self.request(
            "POST", "/admin/login", auth=("teacher", "wrong-password")
        )

        self.assertEqual(status, 401)

    def test_mutations_are_unavailable_without_configured_teacher_accounts(self):
        with patch.object(activities_app, "teacher_accounts", {}):
            status, _ = self.request(
                "POST",
                "/activities/Chess%20Club/signup?email=student%40mergington.edu",
            )

        self.assertEqual(status, 503)

    def test_teacher_accounts_load_from_salted_password_hashes(self):
        password_hash = hash_password(self.password, self.salt)
        with tempfile.TemporaryDirectory() as directory:
            accounts_path = Path(directory) / "teacher_accounts.json"
            accounts_path.write_text(
                json.dumps([{
                    "username": "teacher",
                    "salt": self.salt.hex(),
                    "password_hash": password_hash.hex(),
                }]),
                encoding="utf-8",
            )

            accounts = load_teacher_accounts(accounts_path)

        self.assertEqual(accounts, {"teacher": (self.salt, password_hash)})
