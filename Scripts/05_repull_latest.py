
import requests
import time
from collections import Counter
from datetime import date, datetime
from pathlib import Path


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_URL = (
    "https://portal.amfiindia.com/"
    "DownloadNAVHistoryReport_Po.aspx"
)

# Re-pull the exact window of the latest original weekly file.
START_DATE = date(2026, 12, 11)
END_DATE = date(2026, 12, 16)

MAX_RETRIES = 4
MIN_RESPONSE_BYTES = 50_000

PROJECT_ROOT = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "historical"
    / "reruns"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

RUN_TIMESTAMP = datetime.now().strftime("%Y%m%d_%H%M%S")

OUTPUT_FILE = (
    OUTPUT_DIR
    / f"NAV_{START_DATE:%Y%m%d}_{END_DATE:%Y%m%d}"
      f"_rerun_{RUN_TIMESTAMP}.txt"
)

session = requests.Session()

session.headers.update({
    "User-Agent": "Mozilla/5.0 (compatible; AMFIDataPipeline/1.0)"
})


# --------------------------------------------------
# VALIDATION
# --------------------------------------------------

def validate_response(content):

    if len(content) < MIN_RESPONSE_BYTES:
        raise ValueError(
            f"Suspiciously small response: {len(content):,} bytes"
        )

    text = content.decode("utf-8-sig", errors="strict")

    if "<html" in text[:5000].lower():
        raise ValueError("Received HTML instead of NAV data")

    daily_counts = Counter()
    valid_records = 0
    invalid_date_rows = 0

    for line_number, line in enumerate(
        text.splitlines(), start=1
    ):

        fields = line.split(";")

        if len(fields) != 8:
            continue

        scheme_code = fields[0].strip()

        if not scheme_code.isdigit():
            continue

        date_value = fields[7].strip()

        try:
            nav_date = datetime.strptime(
                date_value, "%d-%b-%Y"
            ).date()

        except ValueError:
            invalid_date_rows += 1
            print(
                f"Invalid date at line {line_number}: "
                f"{date_value}"
            )
            continue

        if not START_DATE <= nav_date <= END_DATE:
            print(
                f"Out-of-window date at line {line_number}: "
                f"{nav_date}"
            )
            continue

        daily_counts[nav_date] += 1
        valid_records += 1

    if valid_records == 0:
        raise ValueError("No valid NAV records found")

    if invalid_date_rows:
        raise ValueError(
            f"Found {invalid_date_rows} NAV rows with invalid dates"
        )

    return daily_counts, valid_records


# --------------------------------------------------
# DOWNLOAD
# --------------------------------------------------

def download():

    params = {
        "frmdt": START_DATE.strftime("%d-%b-%Y"),
        "todt": END_DATE.strftime("%d-%b-%Y"),
    }

    for attempt in range(1, MAX_RETRIES + 1):

        try:
            print(
                f"\nDownloading {START_DATE} to {END_DATE} "
                f"(Attempt {attempt}/{MAX_RETRIES})"
            )

            response = session.get(
                BASE_URL,
                params=params,
                timeout=(30, 180),
            )

            response.raise_for_status()

            daily_counts, total_records = validate_response(
                response.content
            )

            # Preserve the exact response bytes.
            OUTPUT_FILE.write_bytes(response.content)

            print("\nDOWNLOAD SUCCESSFUL")
            print(f"Saved file: {OUTPUT_FILE}")
            print(f"Response size: {len(response.content):,} bytes")
            print(f"Total valid NAV records: {total_records:,}")

            print("\nDAILY NAV RECORD COUNTS")
            print("-" * 35)

            current_date = START_DATE

            while current_date <= END_DATE:

                count = daily_counts.get(current_date, 0)

                print(
                    f"{current_date.strftime('%d-%b-%Y')}: "
                    f"{count:,}"
                )

                current_date = date.fromordinal(
                    current_date.toordinal() + 1
                )

            print("-" * 35)

            print(
                f"16-Dec-2026 present: "
                f"{daily_counts.get(date(2026, 12, 16), 0) > 0}"
            )

            return

        except Exception as error:

            print(f"ERROR: {error}")

            if attempt == MAX_RETRIES:
                raise

            time.sleep(5 * attempt)


if __name__ == "__main__":
    download()
