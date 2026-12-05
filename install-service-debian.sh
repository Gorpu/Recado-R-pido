#!/usr/bin/env bash
set -euo pipefail

SERVICE_NAME="recado_rapido"
UNIT_PATH="/etc/systemd/system/${SERVICE_NAME}.service"
INSTALL_DIR="/opt/RecadoRapido"
INSTALL_BINARY="${INSTALL_DIR}/RecadoRapido"
INSTALL_CONFIG="${INSTALL_DIR}/config.yaml"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
SOURCE_BINARY="${SCRIPT_DIR}/RecadoRapido"
SOURCE_CONFIG="${SCRIPT_DIR}/config.yaml"

usage() {
    cat <<'EOF'
Uso: sudo ./install-service-debian.sh [--user USUARIO]

Instala o executável RecadoRapido que está ao lado deste instalador em
/opt/RecadoRapido/RecadoRapido e configura o serviço systemd com esse binário.
O config.yaml deve estar ao lado do instalador ou já existir em /opt/RecadoRapido.
Por padrão, usa o usuário que chamou sudo.
EOF
}

fail() {
    printf 'Erro: %s\n' "$1" >&2
    exit 1
}

SERVICE_USER="${SUDO_USER:-}"
while (($#)); do
    case "$1" in
        --user)
            (($# >= 2)) || fail 'Informe o usuário após --user.'
            SERVICE_USER="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            usage >&2
            fail "Argumento desconhecido: $1"
            ;;
    esac
done

[[ $EUID -eq 0 ]] || fail 'Execute com sudo para instalar em /opt e registrar a unit systemd.'
[[ -n "$SERVICE_USER" ]] || fail 'Informe o usuário de execução com --user USUARIO.'
[[ "$SERVICE_USER" =~ ^[a-z_][a-z0-9_-]*[$]?$ ]] || fail 'Nome de usuário inválido.'
id "$SERVICE_USER" >/dev/null 2>&1 || fail "Usuário não encontrado: $SERVICE_USER"
command -v systemctl >/dev/null 2>&1 || fail 'systemctl não está disponível.'
command -v runuser >/dev/null 2>&1 || fail 'runuser não está disponível.'
[[ -x "$SOURCE_BINARY" || -x "$INSTALL_BINARY" ]] \
    || fail "Executável RecadoRapido não encontrado ao lado do instalador nem em ${INSTALL_BINARY}."
[[ -f "$SOURCE_CONFIG" || -f "$INSTALL_CONFIG" ]] \
    || fail "config.yaml não encontrado. Coloque-o ao lado do instalador ou em ${INSTALL_CONFIG}."

if [[ "$INSTALL_DIR" == *$'\n'* || "$INSTALL_DIR" == *'%'* ]]; then
    fail 'O caminho de instalação contém caracteres não suportados pela unit systemd.'
fi

SERVICE_GROUP="$(id -gn "$SERVICE_USER")"
install -d -o root -g "$SERVICE_GROUP" -m 0750 "$INSTALL_DIR"

if [[ -f "$SOURCE_CONFIG" && ! -f "$INSTALL_CONFIG" ]]; then
    install -o "$SERVICE_USER" -g "$SERVICE_GROUP" -m 0640 "$SOURCE_CONFIG" "$INSTALL_CONFIG"
fi
chown "$SERVICE_USER:$SERVICE_GROUP" "$INSTALL_CONFIG"
chmod 0640 "$INSTALL_CONFIG"
runuser -u "$SERVICE_USER" -- test -r "$INSTALL_CONFIG" \
    || fail "O usuário $SERVICE_USER não consegue ler ${INSTALL_CONFIG}."

if [[ -x "$SOURCE_BINARY" && "$SOURCE_BINARY" != "$INSTALL_BINARY" ]]; then
    printf 'Validando executável recebido...\n'
    runuser -u "$SERVICE_USER" -- "$SOURCE_BINARY" --build-self-test \
        || fail 'O diagnóstico do executável falhou; nenhum serviço foi atualizado.'
    install -o root -g root -m 0755 "$SOURCE_BINARY" "$INSTALL_BINARY"
else
    [[ -x "$INSTALL_BINARY" ]] || fail "Executável instalado não encontrado: $INSTALL_BINARY"
    printf 'Validando executável já instalado...\n'
    runuser -u "$SERVICE_USER" -- "$INSTALL_BINARY" --build-self-test \
        || fail 'O diagnóstico do executável instalado falhou.'
fi

unit_quote() {
    local value="${1//\\/\\\\}"
    value="${value//\"/\\\"}"
    printf '"%s"' "$value"
}

TEMP_UNIT="$(mktemp)"
trap 'rm -f "$TEMP_UNIT"' EXIT
{
    cat <<EOF
[Unit]
Description=Recado Rápido API
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=${SERVICE_USER}
Group=${SERVICE_GROUP}
WorkingDirectory=$(unit_quote "$INSTALL_DIR")
Environment=PYTHONUNBUFFERED=1
ExecStart=$(unit_quote "$INSTALL_BINARY")
Restart=on-failure
RestartSec=5s
TimeoutStopSec=30s
UMask=0027

[Install]
WantedBy=multi-user.target
EOF
} > "$TEMP_UNIT"

install -m 0644 "$TEMP_UNIT" "$UNIT_PATH"
systemctl daemon-reload
systemctl enable --now "${SERVICE_NAME}.service"

if [[ -x "$SOURCE_BINARY" && "$SOURCE_BINARY" != "$INSTALL_BINARY" ]]; then
    rm -f "$SOURCE_BINARY"
fi

printf '\nServiço instalado e iniciado: %s\n' "${SERVICE_NAME}.service"
printf 'Executável: %s\n' "$INSTALL_BINARY"
printf 'Configuração: %s\n' "$INSTALL_CONFIG"
printf 'Usuário: %s\n' "$SERVICE_USER"
printf 'Ver status: sudo systemctl status %s\n' "${SERVICE_NAME}.service"
printf 'Ver logs:   sudo journalctl -u %s -f\n' "${SERVICE_NAME}.service"
