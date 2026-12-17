# AMFI NAV Data Engineering Project

A Python project for downloading historical mutual-fund NAV data from AMFI.

## Requirements

- Python 3.10 or newer
- Internet access to reach the AMFI data portal

## Create and install the environment

From the project root, run these commands in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

If PowerShell prevents environment activation, either allow activation for the
current terminal with `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`
or invoke the environment's Python directly as `.\.venv\Scripts\python.exe`.

## Run the downloader

```powershell
python Scripts\download_nav_history.py
```

The script downloads date-range chunks into `data\raw\historical` and writes a
combined 90-day file there. Existing chunk files are skipped.

## Project layout

```text
data/
  raw/           Downloaded source data
  staging/       Reserved for intermediate data
  processed/     Reserved for curated outputs
Docs/            Project documentation
Notebooks/       Exploratory notebooks
Scripts/         Runnable pipeline scripts
src/             Reusable project code
tests/           Automated tests
```

Downloaded data, virtual environments, and local environment files are not
included in version control. Do not put credentials or other secrets in source
files; use environment variables if future pipeline components require them.
