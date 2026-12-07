# Load test (Locust)

Local only, with the model provider off. In `backend/`, two terminals:

```bash
pip install locust

# terminal 1: the API (PowerShell: $env:LLM_DISABLED="1" and so on)
LLM_DISABLED=1 TTS_ENGINE=browser RATE_LIMIT_GLOBAL=1000000 RATE_LIMIT_CHAT=1000000 \
  uvicorn alune.main:app --port 8000

# terminal 2: open http://localhost:8089 and choose the number of users
locust -f loadtest/locustfile.py --host http://localhost:8000
```

The rate limits are raised because every simulated user comes from the same IP.

## Results (07/12)

WSL on a 12-core laptop, SQLite, one uvicorn worker, Locust on the same machine, 45 s per step.

| Users | Requests/s | p50 | p95 | p99 | Failures | Server RAM |
|---|---|---|---|---|---|---|
| 10 | 5.3 | 7 ms | 130 ms | 530 ms | 0 | 287 MB |
| 50 | 25.1 | 10 ms | 120 ms | 320 ms | 0 | 290 MB |
| 100 | 46.4 | 37 ms | 210 ms | 430 ms | 0 | 296 MB |

At 100 users `/api/chat` is the slowest (p95 410 ms).

## What these numbers do not say

- The limit was not reached: 100 users gave no failure.
- No LLM: a real chat answer takes seconds, mostly waiting for the provider.
- A free instance has a small fraction of this CPU, so latency there will be much higher.
- 45 s steps are short; the p99 at 10 users comes from few requests, among them first calls
  that still load something. Which part loads late has not been checked.
