#!/usr/bin/env python3
"""
Deploy VPS executor — executes deployment workflow using bundled vps-sync modules.
Called by OpenCode skill to deploy project to VPS.
"""
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

# Skill paths - all files bundled within skill directory
SKILL_DIR = Path(__file__).parent.parent
VPS_SYNC_DIR = SKILL_DIR / "vps-sync"
DEPLOY_DB = VPS_SYNC_DIR / "lib" / "deploy_db.py"
SYNC_SH = VPS_SYNC_DIR / "sync.sh"
CONFIG_FILE = VPS_SYNC_DIR / "config.conf"

# Templates
TEMPLATES_DIR = SKILL_DIR / "templates"


def run_cmd(cmd: list, check=False, capture=True) -> subprocess.CompletedProcess:
    """Run local command"""
    return subprocess.run(cmd, check=check, capture_output=capture, text=True)


def run_ssh(cmd: str, check=False) -> subprocess.CompletedProcess:
    """Run command on VPS via ssh"""
    config = load_config()
    ssh_opts = ["ssh", "-o", "StrictHostKeyChecking=no"]
    if config.get("VPS_PORT"):
        ssh_opts.extend(["-p", config["VPS_PORT"]])
    ssh_opts.append(f"{config['VPS_USER']}@{config['VPS_HOST']}")
    return subprocess.run(ssh_opts + [cmd], check=check, capture_output=True, text=True)


def load_config() -> dict:
    """Load bundled config"""
    config = {}
    if CONFIG_FILE.exists():
        content = CONFIG_FILE.read_text()
        for line in content.splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                config[key.strip()] = value.strip().strip('"')
    return config


def load_deploy_config(project_name: str) -> Optional[dict]:
    """Load deploy config from bundled DB"""
    if not DEPLOY_DB.exists():
        return None
    result = run_cmd(["python3", str(DEPLOY_DB), "get", project_name])
    if result.returncode == 0 and result.stdout.strip() != "null":
        return json.loads(result.stdout.strip())
    return None


def save_deploy_config(config: dict) -> bool:
    """Save deploy config to bundled DB"""
    if not DEPLOY_DB.exists():
        return False
    result = run_cmd(["python3", str(DEPLOY_DB), "set", json.dumps(config)])
    return result.returncode == 0


def render_template(name: str, context: dict) -> str:
    """Render Jinja2 template"""
    try:
        import jinja2
    except ImportError:
        print("[ERROR] jinja2 not installed. Run: pip install jinja2", file=sys.stderr)
        sys.exit(1)
    
    template_path = TEMPLATES_DIR / name
    if not template_path.exists():
        return ""
    
    template = jinja2.Template(template_path.read_text())
    return template.render(**context)


def check_git_remote(project_dir: str) -> Optional[str]:
    """Check if git remote exists"""
    result = run_cmd(["git", "-C", project_dir, "remote", "get-url", "origin"], check=False)
    if result.returncode == 0:
        return result.stdout.strip()
    return None


def push_to_remote(project_dir: str, branch: str = "main") -> bool:
    """Push to git remote"""
    result = run_cmd(["git", "-C", project_dir, "push", "-u", "origin", branch], check=False)
    if result.returncode != 0:
        # Try master if main fails
        result = run_cmd(["git", "-C", project_dir, "push", "-u", "origin", "master"], check=False)
    return result.returncode == 0


def sync_to_vps(project_name: str) -> bool:
    """Sync project to VPS using bundled vps-sync"""
    if not SYNC_SH.exists():
        print(f"[ERROR] vps-sync not found at {SYNC_SH}", file=sys.stderr)
        return False
    
    result = run_cmd([str(SYNC_SH), "push", project_name], check=False)
    return result.returncode == 0


def deploy_docker_on_vps(project_name: str) -> bool:
    """Build and run docker compose on VPS"""
    config = load_config()
    cmd = f"cd /home/dev/{project_name} && docker compose up -d --build"
    result = run_ssh(cmd)
    return result.returncode == 0


def deploy_nginx(project_name: str) -> bool:
    """Deploy nginx config via bundled vps-sync"""
    if not SYNC_SH.exists():
        return False
    result = run_cmd([str(SYNC_SH), "deploy", "nginx", project_name], check=False)
    return result.returncode == 0


def get_docker_status(project_name: str, container_name: str) -> str:
    """Get docker container status on VPS"""
    cmd = f"docker ps --filter name=^{container_name}$ --format '{{{{.Status}}}}'"
    result = run_ssh(cmd)
    return result.stdout.strip() if result.returncode == 0 else "unknown"


def main():
    if len(sys.argv) < 2:
        print("Usage: executor.py <project_dir>", file=sys.stderr)
        sys.exit(1)
    
    project_dir = Path(sys.argv[1]).expanduser()
    if not project_dir.exists():
        print(f"[ERROR] Project directory not found: {project_dir}", file=sys.stderr)
        sys.exit(1)
    
    project_name = project_dir.name
    print(f"\n=== Deploying: {project_name} ===\n")
    
    # Step 1: Check deploy config
    print("[1/7] Checking deploy config...")
    deploy_config = load_deploy_config(project_name)
    
    if not deploy_config:
        print("Deploy config not found. Please provide:")
        domain = input("  Domain (optional, for nginx): ").strip() or None
        internal_port = input("  Internal port [3000]: ").strip() or "3000"
        external_port = input("  External port [8080]: ").strip() or "8080"
        protocol = input("  Protocol [http]: ").strip() or "http"
        container_name = input(f"  Container name [{project_name}]: ").strip() or project_name
        notes = input("  Notes: ").strip() or ""
        
        deploy_config = {
            "name": project_name,
            "domain": domain,
            "internal_port": int(internal_port),
            "external_port": int(external_port),
            "protocol": protocol,
            "container_name": container_name,
            "notes": notes
        }
        save_deploy_config(deploy_config)
        print(f"[OK] Deploy config saved")
    
    # Step 2: Check git remote
    print("\n[2/7] Checking git remote...")
    remote_url = check_git_remote(str(project_dir))
    if not remote_url:
        remote_url = input("  Git remote URL (GitHub, GitLab, etc.): ").strip()
        if remote_url:
            run_cmd(["git", "-C", str(project_dir), "remote", "add", "origin", remote_url], check=False)
            print(f"[OK] Remote added: {remote_url}")
        else:
            print("[WARN] No remote URL provided, skipping git push")
    
    # Step 3: Push to remote
    if remote_url:
        print("\n[3/7] Pushing to remote...")
        if push_to_remote(str(project_dir)):
            print("[OK] Pushed to remote")
        else:
            print("[WARN] Git push failed")
    
    # Step 4: Generate configs
    print("\n[4/7] Generating configs...")
    deploy_dir = project_dir / "deploy"
    deploy_dir.mkdir(exist_ok=True)
    
    # Docker compose
    if (project_dir / "Dockerfile").exists():
        compose_path = deploy_dir / "docker-compose.yml"
        if not compose_path.exists():
            compose_content = render_template("docker-compose.yml.j2", {
                "container_name": deploy_config.get("container_name", project_name),
                "internal_port": deploy_config.get("internal_port", 3000),
                "external_port": deploy_config.get("external_port", 8080),
                "project_name": project_name,
            })
            compose_path.write_text(compose_content)
            print(f"[OK] Generated docker-compose.yml")
    
    # Nginx config
    if deploy_config.get("domain"):
        nginx_path = deploy_dir / "nginx.conf"
        if not nginx_path.exists():
            nginx_content = render_template("nginx.conf.j2", {
                "domain": deploy_config["domain"],
                "external_port": deploy_config.get("external_port", 8080),
            })
            nginx_path.write_text(nginx_content)
            print(f"[OK] Generated nginx.conf")
    
    # Step 5: Sync to VPS
    print("\n[5/7] Syncing to VPS...")
    if sync_to_vps(project_name):
        print("[OK] Synced to VPS")
    else:
        print("[WARN] Sync failed")
    
    # Step 6: Deploy docker
    print("\n[6/7] Building docker container...")
    if deploy_docker_on_vps(project_name):
        print("[OK] Docker container deployed")
    else:
        print("[WARN] Docker deploy failed")
    
    # Step 7: Deploy nginx
    if deploy_config.get("domain"):
        print("\n[7/7] Deploying nginx...")
        if deploy_nginx(project_name):
            print("[OK] Nginx deployed")
        else:
            print("[WARN] Nginx deploy failed")
    
    # Report status
    print("\n=== Deployment Complete ===")
    print(f"Project: {project_name}")
    print(f"Remote: {remote_url or 'N/A'}")
    if deploy_config.get("domain"):
        print(f"Domain: {deploy_config['domain']}")
    print(f"Container: {deploy_config.get('container_name', project_name)}")
    
    container_status = get_docker_status(project_name, deploy_config.get("container_name", project_name))
    print(f"Docker status: {container_status}")


if __name__ == "__main__":
    main()
