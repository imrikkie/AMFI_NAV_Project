
import csv
from collections import Counter
from pathlib import Path

path = Path("reports/structural_exceptions.csv")

with path.open("r", encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    rows = list(reader)
    print("CSV columns:", reader.fieldnames)

print("\nTotal exceptions:", len(rows))

# Identify the content column
content_col = next(
    (c for c in (reader.fieldnames or [])
     if c.lower() in ("content_snippet", "content", "line_content", "text")),
    None
)

if not content_col:
    raise ValueError("Could not identify content column. Share the column names.")

# Count unique structural lines
counts = Counter(
    (row.get(content_col) or "").strip()
    for row in rows
)

print("\nMost common structural lines:")
for line, count in counts.most_common(50):
    print(f"{count:6} | {line[:150]}")

# Show suspicious entries
print("\nPotential error or unusual entries:")
for row in rows:
    content = (row.get(content_col) or "").strip()
    if any(x in content.lower() for x in
           ("#error", "error", "null", "nan", "unknown")):
        print(row)
