# Ham Fact of the Day

A dependency-free Python WSGI application that serves an embeddable amateur-radio fact from an editable catalog. Python 3.9 or newer is required. The standard-library development server is for local testing only.

## Run locally

For a new local checkout, clone the public repository and enter the project directory:

```sh
git clone https://github.com/jpasqua/fotd.git
cd fotd
```

From an existing project checkout, start the application with:

```sh
python3 app.py
```

Open <http://127.0.0.1:8001/>. To use a different port, set `PORT` before starting. Run checks with:

```sh
make check
make test
```

## Embed

```html
<iframe
  src="https://kr4ml.net/fotd/"
  title="Ham Fact of the Day"
  width="100%"
  height="260"
  style="border: 0;"
></iframe>
```

Replace the URL with the actual deployment URL. The host page controls the iframe's width and height; no host-side JavaScript is required.

Optional query parameters:

- `category` selects an initial category, such as `Antennas`. An absent or invalid category selects a random available category.
- `categories=no` hides the category selector and chooses facts from all categories. The default is `yes`; when hidden, `category` is ignored.
- `background`, `text`, and `accent` set colors using six hexadecimal digits, without `#`. For example: `?background=ffffff&text=243746&accent=166d78`. Choose colors with adequate contrast, including accent text on the background.
- `feedback` adds a **Suggest a fact or correction** link. It accepts an `https://`, `http://`, or `mailto:` URL. For example: `?feedback=https%3A%2F%2Fkr4ml.net%2Fcontact%2F`.
- `imageonly=true` limits selection to facts with a valid local image. This is useful for testing, for example: `http://127.0.0.1:8001/?category=Antennas&imageonly=true`.

Visitors get a randomly selected fact from the initial category, can switch freely between categories, and can use **[refresh]** to draw another fact in the selected category. With `categories=no`, refresh draws from all categories. With `imageonly=true`, only categories with usable images are offered and only image-bearing facts are selected. All state remains only while the frame is open; reloading starts over.

## Usage statistics

Each successful fact response is recorded as one compact JSON line in `stats/facts-YYYY-MM.jsonl`, using UTC timestamps. This includes initial selections, refreshes, category changes, and direct API requests. Records contain the format version `v`, time `at`, category `c`, and fact `id`; no visitor identifiers are recorded. Counts represent facts served, not confirmed views or unique visitors. Failed requests are not counted, and logging failures do not prevent a fact from being served.

For example:

```json
{"v":1,"at":"2026-12-13T15:30:00+00:00","c":"Antennas","id":"003"}
```

Set `FOTD_STATS_DIR` to choose a different writable directory. Keep statistics outside the web document root; the application process must be able to create and write to the directory. The default `stats/` directory is excluded from Git. Check the application error log if statistics cannot be written.

An unlinked dashboard is available at `?view=stats` on the application URL (for example, `https://kr4ml.net/fotd/?view=stats`). It shows all recorded history by default, with an option for the last 30 UTC calendar days including today. It displays daily activity and category totals in open sections; expand By fact to load its table on demand. Fact text comes from the current catalog, so renamed or removed facts may not match historical records. The dashboard is **public**: anyone who knows its URL can view it. It does not expose the raw log files.

To show totals by UTC date, category, and fact, or export individual events to CSV:

```sh
python3 scripts/report_stats.py stats
python3 scripts/report_stats.py stats --csv > facts.csv
```

Substitute the configured directory for `stats` when needed. The CSV command replaces an existing `facts.csv`. Invalid records are skipped with a warning. Category and ID identify a fact together; changing either later can affect historical reports.

On Namecheap, run the report from the application directory using the app's Python interpreter. For example:

```sh
~/virtualenv/python_apps/kr4ml/fotd/3.13/bin/python3 scripts/report_stats.py stats
```

For CSV output, add `--csv > facts.csv` to the command. The interpreter path and Python version depend on the application configuration; check **Setup Python App** in cPanel for the correct virtual environment path.

## Future Work

### Reduce historical statistics logs

The following is a proposed design, not current behavior. Its goal is to bound the space used by historical event logs while preserving the counts used by the dashboard and text report. The existing JSONL files and reports remain unchanged until this work is implemented.

**Summary format.** Keep a versioned `summary.json` in the configured statistics directory, outside the web document root. Store nonnegative integer counts keyed by UTC date, category, and fact ID; this preserves daily, category, and fact totals and allows the dashboard to calculate both all-history and last-30-UTC-calendar-day views. Preserve category and ID as strings, including leading zeros. Record the names of the monthly JSONL files incorporated into the summary so the same events cannot be counted twice. The fact text remains in the current catalog, not the summary; changed or removed catalog entries have the same historical-label limitations as today. A missing summary represents no reduced data; an unreadable, malformed, or unsupported summary must produce a clear error rather than silently omit counts.

**Reduction.** Provide an explicit, repeatable maintenance command that summarizes only completed UTC-month files, leaving the current month's JSONL file available for appends. Acquire a shared statistics lock used by the writer, reducer, and report readers before inspecting or modifying the relevant files; define a consistent lock order and hold it through the operations that require a consistent snapshot. Never reduce a file that could still be receiving writes. Validate events with the same rules as the existing report; report invalid records and leave an affected source file intact rather than discard data silently.

Build the next summary from the existing summary plus eligible files not already listed as incorporated. Write and flush a temporary file in the same directory, atomically replace the summary, and only then remove the incorporated source files. If interrupted after replacement but before deletion, later runs and reports must skip the listed files and may safely finish cleanup; if interrupted before replacement, the original files remain available. Do not reuse an incorporated monthly filename for new events. Report failures and counts of processed, skipped, and removed files; do not silently remove files on an error. Document a backup and recovery procedure before enabling reduction, since individual events cannot be reconstructed from aggregate counts.

**Reporting.** Use one shared aggregation implementation for the dashboard and `scripts/report_stats.py`: read a consistent snapshot of the summary and all non-incorporated JSONL files, merge their date/category/fact counts, and apply the requested date range before calculating totals. A missing current-month file is valid. Preserve the dashboard's lazy By fact section and existing UTC date semantics. Ensure concurrent writes and reductions cannot create gaps or duplicate counts in a report. Test empty data, month and year boundaries, repeated reduction, invalid data, interruptions at each replacement/cleanup step, and a report concurrent with writing or reduction.

**CSV compatibility.** Aggregated counts cannot reproduce the timestamps of individual historical events. Keep `--csv` honest: once reduced data exists, do not present an event-level export as complete. Provide a clearly labeled aggregated export by date, category, fact ID, and count, and either explicitly limit any retained event-level export to unreduced files or fail with an explanatory message. Document the chosen interface when implementing it.

## Facts and maintenance

Count facts with `scripts/count-facts` from the project directory. By default, it shows totals for each section and the whole catalog. Add `--detail=all` to include category counts for both sections, `--detail=vetted` for vetted facts, or `--detail=pending` for facts under review. `--detail` without a value is equivalent to `--detail=vetted`, and `--detail=none` explicitly selects the default summary-only output. It counts catalog entries, including any that the application would skip as invalid.

To regenerate the standing-wave animation, install Pillow in a local Python environment and run `python3 scripts/create-standing-wave.py data/images/standing-wave.gif`. The generator refuses to overwrite an existing file; supply a different output path when trying variations. Pillow is needed only for image generation, not for running the widget.

Facts live in `data/facts.json`, grouped by category under `vetted` and `pending`. The widget draws facts and categories only from `vetted`; move a fact into the corresponding vetted category when it is ready to appear. Category names are the labels displayed in the widget:

```json
{
  "vetted": {
    "category": {
      "Electronics / RF": [
        {"id": "005", "fact": "A fact.", "detail": "More context."}
      ]
    }
  },
  "pending": {"category": {}}
}
```

Each fact is an object with these fields:

- `id` — a stable string containing only digits, such as `"010"`. IDs must be unique within each category across both `vetted` and `pending`; different categories may reuse the same ID. Preserve leading zeros.
- `fact` — the concise fact shown in the widget.
- `detail` — optional supporting context shown below the fact.
- `ref` — optional object with a required `url` (an absolute HTTP or HTTPS URL) and an optional `title`. The link appears after the detail, opens in a new tab or window, and defaults to `[learn more]` when no title is supplied. For example: `"ref": {"url": "https://example.org/topic", "title": "Read about this topic"}`.
- `image` — optional local image filename, such as `antenna_takeoff_angles.jpg`.

Categories are discovered from vetted facts in first-appearance order, so adding a category requires no code change. Keep IDs stable and unique within each category so **New fact** can avoid immediately repeating the current fact. Images live in `data/images/` and may use `.png`, `.jpg`, `.jpeg`, `.gif`, or `.webp` extensions. Their filename must not contain a path. When an image is supplied and present, the widget shows a thumbnail; clicking it requests a separate, titled popup window sized to the image, up to 1,000 by 800 pixels and half the available screen width and height. The browser may adjust the size, open a tab instead, or block the popup. If the popup is blocked, the link attempts to open the original image in a tab. A sandboxed iframe needs `allow-popups`; use `allow-popups-to-escape-sandbox` as well if the popup needs to run its image viewer script without inheriting the iframe's sandbox restrictions. After editing the catalog or adding an image, run `make test` before deploying it.

The catalog includes facts inspired by recurring concepts from U.S. amateur exam pools. Rules, regulations, technical standards, and operating conventions can change; review affected facts against current authoritative sources before publishing changes. The `feedback` query parameter is intended to connect the widget to the site's chosen correction or suggestion form.

## Namecheap Shared Hosting deployment

As with Ham Question of the Day, use cPanel's **Setup Python App** and Passenger, with the application root outside the domain's document root. The following example uses `kr4ml.net`, `/fotd`, and `~/python_apps/kr4ml/fotd`; substitute the actual settings as needed.

1. In cPanel **Domains**, add the domain if needed without sharing the primary domain's document root. Point it to Namecheap Web Hosting DNS and wait for it to resolve.
2. In cPanel **Terminal**, clone the public repository outside the document root:

   ```sh
   mkdir -p ~/python_apps
   cd ~/python_apps
   git clone https://github.com/jpasqua/fotd.git kr4ml/fotd
   ```

   This creates `~/python_apps/kr4ml/fotd`. If that directory already exists and is not empty, do not overwrite it; preserve its contents and reconcile them before cloning.
3. Under **Software → Setup Python App**, create an application. Choose Python 3.13 when available (3.9 or newer is required), and configure:

   | Setting | Example value |
   | --- | --- |
   | Application root | `python_apps/kr4ml/fotd` |
   | Application URL domain | `kr4ml.net` |
   | Application URL path | `/fotd` |
   | Application startup file | `passenger_wsgi.py` |
   | Application entry point | `application` |

   Use the public domain, not cPanel's internal addon subdomain. Confirm that the repository's `passenger_wsgi.py` remains in the application root; preserve any cPanel-generated file separately if cPanel creates one.
4. No third-party dependencies or database are required. Use the activation command shown by Setup Python App. It will be similar to:

   ```sh
   source /home/BASE_DOMAIN_ID/virtualenv/python_apps/kr4ml/fotd/3.13/bin/activate && cd /home/BASE_DOMAIN_ID/python_apps/kr4ml/fotd
   ```

5. Check `python --version` if verifying the selected environment.
6. Save the startup settings and click **Restart** in Setup Python App. Once the domain certificate is installed, test the public HTTPS URL and use cPanel's **Namecheap SSL** tool to enable an HTTPS redirect. Verify the widget inside an iframe too: web server headers must permit framing, without conflicting `X-Frame-Options` or CSP `frame-ancestors` restrictions.
7. For a 500 error, reproduce it and check **Metrics → Errors** in cPanel for Passenger/Python messages.

### Updating the app

For a Git-based installation, in cPanel **Terminal** run the following from the application root, using the actual branch name:

```bash
cd ~/python_apps/kr4ml/fotd
git pull origin main
mkdir -p tmp
touch tmp/restart.txt
```

The last command requests a Passenger restart on the next request. If files are uploaded instead, update the relevant files in the same application root and request the same restart. Test the public page and its embedded view after updating. If future versions introduce dependencies, install them in the application's cPanel virtual environment before restarting.
