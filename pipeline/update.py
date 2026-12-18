"""Collect the latest headlines, rebuild the page's data, and check it before it goes live.
    python pipeline/update.py              once
    python pipeline/update.py --every 30   keep going, every 30 minutes, until stopped"""
import argparse, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
run = lambda *a: subprocess.run([sys.executable, '-X', 'utf8', *a], cwd=ROOT).returncode


def once(days):
    t = time.time()
    if run('pipeline/collect.py', '--days', str(days)): print('Collecting failed; rebuilding from the headlines already saved.')
    bad = run('pipeline/build.py') or run('pipeline/pages.py') or run('tests/test_data.py')
    print(f"{'NOT updated' if bad else 'Updated'} in {time.time() - t:.0f} s", flush=True); return bad


ap = argparse.ArgumentParser(); ap.add_argument('--every', type=int, default=0, help='minutes between updates'); ap.add_argument('--days', type=int, default=2); A = ap.parse_args()
while True:
    r = once(A.days)
    if not A.every: sys.exit(r)
    time.sleep(A.every * 60)
