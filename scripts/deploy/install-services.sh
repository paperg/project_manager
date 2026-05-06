#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Please run as root: sudo $0"
  exit 1
fi

INSTALL_DIR="${1:-/opt/project-manager}"
PACKAGE_ARCHIVE="${2:-auto}"
BACKEND_PORT="${BACKEND_PORT:-9527}"
PYTHON_VENV="${PYTHON_VENV:-/home/mongtage/work/pyenv/projm}"
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
RELEASE_ROOT="${PROJECT_ROOT}/release"

BACKEND_SERVICE="project-manager-backend.service"

if [[ "${PACKAGE_ARCHIVE}" == "auto" ]]; then
  PACKAGE_ARCHIVE="$(ls -t "${RELEASE_ROOT}"/project_manager_*.tar.gz 2>/dev/null | head -n 1 || true)"
fi

if [[ -n "${PACKAGE_ARCHIVE}" ]]; then
  if [[ ! -f "${PACKAGE_ARCHIVE}" ]]; then
    echo "Package archive not found: ${PACKAGE_ARCHIVE}"
    exit 1
  fi

  mkdir -p "${INSTALL_DIR}"
  tar -xzf "${PACKAGE_ARCHIVE}" -C "${INSTALL_DIR}" --strip-components=1
  echo "Unpacked package archive to ${INSTALL_DIR}:"
  echo "  ${PACKAGE_ARCHIVE}"
fi

if [[ ! -f "${INSTALL_DIR}/backend/run_backend.sh" ]]; then
  echo "Missing ${INSTALL_DIR}/backend/run_backend.sh"
  echo "Please run package.sh first or pass package archive path as 3rd argument."
  exit 1
fi

if [[ ! -f "${INSTALL_DIR}/backend/static/index.html" ]]; then
  echo "Missing ${INSTALL_DIR}/backend/static/index.html"
  echo "Please run package.sh first or pass package archive path as 3rd argument."
  exit 1
fi

cat > "/etc/systemd/system/${BACKEND_SERVICE}" <<EOF
[Unit]
Description=Project Manager Backend Service
After=network.target

[Service]
Type=simple
WorkingDirectory=${INSTALL_DIR}/backend
Environment=PYTHONUNBUFFERED=1
Environment=PORT=${BACKEND_PORT}
Environment=PYTHON_VENV=${PYTHON_VENV}
ExecStart=/usr/bin/env bash ${INSTALL_DIR}/backend/run_backend.sh
Restart=always
RestartSec=3
User=root
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable "${BACKEND_SERVICE}"
systemctl restart "${BACKEND_SERVICE}"

echo "Installed and started:"
echo "  ${BACKEND_SERVICE}"
