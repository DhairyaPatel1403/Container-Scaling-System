# Container Scaling System

## Overview

This project is a local, ECS-style container orchestration prototype. It uses
the Docker SDK for Python to build and run a FastAPI workload, a FastAPI service
to count requests and select containers, and Streamlit dashboards for container
management and monitoring.

The project demonstrates request-based autoscaling, health probes, unhealthy
container replacement, image rebuilding, dynamic host-port assignment, and
system event logging. It is intended for local development and demonstration,
not production deployment.

## Architecture

```text
Incoming HTTP requests
          |
          v
FastAPI load balancer (:3000)
  - counts requests in 10-second windows
  - GET / selects a running container and requests its /
          |
          +--------------------------+
          |                          |
          v                          v
  Request counter              Docker Engine
  (excludes /request-count)          |
          |                     app_1 ... app_N
          v                     (container port 8000,
  Autoscaler                    dynamic host ports)
  (every 10 seconds)                  |
          |                            |
          +------ delete/recreate -----+

Streamlit container manager (:8501)    Streamlit monitor (:8502)
  - rebuild/restart controls             - request/container charts
  - container list and preview           - health board and event log
```

## Components

### Load balancer — `loadbalancer.py`

- Runs a FastAPI application, typically on port `3000`.
- Counts requests in memory, excluding `/request-count`.
- Resets the request counter every 10 seconds.
- `GET /request-count` returns the count for the current window.
- `GET /` selects a running Docker container in round-robin order, requests
  that container's root endpoint, and returns its response and container
  details.
- This is a simple root-endpoint demo, not a general-purpose reverse proxy.
  It does not filter targets by health.

### Autoscaler — `autoscaler.py` and `utilities/requestsmanager.py`

- After each 10-second request window, calculates the desired number of
  containers as:

  ```text
  max(1, ceil(request_count / 10))
  ```

- Removes the current container set and creates `app_1`, `app_2`, and so on.
- Recreates the set on every scaling cycle, even when the desired count has
  not changed.

### Container lifecycle and health — `containercmds/container.py`

- Builds the workload image from `dummyapp/Dockerfile` and tags it
  `champ-api:1.0`.
- Reuses that image when creating containers, building it if it is missing.
- Runs containers with a `300 MB` memory limit and `0.5` CPU allocation.
- Maps container port `8000` to a dynamically assigned host port.
- Probes `/health`; if that endpoint returns an HTTP error, falls back to `/`.
  It also uses a TCP connection fallback for other probe failures.
- Tracks consecutive probe failures per container. After three failed probes,
  the health board removes and replaces the unhealthy container while the
  monitor is running.
- Provides container listing and removal helpers.

### Container manager — `center.py`

- Builds the workload image once when the Streamlit process initializes and
  registers image removal when the process exits.
- **Delete all containers** removes containers from the configured Docker
  daemon.
- **Rebuild image and restart containers** rebuilds the image, removes existing
  containers, then starts the same number of containers that were running
  before the action (or one if none were running).
- Displays running-container metadata and embeds the load balancer preview.
- Changes to `dummyapp/appcode/app.py` are not watched automatically; use the
  rebuild button to build and run the changed app.

### Monitor — `monitor.py`

- Shows the live request count and running-container count, with short-term
  history charts.
- Displays container health and Docker status in a health board.
- Shows recent system events.
- Refreshes request metrics every 0.5 seconds, the health board every
  2 seconds, and system logs every second.

### Workload — `dummyapp/appcode/app.py`

The example FastAPI application exposes:

- `GET /` — returns a basic service status.
- `POST /process` — accepts a JSON `message`, returns its uppercase form,
  original length, and a success status.

### Event logging — `utilities/systemlogs.py`

Writes timestamped events to `system-events.log` and provides the most recent
entries to the monitoring dashboard.

## Run locally

Prerequisites:

- Docker Engine (or Docker Desktop) running and accessible to the Docker SDK.
- Python 3.10 or later for the host-side services. The workload image uses
  Python 3.12.
- Host-side packages: `docker`, `fastapi`, `uvicorn`, `streamlit`, and `pandas`.

Install the host-side packages in your Python environment:

```bash
python3 -m pip install docker fastapi uvicorn streamlit pandas
```

From the repository root, start each service in a separate terminal:

```bash
uvicorn loadbalancer:app --host 0.0.0.0 --port 3000
```

```bash
streamlit run center.py
```

```bash
streamlit run monitor.py --server.port 8502
```

Open the container manager at `http://localhost:8501`, the monitor at
`http://localhost:8502`, and the load balancer at `http://localhost:3000`.
The workload image is built by the container manager on startup. The
autoscaler creates at least one container after its first request-count
window; the rebuild button can also start a container set directly.

The workload image has its own dependencies in `dummyapp/requirements.txt`,
which Docker installs during the image build.

## Current behavior and limitations

- Scaling and manual rebuilds remove containers before starting replacements.
  These operations are **not rolling updates** and do not guarantee
  zero-downtime service.
- The autoscaler and the manual rebuild action both manage containers, but
  their operations are not synchronized. Avoid triggering a rebuild during an
  autoscaling cycle; overlapping operations can conflict over container names.
- Container deletion is not restricted to containers created by this project:
  the Docker helper lists and removes all containers on the configured Docker
  daemon. Use an isolated development Docker environment.
- Request counts, health-failure counters, and round-robin position are kept in
  process memory and reset when their service processes restart.
- The load balancer is a demonstration endpoint, not production traffic
  routing or a general proxy.

## Feature summary

| Feature | Implementation |
|---|---|
| Request monitoring | In-memory 10-second request windows |
| Horizontal autoscaling | Minimum one container; one container per 10 requests |
| Container management | Docker SDK create, list, and remove operations |
| Resource limits | 300 MB memory and 0.5 CPU per workload container |
| Dynamic port mapping | Random host port mapped to container port 8000 |
| Health monitoring | HTTP and TCP probes with three-failure threshold |
| Self-healing | Unhealthy containers are replaced |
| Image rebuild | Manager startup and manual rebuild/restart button |
| Monitoring UI | Request metrics, container health, and system events |
| Centralized event log | Timestamped events in `system-events.log` |
