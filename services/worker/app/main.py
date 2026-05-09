import redis
import json
import os
import time

r = redis.Redis(host="redis", port=6379, decode_responses=True)

worker_id = os.getenv("WORKER_ID", "unknown")

print(f"{worker_id} started...", flush=True)

while True:
    # STEP 1: CLAIM job (move from events → processing)
    raw = r.rpoplpush("events", "processing")

    if raw is None:
        time.sleep(0.1)
        continue

    try:
        data = json.loads(raw)
        event_id = data["id"]

        # mark when processing started (for recovery)
        data["started_at"] = time.time()
        data["worker"] = worker_id

        # overwrite updated job in processing
        r.lrem("processing", 1, raw)
        r.lpush("processing", json.dumps(data))

        # STEP 2: PROCESS job
        result = {
            "id": event_id,
            "processed_by": worker_id,
            "data": data.get("data")
        }

        # simulate work (optional debugging)
        # time.sleep(0.1)

        # store result
        r.set(event_id, json.dumps(result))

        # STEP 3: ACK (remove from processing)
        r.lrem("processing", 1, json.dumps(data))

        print(f"{worker_id} completed {event_id}", flush=True)

    except Exception as e:
        print(f"{worker_id} failed job: {e}", flush=True)

        # rollback safely
        try:
            r.lrem("processing", 1, raw)
            r.lpush("events", raw)
        except Exception as rollback_error:
            print(f"{worker_id} rollback failed: {rollback_error}", flush=True)