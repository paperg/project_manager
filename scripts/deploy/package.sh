#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
RELEASE_ROOT="${PROJECT_ROOT}/release"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
OUTPUT_DIR="${RELEASE_ROOT}/project_manager_${TIMESTAMP}"

echo "[1/6] Preparing release directory..."
mkdir -p "${OUTPUT_DIR}"

echo "[2/6] Building frontend..."
cd "${PROJECT_ROOT}"
npm ci
npm run build

echo "[3/6] Copying frontend artifacts..."
mkdir -p "${OUTPUT_DIR}/backend/static"
cp -r "${PROJECT_ROOT}/dist/"* "${OUTPUT_DIR}/backend/static/"

echo "[4/6] Preparing backend package..."
mkdir -p "${OUTPUT_DIR}/backend"
cp -r "${PROJECT_ROOT}/backend/app" "${OUTPUT_DIR}/backend/app"
cp "${PROJECT_ROOT}/backend/requirements.txt" "${OUTPUT_DIR}/backend/requirements.txt"

if [[ -f "${PROJECT_ROOT}/backend/.env" ]]; then
  cp "${PROJECT_ROOT}/backend/.env" "${OUTPUT_DIR}/backend/.env"
else
  cp "${PROJECT_ROOT}/backend/.env.example" "${OUTPUT_DIR}/backend/.env"
fi

if rg -q '^MONGODB_DB=' "${OUTPUT_DIR}/backend/.env"; then
  sed -i 's/^MONGODB_DB=.*/MONGODB_DB=pmdb/' "${OUTPUT_DIR}/backend/.env"
else
  echo 'MONGODB_DB=pmdb' >> "${OUTPUT_DIR}/backend/.env"
fi

echo "[5/6] Writing runtime helper files..."
cat > "${OUTPUT_DIR}/backend/run_backend.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}"

PYTHON_VENV="${PYTHON_VENV:-/home/mongtage/work/pyenv/projm}"

if [[ -f "${PYTHON_VENV}/bin/activate" ]]; then
  # Prefer shared project virtual environment.
  source "${PYTHON_VENV}/bin/activate"
else
  if [[ ! -d ".venv" ]]; then
    python3 -m venv .venv
  fi
  source .venv/bin/activate
fi

pip install -r requirements.txt
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-9527}"
EOF
chmod +x "${OUTPUT_DIR}/backend/run_backend.sh"

echo "[6/6] Creating archive..."
mkdir -p "${RELEASE_ROOT}"
tar -czf "${OUTPUT_DIR}.tar.gz" -C "${RELEASE_ROOT}" "$(basename "${OUTPUT_DIR}")"

echo
echo "Release ready:"
echo "  Directory: ${OUTPUT_DIR}"
echo "  Archive:   ${OUTPUT_DIR}.tar.gz"
