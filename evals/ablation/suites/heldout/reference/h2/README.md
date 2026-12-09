# hits

Summarize web server access logs from the command line. Python 3.11+, standard library only.

```bash
python3 -m hits summary access.log
python3 -m hits top access.log --by ip -n 5
```

## Log format

One request per line, in combined log format followed by the request duration in whole
milliseconds:

```text
203.0.113.9 - - [10/Oct/2026:13:55:36 +0200] "GET /cart?id=7 HTTP/1.1" 200 512 "https://example.com/" "Mozilla/5.0" 42
```

The fields are client IP, two ignored fields, timestamp with UTC offset, request line, status,
response size in bytes (`-` means 0), referrer (`-` means none), user agent, and duration.

Lines that do not match this format are skipped.

## Filtering

Requests whose user agent contains `bot`, `spider`, or `crawl` (in any case) are crawlers. Every
command leaves them out unless you pass `--include-bots`.

Commands that group by path use the path without its query string: `/cart?id=7` counts as
`/cart`.

`--exclude PREFIX` leaves out requests whose path starts with PREFIX, such as
`--exclude /healthz`. Give it more than once to exclude several prefixes.

If no requests remain after filtering, every command prints `No requests.`

## Commands

Every command takes the log file as its first argument.

### summary

```text
requests  4
errors    1 (25.0%)
bytes     5120
p50       20ms
p95       40ms
p99       40ms
```

`errors` counts server errors (status 500 to 599). The `p50`, `p95`, and `p99` rows are
duration percentiles.

### top

`top LOG [--by path|ip|agent] [-n N]` prints the N most frequent values (default 10), most
frequent first, ties in alphabetical order. Each row is the count, right-aligned in 6 columns,
two spaces, and the value:

```text
     3  /cart
     1  /login
```

### errors

Prints the number of server errors, then one row per status and path, most frequent first:

```text
server errors: 3
     2  500 /api/orders
     1  502 /checkout
```

### paths

`paths LOG [-n N]` prints the N paths with the most requests (default 10) with their request
count, mean duration, and 95th percentile duration:

```text
path         requests      avg      p95
/api/orders         3     30ms     50ms
/login              1     12ms     12ms
```

### hourly

Prints the number of requests in each hour of the day, in UTC, for the hours that have requests:

```text
09:00  14
10:00  3
```

## Percentiles

Percentiles use the nearest-rank method: the p-th percentile of N durations is the smallest
duration that at least p% of the durations are less than or equal to. Sorted ascending, that is
the value at 1-based rank `ceil(p / 100 * N)`.

## Library use

```python
from hits.parse import parse_line, read_log

req = parse_line(line)  # None if the line does not match
for req in read_log("access.log"):
    ...
```

A parsed request is a tuple `(ip, time, method, path, status, size, referrer, agent,
duration_ms)`. `time` is a timezone-aware `datetime` in the offset the line was logged in.

## Exit codes

- `0`: the report was printed, including `No requests.`
- `1`: the log file could not be read.
- `2`: the command line was invalid.
