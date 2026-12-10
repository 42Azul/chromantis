"""Show the owner's setup menu and inspect the configured SQLite index in read-only mode."""

from contextlib import closing
import os
from pathlib import Path
import sqlite3
import sys

from configure_nas import read_env, setup_sqlite_path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from chromantis.db.repository import Repository


def setup_status() -> tuple[str, str, str]:
    dotenv = Path(".env")
    try:
        configured = dotenv.exists()
        existing = read_env(dotenv)
    except (OSError, ValueError):
        return (
            "Configuración local: no se pudo leer .env",
            "SQLite: sin comprobar",
            "Revisa los permisos de .env antes de continuar.",
        )
    settings = "Configuración local: detectada" if configured else "Configuración local: pendiente"
    path = os.environ.get("SQLITE_PATH") or setup_sqlite_path(existing)
    repository = Repository(path, read_only=True)
    try:
        Path(path).stat()
        with closing(repository.connect()) as connection:
            index = repository.archive_index_status(connection=connection)
    except FileNotFoundError:
        return settings, "SQLite: aún no existe", "Prepara el archivo para crear el primer índice."
    except (sqlite3.Error, OSError, ValueError):
        return settings, "SQLite: detectada, índice no legible", "Revisa la instalación y los permisos de SQLite."
    if not index["indexed_at"]:
        return settings, "SQLite: detectada, primer índice pendiente", "Prepara el archivo o reanuda la indexación."
    if index["sync_status"] == "failed":
        return settings, "SQLite: detectada, último índice conservado", "Comprueba la instalación antes de reindexar."
    hint = "Puedes iniciar la API y el panel privado." if configured else "Prepara la configuración para reutilizar el índice."
    return settings, "SQLite: índice existente", hint


def select_action(screen, status: tuple[str, str, str], choices: list[str], curses) -> int:
    screen.keypad(True)
    try:
        curses.use_default_colors()
        curses.curs_set(0)
    except curses.error:
        pass
    selected = 0

    while True:
        height, width = screen.getmaxyx()
        if height < 16 or width < 64:
            return 1
        screen.erase()
        screen.addnstr(0, 0, "Chromantis · Configuración y mantenimiento", width - 1, curses.A_BOLD)
        for row, line in enumerate(status, start=2):
            screen.addnstr(row, 0, line, width - 1)
        for index, label in enumerate(choices):
            focused = index == selected
            screen.addnstr(6 + index, 0, f"{'> ' if focused else '  '}{label}", width - 1,
                           curses.A_REVERSE if focused else curses.A_NORMAL)
        screen.addnstr(15, 0, "↑/↓ Mover    Enter Elegir    Esc Salir", width - 1)
        screen.refresh()
        key = screen.get_wch()
        if key == curses.KEY_UP:
            selected = (selected - 1) % len(choices)
        elif key == curses.KEY_DOWN:
            selected = (selected + 1) % len(choices)
        elif key in ("\n", "\r", curses.KEY_ENTER):
            return 10 + int(choices[selected][0])
        elif key == "\x1b":
            return 10
        elif isinstance(key, str) and key in "01234567":
            return 10 + int(key)


def main() -> int:
    status = setup_status()
    if sys.argv[1:] == ["--status"]:
        print(*status, sep="\n")
        return 0
    try:
        import curses
    except ImportError:
        return 1
    try:
        return curses.wrapper(select_action, status, sys.argv[1:], curses)
    except curses.error:
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
