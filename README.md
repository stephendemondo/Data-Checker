DataChecker v14.02 – Fast CSV Column Profiler with Custom Data Types
===================================================================

DataChecker is a command‑line Python tool that scans one or more CSV files, classifies the values in selected columns into data types (built‑in and custom), and summarizes what’s really in your data.

It is designed as a “step 1” data sanity check: before you trust a file or feed it into downstream systems, run it through DataChecker to see if the columns actually contain what you think they do.


Key Features
------------

- Chunked processing for large files  
  Streams CSVs in chunks (controlled by --chunksize) so it can handle tens or hundreds of millions of rows without loading the entire file into memory at once.

- Parallel execution  
  Uses ProcessPoolExecutor with configurable --workers to classify chunks in parallel. On a multi‑core machine, this can significantly reduce runtime.

- Rich built‑in data types  
  Detects (among others):

  - int, float, scientific_notation  
  - date, datetime, time  
  - boolean  
  - email, phone (US / INT / EU normalized to “phone”), url  
  - currency, percentage  
  - ip_address, uuid, hexadecimal  
  - zipcode, credit_card  
  - file_path, hashtag, social_handle  
  - string_alpha, string_alnum, null_or_nan  

- Custom data types via JSON config  
  - Define your own patterns in a JSON file (for example: part_number, customer_number, invoice_id).  
  - Control match precedence via a match_order list so domain‑specific IDs aren’t misclassified as generic ints/strings.

- Flexible outputs and logging  
  - Aggregated counts (per file / field / type) can be exported as:
    - CSV (.csv)
    - JSON (.json)
    - Excel (.xlsx)
  - All runs log details to logfile.txt.

- Examples mode  
  - For any requested data type(s), collect sample values for manual review:
    - Log examples to logfile.txt.
    - Optionally export all examples to a CSV file via --examples-output.

- Performance benchmarking  
  - Optional --time flag writes a line to a timelog (default timelog.csv), including:
    - start_time, total_rows, total_columns
    - workers, chunksize
    - elapsed_seconds, rows_per_sec, memory_MB


Repository Contents
-------------------

- datachecker.py  
  Main script – command‑line entry point and core logic. Version header: DataChecker v14.02.

- datack_IN9.json  
  Example custom data types and match order configuration. Out of the box, it defines patterns such as:

  - part_number  
  - sku  
  - customer_number  
  - product_code  
  - invoice_id  
  - serial_number  
  - hex-like  
  - datecode  
  - mixedoptdash  

  and a match_order array specifying detection precedence (with "custom" typically first).

- requirements.txt  
  Python dependencies:
  - pandas
  - psutil
  - openpyxl (for Excel export)

- image.png, image_1.png, image_2.png  
  Optional screenshots you can embed in the README (for example, CLI output or sample results).


Installation
------------

1) Create and activate a virtual environment (recommended)


Create venv:

python -m venv venv


On macOS / Linux:

source venv/bin/activate


On Windows:

venv\Scripts\activate



2) Install dependencies


pip install -r requirements.txt



3) Verify the script runs


python datachecker.py -h


You should see the help text with all available options.


Basic Usage
-----------

Analyze specific fields in a CSV:


python datachecker.py mydata.csv -f CustomerEmail OrderID



Analyze all fields in a CSV:


python datachecker.py mydata.csv -f all



Analyze multiple CSV files in one run (same fields definition applies to each):


python datachecker.py data1.csv data2.csv -f all


Note: -f all means “all columns present in the file”. Otherwise, you must name the fields explicitly.


Command‑Line Options (Overview)
-------------------------------

Positional:

- csv_files  
  One or more CSV file paths.

Required:

- -f, --fields  
  One or more field (column) names to analyze, or the literal "all".

Custom types / type listing:

- --custom-types <json>  
  Path to a JSON file defining custom_types and optional match_order.

- --list-types  
  List all supported data types (built‑in and custom, if JSON is provided), then exit.

Output and formatting:

- --color  
  Enable color‑coded console output (mainly for --list-types and messages).

- -v, --verbose  
  Log each value and its detected type for the selected fields to logfile.txt.

- --summary  
  For each field, log the top 3 detected data types by count.

Result export:

- -o, --output <basename>  
  Base name for result exports (no extension). A normalized table is written with columns:
  - timestamp
  - input_file
  - field
  - data_type
  - count

- --formats csv json excel  
  Output formats to generate when -o is specified. Defaults to "csv". Examples:
  - --formats csv
  - --formats csv json
  - --formats csv json excel

Performance and parallelism:

- -w, --workers <int>  
  Number of parallel worker processes to use. Default: 4.  
  For large files, setting this to roughly the number of CPU cores usually works best.

- -c, --chunksize <int>  
  Rows per chunk when streaming the CSV. Default: 10000.

Examples collection:

- --examples <type1> [type2 ...]  
  Collect examples of values detected as the specified data types.

- --examples-output <file>  
  Optional CSV to save all collected examples. Columns:
  - data_type
  - field
  - value

- --examples-limit <int>  
  Limit of examples per type printed to the log. Default: 50.

Performance tuning:

- --fast-mode  
  Skip caching inside classify_value for potentially faster execution when values are mostly unique.

Benchmarking:

- -t, --time [timelog.csv]  
  Enable timing/benchmark mode. Without a value, defaults to timelog.csv.  
  Appends one row per run with:
  - start_time
  - total_rows
  - total_columns
  - workers
  - chunksize
  - elapsed_seconds
  - rows_per_sec (based on total_rows)
  - memory_MB


Custom Types Configuration (datack_IN9.json)
--------------------------------------------

DataChecker can load a JSON file describing custom types and an optional match_order. The structure looks like:

Root keys:

- "custom_types": object mapping type names to regex patterns.  
- "match_order": array of type names and the special value "custom".

Example (summarized):

"custom_types":

- "part_number": (?i)^[P,N]{2,3}-\\d{4,5}$  
- "sku": (?i)^SKU-\\d{3,6}$  
- "customer_number": (?i)^CUST-?\\d{5}$  
- "product_code": (?i)^PROD-?[A-Za-z0-9]{3,5}$  
- "invoice_id": (?i)^INV-\\d{4,7}$  
- "serial_number": (?i)^SN-[A-Z0-9]{10}$  
- "hex-like": (?i)^ID-[A-F0-9]{8}$  
- "datecode": (?i)^DT-\\d{4}-\\d{2}-\\d{2}$  
- "mixedoptdash": (?i)^X-[A-Z0-9]{4,6}-[A-Z]{2}$

"match_order" (example):

- custom  
- boolean  
- zipcode  
- int  
- date  
- datetime  
- time  
- ip_address  
- phone_US  
- phone_INT  
- phone_EU  
- email  
- url  
- currency  
- uuid  
- hexadecimal  
- percentage  
- scientific_notation  
- float  
- file_path  
- hashtag  
- social_handle

Use it when analyzing a file:


python datachecker.py mydata.csv -f all --custom-types datack_IN9.json



To see all supported types (built‑in plus custom from JSON):


python datachecker.py mydata.csv -f all --custom-types datack_IN9.json --list-types


Example Commands
----------------

1) Profile all columns in a large CSV:


python datachecker.py hugefile.csv -f all --workers 8 --chunksize 60000 -o hugefile_profile --formats csv json excel -t timelog.csv



2) Analyze only selected fields with custom types:


python datachecker.py data1.csv data2.csv -f CustomerID PartNumber --custom-types datack_IN9.json --summary -o selected_fields_profile



3) Collect examples for specific types:


python datachecker.py mydata.csv -f all --examples email phone part_number --examples-limit 100 --examples-output examples.csv


Interpreting the Timelog
------------------------

When you run with --time, each execution appends a line to the timelog (default timelog.csv). The columns are:

- start_time: when the run started  
- total_rows: total data rows across all files (header excluded)  
- total_columns: total number of fields (columns) analyzed (sum across all files in that run)  
- workers: number of parallel processes used  
- chunksize: rows per chunk  
- elapsed_seconds: total runtime for the profiling run  
- rows_per_sec: total_rows / elapsed_seconds  
- memory_MB: approximate peak memory used by the main process (in MB)

This is useful for tuning --workers and --chunksize for your environment and data sizes.


Notes and Limitations
---------------------

- Detection is pattern‑based, not semantic.  
  If a domain‑specific ID looks like an integer, it may be classified as "int" unless a custom pattern takes precedence via match_order.

- The script currently:
  - Reads all chunks into memory at once per file (using list(pd.read_csv(..., chunksize=...))).  
  - Processes chunks in parallel via a ProcessPoolExecutor.

- For extremely large files, ensure the host has sufficient RAM or reduce --chunksize.

- Caching inside classify_value is optional and mainly helps when many repeated values appear in a field. For highly unique data, --fast-mode may be faster.


License
-------

This project is licensed under the MIT License.

See the LICENSE file for details.
