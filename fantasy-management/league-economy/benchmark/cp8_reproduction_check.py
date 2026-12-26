"""CP8.0 reproduction check (Issue #1344).

Re-runs the stored CP7d.2, CP7d.3, CP7e and CP7f research runs with the frozen
kernels (each script verifies its input blob SHAs itself) and compares the fresh
output with the committed JSON. Classifies differences as exact, ULP-only float
(relative 1e-9) or material. careerHash is reported separately: it hashes
floating-point career values and is therefore engine-sensitive.

Usage: python3 cp8_reproduction_check.py OUTDIR [REPORT.json]
Read-only for the repository; writes only into OUTDIR and REPORT.
"""
import collections, concurrent.futures as cf, json, os, platform, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
JOBS = [
 # name, args, stored file, selector of the comparable run inside the stored file
 ('cp7d2-s11', ['cp7d2_system_comparison_v2.mjs', '11', '5'], '2026-11-28-cp7d2-seed11-v2.json', None),
 ('cp7d2-s29', ['cp7d2_system_comparison_v2.mjs', '29', '5'], '2026-11-28-cp7d2-seed29-v2.json', None),
 ('cp7d2-s47', ['cp7d2_system_comparison_v2.mjs', '47', '5'], '2026-11-28-cp7d2-seed47-v2.json', None),
]
for seed in (11, 29):
    for start, slots in ((30, 45), (40, 40), (40, 45), (40, 50), (45, 45), (50, 50)):
        if seed == 29 and (start, slots) in ((45, 45), (50, 50)):
            continue
        JOBS.append((f'cp7d3-s{seed}-{start}-{slots}', ['cp7d3_saturation_v2.mjs', str(seed), '10', str(start), str(slots)] + (['S0,A,B,C'] if start == 30 else []),
                     f'2026-11-28-cp7d3-seed{seed}-start{start}-slots{slots}.json', None))
CP7E = {'control': ('-1', 'control'), 'focus0-joint': ('0', 'joint'), 'focus5-joint': ('5', 'joint'),
        'focus5-draft': ('5', 'draft'), 'focus5-roster': ('5', 'roster')}
for seed in (11, 29):
    for tag, (focus, skill) in CP7E.items():
        stored = f'2026-12-04-cp7e-seed{seed}-{tag}.json'
        if os.path.exists(os.path.join(HERE, stored)):
            JOBS.append((f'cp7e-s{seed}-{tag}', ['cp7e_decision_quality.mjs', str(seed), '5', '30', '45', 'S0,A,B,C', focus, skill], stored, None))
for seed, modes in ((11, 'S0 A B C'), (29, 'S0 A B')):
    for mode in modes.split():
        JOBS.append((f'cp7f-s{seed}-{mode}', ['cp7f_start_persistence.mjs', str(seed), '10', '45', mode],
                     f'2026-12-13-cp7f-seed{seed}-{mode.lower()}.json', 'runs0'))


def diff(a, b, path, c, ex):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        if a == b:
            return
        leaf = path.split('.')[-1].split('[')[0]
        kind = 'careerHash' if leaf == 'careerHash' else ('ulp' if abs(a - b) <= 1e-9 * max(1, abs(a), abs(b)) else 'material')
        c[kind] += 1
        ex.setdefault(kind, [path, a, b])
        return
    if type(a) != type(b):
        c['material'] += 1; ex.setdefault('material', [path, str(a)[:40], str(b)[:40]]); return
    if isinstance(a, dict):
        for k in set(a) | set(b):
            if k not in a or k not in b:
                c['keyOnlyInOne:' + k] += 1
            else:
                diff(a[k], b[k], path + '.' + k, c, ex)
    elif isinstance(a, list):
        if len(a) != len(b):
            c['material'] += 1; ex.setdefault('material', [path, len(a), len(b)]); return
        for i, (u, v) in enumerate(zip(a, b)):
            diff(u, v, f'{path}[{i}]', c, ex)
    elif a != b:
        c['material'] += 1; ex.setdefault('material', [path, a, b])


def run(job, outdir):
    name, args, stored, sel = job
    out = os.path.join(outdir, name + '.json')
    if not os.path.exists(out):
        with open(out, 'w') as f:
            r = subprocess.run(['node'] + args, cwd=HERE, stdout=f, stderr=subprocess.PIPE, text=True)
        if r.returncode:
            return name, {'rc': r.returncode, 'stderr': r.stderr[-400:]}
    fresh = json.load(open(out))
    old = json.load(open(os.path.join(HERE, stored)))
    if sel == 'runs0':
        old = {k: v for k, v in old['runs'][0].items() if k != 'cp7eReplayChecks'}
    c, ex = collections.Counter(), {}
    diff(fresh, old, '', c, ex)
    return name, {'stored': stored, 'args': args, 'counts': dict(c), 'firstExamples': ex,
                  'verdict': 'exact' if not c else ('material' if c.get('material') or any(k.startswith('key') for k in c) else 'ulp-or-hash-only')}


def main():
    outdir = sys.argv[1]
    os.makedirs(outdir, exist_ok=True)
    with cf.ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as pool:
        results = dict(pool.map(lambda j: run(j, outdir), JOBS))
    node = subprocess.run(['node', '--version'], capture_output=True, text=True).stdout.strip()
    report = {'schema': 'cp8-reproduction-check-v1', 'node': node, 'platform': platform.machine(), 'jobs': results,
              'summary': dict(collections.Counter(r.get('verdict', 'error') for r in results.values()))}
    text = json.dumps(report, indent=1, sort_keys=True)
    if len(sys.argv) > 2:
        open(sys.argv[2], 'w').write(text + '\n')
    print(json.dumps(report['summary']))


if __name__ == '__main__':
    main()
