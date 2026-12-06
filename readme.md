# Container-Scaling-System

## Project Overview
This project is a local prototype of an AWS ECS-style container orchestration platform. It uses the Docker SDK for Python to manage containers and several FastAPI/Streamlit services for load balancing, autoscaling, monitoring, and container health.

```text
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