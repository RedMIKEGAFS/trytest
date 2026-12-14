# SeatLog Audit

A small Python CLI that summarizes seat activity from a generic CSV event stream. It reports observed peak concurrent checkouts, sessions still open at the end of the input, denial events, and unmatched or duplicate events. It has no third-party dependencies and does not send data anywhere.

## Run the fictional example

Requires Python 3.9 or later.

```sh
python3 seatlog.py examples/synthetic.csv
python3 -m unittest discover -s tests -v
```

The example observes a peak of two seats, one open session at the end, one denial, and two anomalous records. [Expected output](examples/expected.json) is checked by a CLI regression test.

## Input contract

UTF-8 CSV with exactly `timestamp,event,feature,session_id` in the header. Timestamps are ISO-8601 with a UTC offset (`Z` is allowed); feed records in nondecreasing time order. Equal timestamps are processed in file order. Use opaque IDs, not employee names or email addresses.

- `OUT` opens a session for that feature; a duplicate open is reported and does not count twice.
- `IN` closes a matched session; an unmatched return is reported and does not reduce the count.
- `DENY` counts one denial event, not one unique person or permanently blocked request.
- Bad CSV or invalid input exits with status 2 and prints no partial JSON.

The report starts with an empty pool. A log window beginning mid-session may undercount real occupancy. “Open at end” means no matching return was observed in the supplied input, not that the session is open now. The CLI does not model capacity, reservation rules, or any vendor log format. Input normalization and authorization stay with the operator.

## Reproducing a report problem

Use the smallest fictional CSV that produces the issue. Include the command, Python version, expected and observed JSON, and the affected feature. Do not attach production logs, usernames, machine names, or credentials. A useful fix should add a test that fails before the fix and passes afterwards.

This is an unpublished draft. Public licensing and repository destination are pending owner approval.
