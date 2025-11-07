#!/usr/bin/env python

import argparse
import sys
from glob import glob
from pathlib import Path

from frcprotocols.dslog import DSEvents, DSLog

parser = argparse.ArgumentParser()

parser.add_argument('--path', default='example_logs/')
parser.add_argument('--events', action='store_true')
parser.add_argument('-n', type=int, default=0)
parser.add_argument('-c', type=int, default=None)
group = parser.add_mutually_exclusive_group()
group.add_argument('-l', '--list', action='store_true')
group.add_argument('-f', '--file')

args = parser.parse_args()

log_path = args.path

ftype = 'dslog'
if args.events:
    ftype = 'dsevents'

if args.file:
    logfile = args.file
else:
    files = list(sorted(Path(log_path).glob(f'*.{ftype}')))[::-1]
    if args.list:
        print('\n'.join(str(files)))
        sys.exit(0)
    n = args.n
    if len(files) == 0:
        print(f'Could not find any log files at {log_path}')
        sys.exit(1)
    if n > len(files):
        print(f'Log number {n} does not exist')
        sys.exit(1)
    logfile = files[n]

print(f'Log: {logfile!r}')

try:
    with Path(logfile).open('rb') as f:
        log_data = f.read()
        if not args.events:
            log = DSLog.from_bytes(log_data, max_count=args.c)
        else:
            log = DSEvents.from_bytes(log_data, max_count=args.c)
except (FileNotFoundError, PermissionError, ValueError) as e:
    print(e)
    exit(1)

entries = log.entries
log.entries = []

c = args.c if args.c is not None else len(entries)

print(f'Displaying {c} entries')

print(log)
for entry in entries[:c]:
    print(entry)
