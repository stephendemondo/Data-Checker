# DataChecker v14.02

import argparse
import pandas as pd
import re
import json
import os
import psutil
import sys
import logging
from datetime import datetime
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict

# -------------------------------
# Logging Setup
# -------------------------------
logging.basicConfig(filename="logfile.txt", level=logging.INFO, format="%(message)s")
logger = logging.getLogger()

# -------------------------------
# Supported Data Types
# -------------------------------
DATA_TYPES = [
    "int", "float", "scientific_notation", "date", "datetime", "time",
    "boolean", "email", "phone", "url", "currency", "ip_address", "uuid",
    "hexadecimal", "percentage", "zipcode", "credit_card", "file_path",
    "hashtag", "social_handle", "string_alpha", "string_alnum", "null_or_nan"
]

DATE_PATTERNS = [
    r"^\d{4}-\d{2}-\d{2}$",            # YYYY-MM-DD
    r"^\d{4}/\d{2}/\d{2}$",            # YYYY/MM/DD
    r"^\d{1,2}/\d{1,2}/\d{4}$",        # M/D/YYYY or MM/DD/YYYY
    r"^\d{1,2}-[A-Za-z]{3}-\d{4}$",    # DD-MMM-YYYY
    r"^\d{1,2}-[A-Za-z]{3}-\d{2}$",    # DD-MMM-YY
    r"^[A-Za-z]{3} \d{1,2}, \d{4}$"    # MMM DD, YYYY
]

DATETIME_PATTERN = r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}(:\d{2})?$"
TIME_PATTERN = r"^\d{1,2}:\d{2}(:\d{2})?(\s?(AM|PM))?$"

# -------------------------------
# Regex Patterns
# -------------------------------
PATTERNS = {
    "email": r"^[\w\.-]+@[\w\.-]+\.\w+$",
    "phone_US": r'^\(?\d{3}\)?[-\s]?\d{3}[-\s]?\d{4}$',
    "phone_INT": r'^(?!\d{1,3}(\.\d{1,3}){3}$)(?!\d{4}-\d{2}-\d{2}$)(?!\d{1,2}/\d{1,2}/\d{4}$)\+?\d{1,3}[-\s]?\d{1,4}([-.\s]?\d{1,4}){2,3}$',
    "phone_EU": r'^(?!\d{1,3}(\.\d{1,3}){3}$)(?!\d{4}-\d{2}-\d{2}$)(?!\d{1,2}/\d{1,2}/\d{4}$)\+?\d{2}[-\s]?\d{2,4}([-.\s]?\d{2,4}){2,3}$',
    "url": r"^https?://",
    "currency": r"^[\$€£¥₹]\d+(\.\d{1,2})?$",
    "ip_address": r"^\d{1,3}(\.\d{1,3}){3}$",
    "uuid": r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$",
    "hexadecimal": r"^0x[0-9A-Fa-f]+$",
    "percentage": r"^\d+(\.\d+)?%$",
    "zipcode": r"^\d{5}(-\d{4})?$",
    "credit_card": r"^\d{4}-?\d{4}-?\d{4}-?\d{4}$",
    "file_path": r"^(?:[A-Za-z]:[\\/]|/)(?:[\w\-.]+[\\/])*[\w\-.]+$",
    "hashtag": r"^#[A-Za-z0-9_]+$",
    "social_handle": r"^@[A-Za-z0-9_]+$",
    "scientific_notation": r"^[+-]?\d+(\.\d+)?[eE][+-]?\d+$"
}

COMPILED_PATTERNS = {k: re.compile(v) for k, v in PATTERNS.items()}
DATE_PATTERNS_COMPILED = [re.compile(p) for p in DATE_PATTERNS]
DATETIME_COMPILED = re.compile(DATETIME_PATTERN)
TIME_COMPILED = re.compile(TIME_PATTERN)

# Default match order (used if JSON not provided)
DEFAULT_BUILTIN_ORDER = [
    "boolean", "date", "datetime", "time",
    "int", "scientific_notation", "float",
    "ip_address",
    "phone_US", "phone_INT", "phone_EU",
    "credit_card", "zipcode", "email", "url", "currency",
    "uuid", "hexadecimal", "percentage",
    "file_path", "hashtag", "social_handle"
]

# -------------------------------
# Helper Functions
# -------------------------------
def color_text(text, enable, color_code):
    return f"\033[{color_code}m{text}\033[0m" if enable else text

def classify_value(val, custom_patterns, built_in_patterns, match_order, cache, fast_mode):
    val = str(val).strip()
    if not fast_mode and val in cache:
        return cache[val]

    if val == "" or val.lower() in ["nan", "null", "none"]:
        if not fast_mode: cache[val] = "null_or_nan"
        return "null_or_nan"

    for dtype in match_order:
        if dtype == "custom":
            for ctype, pattern in custom_patterns.items():
                if pattern.match(val):
                    if not fast_mode: cache[val] = ctype
                    return ctype
        elif dtype == "boolean":
            if val.lower() in ["true", "false", "yes", "no"] or val in ["1", "0"]:
                if not fast_mode: cache[val] = "boolean"
                return "boolean"
        elif dtype == "date" and any(p.match(val) for p in DATE_PATTERNS_COMPILED):
            if not fast_mode: cache[val] = "date"
            return "date"
        elif dtype == "datetime" and DATETIME_COMPILED.match(val):
            if not fast_mode: cache[val] = "datetime"
            return "datetime"
        elif dtype == "time" and TIME_COMPILED.match(val):
            if not fast_mode: cache[val] = "time"
            return "time"
        elif dtype == "int":
            if re.match(r"^-?\d+$", val):
                if not fast_mode: cache[val] = "int"
                return "int"
        elif dtype == "scientific_notation" and built_in_patterns[dtype].match(val):
            if not fast_mode: cache[val] = "scientific_notation"
            return "scientific_notation"
        elif dtype == "float":
            try:
                float(val)
                if "." in val:
                    if not fast_mode: cache[val] = "float"
                    return "float"
            except ValueError:
                pass
        elif dtype in built_in_patterns and built_in_patterns[dtype].match(val):
            detected_type = dtype
            if detected_type in ["phone_US", "phone_INT", "phone_EU"]:
                digits_only = re.sub(r"\D", "", val)
                if len(digits_only) < 7:
                    continue
                detected_type = "phone"
            if not fast_mode:
                cache[val] = detected_type
            return detected_type

    if val.isalpha():
        if not fast_mode: cache[val] = "string_alpha"
        return "string_alpha"
    elif any(ch.isalpha() for ch in val) and any(ch.isdigit() for ch in val):
        if not fast_mode: cache[val] = "string_alnum"
        return "string_alnum"

    if not fast_mode: cache[val] = "string_alnum"
    return "string_alnum"

def process_chunk(chunk, column, custom_patterns, built_in_patterns, match_order, cache, fast_mode):
    return chunk[column].apply(lambda v: classify_value(v, custom_patterns, built_in_patterns, match_order, cache, fast_mode))

# -------------------------------
# Main
# -------------------------------
def main():
    parser = argparse.ArgumentParser(description="Detect data types in CSV fields with custom types and match order.")
    parser.add_argument("csv_files", nargs="+", help="Path(s) to CSV file(s)")
    parser.add_argument("-f", "--fields", nargs="+", required=True, help="Fields to analyze or 'all'")
    parser.add_argument("--custom-types", help="Path to JSON file defining custom types and optional match order")
    parser.add_argument("--list-types", action="store_true", help="List all supported data types (built-in and custom)")
    parser.add_argument("--color", action="store_true", help="Enable color-coded output")
    parser.add_argument("-v", "--verbose", action="store_true", help="Print each value and its detected type")
    parser.add_argument("--summary", action="store_true", help="Show top 3 detected types per field")
    parser.add_argument("-o", "--output", help="Base name for output files (without extension)")
    parser.add_argument("--formats", nargs="+", default=["csv"], help="Output formats: csv json excel")
    parser.add_argument("-w", "--workers", type=int, default=4, help="Number of parallel workers")
    parser.add_argument("-c", "--chunksize", type=int, default=10000, help="Rows per chunk")
    parser.add_argument("--examples", nargs="+", help="Print examples of values detected as specified data types")
    parser.add_argument("--examples-output", help="Optional CSV file to save examples")
    parser.add_argument("--examples-limit", type=int, default=50, help="Limit number of examples printed per type")
    parser.add_argument("--fast-mode", action="store_true", help="Skip caching for faster execution")
    parser.add_argument("-t", "--time", nargs="?", const="timelog.csv", help="Benchmark mode: log execution time and metrics")
    args = parser.parse_args()

    custom_patterns, match_order = {}, ["custom"] + DEFAULT_BUILTIN_ORDER
    if args.custom_types:
        try:
            with open(args.custom_types, 'r') as f:
                data = json.load(f)
                match_order = data.get("match_order", ["custom"] + DEFAULT_BUILTIN_ORDER)
                for name, pattern in data.get("custom_types", {}).items():
                    try:
                        compiled = re.compile(pattern)
                        custom_patterns[name] = compiled
                    except re.error:
                        logger.warning(color_text(f"⚠ Invalid regex for custom type '{name}' - skipped", args.color, "31"))
        except (json.JSONDecodeError, FileNotFoundError) as e:
            logger.error(color_text(f"Error loading custom types: {e}", args.color, "31"))
            sys.exit(1)

    if args.list_types:
        print(color_text("Built-in Types:", args.color, "32"))
        print(", ".join(DATA_TYPES))
        if custom_patterns:
            print(color_text("\nCustom Types:", args.color, "34"))
            print(", ".join(custom_patterns.keys()))
        return

    examples_dict = defaultdict(list)
    all_results = []
    total_rows_global = 0
    total_columns_global = 0
    cache = {}

    start_time = datetime.now()

    for csv_file in args.csv_files:
        logger.info(f"\nProcessing file: {csv_file}")
        df_head = pd.read_csv(csv_file, nrows=1)
        all_columns = list(df_head.columns)
        fields_to_analyze = all_columns if "all" in args.fields else args.fields

        total_columns_global += len(fields_to_analyze)

        total_rows_file = sum(1 for _ in open(csv_file)) - 1
        total_rows_global += total_rows_file

        for field in fields_to_analyze:
            print(f'\nfield processing: {field}')
            logger.info(f"\nAnalyzing field: {field}")
            counts = defaultdict(int)


            

            with ProcessPoolExecutor(max_workers=args.workers) as executor:
                futures = []
                chunks = list(pd.read_csv(csv_file, dtype=str, chunksize=args.chunksize))
                # Before starting chunk processing
                total_chunks = len(chunks)
                chunks_processed = 0

                for chunk in chunks:
                    futures.append(executor.submit(process_chunk, chunk, field, custom_patterns, COMPILED_PATTERNS, match_order, cache, args.fast_mode))

                for chunk, future in zip(chunks, futures):
                    detected_types = future.result()
                    chunks_processed += 1

                     # Show progress on screen only (not logged)
                    progress = (chunks_processed / total_chunks) * 100
                    print(f"Progress: {progress:.2f}% completed {chunks_processed}/{total_chunks} chunks", end="\r")

                    for dtype, count in detected_types.value_counts().items():
                        counts[dtype] += count
                    if args.verbose:
                        for original_value, detected_type in zip(chunk[field], detected_types):
                            logger.info(f"Value: [{original_value}] -> Detected Type: {detected_type}")
                    if args.examples:
                        for original_value, detected_type in zip(chunk[field], detected_types):
                            if detected_type in args.examples:
                                examples_dict[detected_type].append((field, original_value))
            print("/n") # keeps the progres info visually working
            logger.info("Detected Data Types:")
            for dtype, count in counts.items():
                logger.info(f"{dtype}: {count}")
            logger.info(f"Total Rows: {total_rows_file}")

            if args.summary:
                top3 = sorted(counts.items(), key=lambda x: x[1], reverse=True)[:3]
                logger.info("\nSummary (Top 3 types):")
                for dtype, count in top3:
                    logger.info(f"{dtype}: {count}")

            timestamp = start_time.strftime('%Y-%m-%d %H:%M:%S')
            rows = [[timestamp, csv_file, field, dtype, count] for dtype, count in counts.items()]
            rows.append([timestamp, csv_file, field, "Total Rows", total_rows_file])
            all_results.extend(rows)

    if args.output:
        df = pd.DataFrame(all_results, columns=["timestamp", "input_file", "field", "data_type", "count"])
        if "csv" in args.formats:
            df.to_csv(args.output + ".csv", index=False)
        if "json" in args.formats:
            df.to_json(args.output + ".json", orient="records", indent=2)
        if "excel" in args.formats:
            df.to_excel(args.output + ".xlsx", index=False)
        logger.info(f"Results exported in formats: {', '.join(args.formats)}")

    if args.examples:
        logger.info("\nExamples for requested data types:")
        for dtype in args.examples:
            logger.info(f"\nData Type: {dtype}")
            examples_to_show = examples_dict[dtype][:args.examples_limit]
            for field, value in examples_to_show:
                logger.info(f"{field}: {value}")
            logger.info(f"Total examples found: {len(examples_dict[dtype])}, showing {len(examples_to_show)}")
        if args.examples_output:
            examples_rows = [(dtype, field, value) for dtype in examples_dict for field, value in examples_dict[dtype]]
            examples_df = pd.DataFrame(examples_rows, columns=["data_type", "field", "value"])
            examples_df.to_csv(args.examples_output, index=False)
            logger.info(f"Examples exported to: {args.examples_output}")

    end_time = datetime.now()
    elapsed = (end_time - start_time).total_seconds()
    rows_per_sec = total_rows_global / elapsed if elapsed > 0 else 0
    mem_usage = psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
    logger.info(f"\nEnd Time: {end_time.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"Elapsed Time: {elapsed:.2f} seconds")
    logger.info(f"Rows/sec: {rows_per_sec:.2f}, Memory Usage: {mem_usage:.2f} MB")

    if args.time:
        timelog_file = args.time
        timelog_row = [[
            start_time.strftime('%Y-%m-%d %H:%M:%S'),
            total_rows_global,
            total_columns_global,
            args.workers,
            args.chunksize,
            f"{elapsed:.2f}",
            f"{rows_per_sec:.2f}",
            f"{mem_usage:.2f}"
        ]]
        timelog_df = pd.DataFrame(
            timelog_row,
            columns=[
                "start_time",
                "total_rows",
                "total_columns",
                "workers",
                "chunksize",
                "elapsed_seconds",
                "rows_per_sec",
                "memory_MB"
            ]
        )
        header = not os.path.exists(timelog_file)
        timelog_df.to_csv(timelog_file, mode='a', header=header, index=False)
        logger.info(f"Benchmark logged to: {timelog_file}")

if __name__ == "__main__":
    main()
