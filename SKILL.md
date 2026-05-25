---
name: deploy-vps
description: Autonomous VPS deployment skill. Bundles vps-sync for complete deployment workflow. Trigger: "deploy to vps", "задеплой на vps".
---

# Deploy VPS Skill (Autonomous)

Deploys current project to VPS with Docker, Nginx, and optional Systemd.

## Architecture

This skill is **fully autonomous** — bundles vps-sync modules internally:

```
deploy-vps/
├── SKILL.md              # This file
├── helpers/
│   └── executor.py       # Deployment executor
├── vps-sync/             # Bundled vps-sync
│   ├── sync.sh           # Main sync script
│   ├── config.conf       # VPS credentials (configure!)
│   ├── exclude.txt       # Rsync exclusions
│   ├── lib/
│   │   ├── remote.sh     # SSH/rsync transport
│   │   └── deploy_db.py  # Deploy metadata DB
│   └── helpers/
│       └── deploy.sh     # Deploy DB helper
└── templates/
    ├── docker-compose.yml.j2
    ├── nginx.conf.j2
    └── systemd.service.j2
```

## Prerequisites

- Project in `~/projects/<project_name>/`
- Git repo with remote (GitHub, SourceCraft, etc.)
- Python 3.10+
- Jinja2: `pip install jinja2`

## Installation

```bash
git clone git@github.com:hdworker/opencode-deploy-vps-skill.git ~/.config/opencode/skills/deploy-vps
pip install -r ~/.config/opencode/skills/deploy-vps/requirements.txt
```

## Configuration

Edit `~/.config/opencode/skills/deploy-vps/vps-sync/config.conf`:

```bash
nano ~/.config/opencode/skills/deploy-vps/vps-sync/config.conf
```

Fill in:
- `VPS_HOST` — your VPS IP
- `VPS_USER` — SSH user
- `VPS_PASS` — password (or use SSH keys, leave empty)

## Workflow

### 1. Detect project
Uses `opencode.cwd` to determine project directory.

### 2. Check deploy config
Queries bundled deploy DB. If null → asks user for:
- domain (optional)
- internal_port, external_port
- protocol, container_name, notes

### 3. Check/create git remote
If no remote → asks for URL.

### 4. Push to remote
```bash
git push -u origin main
```

### 5. Generate configs from templates
- `deploy/docker-compose.yml` (if Dockerfile exists)
- `deploy/nginx.conf` (if domain set)
- `deploy/<project>.service` (optional)

### 6. Sync to VPS
Uses bundled `vps-sync/sync.sh push`.

### 7. Deploy on VPS
- Build and run docker compose
- Deploy nginx config (if domain set)

### 8. Report status
- Git remote URL
- Docker container status
- Domain / URL

## Usage

Trigger phrases:
- "deploy to vps"
- "задеплой на vps"
- "deploy code to vps"

## Manual commands

```bash
# Sync project to VPS
~/.config/opencode/skills/deploy-vps/vps-sync/sync.sh push <project>

# Deploy nginx config
~/.config/opencode/skills/deploy-vps/vps-sync/sync.sh deploy nginx <project>

# Deploy systemd service
~/.config/opencode/skills/deploy-vps/vps-sync/sync.sh deploy systemd <project>
```

## Update flow (after initial deploy)

```bash
# Push from local
git push origin main

# Rebuild on VPS
ssh dev@<host> "cd /home/dev/<project> && docker compose up -d --build"
```

## Security

**Never commit real credentials!**

The bundled `config.conf` uses placeholder values. Edit after installation.