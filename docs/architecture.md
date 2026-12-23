# Architecture

```mermaid
flowchart LR
    S[1,143 CSV reports, 562 MB] -->|checksums| B[(Bronze: one Parquet per report)]
    B -->|types, names, checks| V[(Silver: by year)]
    V --> Q[(Quarantine with reasons)]
    V --> G[(Gold: country by day)]
    G --> R[report.json]
    G --> P[data.json for the page]
    G -. compared with .-> T[Publisher's time series]
    V -. same totals .-> K[PySpark job]
```

## Why three layers

**Bronze keeps each report as it came**, with every value still text. A changed upstream file rebuilds only its own Parquet file, so an unchanged rerun takes 0.4 seconds instead of 38.

**Silver is where judgment happens**: types, names, duplicates and broken files. It is rebuilt whole in 8 seconds and swapped in only when complete, so readers never see half a version.

**Gold is small and answers questions**: 220,393 rows, one per country and day.

## Why DuckDB, and where Spark fits

On two CPU cores, grouping 107 million rows took DuckDB 1.75 seconds and Spark 16.2 seconds. Both gave the same totals, which a test checks. For data that fits on one machine, the single-process engine wins by a wide margin. The Spark job is there for the day the data does not fit: it runs the same grouping and grows by adding workers.

| Rows | Parquet | DuckDB | Spark |
|---|---|---|---|
| 4.3 million | 11 MB | 0.09 s | 3.5 s |
| 21 million | 57 MB | 0.36 s | 4.4 s |
| 107 million | 286 MB | 1.75 s | 16.2 s |

The larger sets copy the real rows under new country names, so they test speed only.

## Choices that matter

- **The date comes from the file name.** Timestamps inside the rows describe when a source was updated and often point to another day.
- **Unknown columns stop the build.** A new column might change the meaning of an old one.
- **Misplaced files are found by agreement.** A file is set aside when a quarter of all places drop or jump around it while the days on both sides agree. A lasting correction moves the days after it too, so it is kept.
