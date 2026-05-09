import redis
import json
import time

r = redis.Redis(host="redis", port=6379, decode_responses=True)

TIMEOUT = 30  # seconds

print("recovery loop started...", flush=True)

while True:
    # STEP 1: read everything currently being processed
    jobs = r.lrange("processing", 0, -1)

    for raw in jobs:
        try:
            job = json.loads(raw)

            started_at = job.get("started_at")
            if not started_at:
                continue

            # STEP 2: detect stuck job
            if time.time() - started_at > TIMEOUT:
                print(f"recovering {job['id']}", flush=True)

                # STEP 3: remove from processing
                r.lrem("processing", 1, raw)

                # STEP 4: push back to queue
                r.lpush("events", raw)

        except Exception as e:
            print(f"recovery error: {e}", flush=True)

    time.sleep(5)