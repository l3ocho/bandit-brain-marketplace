# Q3 platform update

## What changed

Page loads dropped from 2.4 seconds to 0.9 seconds, a 62% improvement. Uptime reached 99.95% between 1 July 2026 and 30 September 2026. By 15 October 2026, 1,284 teams had moved to the new dashboard.

Our head of support, Dana Ortiz, said: "The tickets about slow pages stopped within a week."

## Upgrading

To upgrade without downtime, run:

```bash
platform-cli upgrade --channel=stable --no-restart
```

Then set `--max-retries=3` in `config/app-settings.yaml` and read the guide at https://example.com/docs/q3-update--notes.
