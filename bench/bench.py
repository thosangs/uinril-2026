"""pandas vs DuckDB on the same CSV of tracking events, on one laptop.

The question, in both tools: per day and per event name, how many events and how many unique users.

  uv run --no-project --managed-python --python 3.12 --with pandas --with duckdb python -I tools/bench/bench.py gen    <dir> <rows>
  uv run --no-project --managed-python --python 3.12 --with pandas --with duckdb python -I tools/bench/bench.py pandas <dir>
  uv run --no-project --managed-python --python 3.12 --with pandas --with duckdb python -I tools/bench/bench.py duckdb <dir>
  uv run --no-project --managed-python --python 3.12 --with pandas --with duckdb python -I tools/bench/bench.py all    <dir> <rows> <runs> <out.json>

Each timed run is a fresh process. Time counts everything from reading the CSV to the final table.
Peak memory is the process's max resident set size.
"""
import json, platform, resource, subprocess, sys, time
from pathlib import Path

EVENTS = ['view_item', 'view_item_list', 'view_promotion', 'search', 'scroll', 'click', 'add_to_cart', 'purchase']

SQL = """
SELECT CAST(ts AS DATE) AS day, event,
       COUNT(*) AS events, COUNT(DISTINCT user_id) AS users
FROM read_csv('{csv}')
GROUP BY ALL
ORDER BY day, event
"""

def peak_mb():
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r / 1024 / 1024 if sys.platform == 'darwin' else r / 1024  # bytes on macOS, KiB on Linux

def gen(d, rows):
    import duckdb
    csv = Path(d) / 'events.csv'
    ev = "['" + "','".join(EVENTS) + "']"
    duckdb.sql(f"""
    COPY (
      SELECT TIMESTAMP '2026-11-01' + to_seconds(CAST(hash(i) % 2592000 AS BIGINT)) AS ts,
             CAST(hash(i * 7 + 1) % 1000000 AS BIGINT) AS user_id,
             {ev}[CAST(hash(i * 3 + 2) % {len(EVENTS)} AS BIGINT) + 1] AS event,
             CAST(hash(i * 11 + 3) % 50000 AS BIGINT) AS item_id
      FROM range({rows}) t(i)
    ) TO '{csv}' (HEADER)""")
    print(csv, csv.stat().st_size)

def run_pandas(d):
    import pandas as pd
    t0 = time.perf_counter()
    df = pd.read_csv(Path(d) / 'events.csv', parse_dates=['ts'])
    df['day'] = df['ts'].dt.date
    out = (df.groupby(['day', 'event'])
             .agg(events=('user_id', 'size'), users=('user_id', 'nunique'))
             .reset_index().sort_values(['day', 'event']))
    sec = time.perf_counter() - t0
    return out, sec, pd.__version__

def run_duckdb(d):
    import duckdb
    t0 = time.perf_counter()
    out = duckdb.sql(SQL.format(csv=Path(d) / 'events.csv')).df()
    sec = time.perf_counter() - t0
    return out, sec, duckdb.__version__

def one(tool, d):
    out, sec, ver = (run_pandas if tool == 'pandas' else run_duckdb)(d)
    out['day'] = out['day'].astype(str)
    out = out.sort_values(['day', 'event']).reset_index(drop=True)
    print(json.dumps({'tool': tool, 'version': ver, 'sec': round(sec, 3), 'peak_mb': round(peak_mb()),
                      'groups': len(out), 'events_total': int(out['events'].sum()),
                      'checksum': int(out['events'].sum() + out['users'].sum())}))

def sysinfo():
    def sh(c):
        try: return subprocess.run(c, capture_output=True, text=True).stdout.strip()
        except Exception: return ''
    return {'cpu': sh(['sysctl', '-n', 'machdep.cpu.brand_string']), 'cores': sh(['sysctl', '-n', 'hw.ncpu']),
            'ram_gb': round(int(sh(['sysctl', '-n', 'hw.memsize']) or 0) / 2**30), 'os': platform.platform(),
            'python': platform.python_version()}

def all_(d, rows, runs, out_json):
    csv = Path(d) / 'events.csv'
    if not csv.exists(): gen(d, rows)
    subprocess.run(['cat', str(csv)], stdout=subprocess.DEVNULL)  # warm the file cache for both tools
    res = {'pandas': [], 'duckdb': []}
    for r in range(runs):
        for tool in (('pandas', 'duckdb') if r % 2 == 0 else ('duckdb', 'pandas')):
            p = subprocess.run([sys.executable, '-I', __file__, tool, d], capture_output=True, text=True, check=True)
            row = json.loads(p.stdout.strip().splitlines()[-1]); res[tool].append(row); print(row, flush=True)
    med = lambda xs: sorted(xs)[len(xs) // 2]
    summary = {t: {'version': v[0]['version'], 'sec_median': med([x['sec'] for x in v]), 'sec_all': [x['sec'] for x in v],
                   'peak_mb_median': med([x['peak_mb'] for x in v]), 'groups': v[0]['groups'],
                   'events_total': v[0]['events_total'], 'checksum': v[0]['checksum']} for t, v in res.items()}
    summary['same_result'] = summary['pandas']['checksum'] == summary['duckdb']['checksum']
    summary['rows'] = rows; summary['csv_bytes'] = csv.stat().st_size; summary['runs'] = runs
    summary['machine'] = sysinfo(); summary['date'] = time.strftime('%Y-%m-%d')
    Path(out_json).write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))

if __name__ == '__main__':
    cmd, d = sys.argv[1], sys.argv[2]
    if cmd == 'gen': gen(d, int(sys.argv[3]))
    elif cmd in ('pandas', 'duckdb'): one(cmd, d)
    elif cmd == 'all': all_(d, int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
