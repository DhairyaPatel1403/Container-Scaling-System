# Container Scaling System

## Project Overview

This project is a local prototype of an AWS ECS-style container orchestration platform. It uses the Docker SDK for Python to manage containers and several FastAPI and Streamlit services for load balancing, autoscaling, monitoring, and container health management.

The system demonstrates core container orchestration concepts, including dynamic horizontal scaling, container lifecycle management, health checks, request monitoring, and centralized event logging.

## System Architecture

```text
                    Incoming Requests
                           |
                           v
                 FastAPI Load Balancer
                       (:3000)
                           |
              +------------+------------+
              |                         |
              v                         v
       Request Counter              Round-Robin
       (10-second windows)           Selection
              |
              v
          Autoscaler
              |
              v
        Docker Engine
              |
       Container Lifecycle
              |
       +------+------+------+
       |             |      |
       v             v      v
     app_1         app_2   app_N
       |             |      |
       v             v      v
   Random Host Ports -> FastAPI Apps
                         (:8000)

              |
              v
     Streamlit Dashboards
          and Logs
```

## Main Components

### 1. `loadbalancer.py`

- FastAPI service running on port `3000`.
- Counts incoming HTTP requests in 10-second windows.
- Implements a basic in-memory round-robin container selector.
- Exposes the following endpoints:
  - `/` - Root endpoint.
  - `/request-count` - Returns the current request count.
- Currently implements container selection but does not proxy requests to the selected application container.

### 2. `autoscaler.py`

- Calculates the desired container count using the following formula:

  ```python
  desired_containers = max(1, ceil(request_count / 10))
  ```

- Maintains a minimum of one running container.
- Rebuilds the entire container set during each scaling cycle.
- Removes existing containers and recreates `app_1`, `app_2`, etc.

### 3. `container.py`

Handles Docker SDK integration and container lifecycle management.

Features include:

- Builds and starts containers from the Dockerfile.
- Applies resource limits:
  - Memory limit: 300 MB.
  - CPU allocation: 0.5 CPU.
- Maps random host ports to container port `8000`.
- Performs HTTP `/health` probes with a TCP fallback.
- Replaces containers after three consecutive failed health probes.
- Supports listing and deleting containers.

### 4. `monitor.py`

Streamlit-based monitoring dashboard.

- Displays live request counts and container totals.
- Shows container health and state.
- Displays recent system events.
- Refreshes metrics every 0.5–2 seconds.

### 5. `center.py`

Container management interface.

- Provides a **Delete All Containers** button.
- Attempts to embed the application preview.
- Displays Docker container metadata in JSON format.

### 6. `systemlogs.py`

- Writes timestamped events to `system-events.log`.
- Provides recent log entries for the monitoring dashboard.
- Centralizes system event logging.

### 7. `requestsmanager.py`

- Connects request-window totals to the autoscaler.
- Coordinates request-count information with scaling decisions.

### 8. `app.py`

Example FastAPI workload deployed inside application containers.

Exposes the following endpoints:

- `/` - Reports that the service is running.
- `/process` - Converts input text to uppercase and returns the processed text length.

## ECS-Like Features Implemented

| Feature | Description |
|---|---|
| Container lifecycle management | Container creation and deletion |
| Horizontal autoscaling | Dynamically adjusts the number of containers |
| Resource management | Configures container memory and CPU limits |
| Dynamic port mapping | Maps random host ports to container ports |
| Load balancing | Basic round-robin target selection |
| Health monitoring | Periodically probes container health |
| Self-healing | Replaces unhealthy containers |
| Request monitoring | Tracks incoming request counts |
| Centralized logging | Records timestamped system events |
| Monitoring dashboard | Streamlit-based operator interface |
| Image deployment | Builds and deploys Docker images |

