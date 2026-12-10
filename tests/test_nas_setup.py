from __future__ import annotations

from base64 import b64encode
from http.client import HTTPConnection
import json
import logging
import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from time import monotonic, sleep
from unittest.mock import patch

from scripts import configure_nas
from chromantis.app import ApplicationService
from chromantis.db.repository import Repository
from chromantis.logging_utils import RedactingFormatter


class NasSetupTests(unittest.TestCase):
    def test_guided_menu_previews_and_launches_the_private_dashboard_with_the_api(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = Path(configure_nas.__file__).resolve().parents[1]
            shutil.copytree(source / "src", root / "src")
            scripts = root / "scripts"
            scripts.mkdir()
            for name in ("setup_nas.sh", "configure_nas.py", "run_api.py", "run_owner_dashboard.py",
                         "init_db.py", "reindex_source.py", "check_setup.py", "setup_menu.py"):
                shutil.copyfile(source / "scripts" / name, scripts / name)
            env = {"PATH": os.environ["PATH"]}
            menu = ["bash", "scripts/setup_nas.sh", "--guided"]

            preview = subprocess.run(menu, input="1\nn\n0\n", cwd=root, env=env, capture_output=True,
                                     text=True, timeout=5)
            self.assertEqual(preview.returncode, 0, preview.stderr)
            self.assertIn("Crear .env.", preview.stdout)
            self.assertIn("SQLite: aún no existe", preview.stdout)
            self.assertFalse((root / ".env").exists())
            self.assertFalse((root / "data").exists())

            bin_dir = root / ".venv" / "bin"
            bin_dir.mkdir(parents=True)
            (bin_dir / "python").symlink_to(sys.executable)
            archive = root / "archive"
            album = archive / "2024" / "2024-07-01_playa"
            album.mkdir(parents=True)
            photo = album / "synthetic.jpg"
            photo.write_bytes(b"synthetic-photo")
            with socket.socket() as api, socket.socket() as dashboard, socket.socket() as family:
                api.bind(("127.0.0.1", 0))
                dashboard.bind(("127.0.0.1", 0))
                family.bind(("127.0.0.1", 0))
                api_port = api.getsockname()[1]
                dashboard_port = dashboard.getsockname()[1]
                family_port = family.getsockname()[1]
            password = "synthetic-private-dashboard-password"
            settings = root / ".env"
            settings.write_text(
                f"SOURCE_TYPE=local\nSOURCE_ROOT={archive}\nSQLITE_PATH={root / 'index.db'}\n"
                f"API_PORT={api_port}\nFAMILY_API_PORT={family_port}\n"
                f"API_TOKEN=synthetic-local-api\nOWNER_DASHBOARD_PASSWORD={password}\n",
                encoding="utf-8",
            )
            config_before = settings.read_bytes()
            repository = Repository(str(root / "index.db"))
            repository.init_schema()
            database_before = (root / "index.db").read_bytes()
            pending = subprocess.run(menu, input="0\n", cwd=root, env=env, capture_output=True,
                                     text=True, timeout=5)
            self.assertIn("SQLite: detectada, primer índice pendiente", pending.stdout)
            self.assertEqual((root / "index.db").read_bytes(), database_before)
            indexed = subprocess.run(menu, input="5\n0\n", cwd=root, env=env, capture_output=True,
                                     text=True, timeout=8)
            self.assertEqual(indexed.returncode, 0, indexed.stderr)
            self.assertEqual(repository.get_index_stats().images, 1)
            self.assertIn("SQLite: índice existente", indexed.stdout)

            def request(port, path, headers=None):
                conn = HTTPConnection("127.0.0.1", port, timeout=1)
                try:
                    conn.request("GET", path, headers=headers or {})
                    response = conn.getresponse()
                    return response.status, response.read()
                finally:
                    conn.close()

            with subprocess.Popen(menu, cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True) as process:
                try:
                    process.stdin.write(f"2\n{dashboard_port}\n")
                    process.stdin.flush()
                    deadline = monotonic() + 5
                    while process.poll() is None and monotonic() < deadline:
                        try:
                            if (request(api_port, "/api/v1/health")[0], request(dashboard_port, "/")[0]) == (200, 401):
                                break
                        except ConnectionRefusedError:
                            pass
                        sleep(0.03)
                    else:
                        self.fail("The guided API and dashboard did not start.")
                    auth = b64encode(f"propietario:{password}".encode()).decode()
                    headers = {"Authorization": f"Basic {auth}"}
                    status, payload = request(dashboard_port, "/", headers)
                    self.assertEqual(status, 200)
                    self.assertIn(b'data-ready="true"', payload)
                    self.assertIn(f"Puerto {family_port}.".encode(), payload)
                    self.assertIn(b"Sin respuesta <p>Puerto", payload)

                    local_check = subprocess.run(menu, input="3\n0\n", cwd=root, env=env,
                                                 capture_output=True, text=True, timeout=5)
                    self.assertIn("Comprobación local superada", local_check.stdout)
                    family_check = subprocess.run(menu, input="7\n0\n", cwd=root, env=env,
                                                  capture_output=True, text=True, timeout=5)
                    self.assertIn(f"instancia familiar: {family_port}.", family_check.stdout)
                    self.assertIn("La instancia familiar no responde", family_check.stdout)

                    with subprocess.Popen(menu, cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                          stderr=subprocess.STDOUT, text=True) as listener:
                        try:
                            listener.stdin.write("4\n")
                            listener.stdin.close()
                            deadline = monotonic() + 5
                            while listener.poll() is None and monotonic() < deadline:
                                try:
                                    if request(family_port, "/api/v1/health")[0] == 200:
                                        break
                                except ConnectionRefusedError:
                                    pass
                                sleep(0.03)
                            else:
                                self.fail("The guided family listener did not start.")
                            status, payload = request(dashboard_port, "/", headers)
                            self.assertEqual(status, 200)
                            self.assertIn(f"Puerto {family_port}.".encode(), payload)
                            self.assertIn(b"Lista para el proxy local <p>Puerto", payload)
                            family_check = subprocess.run(menu, input="7\n0\n", cwd=root, env=env,
                                                          capture_output=True, text=True, timeout=5)
                            self.assertIn("Instancia familiar lista para un proxy HTTPS local", family_check.stdout)
                            self.assertIn("Comprobación local superada", family_check.stdout)
                        finally:
                            listener.terminate()
                            listener.wait(timeout=5)
                finally:
                    process.terminate()
                    output, _ = process.communicate(timeout=5)
                    self.assertNotIn(password, output)
            for port in (api_port, dashboard_port, family_port):
                with self.assertRaises(ConnectionRefusedError):
                    request(port, "/")
            self.assertEqual(settings.read_bytes(), config_before)
            self.assertEqual(photo.read_bytes(), b"synthetic-photo")

    def test_family_setup_reuses_the_legacy_default_index(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "archive" / "2024").mkdir(parents=True)
            index = root / "chromantis.db"
            Repository(str(index)).init_schema()
            original = index.read_bytes()
            (root / ".env").write_text(f"SOURCE_TYPE=local\nSOURCE_ROOT={root / 'archive'}\n", encoding="utf-8")
            other_index = root / "data" / "chromantis.db"
            Repository(str(other_index)).init_schema()
            other_before = other_index.read_bytes()
            env = {"PATH": os.environ["PATH"]}
            command = [sys.executable, "-B", str(Path(configure_nas.__file__).resolve()), "--family"]
            preview = subprocess.run(command + ["--preview"], env=env, cwd=root,
                                     capture_output=True, text=True, check=True, timeout=5)
            self.assertIn("Añadir SQLITE_PATH=./chromantis.db.", preview.stdout)
            subprocess.run(command, env=env, cwd=root, capture_output=True, check=True, timeout=5)
            self.assertEqual(configure_nas.read_env(root / ".env")["SQLITE_PATH"], "./chromantis.db")
            self.assertEqual(index.read_bytes(), original)
            self.assertEqual(other_index.read_bytes(), other_before)

    def test_family_setup_preserves_settings_and_never_uses_telegram(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "2024").mkdir()
            config = root / ".env"
            with (
                patch.dict(os.environ, {"CHROMANTIS_PHOTOS": str(root)}),
                patch.object(configure_nas, "telegram_request") as telegram,
                patch.object(configure_nas.getpass, "getpass") as prompt,
            ):
                configure_nas.preview(config, family=True)
                self.assertFalse(config.exists())
                configure_nas.main(path=config, family=True)
                initial = config.read_bytes()
                configure_nas.main(path=config, family=True)
                self.assertEqual(config.read_bytes(), initial)
            telegram.assert_not_called()
            prompt.assert_not_called()
            settings = configure_nas.read_env(config)
            self.assertEqual(settings["API_BIND_HOST"], "127.0.0.1")
            self.assertEqual(settings["THUMBNAIL_CACHE_MIB"], "16")
            self.assertGreaterEqual(len(settings["API_TOKEN"]), 32)
            self.assertGreaterEqual(len(settings["OWNER_DASHBOARD_PASSWORD"]), 32)
            self.assertNotEqual(settings["API_TOKEN"], settings["OWNER_DASHBOARD_PASSWORD"])
            self.assertNotIn("TELEGRAM_TOKEN", settings)
            self.assertEqual(stat.S_IMODE(config.stat().st_mode), 0o600)

            config.write_text(
                f"SOURCE_TYPE=local\nSOURCE_ROOT={root}\n"
                'API_CHAT_TOKENS={"42":"synthetic-owner-only"}\nTELEGRAM_TOKEN=123:synthetic-bot-token\n'
                "OWNER_DASHBOARD_PASSWORD=synthetic-existing-dashboard-password\nTHUMBNAIL_CACHE_MIB=0\n",
                encoding="utf-8",
            )
            configure_nas.main(path=config, family=True)
            updated = configure_nas.read_env(config)
            self.assertNotIn("API_TOKEN", updated)
            self.assertEqual(updated["API_CHAT_TOKENS"], '{"42":"synthetic-owner-only"}')
            self.assertEqual(updated["TELEGRAM_TOKEN"], "123:synthetic-bot-token")
            self.assertEqual(updated["OWNER_DASHBOARD_PASSWORD"], "synthetic-existing-dashboard-password")
            self.assertEqual(updated["THUMBNAIL_CACHE_MIB"], "0")

    def test_resume_index_recovers_from_a_missing_archive_with_existing_settings(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = Path(configure_nas.__file__).resolve().parents[1]
            shutil.copytree(source / "src", root / "src")
            scripts = root / "scripts"
            scripts.mkdir()
            for name in ("setup_nas.sh", "init_db.py", "reindex_source.py"):
                shutil.copyfile(source / "scripts" / name, scripts / name)
            env = {key: value for key, value in os.environ.items() if key == "PATH"}

            def resume():
                return subprocess.run(
                    ["bash", "scripts/setup_nas.sh", "--resume-index"], env=env, cwd=root,
                    capture_output=True, timeout=10, text=True,
                )

            missing = resume()
            self.assertEqual(missing.returncode, 1)
            self.assertIn("Falta la configuración local", missing.stderr)
            self.assertFalse((root / "data").exists())

            bin_dir = root / ".venv" / "bin"
            bin_dir.mkdir(parents=True)
            (bin_dir / "python").symlink_to(sys.executable)
            album = root / "archive" / "2024" / "2024-07-01_playa"
            album.mkdir(parents=True)
            original = album / "Photo_01.jpg"
            original.write_bytes(b"synthetic-photo")
            db = root / "data" / "photos.db"
            config = root / ".env"
            config.write_text(
                f"SOURCE_TYPE=local\nSOURCE_ROOT={root / 'archive'}\nSQLITE_PATH={db}\n"
                "TELEGRAM_TOKEN=123:synthetic-bot-token\nAPI_TOKEN=synthetic-api-token\n",
                encoding="utf-8",
            )
            config.chmod(0o640)
            before = config.read_bytes()
            first = resume()
            self.assertEqual(first.returncode, 0, first.stderr)
            repository = Repository(str(db))
            indexed_at = repository.archive_index_status()["indexed_at"]
            self.assertIsNotNone(indexed_at)
            app = ApplicationService(repository, static_owner_chat_ids=(10,))
            review = app.get_album_review(10)
            app.edit_album_context(10, "2024/2024-07-01_playa", review["id"],
                                   review["context_revision"], {"title": "Synthetic correction"})

            archive = root / "archive"
            disconnected = archive.rename(root / "disconnected")
            failed = resume()
            self.assertEqual(failed.returncode, 1)
            self.assertIn("bash scripts/setup_nas.sh --resume-index", failed.stderr)
            self.assertEqual(repository.archive_index_status()["indexed_at"], indexed_at)

            archive.mkdir()
            empty_mount = resume()
            self.assertEqual(empty_mount.returncode, 1)
            self.assertIn("Check the archive mount or source settings", empty_mount.stderr)
            self.assertEqual(repository.archive_index_status()["indexed_at"], indexed_at)
            self.assertEqual(repository.get_index_stats().images, 1)
            self.assertEqual(app.get_album_review(10)["title"], "Synthetic correction")
            archive.rmdir()

            disconnected.rename(archive)
            (album / "Photo_02.jpg").write_bytes(b"synthetic-new-photo")
            recovered = resume()
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            self.assertEqual(repository.archive_index_status()["sync_status"], "succeeded")
            self.assertEqual(app.get_album_review(10)["title"], "Synthetic correction")
            with repository.session() as connection:
                self.assertEqual(len(repository.indexed_image_metadata(connection)), 2)
            self.assertEqual(config.read_bytes(), before)
            self.assertEqual(stat.S_IMODE(config.stat().st_mode), 0o640)
            self.assertEqual(original.read_bytes(), b"synthetic-photo")
            self.assertNotIn("synthetic-api-token", recovered.stdout + recovered.stderr)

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
