# Post-mortem: four days without the sales of region 07

Date of incident: 2026-03-15 · Author: data team · Status: final

## Summary
The daily revenue of 10, 11, 13 and 14 March was about 10% too low. The files of region 07 arrived after the pipeline had started. The pipeline skipped the missing file and still reported SUCCESS. The four days have been loaded again and are complete.

## Impact
Rp 149.453.000 of revenue (1,169 sales in 50 stores) was missing in `daily_revenue` for up to 5 days. Finance and every dashboard that reads this table saw numbers that were too low. No data was lost: all files were in the landing folder.

## Timeline
- 11 Mar 02:00 First run without the file of region 07. The log says WARNING, the run ends with SUCCESS.
- 11 Mar 02:21 The file arrives, 21 minutes after the start of the run.
- 15 Mar 06:40 Finance reports that revenue looks too low.
- 15 Mar 07:15 The table shows 450 stores on four days, and 500 on all others.
- 15 Mar 07:50 The pipeline is repaired and the four days are loaded again.
- 15 Mar 08:10 All 14 days show 500 stores. Finance confirms the numbers.

## Root cause
The pipeline treated a missing file as normal: it wrote a warning and went on. This was possible from the first day, but it did no harm until 10 March, when the stores of region 07 got a new cash register system and their export moved from 01:10 to 02:10. The start time of the pipeline was fixed, and nobody had a list of who depends on the export times.

## Detection
Finance noticed it after 5 days, by comparing two systems. A check on the number of stores per day would have rung on 11 March at 02:01.

## Action items
- Stop the run with an error when a region file is missing or empty (owner: @data-team, due 2026-03-15)
- Run `monitor.sql` after each load and send its result to the person on duty (owner: @data-team, due 2026-03-18)
- Start the pipeline when all ten files have arrived, not at a fixed time (owner: @platform, due 2026-03-31)
- Ask store systems to announce changes of export times two weeks before (owner: @store-it, due 2026-04-15)
