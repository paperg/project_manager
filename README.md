# Vue 3 + TypeScript + Vite

This template should help get you started developing with Vue 3 and TypeScript in Vite. The template uses Vue 3 `<script setup>` SFCs, check out the [script setup docs](https://v3.vuejs.org/api/sfc-script-setup.html#sfc-script-setup) to learn more.

Learn more about the recommended Project Setup and IDE Support in the [Vue Docs TypeScript Guide](https://vuejs.org/guide/typescript/overview.html#project-setup).

cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env


uvicorn app.main:app --reload --port 9527
npm install
npm run dev

## Deploy Scripts (backend serves frontend static files)

Use scripts in `scripts/deploy/` to package, install service, and manage runtime.

### 1) Build release package

```bash
./scripts/deploy/package.sh
```

Output is generated under `release/` as both a directory and `.tar.gz`.

### 2) Install as systemd service

```bash
sudo ./scripts/deploy/install-services.sh /opt/project-manager
```

- First argument: install directory where release files are unpacked.
- Second argument: package archive path (optional, default: latest in `release/`).
- Backend port is configured by service env `PORT` (default `9527` in `install-services.sh`).
- Service created:
  - `project-manager-backend.service` (serves both `/api/*` and frontend pages)

### 3) Service operations

```bash
./scripts/deploy/service.sh start
./scripts/deploy/service.sh stop
./scripts/deploy/service.sh restart
./scripts/deploy/service.sh status
./scripts/deploy/service.sh logs 300
./scripts/deploy/service.sh follow
```