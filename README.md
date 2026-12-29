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

## Reducing historical statistics

Reduction is an optional, explicit maintenance operation. Stop the app and any reporting or reduction processes before running it. A monthly file is eligible only when its entire UTC month is older than the last 30 UTC calendar days, including today. All individual log files retain their original names and contents. For example, on January 31, December is eligible, but January stays unreduced even though January 1 is outside the protected window.

The fixed-name `summary.json` stores daily counts by category and fact ID, plus the exact filenames already incorporated. The dashboard and text and aggregate CSV reports combine the summary with unincorporated logs; a newly discovered older monthly file is incorporated on the next run. Do not edit incorporated logs or reuse their names: changes are not detected. A shared `.stats.lock` coordinates writers, readers, and reduction, but stopping the app and other processes remains required for reduction.

Back up the complete statistics directory before reduction or manual archiving. Substitute `FOTD_STATS_DIR` for `stats` when applicable:

```sh
python3 scripts/reduce_stats.py stats
python3 scripts/report_stats.py stats --aggregate-csv > fact-totals.csv
```

Reduction validates all eligible logs before updating the summary; an invalid record or a timestamp outside its filename's UTC month stops the operation without changing the summary. The command flushes a temporary summary and atomically replaces `summary.json`. If interrupted, rerun it: the old or new summary's file list prevents double-counting. An unreadable or unsupported summary stops reports and reduction with an error. Aggregate CSV contains UTC date, category, fact ID, and count.

You may manually move incorporated monthly logs to an archive outside the statistics directory to save space; check the `files` list in `summary.json` first. Keep the archive and summary backed up together. The dashboard and aggregate reports continue to include archived months. Individual-event CSV (`--csv`) requires every incorporated monthly log to be present and fails with the missing filenames if any have been archived; restore those logs to export the full history. Moving an unincorporated log removes its events from reports, so do not archive it before reduction.

For recovery, stop the app and maintenance processes, preserve the damaged directory, and restore a consistent backup of the summary and logs. A backup predating later events cannot recover them by itself. Restart the app and check reports before reducing again. CSV redirection replaces an existing output file, even if the command fails.

### Synthetic test data

The generator creates a new, separate directory containing six synthetic events using fact IDs from the current catalog. Three events fall within the last 30 UTC calendar days and three fall earlier; the dates include old eligible months and both sides of the 30-day boundary. It refuses to overwrite an existing directory.

```sh
python3 scripts/create_test_stats.py /tmp/fotd-test-stats
python3 scripts/report_stats.py /tmp/fotd-test-stats
python3 scripts/reduce_stats.py /tmp/fotd-test-stats
python3 scripts/report_stats.py /tmp/fotd-test-stats --aggregate-csv
python3 scripts/report_stats.py /tmp/fotd-test-stats --csv
FOTD_STATS_DIR=/tmp/fotd-test-stats PORT=8002 python3 app.py
```

Open `http://127.0.0.1:8002/?view=stats` to inspect the dashboard; it should show six facts for all history and three for the last 30 days. Run reduction again to verify that no files are incorporated twice. To test archiving, stop the app, move an incorporated file listed in the test directory's `summary.json` to a separate archive, and confirm that the dashboard and aggregate report retain its counts while individual-event CSV reports the missing file. Restore the file to test complete event export. Choose a new directory name for a fresh dataset.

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
