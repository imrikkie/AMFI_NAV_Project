
import requests
import time
import re
from datetime import date, timedelta
from pathlib import Path

# ---------------- CONFIGURATION ----------------

BASE_URL = (
    "https://portal.amfiindia.com/"
    "DownloadNAVHistoryReport_Po.aspx"
)

END_DATE = date.today()-timedelta(days=1)
START_DATE = END_DATE - timedelta(days=89)  # Last 90 days

CHUNK_DAYS = 7
MAX_RETRIES = 4
MIN_RESPONSE_BYTES = 50_000

OUTPUT_DIR = Path("data/raw/historical")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (compatible; AMFIDataPipeline/1.0)"
})


# ---------------- VALIDATION ----------------

def validate_response(content):
    text = content.decode("utf-8-sig", errors="replace")

    if len(content) < MIN_RESPONSE_BYTES:
        raise ValueError(
            f"Suspiciously small response: {len(content)} bytes"
        )

    if "<html" in text[:5000].lower():
        raise ValueError("Received HTML instead of NAV data")

    # Historical NAV rows start with a numeric scheme code.
    valid_rows = re.findall(
        r"(?m)^\s*\d+\s*;[^;\r\n]*;[^;\r\n]*;",
        text
    )

    if not valid_rows:
        raise ValueError("No valid NAV records found")

    return text, len(valid_rows)


# ---------------- DOWNLOAD ----------------

def download_chunk(start_date, end_date):

    params = {
        "frmdt": start_date.strftime("%d-%b-%Y"),
        "todt": end_date.strftime("%d-%b-%Y")
    }

    filename = (
        f"NAV_{start_date:%Y%m%d}_"
        f"{end_date:%Y%m%d}.txt"
    )

    filepath = OUTPUT_DIR / filename

    if filepath.exists():
        print(f"Already downloaded: {filename}")
        return filepath

    for attempt in range(1, MAX_RETRIES + 1):

        try:
            print(
                f"Downloading {start_date} to {end_date} "
                f"(Attempt {attempt})"
            )

            response = session.get(
                BASE_URL,
                params=params,
                timeout=(30, 180)
            )

            response.raise_for_status()

            text, row_count = validate_response(
                response.content
            )

            # Save only after successful validation.
            filepath.write_text(text, encoding="utf-8")

            print(
                f"SUCCESS: {filename} | "
                f"{row_count:,} records | "
                f"{len(response.content):,} bytes"
            )

            return filepath

        except Exception as error:
            print(f"ERROR: {error}")

            if attempt == MAX_RETRIES:
                raise

            time.sleep(5 * attempt)

    return None


# ---------------- MAIN PIPELINE ----------------

def main():

    current_date = START_DATE
    downloaded_files = []

    while current_date <= END_DATE:

        chunk_end = min(
            current_date + timedelta(days=CHUNK_DAYS - 1),
            END_DATE
        )

        filepath = download_chunk(
            current_date,
            chunk_end
        )

        downloaded_files.append(filepath)

        current_date = chunk_end + timedelta(days=1)

        time.sleep(2)

    # Combine downloaded raw chunks.
    combined_file = OUTPUT_DIR / "AMFI_NAV_90_DAYS.txt"

    with combined_file.open("w", encoding="utf-8") as output:

        for filepath in downloaded_files:

            output.write(
                f"\n\n"
                f"===== SOURCE: {filepath.name} =====\n"
            )

            output.write(filepath.read_text(encoding="utf-8"))

    print("\n--------------------------------")
    print("DOWNLOAD COMPLETED")
    print(f"Start date : {START_DATE}")
    print(f"End date   : {END_DATE}")
    print(f"Files      : {len(downloaded_files)}")
    print(f"Combined   : {combined_file}")
    print("--------------------------------")


if __name__ == "__main__":
    main()
