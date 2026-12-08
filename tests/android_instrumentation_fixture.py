"""Run an index-only HTTPS fixture and prepare test-APK assets, never app assets."""
from __future__ import annotations

import argparse
import json
import signal
from pathlib import Path
from threading import Thread

from android_fixture import drop_redemption_reply, open_fixture
from chromantis.db.family_access import FamilyAccess
from chromantis.db.repository import Repository


def interrupt(*_):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cert', required=True)
    parser.add_argument('--key', required=True)
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    config = Path(args.config)
    config.parent.mkdir(parents=True, exist_ok=True)
    signal.signal(signal.SIGTERM, interrupt)
    try:
        with open_fixture(args.cert, args.key, index_only=True) as (server, _, _, invite):
            with open_fixture(
                args.cert, args.key, port=8444, beach_photos=59, tagged_albums=True, missing_preview=True
            ) as (ui_server, ui_db, _, ui_invite):
                repository = Repository(ui_db)
                for number in range(1, 32):
                    repository.create_person(f"Persona de prueba {number:02d}")
                access = FamilyAccess(repository)
                _, launcher_invite = access.invite("Android launcher fixture")
                _, interrupted_invite = access.invite("Android interrupted redemption fixture")
                drop_redemption_reply(ui_server, interrupted_invite)
                worker = Thread(target=ui_server.serve_forever, daemon=True)
                worker.start()
                config.write_text(json.dumps({
                    'origin': 'https://10.0.2.2:8443',
                    'code': invite,
                    'ui_origin': 'https://10.0.2.2:8444',
                    'ui_code': ui_invite,
                    'interrupted_code': interrupted_invite,
                    'launcher_code': launcher_invite,
                    'certificate': Path(args.cert).read_text(),
                }))
                print('Synthetic index-only and visual HTTPS fixtures ready.', flush=True)
                try:
                    server.serve_forever()
                except KeyboardInterrupt:
                    pass
                finally:
                    ui_server.shutdown()
                    worker.join(timeout=5)
    finally:
        config.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
