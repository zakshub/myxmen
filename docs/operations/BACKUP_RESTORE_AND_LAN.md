# MYXMEN Backup, Restore, Portable Export & Safe Cross-Device LAN Access

---

## 1. Hot SQLite Backup & Verified Restore

MYXMEN uses SQLite's online Backup API (`sqlite3.Connection.backup`), making backups safe even while the server is running. Every backup produces:
- `backups/myxmen-backup-<UTC>-<label>.db`
- `backups/myxmen-backup-<UTC>-<label>.db.json` (contains file size + SHA-256 checksum)

### Create a Backup (CLI or Web UI)
```bash
# Works on Linux Mint, Native Termux, and Debian PRoot
./scripts/backup.sh --label daily
```
Or open **System & Backups → + Create Verified Backup** in the MYXMEN web UI.

### List Backups
```bash
PYTHONPATH=src python3 -m myxmen backups
```

### Verify & Restore a Backup
Restoring automatically:
1. Validates the backup's SHA-256 checksum against its `.json` manifest.
2. Runs `PRAGMA integrity_check` on the backup file before touching the live database.
3. Creates a `pre_restore_safety` backup of your current live database first.
4. Restores cleanly and reapplies any pending migrations.

```bash
# CLI (automatically stops a running background server before restoring)
./scripts/restore.sh myxmen-backup-20261202T180000Z-daily.db
./scripts/myxmen.sh start-bg
```
Or in the Web UI (acting as **Zak — Owner**): **System & Backups → Verify & Restore**.

---

## 2. Portable Project Exports (Zero Lock-In)

Export any project (including brief, requirements, assumptions, milestones, work items, specialist runs, decisions, approvals, risks, meetings, verifications, releases, handover, and audit log):

```bash
# Portable JSON bundle
./scripts/myxmen.sh export 1 --format json

# Human-readable Markdown Handover Dossier
./scripts/myxmen.sh export 1 --format markdown
```
Or click **Export JSON** / **Export Markdown** directly inside any Project Workspace.

---

## 3. Safe Cross-Device Access (Run on Laptop, View on Pixel 7 Pro)

By default MYXMEN binds strictly to `127.0.0.1:8787` (loopback only). Two safe options exist if you want to run MYXMEN on your Dell Latitude 5420 (Linux Mint) and operate it from your Pixel 7 Pro browser:

### Option A (Recommended — Zero Firewall Exposure): SSH Port Forwarding

Keep `MYXMEN_HOST=127.0.0.1` on the laptop. From **Termux on your Pixel 7 Pro**:

```bash
# [Termux Native Shell on Pixel 7 Pro]
# Replace <mint-user> and <laptop-lan-ip> with your Linux Mint username and Wi-Fi IP
ssh -N -L 8787:127.0.0.1:8787 <mint-user>@<laptop-lan-ip>
```

Then open `http://127.0.0.1:8787` in Chrome on your Pixel 7 Pro. All traffic is encrypted over SSH without exposing port 8787 to the LAN.

### Option B: Direct Local Wi-Fi LAN Mode (Mandatory PIN Lock + Firewall)

MYXMEN **refuses to start** on `0.0.0.0` unless `MYXMEN_OWNER_PIN` is set to at least 8 characters.

1. **On Linux Mint (Dell Latitude 5420)** — edit `.env`:
   ```env
   MYXMEN_HOST=0.0.0.0
   MYXMEN_PORT=8787
   MYXMEN_OWNER_PIN=replace-with-strong-passphrase-12chars
   MYXMEN_SESSION_SECRET=replace-with-random-32-char-hex-string
   ```
2. **Allow port 8787 ONLY on your private local Wi-Fi subnet in Linux Mint UFW:**
   ```bash
   # [Linux Mint bash]
   ip -4 addr show   # Note your laptop LAN IP (e.g., 192.168.1.42)
   sudo ufw allow from 192.168.0.0/16 to any port 8787 proto tcp comment "MYXMEN local LAN"
   sudo ufw status
   ```
3. **Restart MYXMEN on Linux Mint:**
   ```bash
   # [Linux Mint bash]
   ./scripts/myxmen.sh restart
   ```
4. **Open on Pixel 7 Pro Chrome** (connected to the same Wi-Fi network):
   `http://<laptop-lan-ip>:8787` → enter your `MYXMEN_OWNER_PIN` on the Owner Lock screen.

> [!CAUTION]
> Never expose MYXMEN directly to the public internet without a reverse proxy with TLS (HTTPS). Local LAN mode is designed for trusted private home Wi-Fi or personal mobile hotspot networks.
