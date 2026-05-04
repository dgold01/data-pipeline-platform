from fastapi import FastAPI
import uuid

app = FastAPI()

events = {}

@app.post("/events")
def create_event():
    event_id = str(uuid.uuid4())
    events[event_id] = {"status": "created"}
    return {"event_id": event_id, "status": "created"}

@app.get("/events/{event_id}")
def get_event(event_id: str):
    return events.get(event_id, {"error": "not found"})