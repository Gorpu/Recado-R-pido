#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
IMPORT_ROOT="$(dirname "$PROJECT_DIR")"
PYTHON="$PROJECT_DIR/.venv-linux/bin/python"
OUTPUT_DIRECTORY="$PROJECT_DIR/output/combraca-linux"
TEMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/combraca-linux.XXXXXXXX")"
trap 'rm -rf "$TEMP_ROOT"' EXIT

if [[ ! -x "$PYTHON" ]]; then
    echo "Python Linux não encontrado: $PYTHON" >&2
    echo "Crie .venv-linux nesta pasta e instale requirements.txt e pyinstaller." >&2
    exit 1
fi

"$PYTHON" -c 'import PyInstaller, flask, waitress, yaml, pymysql, playwright.sync_api'
mkdir -p "$OUTPUT_DIRECTORY"
# A entrada fora do pacote impede a descoberta de um combraca homônimo
# na pasta pai do projeto durante a resolução de imports do PyInstaller.
cp "$PROJECT_DIR/build_entry.py" "$TEMP_ROOT/build_entry.py"

"$PYTHON" -m PyInstaller \
    --noconfirm \
    --onefile \
    --console \
    --name Combraca \
    --paths "$IMPORT_ROOT" \
    --distpath "$TEMP_ROOT/dist" \
    --workpath "$TEMP_ROOT/work" \
    --specpath "$TEMP_ROOT/spec" \
    --collect-all playwright \
    --add-data "$PROJECT_DIR/app/static:combraca/app/static" \
    --add-data "$PROJECT_DIR/app/data/migrations:combraca/app/data/migrations" \
    "$TEMP_ROOT/build_entry.py"

BUILT_EXECUTABLE="$TEMP_ROOT/dist/Combraca"
if [[ ! -f "$BUILT_EXECUTABLE" ]]; then
    echo "PyInstaller não produziu o executável esperado." >&2
    exit 1
fi

"$BUILT_EXECUTABLE" --build-self-test
install -m 755 "$BUILT_EXECUTABLE" "$OUTPUT_DIRECTORY/Combraca"
install -m 755 "$PROJECT_DIR/install-service-debian.sh" \
    "$OUTPUT_DIRECTORY/install-service-debian.sh"

echo "Build Linux concluído. Pacote de instalação: $OUTPUT_DIRECTORY"
echo "Inclui Combraca e install-service-debian.sh; adicione config.yaml no servidor antes da instalação."
