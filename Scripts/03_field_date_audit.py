from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime
import csv
import re

RAW_DIR = Path("data/raw/historical")
REPORT_DIR = Path("reports")
REPORT_DIR.mkdir(exist_ok=True)

CONSOLIDATED_NAME = "AMFI_NAV_90_DAYS.txt"

DATE_FORMATS = [
    "%d-%b-%Y",
    "%d-%B-%Y",
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%m/%d/%Y",
]

field_audit = []
date_audit = []
daily_volumes = []
exception_lines = []

def parse_date(value):
    value = value.strip()

    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).date(), fmt
        except ValueError:
            continue

    return None, None


def profile_file(path):

    counts = Counter()
    date_counts = Counter()
    date_formats = Counter()
    exceptions = []

    min_date = None
    max_date = None

    filename_match = re.search(
        r"NAV_(\d{8})_(\d{8})\.txt$",
        path.name,
        re.IGNORECASE
    )

    expected_start = None
    expected_end = None

    if filename_match:
        expected_start = datetime.strptime(
            filename_match.group(1), "%Y%m%d"
        ).date()

        expected_end = datetime.strptime(
            filename_match.group(2), "%Y%m%d"
        ).date()

    with path.open("r", encoding="utf-8-sig") as file:

        for line_number, line in enumerate(file, start=1):

            counts["physical_lines"] += 1

            clean = line.strip()

            if not clean:
                counts["blank_lines"] += 1
                continue

            fields = clean.split(";")
            field_count = len(fields)

            counts[f"fields_{field_count}"] += 1

            if clean.lower().startswith("scheme code;"):
                counts["headers"] += 1

                if field_count != 8:
                    exceptions.append({
                        "file_name": path.name,
                        "line_number": line_number,
                        "field_count": field_count,
                        "classification": "COLUMN_HEADER",
                        "content": clean[:300]
                    })

                continue

            if field_count != 8:

                counts["non_eight_field_lines"] += 1

                exceptions.append({
                    "file_name": path.name,
                    "line_number": line_number,
                    "field_count": field_count,
                    "classification": "UNCLASSIFIED",
                    "content": clean[:300]
                })

                continue

            counts["eight_field_candidates"] += 1

            scheme_code = fields[0].strip()
            scheme_name = fields[1].strip()
            date_value = fields[7].strip()

            parsed_date, date_format = parse_date(date_value)

            if not parsed_date:

                counts["invalid_dates"] += 1

                exceptions.append({
                    "file_name": path.name,
                    "line_number": line_number,
                    "field_count": field_count,
                    "classification": "INVALID_DATE",
                    "content": clean[:300]
                })

                continue

            counts["valid_dates"] += 1
            date_formats[date_format] += 1
            date_counts[parsed_date] += 1

            min_date = (
                parsed_date if min_date is None
                else min(min_date, parsed_date)
            )

            max_date = (
                parsed_date if max_date is None
                else max(max_date, parsed_date)
            )

            if expected_start and not (
                expected_start <= parsed_date <= expected_end
            ):

                counts["dates_outside_filename_range"] += 1

                exceptions.append({
                    "file_name": path.name,
                    "line_number": line_number,
                    "field_count": field_count,
                    "classification": "DATE_OUTSIDE_FILENAME_RANGE",
                    "content": clean[:300]
                })

    file_type = (
        "CONSOLIDATED"
        if path.name == CONSOLIDATED_NAME
        else "WEEKLY"
    )

    field_audit.append({
        "file_name": path.name,
        "file_type": file_type,
        **dict(counts)
    })

    date_audit.append({
        "file_name": path.name,
        "file_type": file_type,
        "expected_start": expected_start,
        "expected_end": expected_end,
        "actual_min_date": min_date,
        "actual_max_date": max_date,
        "distinct_nav_dates": len(date_counts),
        "date_formats": str(dict(date_formats)),
        "valid_date_rows": counts["valid_dates"],
        "invalid_dates": counts["invalid_dates"],
        "dates_outside_range": counts["dates_outside_filename_range"]
    })

    for nav_date, row_count in sorted(date_counts.items()):

        daily_volumes.append({
            "file_name": path.name,
            "date": nav_date,
            "nav_record_count": row_count
        })

    exception_lines.extend(exceptions)

    return counts


# Profile all TXT files
files = sorted(RAW_DIR.glob("*.txt"))

for path in files:
    print(f"Profiling: {path.name}")
    profile_file(path)


def save_csv(filename, rows):

    if not rows:
        return

    all_fields = list(dict.fromkeys(
        key for row in rows for key in row
    ))

    with (REPORT_DIR / filename).open(
        "w", newline="", encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(file, fieldnames=all_fields)
        writer.writeheader()
        writer.writerows(rows)


save_csv("field_count_audit.csv", field_audit)
save_csv("date_audit.csv", date_audit)
save_csv("daily_nav_volumes.csv", daily_volumes)
save_csv("structural_exceptions.csv", exception_lines)


# Console summary
print("\n========== FIELD COUNT SUMMARY ==========")

for row in field_audit:

    print(f"\n{row['file_name']}")

    for key, value in row.items():

        if key.startswith("fields_") or key in [
            "physical_lines",
            "blank_lines",
            "headers",
            "eight_field_candidates",
            "non_eight_field_lines",
            "invalid_dates",
            "valid_dates",
            "dates_outside_filename_range"
        ]:
            print(f"{key}: {value}")

print("\n========== DATE SUMMARY ==========")

for row in date_audit:

    print(f"\n{row['file_name']}")
    print(f"Expected: {row['expected_start']} to {row['expected_end']}")
    print(f"Actual: {row['actual_min_date']} to {row['actual_max_date']}")
    print(f"Distinct NAV dates: {row['distinct_nav_dates']}")
    print(f"Date formats: {row['date_formats']}")
    print(f"Invalid dates: {row['invalid_dates']}")
    print(f"Out-of-range dates: {row['dates_outside_range']}")

print("\n========== REPORTS GENERATED ==========")

for filename in [
    "field_count_audit.csv",
    "date_audit.csv",
    "daily_nav_volumes.csv",
    "structural_exceptions.csv"
]:
    print(REPORT_DIR / filename)
