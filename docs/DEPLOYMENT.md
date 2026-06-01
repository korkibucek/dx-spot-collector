# Deployment

## Supported Hosts

- Ubuntu Server 24.04
- AlmaLinux 10

Other operating systems are rejected by `scripts/deploy.sh` to avoid surprising package-manager behavior.

## One-Command Deployment

```bash
sudo ./scripts/deploy.sh
```

The script:

- detects and validates the OS
- installs Docker and Compose support when missing
- creates `.env` from `.env.example` when missing
- generates a database password for new deployments
- builds and starts containers
- waits for API and collector health endpoints
- prints API and CLI connection details

## Options

```bash
sudo ./scripts/deploy.sh --interface 0.0.0.0
sudo ./scripts/deploy.sh --api-port 8080
sudo ./scripts/deploy.sh --cli-port 5959
sudo ./scripts/deploy.sh --rebuild
sudo ./scripts/deploy.sh --status
sudo ./scripts/deploy.sh --logs
```

## Manual Compose Commands

```bash
cp .env.example .env
docker compose up -d --build
docker compose ps
docker compose logs -f --tail=200
```

## Uninstall

Stop and remove containers while preserving data:

```bash
sudo ./scripts/uninstall.sh
```

Stop containers and delete the PostgreSQL data volume:

```bash
sudo ./scripts/uninstall.sh --purge-data
```

## Post-Deploy Checks

```bash
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8080/stats
telnet 127.0.0.1 5959
```

Inside the CLI:

```text
HELP
RECENT 10
STATS
QUIT
```

## Upgrade

For code-only upgrades:

```bash
git pull
sudo ./scripts/deploy.sh --rebuild
```

For future schema-changing releases, check release notes first. Version `0.1.0` uses PostgreSQL initialization SQL for new volumes and does not yet include a migration runner.

