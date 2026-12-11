"""Aggregate anonymous JSON log events by loaded catalog version and path."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
from statistics import median


def summarize(lines):
    groups = defaultdict(list)
    for line in lines:
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(row, dict) or row.get('message') != 'agent_turn_metrics':
            continue
        latency = row.get('latency_ms')
        if not isinstance(latency, (int, float)) or not math.isfinite(latency) or latency < 0:
            continue
        groups[(row['catalog_version'], row['path'])].append(row)
    result = []
    for (version, path), rows in sorted(groups.items()):
        values = sorted(row['latency_ms'] for row in rows)
        result.append(dict(catalog_version=version, path=path, samples=len(rows),
            deterministic_ask=sum(row['path'] == 'deterministic_ask' for row in rows),
            **{key: sum(int(row.get(key, 0)) for row in rows) for key in ('llm_residual', 'search', 'handoff', 'error')},
            median_ms=median(values),
            p95_ms=values[math.ceil(.95 * len(values)) - 1] if len(values) >= 20 else None))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with args.log.open(encoding='utf-8-sig') as source:
        report = summarize(source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
