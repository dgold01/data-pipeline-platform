# Data Pipeline Platform

A distributed event processing platform with competing workers, Redis-backed queuing, and automatic crash recovery. Runs on Docker Compose for local development and Kubernetes (Minikube) for orchestrated deployments.

## Architecture

```
                         +-----------+
                         |   Client  |
                         +-----+-----+
                               |
                               v
                         +-----+-----+
                         |  FastAPI  |
                         |   (API)   |
                         +-----+-----+
                               |
                         lpush |
                               v
                    +----------+----------+
                    |       Redis         |
                    |                     |
                    |  events (queue)     |
                    |  processing (list)  |
                    |  results (k/v)      |
                    +--+------+--------+--+
                       |      |        |
              rpoplpush|      |        |rpoplpush
                       v      v        v
                  +------+ +------+ +------+
                  |Worker| |Worker| |Worker|
                  |  1   | |  2   | |  3   |
                  +------+ +------+ +------+
                       ^      ^        ^
                       |      |        |
                    re-queue if stuck
                       |      |        |
                    +--+------+--------+--+
                    |   Recovery Service   |
                    +----------------------+
```

**How it works:**

1. The **API** receives events via `POST /event` and pushes them onto the Redis `events` queue
2. **Workers** compete to claim jobs using `rpoplpush`, atomically moving events from `events` to `processing`
3. Workers process the event, store the result in Redis, and remove the job from `processing`
4. The **Recovery Service** polls the `processing` list and re-queues any job that has been stuck for over 30 seconds
5. Clients retrieve results via `GET /event/{event_id}`

## Project Structure

```
data-pipeline-platform/
├── docker-compose.yml
├── services/
│   ├── api/                 # FastAPI ingestion service
│   │   ├── Dockerfile
│   │   ├── app/main.py
│   │   └── requirements.txt
│   ├── worker/              # Competing consumer workers
│   │   ├── Dockerfile
│   │   ├── app/main.py
│   │   └── requirements.txt
│   └── recovery/            # Stuck job recovery service
│       ├── Dockerfile
│       ├── recovery.py
│       └── requirements.txt
└── infra/
    └── kubernetes/
        ├── api.yaml         # API Deployment + LoadBalancer Service
        ├── worker.yaml      # Worker Deployment (3 replicas)
        ├── recovery.yaml    # Recovery Deployment
        └── redis.yaml       # Redis Deployment + ClusterIP Service
```

## Running Locally (Docker Compose)

```bash
docker compose up --build
```

This starts Redis, the API on `http://localhost:8000`, 3 workers, and the recovery service.

## Running on Kubernetes (Minikube)

### Prerequisites

- [Minikube](https://minikube.sigs.k8s.io/docs/start/)
- [kubectl](https://kubernetes.io/docs/tasks/tools/)

### Setup

```bash
# Start Minikube
minikube start

# Point your shell to Minikube's Docker daemon
eval $(minikube docker-env)

# Build images inside Minikube
docker build -t api-image services/api/
docker build -t worker-image services/worker/
docker build -t recovery-image services/recovery/

# Deploy to the cluster
kubectl apply -f infra/kubernetes/

# Expose the API
minikube service api --url
```

The API (with Swagger UI at `/docs`) will be available at the URL printed by the last command.

## API Usage

### Submit an event

```bash
curl -X POST http://localhost:8000/event \
  -H "Content-Type: application/json" \
  -d '{"type": "order", "item": "widget", "quantity": 5}'
```

```json
{"status": "queued", "event_id": "a1b2c3d4-..."}
```

### Check result

```bash
curl http://localhost:8000/event/a1b2c3d4-...
```

```json
{"id": "a1b2c3d4-...", "processed_by": "worker-1", "data": {"type": "order", "item": "widget", "quantity": 5}}
```

## Key Design Decisions

- **Competing consumers**: Workers use `rpoplpush` for atomic job claiming — no duplicate processing, no coordinator needed
- **At-least-once delivery**: Failed jobs are rolled back to the queue; the recovery service catches anything that falls through the cracks
- **`imagePullPolicy: Never`**: Worker/API/recovery images are built directly in Minikube's Docker daemon, avoiding the need for a container registry
- **Redis as both queue and store**: Keeps the stack simple — events queue, processing list, and result storage all in one place
