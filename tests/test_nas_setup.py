from __future__ import annotations

import json
import logging
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import configure_nas
from chromantis.logging_utils import RedactingFormatter


class NasSetupTests(unittest.TestCase):
    def test_preview_from_installer_leaves_fresh_and_existing_checkouts_untouched(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            scripts = root / "scripts"
            scripts.mkdir()
            source = Path(configure_nas.__file__).parent
            for name in ("configure_nas.py", "setup_nas.sh"):
                shutil.copyfile(source / name, scripts / name)
            env = {key: value for key, value in os.environ.items() if key == "PATH"}

            def preview():
                return subprocess.run(["bash", "scripts/setup_nas.sh", "--preview"], env=env, cwd=root,
                                      capture_output=True, timeout=5, text=True)

            fresh = preview()
            self.assertEqual(fresh.returncode, 0)
            self.assertIn("Crear .env.", fresh.stdout)
            self.assertIn("Pedir la ruta del archivo local", fresh.stdout)
            self.assertIn("Añadir API_BIND_HOST=127.0.0.1.", fresh.stdout)
            self.assertEqual(list(root.iterdir()), [scripts])

            archive = root / "synthetic-private-path"
            archive.mkdir()
            (archive / "2024").mkdir()
            env_file = root / ".env"
            env_file.write_text(
                f"SOURCE_TYPE=local\nSOURCE_ROOT={archive}\n"
                "TELEGRAM_TOKEN=123:synthetic-bot-token\nTELEGRAM_ADMIN_CHAT_ALLOWLIST=42\n"
                'API_CHAT_TOKENS={"42":"synthetic-web-token"}\nAPI_PORT=7899\n',
                encoding="utf-8",
            )
            env_file.chmod(0o640)
            before = env_file.read_bytes()
            existing = preview()
            self.assertEqual(existing.returncode, 0)
            self.assertIn("Reutilizar .env existente.", existing.stdout)
            self.assertIn("Conservar el token de Telegram.", existing.stdout)
            self.assertIn("Conservar el token web del propietario.", existing.stdout)
            self.assertIn("Conservar API_PORT.", existing.stdout)
            self.assertNotIn("synthetic-", existing.stdout)
            self.assertEqual(env_file.read_bytes(), before)
            self.assertEqual(stat.S_IMODE(env_file.stat().st_mode), 0o640)
            self.assertFalse((root / "data").exists())
            self.assertFalse((root / ".venv").exists())

            archive.rename(root / "unmounted")
            failure = preview()
            self.assertEqual(failure.returncode, 1)
            self.assertIn("debe estar montada", failure.stderr)
            self.assertEqual(env_file.read_bytes(), before)

    def test_existing_config_starts_without_prompts_or_telegram_requests(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "2021").mkdir()
            env_file = root / ".env"
            env_file.write_text(
                f"SOURCE_TYPE=local\nSOURCE_ROOT={root}\n"
                "TELEGRAM_TOKEN=123:example\nTELEGRAM_ADMIN_CHAT_ALLOWLIST=42\n"
                'API_CHAT_TOKENS={"42":"existing-web-token"}\nLOG_LEVEL=DEBUG\n',
                encoding="utf-8",
            )
            env_file.chmod(0o644)
            with (
                patch.dict(os.environ, {"CHROMANTIS_OWNER_CHAT_ID": ""}),
                patch.object(configure_nas, "telegram_request") as telegram,
                patch.object(configure_nas.getpass, "getpass") as prompt,
            ):
                configure_nas.main(path=env_file)
            prompt.assert_not_called()
            telegram.assert_not_called()
            settings = configure_nas.read_env(env_file)
            self.assertEqual(json.loads(settings["API_CHAT_TOKENS"]), {"42": "existing-web-token"})
            self.assertEqual(settings["LOG_LEVEL"], "DEBUG")
            self.assertEqual(stat.S_IMODE(env_file.stat().st_mode), 0o600)

    def test_first_install_creates_env_with_two_separate_tokens(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "2021").mkdir()
            env_file = root / ".env"
            with (
                patch.dict(os.environ, {"CHROMANTIS_PHOTOS": str(root), "CHROMANTIS_OWNER_CHAT_ID": ""}),
                patch.object(configure_nas.sys.stdin, "isatty", return_value=True),
                patch.object(configure_nas.getpass, "getpass", return_value="123:new-token"),
                patch.object(configure_nas, "telegram_request", return_value={"username": "test_bot"}) as telegram,
                patch.object(configure_nas, "enroll_owner", return_value=42),
            ):
                configure_nas.main(path=env_file)
            telegram.assert_called_once_with("123:new-token", "getMe")
            settings = configure_nas.read_env(env_file)
            self.assertEqual(settings["TELEGRAM_TOKEN"], "123:new-token")
            self.assertEqual(settings["SOURCE_ROOT"], str(root))
            self.assertEqual(settings["TELEGRAM_ADMIN_CHAT_ALLOWLIST"], "42")
            self.assertNotEqual(json.loads(settings["API_CHAT_TOKENS"])["42"], "123:new-token")
            self.assertEqual(stat.S_IMODE(env_file.stat().st_mode), 0o600)

    def test_new_owner_must_send_exact_challenge_in_a_private_chat(self) -> None:
        updates = [
            {"message": {"chat": {"id": -3, "type": "group"}, "text": "/start proof"}},
            {"message": {"chat": {"id": 4, "type": "private"}, "text": "/start stale"}},
            {"message": {"chat": {"id": 5, "type": "private"}, "text": "/start proof"}},
        ]
        self.assertEqual(configure_nas.find_owner(updates, "proof"), 5)
        self.assertIsNone(configure_nas.find_owner(updates[:2], "proof"))

    def test_telegram_token_is_hidden_in_request_logs(self) -> None:
        formatter = RedactingFormatter("123:example")
        record = logging.LogRecord("httpx", logging.INFO, "", 1, "GET %s",
                                   ("https://api.telegram.org/bot123:example/getMe",), None)
        self.assertIn("bot[redacted]/getMe", formatter.format(record))
        self.assertNotIn("123:example", formatter.format(record))
