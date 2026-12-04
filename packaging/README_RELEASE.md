# AshkanERP Phase 121 — Production Packaging

## Goal
Create a Windows production build without requiring Python on the target machine.

## Build prerequisites
- Windows 10/11 x64
- Python 3.12+ recommended for the build environment
- Internet access for package installation
- Inno Setup 6 for the final installer

## Portable build
From the project root in PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\packaging\build_release.ps1
```

This produces:

```text
dist\AshkanERP\AshkanERP.exe
```

## Installer
After the portable build exists, run Inno Setup Compiler against:

```text
packaging\AshkanERP.iss
```

The installer is emitted to `release\`.

## Data safety
The application stores its database and backups in a writable data directory. Existing user data must never be replaced by an installer upgrade.

For an installed build, the application honors `ASHKANERP_DATA_DIR` when set. If not set, it uses a writable `data` directory next to the executable (or the executable's parent for a frozen build).

The installer does not ship `ashkanerp.db`.
