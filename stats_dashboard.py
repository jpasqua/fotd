"""Render a public, unlinked summary of fact usage."""
from collections import Counter
import datetime as dt
from html import escape
from scripts.stats_store import snapshot


def render(directory, catalog=None, period='all', now=None, section=None):
    if period not in ('all', '30'):
        raise ValueError('Invalid statistics period.')
    today = (now or dt.datetime.now(dt.timezone.utc)).date()
    first = today - dt.timedelta(days=29)
    days, categories, facts = Counter(), Counter(), Counter()
    for (date, category, fact_id), count in snapshot(directory).items():
        day = dt.date.fromisoformat(date)
        if period == '30' and not first <= day <= today:
            continue
        days[day.isoformat()] += count
        categories[category] += count
        facts[(category, fact_id)] += count
    if section not in (None, 'facts'):
        raise ValueError('Invalid statistics section.')
    if section == 'facts':
        labels = {(item['category'], item['id']): item['fact'] for item in (catalog or [])}
        fact_rows = ''.join(f'<tr><td>{escape(category)}</td><td>{escape(fact_id)}</td><td>{escape(labels.get((category, fact_id), "Not in current catalog"))}</td><td>{count:,}</td></tr>' for (category, fact_id), count in facts.most_common())
        empty = '<tr><td colspan="4">No events in this period.</td></tr>'
        return f'<p><small>Fact text comes from the current catalog; historical IDs may no longer match.</small></p><div class="scroll"><table><thead><tr><th>Category</th><th>ID</th><th>Fact</th><th>Facts served</th></tr></thead><tbody>{fact_rows or empty}</tbody></table></div>'.encode('utf-8')
    maximum = max(days.values(), default=1)
    def day_row(day, count):
        width = 100 * count / maximum
        return f'<tr><th scope="row">{escape(day)}</th><td><span class="bar" style="width:{width:.2f}%"></span></td><td>{count:,}</td></tr>'
    daily = ''.join(day_row(day, count) for day, count in sorted(days.items(), reverse=True))
    category_rows = ''.join(f'<tr><th scope="row">{escape(category)}</th><td>{count:,}</td></tr>' for category, count in categories.most_common())
    empty = '<tr><td colspan="4">No events in this period.</td></tr>'
    all_current = ' aria-current="page"' if period == 'all' else ''
    recent_current = ' aria-current="page"' if period == '30' else ''
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex, nofollow"><title>Fact usage statistics</title><style>
body{{font:16px system-ui,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#243746}} h1{{margin-bottom:.3rem}} nav{{display:flex;gap:.75rem;margin:1.5rem 0}} nav a{{color:#166d78;padding:.5rem .8rem;border:1px solid #166d78;border-radius:.35rem;text-decoration:none}} nav a[aria-current]{{background:#166d78;color:white}} .total{{font-size:1.3rem}} .scroll{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;margin-bottom:2rem;text-align:left}} th,td{{padding:.55rem;border-bottom:1px solid #d9e1e3;vertical-align:top}} .bar{{display:block;background:#398a94;height:1rem;min-width:2px}} .daily td:nth-child(2){{width:55%}} small{{color:#52656b}} details{{margin:1.5rem 0}} summary{{font-size:1.5rem;font-weight:700;cursor:pointer}}
</style></head><body><h1>Fact usage statistics</h1><p>Facts served, not unique visitors or confirmed views. Dates are UTC.</p><nav aria-label="Time period"><a href="?view=stats"{all_current}>All history</a><a href="?view=stats&amp;period=30"{recent_current}>Last 30 days</a></nav><p class="total"><strong>{sum(days.values()):,}</strong> facts served</p><details open><summary>By day</summary><div class="scroll"><table class="daily"><thead><tr><th>Date (UTC)</th><th>Activity</th><th>Facts served</th></tr></thead><tbody>{daily or empty}</tbody></table></div></details><details open><summary>By category</summary><div class="scroll"><table><thead><tr><th>Category</th><th>Facts served</th></tr></thead><tbody>{category_rows or empty}</tbody></table></div></details><details id="facts"><summary>By fact</summary><div id="facts-content"><p>Loading…</p></div></details><noscript><p><a href="?view=stats&amp;period={period}&amp;section=facts">View facts table</a></p></noscript><script>
const section = document.getElementById('facts');
section.addEventListener('toggle', async () => {{
  if (!section.open || section.dataset.loaded || section.dataset.loading) return;
  section.dataset.loading = 'yes';
  const content = document.getElementById('facts-content');
  content.textContent = 'Loading…';
  try {{
    const url = new URL(window.location.href);
    url.searchParams.set('section', 'facts');
    const response = await fetch(url);
    if (!response.ok) throw new Error('Request failed');
    content.innerHTML = await response.text();
    section.dataset.loaded = 'yes';
  }} catch (_) {{
    content.textContent = 'Could not load facts. Close and reopen this section to retry.';
  }} finally {{
    delete section.dataset.loading;
  }}
}});
</script></body></html>'''.encode('utf-8')
