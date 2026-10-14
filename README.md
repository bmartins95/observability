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
| `typescript/` | `@bmartins95/observability` | Browser apps (no framework dependency) |

Both packages share one version. The git tag `vX.Y.Z` publishes the npm package, and pip installs the Python package from that same tag.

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
bmartins95-observability @ git+https://github.com/bmartins95/observability@v0.1.1#subdirectory=python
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

## TypeScript (browser)

### Install

The package is on GitHub Packages. Add this to the app's `.npmrc`, with `NODE_AUTH_TOKEN` set to a token that can read packages. In GitHub Actions, the workflow's own `GITHUB_TOKEN` works once the package grants the app's repository access.

```
@bmartins95:registry=https://npm.pkg.github.com
//npm.pkg.github.com/:_authToken=${NODE_AUTH_TOKEN}
```

```
npm install @bmartins95/observability
```

### Send a request id on every API call

```ts
import { createRequestId, REQUEST_ID_HEADER } from '@bmartins95/observability';

const requestId = createRequestId();
const res = await fetch(url, { headers: { [REQUEST_ID_HEADER]: requestId } });
```

Keep the id with any failure you show or record. It's the key that finds the matching backend lines. Your backend's CORS must list `X-Request-Id` in its exposed headers if the browser needs to read the echoed value.

### Report front-end errors

```ts
import { installErrorReporting } from '@bmartins95/observability';

const reporter = installErrorReporting({
  endpoint: `${BACKEND_URL}/api/client-errors`,
  app: 'datum',
  release: import.meta.env.VITE_RELEASE,         // for example the git SHA
  getHeaders: async () => ({ Authorization: `Bearer ${await getToken()}` }),
});

reporter.report(error, { kind: 'boundary', requestId });  // from an error boundary
```

`installErrorReporting` listens for uncaught errors and unhandled promise rejections. It POSTs one JSON report per distinct error, with `keepalive`, so a report still goes out while the page unloads. The report has these fields:
- `app`, `release` and `kind` (`error`, `unhandledrejection` or `boundary`)
- `message` (at most 500 characters) and `stack` (at most 4,000)
- `route`: the path only, never the query string
- `userAgent`
- `requestId`, when there is one

Before sending, `scrub` masks e-mails and addresses, and the reporter stops after `maxReports` (default 10) per page load. If `getHeaders` throws, for example because the visitor is signed out, the report goes without them. A failed send is dropped rather than reported, so it can't loop.

**The app's backend owns the endpoint.** It should:
- accept a report with or without auth
- cap the body (8 KB is plenty)
- `scrub` the text again
- hash the user id from the token with `hash_user`
- call `report_error("web", "client_error", **fields)`

That emits `Errors{Source=web}` and keeps every event inside the app's own AWS account.

## Development

```
cd python
uv run --python 3.12 --extra test pytest --cov

cd typescript
npm ci && npm run coverage
```

Coverage must stay at 90% or more in both; CI fails below it.

On Windows, App Control can block freshly installed native binaries (Vitest's rolldown binding). If so, run the TypeScript tests in a container:

```
docker run --rm -v "$PWD/typescript:/src:ro" -w /work node:20 sh -c "cp -r /src/. . && rm -rf node_modules && npm ci && npm run coverage"
```

## Releasing

1. Bump `python/pyproject.toml` and `typescript/package.json` to the same version, in a PR.
2. After it merges, tag `master` with `vX.Y.Z` and push the tag. The Publish workflow checks both versions match the tag, runs both test suites, and publishes the npm package.
