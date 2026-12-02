# MYXMEN Laptop Runbook — Dell Latitude 5420 (Linux Mint)

**Target Device:** Dell Latitude 5420  
**Execution Environment:** Linux Mint (21.x / 22.x, x86_64 glibc, native bash)  
**Docker Required:** No  
**External Paid Services Required:** No (`$0.00` spend by default)

---

## 1. Prerequisites

Linux Mint ships with `python3` (with built-in `sqlite3`) and `git`. Verify they are installed:

```bash
# [Linux Mint bash]
python3 --version   # Must be Python 3.10 or newer
git --version
```

If `git` or `python3` is missing:

```bash
# [Linux Mint bash]
sudo apt-get update
sudo apt-get install -y git python3
```

---

## 2. Clean Clone & First-Time Setup

```bash
# [Linux Mint bash]
git clone https://github.com/zakshub/myxmen.git
cd myxmen

# Optional: create local environment configuration (never committed to Git)
cp .env.example .env

# Initialize SQLite WAL database, apply migrations, and seed canonical 33-role roster
./scripts/myxmen.sh init

# Optional: load clearly labeled [DEMO DATA] sample project & feature to inspect immediately
./scripts/myxmen.sh seed-demo

# Run local health & integrity diagnostics
./scripts/myxmen.sh doctor
```

---

## 3. Start, Access, Status, and Stop

### Start in foreground (recommended while evaluating; press `Ctrl+C` to stop)
```bash
# [Linux Mint bash]
./scripts/myxmen.sh start
```

### Start in background (persists cleanly after closing terminal tab)
```bash
# [Linux Mint bash]
./scripts/myxmen.sh start-bg
./scripts/myxmen.sh status
```

### Open in Browser (and optional Desktop PWA Install)
Open `http://127.0.0.1:8787` in Chromium, Chrome, Brave, or Firefox.
- In Chromium/Chrome, click the **Install MYXMEN** icon in the address bar to pin MYXMEN as a standalone desktop Progressive Web App.

### Stop or Restart
```bash
# [Linux Mint bash]
./scripts/myxmen.sh stop
./scripts/myxmen.sh restart
```

---

## 4. Update from GitHub Safely

Always back up your local SQLite database before pulling updates:

```bash
# [Linux Mint bash]
cd ~/myxmen
./scripts/myxmen.sh backup --label pre_update
./scripts/myxmen.sh stop
git pull origin main
./scripts/myxmen.sh init
./scripts/check.sh
./scripts/myxmen.sh start-bg
```

---

## 5. Run Verification Checks & Tests Locally

```bash
# [Linux Mint bash]
./scripts/check.sh
```

This runs:
1. Python bytecode compilation check (`compileall`).
2. Secret hygiene scan across repository files.
3. PWA manifest & static asset integrity checks (plus JS syntax checks if Node is installed).
4. Clean temp-DB migration & 33-role organization smoke test.
5. Full automated unit & HTTP integration test suite (`tests/test_*.py`).

---

## 6. Reset or Remove Demo Data

To remove ONLY `[DEMO DATA]` projects while keeping your real projects intact:
```bash
# [Linux Mint bash]
./scripts/myxmen.sh clear-demo
```

To completely wipe local state and start fresh (back up first!):
```bash
# [Linux Mint bash]
./scripts/myxmen.sh stop
./scripts/myxmen.sh backup --label before_reset
rm -f data/myxmen.db data/myxmen.db-wal data/myxmen.db-shm
./scripts/myxmen.sh init
```

---

## 7. Accessing Laptop-Hosted MYXMEN from Your Pixel 7 Pro

See [BACKUP_RESTORE_AND_LAN.md](BACKUP_RESTORE_AND_LAN.md) for:
- **Option A (Most Secure):** SSH local port forwarding (`ssh -L 8787:127.0.0.1:8787 ...`) — keeps MYXMEN bound to `127.0.0.1`!
- **Option B (Local Wi-Fi LAN):** Setting a strong `MYXMEN_OWNER_PIN` (min 8 chars), setting `MYXMEN_HOST=0.0.0.0`, and opening port `8787/tcp` only for your local subnet in Linux Mint UFW (`sudo ufw allow from 192.168.0.0/16 to any port 8787 proto tcp`).

---

## 8. Troubleshooting (Linux Mint)

| Symptom | Cause | Fix |
|---|---|---|
| `Address already in use` on port `8787` | Another process or previous MYXMEN run holds port `8787`. | Run `./scripts/myxmen.sh stop` or set `MYXMEN_PORT=8788` in `.env`. |
| `Refusing to bind MYXMEN to non-loopback host` | `MYXMEN_HOST=0.0.0.0` was set without an 8+ char `MYXMEN_OWNER_PIN`. | Keep `MYXMEN_HOST=127.0.0.1` or set `MYXMEN_OWNER_PIN` (8+ chars) in `.env`. |
| `Permission denied` running `./scripts/myxmen.sh` | Executable bit missing after zip/copy. | Run `chmod +x scripts/*.sh`. |
| Logs inspection for background run | Checking startup errors. | Run `tail -n 50 data/myxmen.log`. |
