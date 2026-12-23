# Security

Report a problem privately through **Security → Report a vulnerability** on this repository.

## Supply of data

- The source reports are fetched at one pinned commit, and every one of the 1,143 files is compared with a SHA-256 list kept here (`src/rafid/reference/manifest.sha256`). A changed, missing or extra file stops the build. `--any-files` skips this on purpose only.
- The build refuses a report with a column it has never seen, instead of guessing what it means.
- Values from the files are always passed to DuckDB as parameters or read as data. Folder paths are the only text placed in queries, and they come from the command line of the person running the build.

## Queries

`rafid query` copies the tables into memory, then switches off file and network access and locks the settings before it runs the query. A query cannot read other files, write results to disk, attach a database or install an extension. Tests try each of these.

## The page

The dashboard reads one JSON file from its own site. A content policy blocks scripts, styles and connections from anywhere else, and every value is inserted as text, never as markup. It has no forms, accounts or tracking.

## Limits

- GitHub Pages cannot send headers, so the policy is a `<meta>` tag, which cannot stop the page being framed.
- The lake is not encrypted. It holds public, aggregated data only.
