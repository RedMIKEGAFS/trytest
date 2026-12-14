"""Audit an explicitly documented, generic CSV seat-event stream."""
import argparse
import csv
import json
import sys
from datetime import datetime

HEADER = ["timestamp", "event", "feature", "session_id"]
EVENTS = {"OUT", "IN", "DENY"}

def audit(stream):
    reader = csv.reader(stream, strict=True)
    if next(reader, None) != HEADER:
        raise ValueError("expected CSV columns: " + ",".join(HEADER))
    active, stats, anomalies = {}, {}, []
    previous_time = None
    for row in reader:
        line = reader.line_num
        if len(row) != 4:
            raise ValueError(f"line {line}: expected four fields")
        timestamp, kind, feature, session = row
        try:
            when = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            if when.utcoffset() is None:
                raise ValueError()
        except ValueError:
            raise ValueError(f"line {line}: expected ISO-8601 timestamp with offset") from None
        if previous_time is not None and when < previous_time:
            raise ValueError(f"line {line}: timestamps must be nondecreasing")
        previous_time = when
        if kind not in EVENTS or not feature or not session or any(
            not value.strip() or value != value.strip() or any(ord(c) < 32 for c in value)
            for value in (feature, session)
        ):
            raise ValueError(f"line {line}: invalid event, feature, or session_id")
        count = stats.setdefault(feature, {"peak_observed": 0, "open_at_end": 0, "denied_events": 0})
        sessions = active.setdefault(feature, set())
        if kind == "DENY":
            count["denied_events"] += 1
        elif kind == "OUT":
            if session in sessions:
                anomalies.append({"line": line, "feature": feature, "kind": "duplicate_checkout"})
            else:
                sessions.add(session)
                count["peak_observed"] = max(count["peak_observed"], len(sessions))
        elif session in sessions:
            sessions.remove(session)
        else:
            anomalies.append({"line": line, "feature": feature, "kind": "unmatched_checkin"})
        count["open_at_end"] = len(sessions)
    return {"basis": "observed_from_empty", "features": stats, "anomalies": anomalies}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", help="UTF-8 CSV event log")
    args = parser.parse_args(argv)
    try:
        with open(args.log, encoding="utf-8-sig", newline="") as stream:
            report = audit(stream)
    except (OSError, UnicodeError, csv.Error, ValueError) as exc:
        print(f"seatlog: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
