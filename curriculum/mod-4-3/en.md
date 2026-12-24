---
title: Capstone: Real-Time Event Streaming, Watermarks & Late Data Handling
duration: 3 weeks
summary: Build a high-throughput, fault-tolerant real-time stream processor on fleet telemetry data: parse continuous vehicle telemetry events with simulated cellular network jitter, calculate event-time aggregations across tumbling and sliding windows, track monotonic high watermarks with bounded allowed lateness, quarantine expired late events into an auditable Dead-Letter Queue (DLQ), commit consumer offsets atomically with in-flight window accumulators, and emit aggregated metrics idempotently into DuckDB.
why: In production data engineering, data arrives as a continuous, messy, and unordered stream from mobile devices, connected vehicles, and IoT sensors. Clock skew, poor cellular signal, and network retries guarantee that events arrive out of order. If your pipeline groups events by processing time (when the server receives the packet), your metrics will distort during network spikes, triggering false surge billing and flawed operational decisions. This capstone challenges you to build a true event-time streaming engine from scratch that handles watermarks, late arrivals, and crash recovery with zero duplicate metrics.
---

## @outcomes
- Distinguish event-time, ingestion-time, and processing-time semantics under real-world mobile network latency and clock jitter
- Implement event-time tumbling and sliding window bucketing algorithms with strict mathematical boundary alignment
- Track monotonic high watermarks and enforce allowed lateness policies to process out-of-order event streams accurately
- Isolate late-arriving events that breach watermark boundaries into an auditable Dead-Letter Queue (DLQ) with diagnostic metadata
- Guarantee crash-resilient stream checkpointing via atomic offset commits and idempotent analytical database upserts

## @prereq
Modules 0.1 (terminal and virtual environment), 1.2 (idempotency, retries, and atomic operations), 2.1 (DuckDB and analytical storage), 3.2 (Kafka, Redpanda, and event logs), and 3.3 (Stream processing, windowing, and watermarks). You need Python 3.10+, about 1 GB of free disk space, and DuckDB installed.

## @lesson How this capstone works
> **Prior Modules Synthesized:** This capstone pulls together **Module 0.1** (terminal & venv), **Module 1.2** (atomic swaps & idempotency), **Module 2.1** (DuckDB table upserts), **Module 3.2** (consumer offsets & partitions), and **Module 3.3** (tumbling/sliding windows & monotonic watermarks). Lessons 2–6 map 1-to-1 to `check.py --step 1` through `--step 5`.

Every lab earlier in the course provided predefined test files, unit assertions, and guided boilerplate code. In this capstone, **you receive an architectural contract, realistic streaming telemetry, and an automated verification suite that stress-tests your stream processor.**

The verification harness does not evaluate stylistic choices; it verifies **observable stream processing outcomes and state contracts**:
- Does your processor calculate accurate event-time window metrics (trips, passengers, total fares, and average fares) in DuckDB?
- When events arrive out of order due to simulated cellular jitter, are valid out-of-order events incorporated into their proper open windows?
- When severely delayed events arrive after a window has closed, are they rejected from the database and routed cleanly to a Dead-Letter Queue (`dlq/late_events.jsonl`)?
- When the processor is killed mid-stream, does it resume from its last committed offset and open window accumulators with **zero duplicate window rows** and **zero dropped records**?
- When configured for sliding windows (`--window-slide 60`), does every incoming event correctly update all overlapping window buckets?

The rules of engagement:
1. **Build it yourself.** Work in your own isolated directory (e.g. `~/fleet`) inside your virtual environment. Your workspace contains four files you create: `stream_processor.py`, `profile.json`, `DESIGN.md`, and `NOTES.md`.
2. **Verify incrementally after each step:**
   ```bash
   python3 labs/mod-4-3/check.py ~/fleet --step 1
   python3 labs/mod-4-3/check.py ~/fleet --step 2
   python3 labs/mod-4-3/check.py ~/fleet --step 3
   python3 labs/mod-4-3/check.py ~/fleet --step 4
   python3 labs/mod-4-3/check.py ~/fleet --step 5
   python3 labs/mod-4-3/check.py ~/fleet --step all
   ```
3. **Use tiered hints when stuck:** You can request `--hint 1` (a subtle nudge), `--hint 2` (conceptual explanation), or `--hint 3` (detailed technical hint). Wrestle with the problem for at least 30 minutes before requesting a hint.
4. **The checker attacks your processor.** In steps 3, 4, and 5, the verification suite feeds controlled out-of-order events, simulates abrupt mid-stream terminations, and tests overlapping sliding windows against ground-truth mathematical baselines.

**When a check fails, find out whose fault it is.** First run `python3 scripts/doctor.py mod-4-3`: it checks your computer (Python, tools, packages), not your code. If it is happy, rerun only the failing step, for example `python3 labs/mod-4-3/check.py ~/fleet --step 3`, and read the first line of the message: it names the file, the number or the behaviour that is wrong. A failure that mentions a missing command, a busy port or no space left is your laptop; a failure that names a number or a file you write is your code.

Setup your workspace:
```bash
cd ~/projects/DECourse          # run the setup from the course folder: the labs/ paths below live there
mkdir -p ~/fleet
python3 -m venv ~/fleet/venv && source ~/fleet/venv/bin/activate
pip install -r labs/mod-4-3/requirements.txt
python3 labs/mod-4-3/fetch_data.py
cp labs/mod-4-3/starter/stream_processor.py ~/fleet/stream_processor.py
```

> 🛠 **Try it (20 min, terminal).** Do the setup above in `~/fleet`. Before you write the processor, run the checker for step 1 on the untouched starter: `python3 labs/mod-4-3/check.py ~/fleet --step 1`, then `--hint 1`. Write down in one sentence what you think "out of order" will mean for the data in `events_seed.jsonl`, then open `labs/mod-4-3/data/events_seed.jsonl` and check your guess against the first twenty lines.
>
> **You should see:** `fetch_data.py` reports `events_seed.jsonl` with a matching hash. The checker prints `--- Step 1: Raw stream profiling (profile.json) ---`, `FAIL  profile.json exists in workspace`, and `Summary: 0 passed, 1 failed`. In the file, the second line already has an earlier `event_time` than the first. That is what the watermark in this capstone has to deal with.

:::ask What does the stream checker verify about out-of-order events?
@options
that events are processed in the order they arrived
* that event-time windows are right despite lateness
that out-of-order events are all discarded
@why
Cellular jitter reorders events, so the checker tests outcomes: correct event-time aggregates, watermarks that never move backward, a dead-letter queue for too-late data, and a clean resume.
:::

## @lesson Time semantics: Event time, processing time & out-of-order streams
In batch processing, time is static: a file contains historical rows from yesterday, and you run a SQL query over the whole dataset. In stream processing, time is continuous and multifaceted. There are three distinct notions of time:

```
[Event Occurrence in Taxi] ─────> [Network Ingestion Gateway] ─────> [Stream Processor Engine]
       Event Time                       Ingestion Time                     Processing Time
 (t = 1704067250 UTC)                (t = 1704067275 UTC)                (t = 1704067282 UTC)
```

1. **Event Time:** The instant at which the physical event occurred in the real world, captured by the sensor or client device clock (e.g., when a passenger tapped their credit card in taxi `taxi_12`).
2. **Ingestion Time:** The instant at which the event crossed the firewall and was appended to the distributed messaging log (e.g., Kafka or Redpanda partition leader).
3. **Processing Time:** The local wall-clock time of the worker node executing the window aggregation code.

### The Processing Time Trap:
Why not simply use processing time? It requires no stateful watermarking, no late data handling, and zero buffer queues.
Consider connected fleet vehicles driving through urban tunnels or cellular dead zones:
- A thousand taxis complete one trip each between 08:00 and 08:05.
- Because they are inside an underground tunnel, their cellular modems cannot transmit packets.
- At 08:15, all of them emerge from the tunnel and establish 5G connectivity.
- Their telemetry buffers dump the 1,000 buffered trip events into the ingestion gateway simultaneously within two seconds.

If you group events by **processing time**, your pipeline will register 0 trips between 08:00 and 08:05, and a massive spike of 1,000 trips between 08:15 and 08:16! An automated surge-pricing system or fleet capacity allocator will conclude that an unprecedented emergency surge occurred at 08:15 and raise passenger fares unfairly, while assuming 08:00 had zero customer demand.

Only **event-time windowing** provides truthful analytical metrics. Regardless of when the data arrives at the server, an event from 08:02:30 must be assigned to the `[08:00:00, 08:05:00)` window.

### Meet the Seed Dataset:
**Honest note: this stream is synthetic.** `fetch_data.py` generates it from a fixed random seed to imitate vehicles with delayed, out-of-order delivery; it is not real taxi telemetry (for real data, see Module 4.1 and 4.2). What is real is the problem: every number below was measured on these 1,000 events.

Our seed stream (`labs/mod-4-3/data/events_seed.jsonl`) consists of 1,000 deterministic fleet telemetry events spanning 50 vehicles across dense urban taxi zones:
```json
{
  "event_id": "evt_0001",
  "vehicle_id": "taxi_08",
  "event_time": 1704067318,
  "zone_id": 161,
  "fare_amount": 49.49,
  "trip_distance": 3.32,
  "passenger_count": 1
}
```
Because mobile devices experience variable network jitter, **346 events in this stream arrive out of order** (where `event_time < previous_event_time`). Your processor must restore order mathematically.

> 💡 **Practice Pause 1 (Step 1: Raw Stream Profiling & profile.json Creation):**
> 1. Create `profile.json` in your workspace folder (`~/fleet/profile.json`) using your text editor.
> 2. Compute the 7 statistical metrics from `events_seed.jsonl`: `total_stream_events`, `min_event_time`, `max_event_time`, `distinct_vehicles`, `out_of_order_count`, `busiest_zone_id`, and `busiest_zone_event_count`.
> 3. Run the step 1 check in terminal:
>    `python3 labs/mod-4-3/check.py ~/fleet --step 1`
> 4. **Success Indicator:** All 7 metrics report `PASS`, confirming your raw stream profiling matches reference truth.

:::ask A taxi taps its card at 08:02:30, but the event reaches the server at 08:15. With 5-minute windows by event time, where does it belong?
@options
in the [08:15, 08:20) window, when the server saw it
in a new window made just for late events
* in the [08:00, 08:05) window, when it really happened
@why
Event time is when the thing happened. Only grouping by it gives true metrics; grouping by arrival time would show a fake spike at 08:15 and nothing at 08:00.
:::

## @lesson Tumbling event-time windows & DuckDB analytical storage
When a continuous stream arrives, the first structural step is bucketing timestamps into bounded intervals and defining the destination warehouse table.

```
Tumbling Windows (Size = 300s, Slide = 300s): Non-overlapping, contiguous fixed blocks
[00:00 - 05:00)        [05:00 - 10:00)        [10:00 - 15:00)
```

### 1. Tumbling Window Alignment:

:::talk Which window is 10:07:30 in?
@teacher Tumbling windows are 5 minutes wide, aligned to the clock: [10:00, 10:05), [10:05, 10:10) and so on. An event arrives with the event time 10:07:30.
@ask Which window does it belong to?
@choice [10:07, 10:12), because the window starts at the event | Windows are fixed on the clock and do not start at events. Try again.
@choice * [10:05, 10:10): the event time rounded down to a multiple of 5 minutes gives the window start | Yes. A tumbling window's start is the timestamp divided by the window size, rounded down, times the size. Every event lands in exactly one window.
@choice [10:00, 10:05), because 10:07 is closer to 10:00 | Rounding is always down, not to the nearest. Try again.
@teacher Align windows to the clock with floor division, and the same event always lands in the same window, on every rerun.
:::

Tumbling windows partition time into non-overlapping, contiguous chunks. For window size `L`, an event at timestamp `t` belongs to exactly **one** window starting at:
`t_start = floor(t / L) * L`
`t_end = t_start + L`
Tumbling windows are ideal for discrete periodic financial settlements (e.g., hourly revenue reconciliation, daily driver payouts).

### 2. Idempotent Target Schema in DuckDB:
Each emitted `(window_start, window_end, zone_id)` row must have a composite primary key so retries or re-emits overwrite cleanly via temporary staging swaps rather than creating duplicate metrics:
```sql
CREATE TABLE IF NOT EXISTS windowed_metrics (
    window_start TIMESTAMP,
    window_end TIMESTAMP,
    zone_id INTEGER,
    total_trips BIGINT,
    total_passengers BIGINT,
    total_fare DOUBLE,
    avg_fare DOUBLE,
    emitted_at TIMESTAMP,
    PRIMARY KEY (window_start, window_end, zone_id)
);
```

> 💡 **Practice Pause 2 (Step 2: Baseline Tumbling Event-Time Windows & DuckDB Storage):**
> 1. Open `stream_processor.py` in your workspace (`~/fleet/stream_processor.py`) using your text editor.
> 2. Implement CLI arguments (`--input-stream`, `--output-dir`, `--state-file`, `--window-size`, `--watermark-delay`), tumbling window calculation (`start = floor(ts / size) * size`), and create table `windowed_metrics` in DuckDB idempotently.
> 3. Run the step 2 check in terminal:
>    `python3 labs/mod-4-3/check.py ~/fleet --step 2`
> 4. **Success Indicator:** All step 2 checks report `PASS`, validating DuckDB schema, tumbling window grouping, and aggregate metric emission.

:::drill python Which five-minute window?
A tumbling window of `size` seconds starts at every multiple of `size`. Write `tumbling_start(ts, size)`: return the start of the window that contains the second `ts`.
@starter
# write your function below this line

@check
defines("tumbling_start") ## Define tumbling_start(ts, size).
tumbling_start(150, 300) == 0 ## 150 s is inside the first window [0, 300).
tumbling_start(300, 300) == 300 ## An event exactly on the boundary starts the next window.
tumbling_start(1704067250, 300) == 1704067200 ## A real Unix timestamp rounds down to the 5-minute mark.
tumbling_start(59, 60) == 0 ## One-minute windows.
@hint
Use integer division by `size` to find which whole bucket index `ts` falls into, then multiply back by `size` (or subtract the remainder).
@solution
def tumbling_start(ts, size):
    return ts // size * size
:::

:::ask Why does the windowed_metrics table store both window_start and window_end?
@options
* so each row names the time slice it covers
because the database requires two time columns
to make the table twice as large
@why
A metric is only meaningful with its time slice. Storing both ends makes each row self-describing and makes it easy to check that windows do not overlap or leave gaps.
:::

## @lesson Watermarks, allowed lateness & Late-Data DLQ
If we aggregate by event time, a critical dilemma arises: **how long must the stream processor wait before declaring a window complete and emitting its metrics?**
If a taxi's cellular modem reconnects three days late, can we keep all past windows open indefinitely? No. Keeping millions of historical windows open in memory would exhaust RAM (Out Of Memory crash).

:::talk Out of order, or late?
@teacher Windows are 5 minutes wide. The watermark is at 10:05, so the window [10:00, 10:05) is closed and [10:05, 10:10) is open. Two events arrive now: one with the event time 10:06, one with the event time 10:02.
@ask Which one is late, and what happens to it?
@choice Both are late, because both arrive after the watermark | The 10:06 event is not older than the watermark: it belongs in a window that is still open. Try again.
@choice * The 10:02 event: its window is already closed, so it is late and goes to the late-data dead-letter queue | Yes. The 10:06 event is merely out of order and is counted normally. Only an event for a window that has already been closed is late.
@choice Neither: in event time nothing is ever late | The watermark is exactly what defines when a window is closed. Try again.
@teacher Out of order is normal and handled by waiting. Late is the decision you made when you closed the window, so keep late events visible in a dead-letter queue.
:::

Enter **watermarks** (conceptualized by Tyler Akidau et al. in the Google MillWheel and Apache Beam models).

```
Event Stream:  [e1: t=100] ──> [e2: t=250] ──> [e3: t=190] ──> [e4: t=400]
                                                                     │
                                                 Delay = 120s        ▼
                                          Watermark = 400 - 120 = 280
                                          Windows with end <= 280 are CLOSED!
```

### 1. Watermark Definition:
A watermark is a monotonically non-decreasing metric timestamp representing temporal completeness. When watermark `W = t`, the streaming engine asserts:
`"We expect no further events with event_time <= t to arrive."`

In our streaming engine, we implement **bounded out-of-orderness watermarks** with an allowed lateness delay `D`:
`W_candidate = t_event - D`
`W = max(W_previous, W_candidate)`

Watermarks must **never move backward**, even when an out-of-order event arrives with a timestamp smaller than the newest event seen.

### 2. Window Lifecycles and Eviction:
A window is defined by a half-open temporal interval `[t_start, t_end)`.
- **Open Window:** While `t_end > W`, the window remains open in memory. Any event falling into this interval is aggregated into the window accumulator.
- **Eviction / Closure:** When watermark advances such that `t_end <= W`, the window is closed. Its final aggregates are emitted to analytical storage (DuckDB), and its in-memory accumulator is evicted to reclaim RAM.
- **End-of-Stream (EOF) Flush & UTC Timestamps:** Because this lab processes finite stream slices, at EOF your processor must also upsert all remaining still-open windows from `window_state` into DuckDB so current partial totals are queryable, while keeping those windows inside `open_windows` in `offsets.json` so a resumed run merges new events and cleanly overwrites the partial rows via upsert. Convert epoch seconds to naive UTC (`datetime.fromtimestamp(ts, tz=timezone.utc).replace(tzinfo=None)`) when writing `window_start` and `window_end` to DuckDB so non-UTC machines (e.g., WIB UTC+7) match `epoch(window_start)`.

### 3. Out-of-Order vs. Late Data & Dead-Letter Queue (DLQ):
It is crucial to distinguish **out-of-order events** from **late events**:
- **Out-of-order event:** An event whose `t_event < t_newest_seen`, but whose candidate window has not closed yet (`t_end > W`). This event is **valid and welcomed**; it is folded into the open window accumulator.
- **Late event:** An event whose candidate window has already been closed and evicted (`t_end <= W`). The window aggregate was already emitted and published to downstream consumers. Silently discarding it destroys auditability; allowing it into closed windows corrupts historical reports. The production solution is appending the dropped event to a **Dead-Letter Queue (DLQ)** (`<output-dir>/dlq/late_events.jsonl`) with audit metadata (`error_code: "LATE_EVENT"`, `event_id`, `event_time`, `current_watermark`, `dropped_at`, `raw_payload`):
```json
{
  "error_code": "LATE_EVENT",
  "event_id": "evt_0842",
  "event_time": 1704067280,
  "current_watermark": 1704067830,
  "dropped_at": "2024-01-08T12:00:00Z",
  "raw_payload": { ... }
}
```
A line that is **not a valid event** (cut in half, or a field is missing) goes to the same file with `error_code: "MALFORMED_EVENT"`, `event_id: null` and the raw line as `raw_payload`. The stream goes on, and nothing disappears silently.

Site reliability engineers can monitor DLQ arrival rates, alert when cellular towers cause excessive packet lag, and replay quarantined records into batch reconciliation pipelines.

> 💡 **Practice Pause 3 (Step 3: Monotonic Watermark & Late Data DLQ Quarantine):**
> 1. Open `stream_processor.py` in your workspace using your text editor.
> 2. Implement monotonic bounded watermark (`W = max(W, ts - delay)`), evict and emit windows when `window_end <= W`, and route late events to `<output-dir>/dlq/late_events.jsonl` with `error_code: "LATE_EVENT"`.
> 3. Run the step 3 check in terminal:
>    `python3 labs/mod-4-3/check.py ~/fleet --step 3`
> 4. **Success Indicator:** All step 3 checks report `PASS`, proving out-of-order events are absorbed correctly and late events are quarantined cleanly.

:::drill python Move the watermark
A bounded out-of-orderness watermark trails the newest event by a delay `D`, and **never moves backward**. Write `advance_watermark(w, event_time, delay)`: `w` is the current watermark (or `None` at the start). Return `max(w, event_time - delay)`; when `w` is `None`, return `event_time - delay`.
@starter
# write your function below this line

@check
defines("advance_watermark") ## Define advance_watermark(w, event_time, delay).
advance_watermark(None, 100, 30) == 70 ## The first event sets the watermark.
advance_watermark(70, 250, 30) == 220 ## A newer event moves it forward.
advance_watermark(220, 190, 30) == 220 ## An older (out-of-order) event must not move it backward.
advance_watermark(220, 250, 30) == 220 ## The same candidate gives the same watermark.
@hint
First compute the candidate watermark by subtracting `delay` from `event_time`. If there is no existing watermark yet, return the candidate directly; otherwise keep the larger of the previous watermark and the candidate.
@solution
def advance_watermark(w, event_time, delay):
    candidate = event_time - delay
    if w is None:
        return candidate
    return max(w, candidate)
:::

:::drill python Too late for its window?
A tumbling window is **closed** once the watermark has reached its end. An event whose window is closed is too late and goes to the dead-letter queue. Write `is_too_late(event_time, size, watermark)`: return `True` when the event's window end is at or before the watermark.
@starter
# write your function below this line

@check
defines("is_too_late") ## Define is_too_late(event_time, size, watermark).
is_too_late(150, 300, 100) == False ## The window [0, 300) is still open: the watermark is 100.
is_too_late(150, 300, 300) == True ## The watermark reached the window's end.
is_too_late(450, 300, 300) == False ## This event belongs to [300, 600), which is open.
is_too_late(299, 300, 1000) == True ## A long-closed window.
@hint
Find the start of the event's tumbling window, add `size` to get its exclusive end boundary, and check whether the watermark has reached or passed that end.
@solution
def is_too_late(event_time, size, watermark):
    end = (event_time // size + 1) * size
    return end <= watermark
:::

:::ask An out-of-order event arrives with a timestamp older than the newest event so far. What happens to the watermark?
@options
it moves back to the older timestamp
* nothing: it only moves forward
it resets to zero and starts again
@why
W = max(W_previous, t_event - D), so a smaller candidate changes nothing. If the watermark could go backward, windows already declared complete would reopen.
:::

## @lesson Consumer offsets, checkpointing & analytical idempotency
Streaming engines run continuously for months. Hardware failures, operating system kernel updates, and container restarts are guaranteed occurrences. A robust engine must survive crashes with **exactly-once processing semantics** at the storage layer.

:::talk Saving the position is not enough
@teacher Your stream processor adds up trips per 5-minute window in memory, and saves its position in the stream, the offset, every minute. At 10:03 it crashes in the middle of the window [10:00, 10:05) and restarts.
@ask What must the checkpoint have saved, besides the offset?
@choice Nothing else: the events can simply be read again | Reading starts again at the saved offset, so events before it are not re-read, and their share of the window's total is gone. Try again.
@choice The wall-clock time of the crash | The time of the crash says nothing about what was already counted. Try again.
@choice * The partial window totals held in memory, saved together with the offset | Yes. Position and partial sums must be saved as one unit. Otherwise the window restarts from the middle and emits an incomplete total.
@teacher A checkpoint is a snapshot of everything the job needs to continue as if nothing happened: where it was, and what it had counted so far.
:::

```
Incoming Stream (JSONL / Kafka)
           │
           ▼
┌───────────────────────┐
│ Stream Processor      │ ──[Save Checkpoint]──> offsets.json.tmp ──> [os.replace] ──> offsets.json
│ • Reads line N        │
│ • Updates accumulators│
└──────────┬────────────┘
           │
           ▼ [Emit Window via Temp Staging Table]
┌───────────────────────┐
│ DuckDB Warehouse      │ (DELETE WHERE pk IN staging; INSERT SELECT * FROM staging;)
│ PRIMARY KEY:          │
│ (start, end, zone_id) │
└───────────────────────┘
```

### 1. The Checkpoint Contract (`offsets.json`):
To resume processing without reprocessing the entire stream from scratch, the processor tracks its consumption progress in a checkpoint state file (`last_offset` is a **1-based line count**, `150` after reading 150 lines via `enumerate(lines, start=1)`; on resume, skip lines where `idx <= last_offset` and preserve `last_offset` if zero new lines arrive):
```json
{
  "last_offset": 200,
  "high_watermark": 1704071270,
  "total_events_processed": 200,
  "total_late_events_dropped": 0,
  "total_windows_emitted": 118,
  "open_windows": {
    "1704071100_1704071400_186": {
      "trips": 4,
      "passengers": 7,
      "total_fare": 112.50
    }
  }
}
```

### 2. The In-Flight Accumulator Preservation Rule:
A common architectural error in novice streaming systems is checkpointing *only* the offset integer (`last_offset: 200`) while ignoring in-memory window accumulators.
If the processor terminates while a 5-minute window is halfway through accumulating, restarting with an empty in-memory state will split the window in two: the pre-crash trips were emitted with incomplete counts, and post-crash trips form a separate incomplete window!
To guarantee exact stream continuity, a state checkpoint must serialize both the stream offset **and the open window accumulators (`open_windows`)**. At end-of-stream (EOF), upsert all remaining still-open windows from `window_state` into DuckDB so partial totals are queryable immediately, while **also** keeping them in `open_windows` in `offsets.json`. On restart, open accumulators are restored into memory seamlessly and later upserts cleanly overwrite the prior partial rows.

### 3. Atomic State Commit via POSIX Rename:
Writing directly to `offsets.json` risks corrupting the file if the operating system crashes mid-write:
```python
tmp_file = state_path.with_suffix(state_path.suffix + ".tmp")
tmp_file.write_text(json.dumps(state_data, indent=2))
tmp_file.replace(state_path)  # Atomic on POSIX filesystems via rename(2)
```
Any concurrent reader or recovering process always sees either the complete prior checkpoint or the complete new checkpoint, never a half-flushed buffer.

### 4. Idempotent Storage Emission in DuckDB:
When an engine crashes and recovers, it may replay events from the last committed checkpoint. If your database write is a naive `INSERT`, duplicate rows will pollute analytical metrics. Using the `windowed_metrics` primary key `(window_start, window_end, zone_id)` above, emit new aggregates via a temporary staging table, delete matching keys, and insert the refreshed rows cleanly.

:::ask A stream consumer processes a batch and must save its offset. Which order survives a crash best?
@options
save the offset first, then process the batch
* write the results first, then save offset
either order works, since Kafka retries
@why
If you save the offset first and crash while processing, the batch is skipped forever. Saving it after the results are written means a crash only replays the batch, which an idempotent write absorbs. Same rule as checkpoints in the ingestion capstone.
:::

> 💡 **Practice Pause 4 (Step 4: Consumer Offset Checkpointing & Crash Recovery):**
> 1. Open `stream_processor.py` in your workspace using your text editor.
> 2. Persist `last_offset` and in-flight `open_windows` accumulators atomically (`.tmp` + `os.replace`), and read the offset upon startup to skip previously committed events.
> 3. Run the step 4 check in terminal:
>    `python3 labs/mod-4-3/check.py ~/fleet --step 4`
> 4. **Success Indicator:** All step 4 checks report `PASS`, confirming mid-stream crash recovery resumes without duplicate records or data loss.

:::ask How does a stream processor save its checkpoint so a crash never leaves a half-written file?
@options
overwrite offsets.json directly, line by line
keep the offset only in memory
* write a .tmp file, then rename it over the old one
@why
A rename is atomic: a reader or a recovering process sees either the complete old checkpoint or the complete new one, never a half-flushed buffer.
:::

## @lesson Sliding windows (`k_min .. k_max`) & partial eviction
Real-time streaming architectures also need continuous smoothed metrics over time (e.g., 5-minute moving average fare computed every 60 seconds):

```
Sliding Windows (Size = 300s, Slide = 60s): Overlapping moving blocks
[00:00 - 05:00)
   [01:00 - 06:00)
      [02:00 - 07:00)
         [03:00 - 08:00)
            [04:00 - 09:00)
```

Given window duration `L` and slide step `S` (where `S < L`), a single event at timestamp `t` falls into multiple overlapping windows starting at integer multiples `k * S` such that:
`k * S <= t < k * S + L`
Solving for integer `k`:
`t - L < k * S <= t`, so `(t - L) / S < k <= t / S`
The discrete window indices `k` range from:
`k_min = floor((t - L + S) / S)` to `k_max = floor(t / S)`
For `L = 300s` and `S = 60s`, an event falls into exactly `(300 / 60) = 5` overlapping windows! Your accumulator logic must update all 5 buckets simultaneously.

- **Sliding windows (a known limitation):** an event is dead-lettered only when *all* of its windows are closed. If some are closed and some still open, the event updates the open ones and the closed windows silently miss it. Real engines count such partial drops in a metric; keep that in mind when you compare sliding results with a batch recount.

:::ask With a 300-second window sliding every 60 seconds, in how many windows does one ordinary event fall?
@options
* 5: window size divided by the slide
1: every event has one timestamp
300: one for each second of the window
@why
An event at time t is in every window starting at a multiple of the slide S with k*S <= t < k*S + L. For L = 300 and S = 60 that is 300 / 60 = 5 windows.
:::

## @lab Lab: five steps to a production streaming engine
Build `stream_processor.py` and `profile.json` in your own workspace, one step at a time, running the checker after each step. The checker feeds the seed stream (synthetic, see Lesson 2) and short streams it builds itself, with out-of-order and late events, drops/crashes mid-stream, verifies late-event DLQ routing, and asserts sliding window mathematical invariants.

### @steps
1. **Setup.** Follow the setup instructions in Lesson 1 (create `~/fleet`, activate virtual environment, install requirements, run `fetch_data.py`, copy `starter/stream_processor.py`). Inspect `events_seed.jsonl` with Python or DuckDB.
2. **Step 1: Raw stream profiling.** Profile the 1,000 seed events and write `profile.json` with 7 keys: `total_stream_events`, `min_event_time`, `max_event_time`, `distinct_vehicles`, `out_of_order_count`, `busiest_zone_id`, and `busiest_zone_event_count`. Verify with `--step 1`.
3. **Step 2: Baseline tumbling event-time windows.** Implement CLI argument parsing and tumbling window aggregation (`--window-size 300`, `--watermark-delay 120`). Convert epoch seconds to naive UTC (`datetime.fromtimestamp(ts, tz=timezone.utc).replace(tzinfo=None)`) when writing `window_start`/`window_end` into `<output-dir>/warehouse.duckdb` (table `windowed_metrics`) so non-UTC machines (e.g., WIB UTC+7) match `epoch(window_start)`. Aggregate `total_trips`, `total_passengers`, `total_fare`, and `avg_fare`, and upsert any remaining open windows at EOF so partial totals are queryable. Ensure re-running the processor produces zero duplicate rows. Verify with `--step 2`.
4. **Step 3: Watermark progression & late event DLQ.** Track monotonic watermark (`W = max(W, t - delay)`). Evict closed windows when `t_end <= W`, and at EOF upsert remaining still-open windows from `window_state` into DuckDB while keeping them in `open_windows`. Quarantine late-arriving events that fall outside open windows into `<output-dir>/dlq/late_events.jsonl` with `error_code: "LATE_EVENT"`. The checker also feeds a stream in which an out-of-order event would lower a careless watermark, and a stream in which the watermark lands exactly on the end of a window (a window is closed when `t_end <= W`, equal included). Verify with `--step 3`.
5. **Step 4: Consumer offset checkpointing & recovery.** Save 1-based `last_offset` (`150` after 150 lines, `enumerate(lines, start=1)`) and open window accumulators (`open_windows`) atomically to `--state-file` (`.tmp` + `os.replace`). At EOF, upsert still-open windows into DuckDB while keeping them in `open_windows` in `offsets.json` so a resumed run merges new events and overwrites partial rows cleanly via upsert. The checker simulates a process crash after 150 events, resumes with the full stream, and verifies that the engine completes without duplicating or losing records. Verify with `--step 4`.
6. **Step 5: Sliding windows.** Add support for `--window-slide` (e.g., size 300s, slide 60s). Route each incoming event to all active overlapping window buckets. Verify that total aggregated trip and fare counts match the theoretical multi-window factor (`(size / slide) * raw`). Verify with `--step 5` and `--step all`.
7. **Proof.** When `--step all` passes, run `python3 scripts/prove.py mod-4-3 ~/fleet` to generate your proof code for the course app.

> 💡 **Practice Pause 5 (Step 5: Sliding Windows, End-to-End Verification & Proof Token):**
> 1. In `stream_processor.py`, add sliding window support (`--window-slide`) by dispatching each event into all active overlapping intervals `[k * S, k * S + L)`.
> 2. Run the complete verification suite in terminal:
>    `python3 labs/mod-4-3/check.py ~/fleet --step all`
> 3. Generate your Capstone verification proof token:
>    `python3 scripts/prove.py mod-4-3 ~/fleet`
> 4. **Success Indicator:** All verification checks report `PASS` and your completion proof token is printed to terminal.

### @files
- labs/mod-4-3/starter/stream_processor.py :: Your starter template: copy it to your workspace and build the processor there :: starter
- labs/mod-4-3/check.py :: The automated checker: five steps, tiered hints, and chaos injection harness :: test
- labs/mod-4-3/fetch_data.py :: Generates and verifies the seed stream dataset with SHA-256 integrity :: config
- labs/mod-4-3/requirements.txt :: duckdb, pyarrow :: config

### @deliverables
- `python3 labs/mod-4-3/check.py ~/fleet --step all` passes on your computer inside your virtual environment
- You can explain why processing time causes artificial metric spikes during mobile network bursts
- You can explain how bounded watermarks allow out-of-order events while bounding memory consumption
- You can explain why stream checkpoints must serialize in-flight window accumulators alongside consumer offsets
- Your `NOTES.md` records your architectural reflections on the trade-offs between low latency and late data completeness
- Before you write code: a one-page `DESIGN.md` in your workspace (template: `labs/shared/writing/design_doc_template.md`) that passes `python3 scripts/check_writing.py design ~/fleet/DESIGN.md`, then kept up to date when a decision changes

### @verify
```bash
python3 labs/mod-4-3/check.py ~/fleet --step all
python3 scripts/prove.py mod-4-3 ~/fleet
```

## @chaos The cellular dead-zone burst & billing window distortion
### @scenario
At 08:30 on a rainy Monday morning, commuter vehicle traffic entered a major 3-kilometer highway tunnel under the bay. Cellular signal dropped completely for thousands of vehicles. When vehicles exited the tunnel 12 minutes later, their onboard telematics devices flushed 45,000 buffered GPS trip completion events into the central Kafka cluster in less than five seconds.

The engineering team's legacy stream processing job grouped incoming records by **processing time** (using `datetime.now()` at the ingestion server). Within five seconds, the 08:42 processing-time window recorded 45,000 completed trips, while the windows between 08:30 and 08:41 recorded zero trips. An automated demand algorithm flagged an unprecedented demand surge, multiplying dynamic passenger fares by 4.5x and dispatching dozens of empty emergency support vans to the tunnel exit. Concurrently, driver earnings reports calculated zero trips during the tunnel crossing, triggering hundreds of support tickets.

### @cause
The legacy processor conflated ingestion arrival time with physical event occurrence time. Because it lacked event-time windowing and watermark tracking, network transit delays were falsely interpreted as physical real-world demand swings.

### @fix
1. **Switch to event time:** Window boundaries must be computed strictly from the vehicle sensor's GPS timestamp (`event_time`).
2. **Implement bounded watermarks:** Advance watermark monotonically with a configured allowed lateness delay (e.g., 15 minutes for highway transit).
3. **Quarantine true stragglers:** If an event arrives after its 15-minute watermark window has closed, reject it from active real-time operational windows and route it to an auditable Dead-Letter Queue for offline reconciliation.

### @pattern
Decouple event time from network arrival time in all real-time architectures. Allow out-of-order events within a bounded watermark delay, preserve in-flight accumulators across restarts, and isolate late data into a DLQ without polluting finalized production windows.

## @quiz
### Why does grouping streaming telemetry by processing time produce dangerous analytical errors during mobile network disruptions?
- [ ] Processing time requires specialized hardware acceleration that causes excessive battery drain on mobile vehicle devices
- [ ] Processing time forces analytical databases to lock tables exclusively and reject all concurrent analytical dashboard queries
- [x] Network latency bursts concentrate queued records into artificial spikes instead of their true physical occurrence times
- [ ] The JSON format strictly forbids timestamps generated by operating system clocks on Linux client vehicle containers

> When mobile clients experience connectivity dead zones, they buffer events locally and transmit them in sudden bursts upon reconnecting. If grouped by processing time, all buffered events fall into the single arrival window, creating an artificial demand spike while falsely depicting earlier periods as empty.

### How does a bounded out-of-orderness watermark behave when an event arrives with a timestamp smaller than the highest timestamp previously observed?
- [x] The watermark remains strictly unchanged because watermarks are monotonic and can only advance forward to larger timestamps
- [ ] The watermark resets backward to match the smaller timestamp and reopens previously evicted analytical window buckets
- [ ] The processor crashes with an unhandled timestamp exception and purges all active consumer group offsets from the brokers
- [ ] The watermark pauses the entire distributed streaming pipeline until an external human administrator confirms network health

> Watermarks represent a guarantee of temporal completeness and are strictly monotonic (non-decreasing). When an out-of-order event arrives, the watermark retains its current high value: `W = max(W_prev, ts - delay)`. It never regresses backward.

### In event-time stream processing, what is the critical difference between an out-of-order event and a late event?
- [ ] Out-of-order events arrive from cellular modems while late events are generated exclusively by fixed fiber-optic IoT sensor infrastructure
- [ ] Out-of-order events are routed to a Dead-Letter Queue while late events are silently dropped without any audit log recording
- [ ] Out-of-order events contain missing primary key identifiers while late events contain negative financial transaction amounts
- [x] An out-of-order event falls into an open window whose end exceeds the watermark, while a late event belongs to an already closed window

> An event is out of order if it arrives after events with higher timestamps, but its candidate window remains open (`t_end > W`). It is successfully aggregated. An event is late when its window has already closed (`t_end <= W`); because that window was already published, the late event is quarantined into a DLQ.

### For sliding windows with duration 300 seconds and slide step 60 seconds, how many distinct overlapping windows will an event at timestamp 1704067250 belong to?
- [ ] Exactly one window because streaming engines assign each discrete record to a single unique window bucket to avoid duplicate counts
- [x] Exactly five overlapping windows because the window duration divided by the slide step equals five overlapping 60-second intervals
- [ ] Exactly ten overlapping windows because each sliding window bucket requires a separate bidirectional pairing with adjacent bounds
- [ ] Exactly zero windows until the high watermark advances past the upper boundary of the entire hourly analytical partition block

> In sliding windows, the number of overlapping windows containing any timestamp is `(duration / slide)`. With duration 300s and slide 60s, `(300 / 60) = 5`. The event belongs to all five windows spanning `[1704066960, 1704067260)` through `[1704067200, 1704067500)`.

### Why must a stream processor checkpoint its in-memory window accumulators alongside consumer stream offsets in offsets.json?
- [x] To prevent in-flight windows from splitting into incomplete fragments if the processor crashes and restarts before a window closes
- [ ] Because the DuckDB storage engine requires external JSON state files to recreate its internal columnar compression tables
- [ ] Because the Linux POSIX kernel automatically clears all analytical database tables whenever a running Python script exits abruptly
- [ ] To encrypt the offset integers with a cryptographic signature that prevents unauthorized replay attacks on public cloud networks and gateways

> If an engine checkpoints only the offset integer, any crash mid-window leaves the in-memory window state lost. On restart, pre-crash events cannot be merged with post-crash events, creating fragmented windows with partial counts. Persisting `open_windows` ensures seamless resumption.

### How does an analytical warehouse destination guarantee idempotency when a stream processor re-emits window aggregates after recovering from a crash?
- [ ] By rejecting any subsequent incoming batch that contains timestamps identical to previously processed data with an HTTP error
- [ ] By automatically shutting down the entire streaming pipeline whenever an emitted record contains an identical zone identifier
- [x] By defining a composite primary key on window boundaries and zone ID, deleting existing matching rows, and inserting updated records
- [ ] By saving all window metrics into unversioned append-only text logs and delegating deduplication to downstream business dashboard users

> Idempotent storage writes ensure that replaying an event batch produces identical database state. By creating a composite primary key on `(window_start, window_end, zone_id)` and executing an upsert (staging table insert followed by atomic replace), re-emitted windows overwrite stale state without duplicating rows.

### Why is an atomic file swap pattern (writing to .tmp and using os.replace) required when persisting stream checkpoints to disk?
- [ ] Because standard Python file write functions cannot serialize complex dictionary objects containing nested floating-point numerical values on disk
- [ ] Because the POSIX operating system requires temporary file extensions before granting write permissions to user application processes
- [ ] Because atomic renaming automatically synchronizes file contents across multiple physical server nodes in a distributed cloud cluster
- [x] Because writing directly to the target file leaves a corrupted, half-written JSON payload if the process is killed in the middle of a write

> If a server loses power or the operating system terminates a process mid-write, writing directly to `offsets.json` leaves the file truncated and corrupt, destroying state history. Writing to a `.tmp` file and executing `os.replace` guarantees an atomic rename: the file is always either the complete prior state or the complete new state.

### What is the primary operational role of a Dead-Letter Queue (DLQ) in a production event streaming architecture?
- [ ] To store valid high-priority events so they can be processed ahead of standard streaming traffic during peak business demand periods
- [x] To quarantine expired or malformed events with audit metadata so the pipeline continues running while preserving data for investigation
- [ ] To act as an in-memory caching layer that accelerates downstream SQL analytical queries on frequently accessed dimensional tables
- [ ] To automatically fix corrupted timestamps using machine learning interpolation algorithms before re-inserting them into warehouse tables

> A Dead-Letter Queue provides fault isolation without data loss. If an event is too late or malformed, failing the entire pipeline halts operations for all clean traffic, while silently dropping the record loses audit traceability. A DLQ quarantines defective payloads with error metadata for offline inspection and replay.

## @resources
- [The Dataflow Model: A Practical Approach to Balancing Correctness, Latency, and Cost (Akidau et al., VLDB 2015)](https://www.vldb.org/pvldb/vol8/p1792-Akidau.pdf)
- [Streaming Systems: What, Where, When, and How of Large-Scale Data Processing (O'Reilly)](https://www.oreilly.com/library/view/streaming-systems/9781491983867/)
- [Apache Flink Documentation: Timely Stream Processing & Watermarks](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/time/)
- [DuckDB Documentation: Window Functions and Upsert Statements](https://duckdb.org/docs/sql/statements/insert#insert-on-conflict)
