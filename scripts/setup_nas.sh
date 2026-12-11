#!/usr/bin/env bash
set -euo pipefail
umask 077
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

find_setup_python() {
    local candidate
    for candidate in .venv/bin/python data/nas-venv/bin/python python3; do
        if "$candidate" -c 'import sys; assert sys.version_info >= (3, 10)' 2>/dev/null; then
            echo "$candidate"
            return
        fi
    done
    echo "La comprobación requiere Python 3.10 o posterior." >&2
    return 1
}

guided_setup() {
    local option answer port checker menu_result visual
    local choices=(
        "1  Preparar el archivo de fotos"
        "2  Iniciar la API y el panel privado"
        "3  Comprobar la instalación"
        "4  Iniciar la instancia familiar para un proxy"
        "5  Reanudar la indexación"
        "6  Iniciar solo el panel si la API ya está en marcha"
        "7  Comprobar la instancia familiar para un proxy"
        "0  Salir"
    )
    while true; do
        checker="$(find_setup_python 2>/dev/null || true)"
        visual=false option=
        if [[ -t 0 && -t 1 && -n "$checker" ]]; then
            menu_result=0
            "$checker" -B scripts/setup_menu.py "${choices[@]}" || menu_result=$?
            if [[ "$menu_result" == 130 ]]; then return 130; fi
            if (( menu_result >= 10 && menu_result <= 17 )); then
                visual=true option=$((menu_result - 10))
            fi
        fi
        if ! "$visual"; then
            printf '\nChromantis · Configuración y mantenimiento\n\n'
            if [[ -n "$checker" ]]; then
                "$checker" -B scripts/setup_menu.py --status || true
                printf '\n'
            fi
            printf '  %s\n' "${choices[@]}"
            read -r -p "Elige una opción [0]: " option || return 0
        fi
        case "$option" in
            1)
                if bash scripts/setup_nas.sh --setup-family --preview; then
                    read -r -p "¿Aplicar estos cambios? [s/N]: " answer || return 0
                    if [[ "$answer" == [sS] ]]; then
                        bash scripts/setup_nas.sh --setup-family || true
                    fi
                fi
                ;;
            2|6)
                read -r -p "Puerto local del panel [8788]: " port || return 0
                if [[ -n "$port" && ! "$port" =~ ^[0-9]{1,5}$ ]]; then
                    echo "Introduce un número de puerto entre 1 y 65535."
                elif [[ "$option" == 2 ]]; then
                    exec bash scripts/setup_nas.sh --start-owner "${port:-8788}"
                elif checker="$(find_setup_python)"; then
                    exec "$checker" scripts/run_owner_dashboard.py --port "${port:-8788}"
                fi
                ;;
            3)
                if checker="$(find_setup_python)"; then
                    "$checker" scripts/check_setup.py || true
                fi
                ;;
            4) exec bash scripts/setup_nas.sh --start-family-api ;;
            5) bash scripts/setup_nas.sh --resume-index || true ;;
            7)
                if checker="$(find_setup_python)"; then
                    "$checker" scripts/check_setup.py --family-port || true
                fi
                ;;
            ""|0) return 0 ;;
            *) echo "Elige un número del menú." ;;
        esac
        if "$visual"; then
            read -r -p "Pulsa Enter para volver al menú. " answer || return 0
        fi
    done
}

config_args=()
setup_package='.[telegram]'
resume_index=false
start_api_only=false
owner_port=
start_family_api=false
family_port_args=()
preview=false
case "${1:-}" in
    "") setup=true; launch=true ;;
    --guided)
        if [[ "$#" -ne 1 ]]; then
            echo "Usa --guided como opción única." >&2
            exit 2
        fi
        guided_setup
        exit
        ;;
    --setup-only) setup=true; launch=false ;;
    --start-only) setup=false; launch=true ;;
    --start-api-only)
        if [[ "$#" -ne 1 ]]; then
            echo "Usa --start-api-only como opción única." >&2
            exit 2
        fi
        setup=false; launch=true; start_api_only=true
        ;;
    --start-owner)
        if [[ "$#" -gt 2 || ! "${2-8788}" =~ ^[0-9]{1,5}$ ]]; then
            echo "Usa --start-owner [PUERTO]." >&2
            exit 2
        fi
        setup=false; launch=true; owner_port="${2-8788}"
        ;;
    --start-family-api)
        if [[ "$#" -gt 2 || ( "$#" -eq 2 && ! "$2" =~ ^[0-9]{1,5}$ ) ]]; then
            echo "Usa --start-family-api [PUERTO]." >&2
            exit 2
        fi
        setup=false; launch=true; start_family_api=true
        family_port_args=("${@:2}")
        ;;
    --resume-index)
        if [[ "$#" -ne 1 ]]; then
            echo "Usa --resume-index como opción única." >&2
            exit 2
        fi
        setup=false; launch=false; resume_index=true
        if [[ ! -s .env || ! -r .env ]]; then
            echo "Falta la configuración local. Ejecuta primero bash scripts/setup_nas.sh." >&2
            exit 1
        fi
        ;;
    --rotate-token) setup=true; launch=true; config_args=(--rotate-token) ;;
    --setup-family)
        if [[ "$#" -gt 2 || ( "$#" -eq 2 && "${2:-}" != --preview ) ]]; then
            echo "Usa --setup-family [--preview]." >&2
            exit 2
        fi
        setup=true; launch=false
        config_args=(--family)
        setup_package='.[thumbnails]'
        if [[ "${2:-}" == --preview ]]; then preview=true; fi
        ;;
    --preview)
        if [[ "$#" -ne 1 ]]; then
            echo "Usa --preview como opción única." >&2
            exit 2
        fi
        preview=true
        ;;
    *) echo "Usage: bash scripts/setup_nas.sh [--guided|--preview|--setup-family [--preview]|--setup-only|--resume-index|--start-only|--start-api-only|--start-owner [PORT]|--start-family-api [PORT]|--rotate-token]" >&2; exit 2 ;;
esac

if "$preview"; then
    preview_python="$(find_setup_python)"
    exec "$preview_python" -B scripts/configure_nas.py "${config_args[@]}" --preview
fi

mkdir -p data
if ! "$resume_index"; then
    lock_file=data/nas.lock
    if "$start_family_api"; then lock_file=data/family-api.lock; fi
    exec 9>"$lock_file"
    if ! flock -n 9; then
        if "$start_family_api"; then
            echo "La instancia familiar ya está en ejecución en este directorio." >&2
        else
            echo "Chromantis is already running or being configured in this checkout." >&2
        fi
        exit 1
    fi
fi

if "$setup" || "$resume_index"; then
    # Setup can change .env or Python. A running API only holds its runtime lock.
    exec 8>data/nas-setup.lock
    if ! flock -n 8; then
        echo "Ya hay una instalación o indexación en marcha. Espera a que termine." >&2
        exit 1
    fi
fi

venv=.venv
if [[ -e "$venv" ]] && ! "$venv/bin/python" -c 'import sys; assert sys.version_info >= (3, 10)' 2>/dev/null; then
    venv=data/nas-venv
fi
python="$venv/bin/python"

find_uv() {
    if command -v uv >/dev/null 2>&1; then
        uv="$(command -v uv)"
        return
    fi
    uv="$HOME/.local/bin/uv"
    if [[ ! -x "$uv" ]]; then
        (
            installer="$(mktemp)"
            trap 'rm -f -- "$installer"' EXIT
            curl -fsSL https://astral.sh/uv/install.sh -o "$installer"
            UV_INSTALL_DIR="$HOME/.local/bin" UV_NO_MODIFY_PATH=1 sh "$installer"
        )
    fi
}

if "$setup"; then
    if ! "$python" -c 'import sys; assert sys.version_info >= (3, 10)' 2>/dev/null; then
        if python3 -c 'import sys; assert sys.version_info >= (3, 10)' 2>/dev/null; then
            python3 -m venv "$venv" || { find_uv; "$uv" venv --allow-existing --python "$(command -v python3)" "$venv"; }
        else
            find_uv
            "$uv" python install 3.12
            "$uv" venv --allow-existing --python 3.12 "$venv"
        fi
    fi
    if "$python" -m pip --version >/dev/null 2>&1; then
        "$python" -m pip install "$setup_package"
    else
        find_uv
        "$uv" pip install --python "$python" "$setup_package"
    fi
    "$python" scripts/configure_nas.py "${config_args[@]}"
fi

if "$resume_index" && ! "$python" -c 'import sys; assert sys.version_info >= (3, 10)' 2>/dev/null; then
    echo "Falta el entorno Python preparado. Ejecuta primero bash scripts/setup_nas.sh." >&2
    exit 1
fi

if "$setup" || "$resume_index"; then
    if ! "$python" scripts/reindex_source.py --incremental --progress-every 500; then
        echo "No se completó el índice. Corrige el error anterior y ejecuta bash scripts/setup_nas.sh --resume-index." >&2
        exit 1
    fi
    exec 8>&-
fi

if [[ "${config_args[0]:-}" == --family ]]; then
    echo "Índice listo. En el menú guiado, elige 2 para iniciar la API y el panel privado."
    echo "Para abrir el menú desde la terminal: bash scripts/setup_nas.sh --guided"
fi

if "$launch"; then
    if [[ ! -r .env || ! -x "$python" ]]; then
        echo "Run bash scripts/setup_nas.sh first." >&2
        exit 1
    fi
    if "$start_family_api"; then
        exec "$python" -u scripts/run_api.py --family-port "${family_port_args[@]}"
    fi
    if "$start_api_only"; then
        # The foreground API inherits fd 9 and holds the installer lock until it exits.
        exec "$python" -u scripts/run_api.py
    fi
    api_pid= companion_pid=
    cleanup() {
        for pid in "$api_pid" "$companion_pid"; do
            if [[ -n "$pid" ]]; then
                kill "$pid" 2>/dev/null || true
            fi
        done
        for pid in "$api_pid" "$companion_pid"; do
            if [[ -n "$pid" ]]; then
                wait "$pid" 2>/dev/null || true
            fi
        done
    }
    trap cleanup EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    trap 'exit 129' HUP
    "$python" -u scripts/run_api.py &
    api_pid=$!
    if [[ -n "$owner_port" ]]; then
        "$python" -u scripts/run_owner_dashboard.py --port "$owner_port" &
        companion_pid=$!
        echo "Pulsa Ctrl+C para detener la API y el panel privado."
    else
        "$python" -u scripts/run_bot.py &
        companion_pid=$!
        echo "Press Ctrl+C to stop the API and bot."
    fi
    if wait -n; then
        echo "A Chromantis process stopped."
    else
        exit "$?"
    fi
fi
