"""Summarize standard Apache/Nginx common or combined access logs."""
import argparse
import json
import re
from collections import Counter

LINE = re.compile(r'^(\S+) \S+ \S+ \[[^\]]+\] "([^"]*)" (\d{3})(?:\s|$)')

def summarize(lines, top=5):
    statuses, paths, peers = Counter(), Counter(), Counter()
    malformed = 0
    for line in lines:
        m = LINE.match(line)
        if not m:
            malformed += 1
            continue
        peer, request, status = m.groups()
        statuses[status] += 1
        peers[peer] += 1
        parts = request.split()
        if len(parts) >= 2:
            paths[parts[1].split("?", 1)[0]] += 1
    def ordered(counts):
        return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:top]
    return {"requests": sum(statuses.values()), "not_found": statuses["404"],
            "statuses": dict(sorted(statuses.items())), "top_paths": ordered(paths),
            "top_clients": ordered(peers), "malformed_lines": malformed}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("log_file")
    parser.add_argument("--top", type=int, default=5)
    args = parser.parse_args()
    if args.top < 1:
        parser.error("--top must be positive")
    try:
        with open(args.log_file, encoding="utf-8", errors="replace") as source:
            print(json.dumps(summarize(source, args.top), indent=2))
    except OSError as exc:
        parser.exit(2, f"Cannot read log: {exc}\n")

if __name__ == "__main__":
    main()
