#!/usr/bin/env python3
"""Capstone 4.3: Real-Time Event Streaming, Watermarks & Late Data Handling.

Copy this file into your workspace folder (e.g. ~/fleet) and build it there:
    python stream_processor.py --input-stream STREAM.jsonl --output-dir OUT --state-file OUT/offsets.json --window-size 300 --watermark-delay 120

Check your work after every step:
    python3 labs/mod-4-3/check.py ~/fleet --step 1
    ...
    python3 labs/mod-4-3/check.py ~/fleet --step all

Key implementation contracts:
    - UTC timestamps: convert epoch seconds to naive UTC with
      datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).replace(tzinfo=None)
      when writing window_start and window_end to DuckDB so non-UTC machines
      (e.g., WIB UTC+7) match epoch(window_start) exactly.
    - 1-based last_offset: count lines 1-based via enumerate(lines, start=1)
      (so last_offset is 150 after 150 lines), skip lines with idx <= last_offset
      on resume, and preserve last_offset if zero new lines are read.
    - End-of-stream (EOF) flush: at EOF, upsert all remaining still-open windows
      from window_state into DuckDB so current partial totals are queryable, while
      ALSO keeping them in open_windows in offsets.json so a resumed run merges
      new events and cleanly overwrites the partial rows via upsert.

Exit codes:
    0 = stream processed successfully
    anything else = error / crash
"""
import argparse
import datetime  # noqa: F401
import json  # noqa: F401
import math  # noqa: F401
import os  # noqa: F401
import sys
from pathlib import Path  # noqa: F401

try:
    import duckdb  # noqa: F401
except ImportError:
    print("duckdb is required. Run: pip install duckdb pyarrow", file=sys.stderr)
    sys.exit(1)


def get_window_starts(ts, size, slide):
    """Return list of start timestamps for all windows of length `size` and step `slide` containing `ts`.
    
    # TODO Step 2 & 5: Compute window start boundaries containing timestamp `ts`.
    # For tumbling windows (slide == size or slide is None), an event belongs to exactly 1 window:
    #   k = floor(ts / size) * size
    # For sliding windows (slide < size), an event belongs to multiple overlapping windows:
    #   k in [floor((ts - size + slide) / slide), floor(ts / slide)]
    """
    raise NotImplementedError("TODO: implement get_window_starts")


def run_stream(args):
    # TODO Step 2: Ingest jsonl streaming events, calculate tumbling event-time windows (e.g. 300s),
    #              and store aggregated metrics into <args.output_dir>/warehouse.duckdb (table windowed_metrics).
    #              Metrics per window and zone: total_trips, total_passengers, total_fare, avg_fare.
    #              Convert epoch seconds to naive UTC:
    #                datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).replace(tzinfo=None)
    #              for window_start and window_end so non-UTC machines match epoch(window_start).
    # TODO Step 3: Implement watermark tracking with allowed lateness delay:
    #              watermark = max(watermark, event_time - args.watermark_delay)
    #              Evict closed windows when window_end <= watermark.
    #              Drop late events arriving after their window is already closed and route them
    #              to <args.output_dir>/dlq/late_events.jsonl.
    #              At EOF, upsert remaining still-open windows from window_state into DuckDB so partial
    #              totals are queryable, while keeping them in open_windows in offsets.json.
    #              A line that is not a valid event goes there too: error_code MALFORMED_EVENT, event_id null, raw_payload = the line.
    # TODO Step 4: Implement consumer offset checkpointing in args.state_file.
    #              Use 1-based line counting (enumerate(lines, start=1) -> last_offset=150 after 150 lines),
    #              preserve last_offset on zero-new-line reruns, persist open_windows alongside last_offset,
    #              write offsets atomically (.tmp file + os.replace), and ensure idempotent resumption.
    # TODO Step 5: Support sliding windows when --window-slide is specified (e.g. size 300s, slide 60s).
    print("not implemented yet: stream processor", file=sys.stderr)
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Real-Time Event Stream Windowed Processor")
    parser.add_argument("--input-stream", required=True, help="Path to input jsonl event stream")
    parser.add_argument("--output-dir", required=True, help="Destination directory for duckdb & dlq")
    parser.add_argument("--state-file", required=True, help="Path to offset state checkpoint json")
    parser.add_argument("--window-size", type=int, default=300, help="Window length in seconds (default 300)")
    parser.add_argument("--window-slide", type=int, default=None, help="Window slide step in seconds (default: tumbling)")
    parser.add_argument("--watermark-delay", type=int, default=120, help="Allowed lateness delay in seconds (default 120)")
    
    args = parser.parse_args()
    return run_stream(args)


if __name__ == "__main__":
    sys.exit(main())

