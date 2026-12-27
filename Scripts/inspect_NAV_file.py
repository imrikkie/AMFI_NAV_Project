from pathlib import Path
from datetime import datetime

#define the path to the NAV file
file_path = Path("data/raw/historical/NAV_20260918_20260924.txt")

#read the NAV file
content = file_path.read_text(encoding='utf-8-sig')

#Split the content into lines
lines = content.splitlines()

#display the basic information about the NAV file
print(f"length of lines : {len(lines)}")
print(f"size of the file : {file_path.stat().st_size} bytes")

#display the first 15 lines of the NAV file
print("\nFirst 15 lines of the NAV file:")
for i, line in enumerate(lines[:15], start=1):
    print(f"{i}: {line}")


#counting type of lines in the NAV file

blank_lines = 0
header_lines =0
nav_cand_records = 0 
category_lines = 0
amc_lines = 0
other_lines = 0 
text_lines = 0
other_line_details = []
text_lines_details = []
nav_cand_rows=[]

# loop through each line and categorize them

for line in lines:
    stripped_line = line.strip()
    if not stripped_line :
        blank_lines +=1
    elif stripped_line.upper().startswith("SCHEME CODE"):
        header_lines +=1
    elif stripped_line.upper().endswith("MUTUAL FUND"):
        amc_lines +=1
    elif stripped_line.upper().startswith("OPEN ENDED") or stripped_line.upper().startswith("CLOSE ENDED"):
        category_lines +=1

    else:
        fields = stripped_line.split(";")
        if len(fields)== 8 :
            nav_cand_records +=1
            nav_cand_rows.append(fields)

        elif ";"  in stripped_line:
            other_lines += 1
            other_line_details.append(stripped_line)

        else:
            text_lines +=1
            text_lines_details.append(stripped_line)

print("\n Summary of line types in the NAV file:")
print(f"Blank lines: {blank_lines}")
print(f"Header lines: {header_lines}")
print(f"NAV candidate records: {nav_cand_records}")
print(f"Category lines: {category_lines}")
print(f"AMC lines: {amc_lines}")
print(f"Text lines: {text_lines}")
print(f"Other lines: {other_lines}")

print("\nUnclassified lines:")

for line in other_line_details:
    print(repr(line))

print("\nText lines:")

for line in text_lines_details:
    print(repr(line))
print(f"\nNAV records: {nav_cand_rows[0]}" ) # Display the first NAV record for verification
print(f"number of captured records: {len(nav_cand_rows)} \n")

total_classified = (
    blank_lines
    + header_lines
    + nav_cand_records
    + category_lines
    + amc_lines
    + other_lines
    + text_lines
)

print("Total lines:", len(lines))
print("Total classified:", total_classified)
print("Unaccounted lines:", len(lines) - total_classified)

# Validation of NAV records

valid_nav_records = 0
invalid_nav_records = 0
nav_values = []
invalid_nav_details = []

for row in nav_cand_rows:
    try:
        nav_value = float(row[6])
        nav_values.append(nav_value)
        valid_nav_records += 1
    except ValueError:
        invalid_nav_records += 1  
        invalid_nav_details.append(row)      

print("\nNAV Records Validation:")
print(f"Valid NAV records: {valid_nav_records}")        
print(f"Invalid NAV records: {invalid_nav_records}")
print(f"Total NAV records: {valid_nav_records + invalid_nav_records}")



valid_scheme_codes = 0
invalid_scheme_codes = 0 
invalid_scheme_code_details = []

for row in nav_cand_rows:
    scheme_code = row[0].strip()

    if scheme_code.isdigit():
        valid_scheme_codes += 1
    else:
        invalid_scheme_codes += 1
        invalid_scheme_code_details.append(row)

print(f"valid_scheme_codes: {valid_scheme_codes}")
print(f"invalid scheme codes: {invalid_scheme_codes}")
print(f"Total scheme codes: {valid_scheme_codes + invalid_scheme_codes}")
if invalid_scheme_code_details:
    print(f"Invalid scheme code details: {invalid_scheme_code_details}")
else:
    print("No invalid scheme codes found.")


# Validating Date

valid_date_records = 0
invalid_date_records = 0
invalid_date_details = []

for row in nav_cand_rows:
    date_str = row[7].strip()
    try:
        datetime.strptime(date_str, "%d-%b-%Y")
        valid_date_records +=1
    except ValueError:
        invalid_date_records +=1
        invalid_date_details.append(row)

print(f"valid date records: {valid_date_records}")
print(f"invalid date records: {invalid_date_records}")
if invalid_date_details:
    print(f"Invalid date details: {invalid_date_details}")
else:
    print("No invalid dates found.")

valid_scheme_names = 0 
invalid_scheme_names = 0
invalid_scheme_name_details = []

for row in nav_cand_rows:
    scheme_name = row[1].strip()
    if scheme_name:
        valid_scheme_names +=1
    else:
        invalid_scheme_names +=1
        invalid_scheme_name_details.append(row)
    

print(f" valid scheme name: {valid_scheme_names}")
print(f" invalid scheme names: {invalid_scheme_names}")
print(f"Total scheme names: {valid_scheme_names + invalid_scheme_names}")
print(f"Invalid scheme name details: {invalid_scheme_name_details}" if invalid_scheme_name_details else "No invalid scheme names found.")

# Validating NAV values

print("\nNAV Values Validation:")
print(f"minimum NAV value : {min(nav_values) if nav_values else 'N/E'}")
print(f"maximum NAV value : {max(nav_values) if nav_values else 'N/E'}")
print(f"average nav value : {sum(nav_values)/len(nav_values):.4f}" if nav_values else "N/E")
print (f"Total NAV records: {len(nav_values)}")
