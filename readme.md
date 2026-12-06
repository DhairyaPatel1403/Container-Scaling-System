# Container-Scaling-System

Project Overview
This project is a local prototype of an AWS ECS-style container orchestration platform. It uses Docker SDK for Python to manage containers and several FastAPI/Streamlit services for load balancing, autoscaling, monitoring, and container health.


Incoming requests
       |
       v
FastAPI “load balancer” (:3000)
       |
       +-- every 10 seconds --> request counter
       |                              |
       |                              v
       |                         autoscaler
       |                              |
       |                              v
Docker Engine -----------------> container lifecycle
       |
       +-- app_1 -> random host port -> FastAPI app (:8000)
       +-- app_2 -> random host port -> FastAPI app (:8000)
       +-- app_N -> random host port -> FastAPI app (:8000)
       |
       v
Streamlit dashboards and logs

Main Components
loadbalancer.py

FastAPI service running on port 3000.
Counts HTTP requests in 10-second windows.
Implements a basic in-memory round-robin container selector.
Exposes / and /request-count.
Does not currently proxy requests to the selected application container.
autoscaler.py

Calculates desired container count as ceil(request_count / 10), with a minimum of one container.
Rebuilds the entire container set on every scaling cycle.
Removes existing containers and recreates app_1, app_2, etc.
container.py

Docker SDK integration.
Builds and starts containers from Dockerfile.
Applies:
300 MB memory limit
0.5 CPU allocation
Random host ports mapped to container port 8000
Performs HTTP /health probes with a TCP fallback.
Replaces containers after three consecutive failed probes.
Supports listing and deleting containers.

monitor.py

Streamlit monitoring dashboard.
Shows live request counts and container totals.
Displays container health and state.
Displays recent system events.
Refreshes metrics every 0.5–2 seconds.
center.py

Container management UI.
Provides a “Delete all containers” button.
Attempts to embed the application preview.
Shows Docker container metadata as JSON.
systemlogs.py

Writes timestamped events to system-events.log.
Provides the recent log entries used by the monitoring dashboard.
requestsmanager.py

Connects request-window totals to the autoscaler.
app.py

Example FastAPI workload.
/ reports that the service is running.
/process uppercases text and returns the processed length.

ECS-like Features Already Implemented
Container task creation and deletion
Dynamic horizontal scaling
Container naming and resource limits
Basic round-robin target selection
Health probing and unhealthy container replacement
Request-count monitoring
Centralized event logging
Streamlit operator dashboard
Docker image build and deployment
Important Limitations
Scaling recreates every container, even when the desired count is unchanged.
The load balancer discovers containers directly through Docker but does not forward HTTP traffic.
It is tied to a single Docker daemon and single host.
There is no persistent desired-state database or task/service model.
Container health replacement may conflict with autoscaling because both operate through shared Docker state.
There is no deployment rollout, versioning, task definitions, IAM, secrets, networking isolation, or AWS-style control plane.
The preview is configured to show the FastAPI load balancer at port 3000, rather than an application container.
No tests or dependency manifest for the control-plane services is present.
The .venv directory is generated environment data and should not be treated as source code.