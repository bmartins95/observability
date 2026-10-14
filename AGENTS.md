# observability — guide for agents

App-agnostic client libraries for AWS-native monitoring. The README is the contract: any change to a metric name, dimension, log field or the request-id rule must update it in the same PR, because apps and the `aws-infra` dashboards and alarms depend on those names.

- `python/`: stdlib-only package `observability`. No runtime dependencies; keep it that way so it installs cleanly into any Lambda.
- Branch from `master` with `feat/`, `fix/`, `chore/`, `docs/` or `test/`. Open a PR to `master`.
- Commits: one line, at most 72 characters, conventional prefix, no body.
- No code comments except a single line explaining a hidden constraint.
- `typescript/`: browser package `@bmartins95/observability`, published to GitHub Packages. No runtime dependencies and no framework.
- Tests live in `python/tests/` and next to the source as `typescript/src/*.test.ts`; coverage must stay at or above 90% in both.
- Never put personal data in a metric dimension or a log field. User ids are hashed with `hash_user`, free text goes through `scrub`.
- Releases are git tags `vX.Y.Z`; the tag must match both `python/pyproject.toml` and `typescript/package.json`.
- `scrub` exists in both languages with the same rules; change them together.
