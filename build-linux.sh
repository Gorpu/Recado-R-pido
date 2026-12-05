#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
PYTHON="$PROJECT_DIR/.venv-linux/bin/python"
OUTPUT_DIRECTORY="$PROJECT_DIR/output/RecadoRapido-Linux"
TEMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/recado-rapido-linux.XXXXXXXX")"
trap 'rm -rf "$TEMP_ROOT"' EXIT

if [[ ! -x "$PYTHON" ]]; then
    echo "Python Linux não encontrado: $PYTHON" >&2
    echo "Crie .venv-linux nesta pasta e instale requirements.txt e pyinstaller." >&2
    exit 1
fi

"$PYTHON" -c 'import PyInstaller, flask, waitress, yaml, pymysql, playwright.sync_api'

"$PYTHON" -m PyInstaller \
    --noconfirm \
    --onefile \
    --console \
    --name RecadoRapido \
    --distpath "$TEMP_ROOT/dist" \
    --workpath "$TEMP_ROOT/work" \
    --specpath "$TEMP_ROOT/spec" \
    --collect-data playwright \
    --add-data "$PROJECT_DIR/app/static:app/static" \
    --add-data "$PROJECT_DIR/app/data/migrations:app/data/migrations" \
    "$PROJECT_DIR/build_entry.py"

BUILT_EXECUTABLE="$TEMP_ROOT/dist/RecadoRapido"
if [[ ! -f "$BUILT_EXECUTABLE" ]]; then
    echo "PyInstaller não produziu o executável esperado." >&2
    exit 1
fi

"$BUILT_EXECUTABLE" --build-self-test
install -D -m 755 "$BUILT_EXECUTABLE" "$OUTPUT_DIRECTORY/RecadoRapido"
echo "Build Linux concluído: $OUTPUT_DIRECTORY/RecadoRapido"
