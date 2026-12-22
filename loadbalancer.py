
import asyncio
import json
import logging
from contextlib import asynccontextmanager, suppress
from collections import Counter
from urllib.request import urlopen

from fastapi import FastAPI, Request
from starlette.concurrency import run_in_threadpool

from containercmds.container import client
from utilities.requestsmanager import process_requests
from utilities.systemlogs import log_event


LOADBALANCER_URL = "http://localhost:3000"


def get_request_count():
    with urlopen(f"{LOADBALANCER_URL}/request-count", timeout=2) as response:
        payload = json.load(response)

    request_count = payload["request_count"]
    if isinstance(request_count, bool) or not isinstance(request_count, int):
        raise ValueError("The request-count endpoint returned a non-integer count")

    return request_count


# Request counter for the current 10-second window
request_counts = Counter()
total_requests = 0


async def monitor_requests():
    global request_counts, total_requests

    while True:
        await asyncio.sleep(10)

        window_counts = request_counts
        request_counts = Counter()

        total_requests = sum(window_counts.values())

        print(f"Requests in last 10 seconds: {total_requests}")
        log_event(
            f"Request window closed: {total_requests} requests in 10 seconds "
            f"({dict(window_counts)})"
        )

        try:
            actual_count = await run_in_threadpool(
                process_requests,
                total_requests
            )

            print(f"Active containers: {actual_count}")
            log_event(f"Autoscaling completed: {actual_count} active containers")

        except Exception as exc:
            print(f"Autoscaling failed: {exc}")
            log_event(f"Autoscaling failed: {exc}", level=logging.ERROR)

@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(monitor_requests())

    yield

    task.cancel()

    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(lifespan=lifespan)


# Count incoming requests
@app.middleware("http")
async def count_requests(request: Request, call_next):

    endpoint = request.url.path
    method = request.method

    if endpoint != "/request-count":
        request_counts[f"{method} {endpoint}"] += 1

    response = await call_next(request)

    return response


# Round-robin container selection
_container_index = 0


@app.get("/")
def index():
    global _container_index

    containers = client.containers.list()

    if not containers:
        return {"message": "No running containers"}

    container = containers[_container_index % len(containers)]
    _container_index += 1

    ports = container.attrs.get(
        "NetworkSettings", {}
    ).get("Ports", {})

    host_port = None

    for bindings in ports.values():
        if bindings:
            host_port = bindings[0].get("HostPort")
            break

    response_data = None
    response_error = None

    if host_port:
        try:
            with urlopen(f"http://127.0.0.1:{host_port}/", timeout=5) as response:
                raw_response = response.read().decode("utf-8")
                try:
                    response_data = json.loads(raw_response)
                except json.JSONDecodeError:
                    response_data = raw_response
        except Exception as exc:
            response_error = str(exc)

    return {
        "name": container.name,
        "host_port": host_port,
        "response": response_data,
        "response_error": response_error,
    }


@app.get("/request-count")
def request_count():
    return {"request_count": sum(request_counts.values())}