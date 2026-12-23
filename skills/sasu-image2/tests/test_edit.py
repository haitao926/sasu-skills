import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx
from openai import BadRequestError

spec = importlib.util.spec_from_file_location("edit_roil", Path(__file__).resolve().parents[1] / "scripts" / "edit.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class EditTests(unittest.TestCase):
    def test_dedicated_environment_key(self):
        with patch.dict(module.os.environ, {"SASU_ROIL_API_KEY": "test-only"}, clear=True):
            self.assertEqual(module.load_key(), "test-only")

    def test_rejects_key_associated_with_other_host(self):
        with patch.dict(module.os.environ, {
            "SASU_IMAGE2_BASE_URL": "https://api.osirclaw.com/v1",
            "SASU_IMAGE2_API_KEY": "test-only",
        }, clear=True):
            with self.assertRaises(RuntimeError):
                module.load_key()

    def test_sdk_multipart_and_fixed_domain(self):
        calls = []

        def handler(request):
            calls.append(request)
            body = request.read()
            self.assertEqual(str(request.url), "https://api.roil.top/v1/images/edits")
            self.assertTrue(request.headers["content-type"].startswith("multipart/form-data;"))
            self.assertTrue(request.headers["user-agent"].startswith("OpenAI/Python"))
            self.assertIn(b'name="image"', body)
            self.assertIn(b"gpt-image-2.6", body)
            return httpx.Response(200, json={"created": 1, "data": [{"b64_json": "cG5n"}]})

        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "test.png"
            image.write_bytes(b"synthetic-test-only")
            with module.make_client("local-test-key", httpx.MockTransport(handler)) as client:
                result = module.edit(client, image, "test")
            self.assertEqual(result.data[0].b64_json, "cG5n")
        self.assertEqual(len(calls), 1)

    def test_no_retry_on_bad_request(self):
        calls = []

        def handler(request):
            calls.append(request)
            return httpx.Response(400, json={"error": {"message": "test"}})

        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "test.png"
            image.write_bytes(b"synthetic-test-only")
            with module.make_client("local-test-key", httpx.MockTransport(handler)) as client:
                with self.assertRaises(BadRequestError):
                    module.edit(client, image, "test")
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
