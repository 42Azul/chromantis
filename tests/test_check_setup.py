import os
from contextlib import closing, ExitStack
from http.client import HTTPConnection
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Thread
import unittest
from urllib.parse import urlencode

from chromantis.api.server import ApiServer, make_api_handler
from chromantis.app import ApplicationService
from chromantis.db.repository import Repository
from chromantis.parsing.path_parser import PathParser
from chromantis.source import ArchiveScanner, LocalArchiveSource
from family_relay_fixture import serve


COMMAND = Path(__file__).resolve().parents[1] / "scripts" / "check_setup.py"


class CheckSetupTests(unittest.TestCase):
    def test_setup_checks_the_family_listener_before_a_proxy_is_connected(self):
        with tempfile.TemporaryDirectory() as temp, ExitStack() as servers:
            root = Path(temp)
            archive = root / "archive"
            album = archive / "2024" / "20240101 - Synthetic"
            album.mkdir(parents=True)
            original = album / "synthetic.jpg"
            original.write_bytes(b"synthetic fixture")
            database = root / "index.db"
            repository = Repository(str(database))
            repository.init_schema()
            ArchiveScanner(LocalArchiveSource(str(archive)), repository, PathParser()).scan()
            service = ApplicationService(repository)
            handler = make_api_handler(service, api_token="synthetic-local-setup-token", trust_local_proxy=True)
            owner = servers.enter_context(serve(ApiServer(("127.0.0.1", 0), handler)))
            family = servers.enter_context(ApiServer(("127.0.0.1", 0), handler))
            config = root / ".env"
            config.write_text(
                f"SOURCE_TYPE=local\nSOURCE_ROOT={archive}\nSQLITE_PATH={database}\nAPI_PORT={owner.server_port}\n"
                "API_TOKEN=synthetic-local-setup-token\n", encoding="utf-8",
            )
            config_before = config.read_bytes()
            database_before = database.read_bytes()
            environment = {key: value for key, value in os.environ.items() if key in {"PATH", "SYSTEMROOT"}}

            def check(port, exit_code, message):
                result = subprocess.run([sys.executable, str(COMMAND), "--family-port", str(port)],
                                        cwd=root, env=environment, capture_output=True, text=True, timeout=5)
                self.assertEqual(result.returncode, exit_code, result.stdout)
                self.assertIn(message, result.stdout)
                self.assertNotIn("synthetic-local-setup-token", result.stdout + result.stderr)

            check(owner.server_port, 1, "puerto familiar distinto")
            # A bound socket without a running HTTP server cannot satisfy the probe.
            check(family.server_port, 1, "instancia familiar no responde")
            servers.enter_context(serve(family))
            check(family.server_port, 1, "El puerto no confirma el modo familiar")
            family.RequestHandlerClass = make_api_handler(
                service, api_token="synthetic-local-setup-token", family_only=True,
            )
            check(family.server_port, 1, "no acepta HTTPS del proxy local")
            family.RequestHandlerClass = make_api_handler(
                service, api_token="synthetic-local-setup-token", family_only=True, trust_local_proxy=True,
            )
            check(family.server_port, 0, "Instancia familiar lista para un proxy HTTPS local")
            self.assertEqual(config.read_bytes(), config_before)
            self.assertEqual(database.read_bytes(), database_before)
            self.assertEqual(original.read_bytes(), b"synthetic fixture")

    def test_setup_check_recovers_from_fresh_installation_and_preserves_existing_state(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / "synthetic-archive"
            database = root / "data" / "index.db"
            config = root / ".env"
            config_settings = (
                f"SOURCE_TYPE=local\nSOURCE_ROOT={archive}\nSQLITE_PATH={database}\n"
                "API_TOKEN=synthetic-local-setup-token\n"
            )
            clean_environment = {key: value for key, value in os.environ.items()
                                 if key in {"PATH", "SYSTEMROOT"}}

            def run():
                return subprocess.run([sys.executable, str(COMMAND)], cwd=root, env=clean_environment,
                                      capture_output=True, text=True, timeout=5)

            config.write_text(config_settings + "API_PORT=0\n", encoding="utf-8")
            fresh = run()
            self.assertEqual(fresh.returncode, 1)
            self.assertIn("API local sin respuesta", fresh.stdout)
            self.assertIn("SQLite inaccesible", fresh.stdout)
            self.assertFalse(database.parent.exists())

            repository = Repository(str(database))
            repository.init_schema()
            app_service = ApplicationService(repository)
            source = LocalArchiveSource(str(archive))
            with ApiServer(("127.0.0.1", 0), make_api_handler(
                app_service, api_token="synthetic-local-setup-token", image_fetcher=source.read_bytes,
            )) as server:
                thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
                thread.start()
                try:
                    config.write_text(config_settings + f"API_PORT={server.server_port}\n", encoding="utf-8")
                    unindexed = run()
                    self.assertEqual(unindexed.returncode, 1)
                    self.assertIn("Falta el primer índice correcto", unindexed.stdout)
                    self.assertIn("API local disponible", unindexed.stdout)

                    album = archive / "2024(2)" / "20240101 - Synthetic"
                    album.mkdir(parents=True)
                    photo = album / "synthetic.jpg"
                    photo.write_bytes(b"synthetic fixture")
                    ArchiveScanner(source, repository, PathParser()).scan()
                    _, invite = app_service.family_access.invite("Synthetic device")
                    session = app_service.family_access.redeem(invite)
                    route = "/api/v1/image?" + urlencode({"path": photo.relative_to(archive).as_posix()})

                    def open_photo():
                        with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=1)) as conn:
                            conn.request("GET", route, headers={"Cookie": f"chromantis_family={session}"})
                            response = conn.getresponse()
                            return response.status, response.read()

                    def check_read_only():
                        # The setup probe never writes. Requests to open a photo have
                        # their own access history even while a mount is unavailable.
                        before = database.read_bytes()
                        result = run()
                        self.assertEqual(database.read_bytes(), before)
                        return result

                    self.assertEqual(open_photo(), (200, b"synthetic fixture"))
                    before_config = config.read_bytes()
                    before_database = database.read_bytes()
                    for _ in range(2):
                        installed = run()
                        self.assertEqual(installed.returncode, 0)
                        self.assertIn("Comprobación local superada", installed.stdout)
                        self.assertNotIn("synthetic-local-setup-token", installed.stdout)
                    self.assertEqual(config.read_bytes(), before_config)
                    self.assertEqual(database.read_bytes(), before_database)

                    disconnected = root / "disconnected-archive"
                    archive.rename(disconnected)
                    missing_archive = check_read_only()
                    self.assertEqual(missing_archive.returncode, 1)
                    self.assertIn("API local disponible", missing_archive.stdout)
                    self.assertIn("Último índice correcto", missing_archive.stdout)
                    self.assertIn("Archivo local inaccesible", missing_archive.stdout)
                    self.assertNotIn(str(archive), missing_archive.stdout)
                    self.assertFalse(archive.exists())
                    self.assertEqual(open_photo()[0], 502)

                    archive.mkdir()
                    empty_mount = check_read_only()
                    self.assertEqual(empty_mount.returncode, 1)
                    self.assertIn("Archivo local vacío", empty_mount.stdout)
                    self.assertEqual(list(archive.iterdir()), [])
                    self.assertEqual(open_photo()[0], 502)

                    (archive / "lost+found").mkdir()
                    (archive / "2024").touch()
                    (archive / "2024(2)").symlink_to(disconnected / "2024(2)", target_is_directory=True)
                    wrong_mount = check_read_only()
                    self.assertEqual(wrong_mount.returncode, 1)
                    self.assertIn("Archivo local sin carpetas por año", wrong_mount.stdout)
                    self.assertNotIn("Comprobación local superada", wrong_mount.stdout)
                    self.assertEqual(open_photo()[0], 404)

                    archive.rename(root / "placeholder")
                    disconnected.rename(archive)
                    mounted = check_read_only()
                    self.assertEqual(mounted.returncode, 0)
                    self.assertIn("Directorio del archivo local accesible", mounted.stdout)
                    self.assertEqual(open_photo(), (200, b"synthetic fixture"))
                    self.assertEqual(config.read_bytes(), before_config)
                    with repository.session() as connection:
                        outcomes = connection.execute(
                            "SELECT outcome FROM access_audit WHERE action = 'photo_open' ORDER BY id"
                        )
                        self.assertEqual([row[0] for row in outcomes], ["ok", "error", "error", "denied", "ok"])
                    self.assertEqual((album / "synthetic.jpg").read_bytes(), b"synthetic fixture")

                    server.RequestHandlerClass = make_api_handler(app_service)
                    unprotected = run()
                    self.assertEqual(unprotected.returncode, 1)
                    self.assertIn("La API no confirma la autenticación", unprotected.stdout)
                finally:
                    server.shutdown()
                    thread.join()


if __name__ == "__main__":
    unittest.main()
