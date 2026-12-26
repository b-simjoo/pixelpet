#!/usr/bin/env python3
"""Runs all tests, a few at a time: python3 tests/run.py [name ...]"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
names = sys.argv[1:] or sorted(p.stem.removeprefix("test_") for p in HERE.glob("test_*.py"))


def run(name):
    start = time.monotonic()
    done = subprocess.run([sys.executable, "-B", HERE / f"test_{name}.py"], capture_output=True, text=True,
                          env={**os.environ, "PYTHONPATH": str(HERE.parent)})
    print(f"{'ok  ' if done.returncode == 0 else 'FAIL'} {name} ({time.monotonic() - start:.0f} s)", flush=True)
    if done.returncode:
        print(done.stdout[-1500:], done.stderr[-2500:], sep="\n", flush=True)
    return done.returncode


with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
    sys.exit(any(list(pool.map(run, names))))
