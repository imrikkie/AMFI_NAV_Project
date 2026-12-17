from pathlib import Path
import hashlib
import csv

RAW_DIR = Path("data/raw/historical")
REPORT_DIR = Path("reports")
REPORT_DIR.mkdir(exist_ok=True)

CONSOLIDATED_FILE = "AMFI_NAV_90_DAYS.txt"

inventory = []

for path in sorted(RAW_DIR.iterdir()):

    if not path.is_file():
        continue

    line_count = 0
    read_error = ""
    first_line = ""
    last_line = ""

    try:
        with path.open("r", encoding="utf-8-sig") as f:
            for line in f:
                line = line.rstrip("\r\n")
                if line_count == 0:
                    first_line = line
                last_line = line
                line_count += 1

    except Exception as error:
        read_error = str(error)

    sha256 = hashlib.sha256(path.read_bytes()).hexdigest()

    inventory.append({
        "file_name": path.name,
        "file_type": (
            "CONSOLIDATED"
            if path.name == CONSOLIDATED_FILE
            else "WEEKLY"
        ),
        "size_bytes": path.stat().st_size,
        "size_mb": round(path.stat().st_size / 1048576, 3),
        "line_count": line_count,
        "sha256": sha256,
        "first_line": first_line[:150],
        "last_line": last_line[:150],
        "read_error": read_error
    })

# Save complete inventory
if inventory:
    with open(REPORT_DIR / "file_inventory.csv", "w",
              newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=inventory[0].keys())
        writer.writeheader()
        writer.writerows(inventory)

# Separate summary
for file_type in ["WEEKLY", "CONSOLIDATED"]:

    subset = [x for x in inventory if x["file_type"] == file_type]

    print(f"\n========== {file_type} FILES ==========")
    print(f"File count: {len(subset)}")
    print(f"Total size: {sum(x['size_bytes'] for x in subset)/1048576:.2f} MB")
    print(f"Total lines: {sum(x['line_count'] for x in subset):,}")
    print(f"Empty files: {sum(x['size_bytes'] == 0 for x in subset)}")
    print(f"Unreadable files: {sum(bool(x['read_error']) for x in subset)}")

print("\nInventory saved to reports/file_inventory.csv")