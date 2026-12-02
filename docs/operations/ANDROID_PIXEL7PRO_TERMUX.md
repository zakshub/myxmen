# MYXMEN Android Runbook — Google Pixel 7 Pro (Termux & Debian PRoot)

**Target Device:** Google Pixel 7 Pro (Android, ARM64 / `aarch64`, 393×851 logical viewport)  
**Docker Required:** **No** (Docker is unavailable and unsupported inside Android Termux)  
**Native C++/Rust Compilation Required:** **No** (Zero third-party runtime dependencies; uses built-in Python `sqlite3`)

> [!IMPORTANT]
> **Environment Separation Rule:** Native Android Termux (Bionic libc, `$PREFIX` paths) and Debian PRoot (Glibc ARM64, virtual FHS `/` via `ptrace`) are **different execution environments**. Follow **either** Path A (Recommended: Native Termux) **or** Path B (Debian PRoot) — never mix `pkg` and `apt-get` commands across environments.

---

## Step 0: Android OS Preparation (Android UI)

1. Install **Termux** from **F-Droid** (or GitHub Releases) — do **not** use the outdated Google Play Store build.
2. Open Android Settings → Apps → Termux → Battery → set to **Unrestricted** if you want MYXMEN to stay running while switching to Chrome.
3. Keep Chrome (or Firefox/Brave) ready to open `http://127.0.0.1:8787` and install MYXMEN to your Android Home Screen as a PWA (`Menu ⋮ → Add to Home screen / Install app`).

---

## Path A (Recommended): Native Android Termux (Bionic ARM64)

Native Termux avoids PRoot `ptrace` syscall emulation overhead, starts in under 1 second, and uses ~30MB RAM (well inside Android Low Memory Killer limits).

### A1. Install Prerequisites `[Termux Native Shell]`
```bash
# [Termux Native Shell — Bionic ARM64]
pkg update -y && pkg upgrade -y
pkg install -y git python
python3 --version
```

### A2. Clone, Initialize, and Seed Demo Data `[Termux Native Shell]`
```bash
# [Termux Native Shell — Bionic ARM64]
cd ~
git clone https://github.com/zakshub/myxmen.git
cd myxmen
cp .env.example .env

# Initialize DB, migrations, and canonical 33-role roster
bash ./scripts/myxmen.sh init

# Optional: seed clearly labeled [DEMO DATA] projects
bash ./scripts/myxmen.sh seed-demo

# Verify Termux runtime, SQLite WAL, and authority invariants
bash ./scripts/myxmen.sh doctor
```

### A3. Start, Use in Android Browser, and Stop `[Termux Native Shell]`
```bash
# [Termux Native Shell — Bionic ARM64]
# Option 1: Foreground (keeps Termux wake lock visible; Ctrl+C to stop)
termux-wake-lock
bash ./scripts/myxmen.sh start

# Option 2: Background inside Termux session
termux-wake-lock
bash ./scripts/myxmen.sh start-bg
bash ./scripts/myxmen.sh status

# Stop cleanly & release wake lock
bash ./scripts/myxmen.sh stop
termux-wake-unlock
```

Open Chrome on your Pixel 7 Pro and visit: **`http://127.0.0.1:8787`**

### A4. Update & Verify `[Termux Native Shell]`
```bash
# [Termux Native Shell — Bionic ARM64]
cd ~/myxmen
bash ./scripts/myxmen.sh backup --label pre_update
bash ./scripts/myxmen.sh stop
git pull origin main
bash ./scripts/myxmen.sh init
bash ./scripts/check.sh
bash ./scripts/myxmen.sh start-bg
```

---

## Path B (Alternative): Debian PRoot inside Termux (Glibc ARM64)

Use this path if you prefer running MYXMEN inside your existing Debian PRoot workspace on Pixel 7 Pro.

### B1. Enter Debian PRoot `[Termux Native Shell]`
```bash
# [Termux Native Shell]
pkg install -y proot-distro
proot-distro install debian   # skip if Debian is already installed
proot-distro login debian
```

### B2. Install Prerequisites & Clone `[Debian PRoot Shell]`
```bash
# [Debian PRoot Shell — Glibc ARM64]
apt-get update
apt-get install -y git python3

cd ~
git clone https://github.com/zakshub/myxmen.git
cd myxmen
cp .env.example .env

bash ./scripts/myxmen.sh init
bash ./scripts/myxmen.sh seed-demo
bash ./scripts/myxmen.sh doctor
```

### B3. Start, Stop & Update `[Debian PRoot Shell]`
```bash
# [Debian PRoot Shell — Glibc ARM64]
bash ./scripts/myxmen.sh start-bg
bash ./scripts/myxmen.sh status

# Stop cleanly
bash ./scripts/myxmen.sh stop

# Update safely
bash ./scripts/myxmen.sh backup --label pre_update
bash ./scripts/myxmen.sh stop
git pull origin main
bash ./scripts/myxmen.sh init
bash ./scripts/check.sh
bash ./scripts/myxmen.sh start-bg
```

Open Chrome on your Pixel 7 Pro and visit: **`http://127.0.0.1:8787`** (PRoot shares the Android loopback interface `127.0.0.1`).

> [!NOTE]
> Inside Debian PRoot, disk I/O runs through `ptrace` emulation and is slightly slower than native Termux. Keep backups pruned periodically to save mobile flash storage.

---

## Troubleshooting (Android / Termux / Debian PRoot)

| Symptom | Context | Fix |
|---|---|---|
| `Permission denied` on `./scripts/myxmen.sh` | Termux/PRoot | Run with `bash ./scripts/myxmen.sh ...` or `chmod +x scripts/*.sh`. |
| Android kills server when switching to Chrome | Android OS | Run `termux-wake-lock` in Termux and set Termux battery optimization to **Unrestricted**. |
| `env: 'bash': No such file or directory` | Termux | Run `pkg install bash` or invoke `python3 -m myxmen serve` with `PYTHONPATH=src`. |
| `sqlite3.OperationalError: database is locked` in shared storage (`/sdcard`) | Android OS | **Do not** place `data/myxmen.db` inside `/sdcard` (FAT/FUSE lacks POSIX WAL locks). Keep the repo inside Termux home (`~/myxmen`). |
| Port `8787` already in use | Termux & PRoot share localhost | Ensure MYXMEN is not running simultaneously in both Termux and Debian PRoot, or set `MYXMEN_PORT=8788` in `.env`. |

---

## Manual Verification Checklist for Physical Google Pixel 7 Pro

> [!WARNING]
> **Honest Verification Disclosure:** Physical Google Pixel 7 Pro hardware was **not** connected to the remote build environment. Compatibility was verified via zero-native-dependency Python stdlib design, clean-clone Linux execution, and headless Chromium Playwright testing at the exact Pixel 7 Pro viewport (`393×851`). Zak should verify the following steps on the physical phone:

- [ ] Run Path A (Native Termux) or Path B (Debian PRoot) setup commands from a fresh clone on Pixel 7 Pro.
- [ ] Run `bash ./scripts/myxmen.sh doctor` on Pixel 7 Pro and confirm `runtime_environment` and `ok: true`.
- [ ] Run `bash ./scripts/check.sh` on Pixel 7 Pro and confirm all unit/integration tests pass.
- [ ] Open `http://127.0.0.1:8787` in Android Chrome on Pixel 7 Pro, test bottom thumb-zone navigation, create a project, restart the server, and confirm persistence.
- [ ] Test **Add to Home screen / Install app** PWA flow in Android Chrome.
- [ ] Optional: test viewing Laptop-hosted MYXMEN from Pixel 7 Pro via SSH tunnel or PIN-protected local Wi-Fi (see [BACKUP_RESTORE_AND_LAN.md](BACKUP_RESTORE_AND_LAN.md)).
