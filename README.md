# observability

Client libraries for AWS-native monitoring, for any app and any stage:

- structured JSON logs
- CloudWatch Embedded Metric Format (EMF) metrics
- a request id shared by the browser and the backend
- front-end error reporting

The libraries only write to stdout and to your app's own backend. CloudWatch turns the output into metrics, alarms and dashboards; no other service receives the events.

| Folder | Package | For |
|---|---|---|
| `python/` | `bmartins95-observability` (import `observability`) | Python backends and Lambda jobs (ASGI apps such as FastAPI) |

## The contract

Every app sends the same shapes, so one dashboard and one set of alarms fit any app.

### Metrics

- **Namespace:** `Observability`.
- **Dimensions:** every metric has `App` and `Stage`, plus at most one more from the table below.

| Metric | Extra dimension | Meaning |
|---|---|---|
| `ApiCalls` | `Provider` | One call to an external API |
| `ApiFailures` | `Provider` | The call raised, or answered 4xx/5xx (except the statuses you mark as expected) |
| `ApiRateLimited` | `Provider` | The call answered 429 |
| `ApiQuotaRemainingPct` | `Provider` | Remaining quota, when the provider reports it (0–100) |
| `Errors` | `Source` (`backend`, `web`, `job`) | An unhandled or reported error |
| `JobFailures` | `Job` | A scheduled job raised |

An app can add its own counters with `metric()`. A dimension must take a small, fixed set of values: never a user, a route or an id. Each distinct combination is a billed CloudWatch metric (US$0.30 a month for each hour it's sent).

### Log events

One JSON object per line, with these fields:

- `timestamp` and `severity`
- `logger` and `message`
- `kind`: `log`, `request`, `api_call`, `error` or `job`
- `app` and `stage`
- `request_id`
- any extra attributes, for example `provider`, `operation`, `status`, `outcome`, `duration_ms`, `user_hash`, `route` and `release`

**Never log personal data:**
- hash user ids with `hash_user`
- pass free text from users or browsers through `scrub`

### Request id

1. The browser sends `X-Request-Id` on every API call.
2. The backend keeps the id if it matches `^[A-Za-z0-9-]{8,64}$`, and makes a new one otherwise.
3. The backend adds the id to every log line and EMF event, and echoes it in the `X-Request-Id` response header.

To find every line for one request, run this in Logs Insights:

```
fields @timestamp, severity, message
| filter request_id = "<id>"
| sort @timestamp asc
```

## Python

### Install

The repository is private, so install from a git tag. Pip reads it with your GitHub credentials. In CI, use a read-only token:

```
bmartins95-observability @ git+https://github.com/bmartins95/observability@v0.1.0#subdirectory=python
```

```yaml
- name: Allow pip to read private packages
  run: git config --global url."https://x-access-token:${{ secrets.OBSERVABILITY_READ_TOKEN }}@github.com/".insteadOf "https://github.com/"
```

`OBSERVABILITY_READ_TOKEN` is a fine-grained token with read-only **Contents** access to this repository.

### Set up once per process

```python
from observability import RequestIdMiddleware, configure

configure(app="datum", stage=settings.stage)  # JSON logs; metrics are off until this runs
app.add_middleware(RequestIdMiddleware)       # FastAPI/Starlette; add it last so it wraps everything
```

`configure` formats the root logger's existing handlers. That includes Lambda's own handler, so the output stays in CloudWatch. If the root logger has no handler, it adds one that writes to stdout.

`RequestIdMiddleware`:
- sets the request id
- returns it in the response header
- logs one `kind=request` line with the method, path, status and `duration_ms`

The query string is never logged.

### Track an external call

```python
from observability import track_call

with track_call("coingecko", "prices") as call:
    response = client.get(url)
    call.response(response)  # any object with .status_code
```

The call:
- emits `ApiCalls`, plus `ApiFailures` and `ApiRateLimited` when they apply
- logs a `kind=api_call` line with the status, outcome and duration
- if the block raises, records the failure and re-raises

If a status means "not found" rather than a failure, mark it as expected:

```python
with track_call("coingecko", "contract", ok_statuses=frozenset({404})) as call:
    ...
```

If the provider reports its quota, pass it on:

```python
call.quota(remaining=float(r.headers["RateLimit-Org-Day-Remaining"]),
           limit=float(r.headers["RateLimit-Org-Day-Limit"]))
```

### Report an error

```python
from observability import report_error

report_error("backend", "unhandled_exception", exc, path=request.url.path)
```

It emits `Errors{Source}` and logs a `kind=error` line with the traceback.

### Wrap a scheduled job

```python
from observability import job

@job("scheduled_sync")
def handler(event, context): ...
```

Each run:
- gets its own request id
- logs `job_started` and `job_finished` with `duration_ms`

When a run raises, `job` emits `JobFailures{Job}` and `Errors{Source=job}`, then re-raises.

### Your own counters

```python
from observability import metric

metric("ConnectionSyncFailures")
metric("QueueDepth", 12, "Count", Queue="emails")
```

### Personal data helpers

```python
from observability import hash_user, scrub

hash_user(user_id, key)  # HMAC-SHA256, 32 hex chars; keep the key in a secret store
scrub(text, limit=500)   # see below
```

`scrub`:
- drops query strings and fragments from URLs
- masks e-mails, `0x…` addresses and hashes, and base58 addresses
- truncates the text to `limit`

## Development

```
cd python
uv run --python 3.12 --extra test pytest --cov
```

Coverage must stay at 90% or more; CI fails below it.
