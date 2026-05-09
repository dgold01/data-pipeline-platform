from fastapi import FastAPI
import redis
import json
import uuid

app = FastAPI()
r = redis.Redis(host="redis", port=6379)

@app.post("/event")
def create_event(payload: dict):
    event = {
        "id": str(uuid.uuid4()),
        "data": payload
    }

    r.lpush("events", json.dumps(event))

    return {
        "status": "queued",
        "event_id": event["id"]
    }


@app.get("/event/{event_id}")
def get_event(event_id: str):
    result = r.get(event_id)

    if not result:
        return {"status": "not ready"}

    return json.loads(result)