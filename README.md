# OpenCode Deploy VPS Skill (Autonomous)

Fully autonomous VPS deployment skill for OpenCode. Bundles vps-sync internally — no external dependencies.

## Features

- ✅ Complete deployment workflow
- ✅ Bundled vps-sync (no external install needed)
- ✅ Docker Compose support
- ✅ Nginx auto-configuration
- ✅ Systemd service deployment
- ✅ Git-based sync (push/pull)
- ✅ Deploy metadata database (SQLite)

## Quick Start

```bash
# Clone skill
git clone git@github.com:hdworker/opencode-deploy-vps-skill.git ~/.config/opencode/skills/deploy-vps

# Install Python dependencies
pip install -r ~/.config/opencode/skills/deploy-vps/requirements.txt

# Configure VPS credentials
nano ~/.config/opencode/skills/deploy-vps/vps-sync/config.conf
```

Fill in `config.conf`:
```
VPS_HOST="46.30.42.129"
VPS_USER="dev"
VPS_PASS=""  # or your password, or use SSH keys
```

## Usage in OpenCode

Trigger phrases:
- "deploy to vps"
- "задеплой на vps"
- "deploy code to vps"

## Structure

```
deploy-vps/
├── SKILL.md              # Skill definition
├── README.md             # This file
├── requirements.txt      # Python dependencies
├── helpers/
│   └── executor.py       # Main deployment logic
├── vps-sync/             # Bundled vps-sync
│   ├── sync.sh           # Sync script
│   ├── config.conf       # VPS credentials
│   ├── exclude.txt       # Rsync exclusions
│   ├── lib/
│   │   ├── remote.sh     # SSH transport
│   │   └── deploy_db.py  # Deploy DB
│   └── helpers/
│       └── deploy.sh     # DB helper
└── templates/
    ├── docker-compose.yml.j2
    ├── nginx.conf.j2
    └── systemd.service.j2
```

## Requirements

- Python 3.10+
- Jinja2 (`pip install jinja2`)
- Git configured with SSH keys
- Docker on VPS
- Nginx on VPS (optional)

## Security

**Important:** The bundled `config.conf` contains example values only. Edit it after installation with your real credentials.

Never commit `config.conf` with real credentials to git!