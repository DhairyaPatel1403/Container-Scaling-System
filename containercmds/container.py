from pathlib import Path
import logging
import socket
import urllib.error
import urllib.request
import docker

from utilities.systemlogs import log_event

client = docker.from_env()
APP_IMAGE_TAG = "champ-api:1.0"
APP_IMAGE_PATH = Path(__file__).resolve().parent.parent / "dummyapp"

# Tracks consecutive failed probes per container ID in memory
_failure_counts: dict[str, int] = {}
_health_states: dict[str, str] = {}
UNHEALTHY_THRESHOLD = 3


def build_app_image():
    image, build_logs = client.images.build(
        path=str(APP_IMAGE_PATH),
        dockerfile="Dockerfile",
        tag=APP_IMAGE_TAG,
    )
    log_event(f"Application image built: {APP_IMAGE_TAG} (ID {image.id[:12]})")
    return image


def remove_app_image():
    try:
        client.images.remove(image=APP_IMAGE_TAG, force=True)
    except docker.errors.ImageNotFound:
        return
    log_event(f"Application image removed: {APP_IMAGE_TAG}")


def create_container(cont_name: str = "dummy"):
    try:
        image = client.images.get(APP_IMAGE_TAG)
    except docker.errors.ImageNotFound:
        image = build_app_image()

    container = client.containers.run(
        image=image,
        name=cont_name,
        detach=True,
        ports={"8000/tcp": None},
        mem_limit="300m",
        nano_cpus=500_000_000,
    )

    log_event(f"Container created: {cont_name} (ID {container.id[:12]})")
    return container


def _get_host_port(container) -> str | None:
    ports = (container.attrs.get("NetworkSettings") or {}).get("Ports") or {}
    port_bindings = ports.get("8000/tcp") or []
    return port_bindings[0]["HostPort"] if port_bindings else None


def _probe_container(host_port: str | None, path: str = "/health") -> bool:
    if not host_port:
        return False

    # 1. Try HTTP check first (treats 2xx as healthy)
    url = f"http://127.0.0.1:{host_port}{path}"
    try:
        with urllib.request.urlopen(url, timeout=1.5) as resp:
            if 200 <= resp.status < 300:
                return True
    except urllib.error.HTTPError:
        # If /health doesn't exist (404), fall back to checking root "/"
        if path != "/":
            return _probe_container(host_port, path="/")
        return False
    except Exception:
        pass

    # 2. Fallback TCP check if the app doesn't speak HTTP on that port
    try:
        with socket.create_connection(("127.0.0.1", int(host_port)), timeout=1.0):
            return True
    except OSError:
        return False


def _evaluate_health(container, host_port: str | None) -> str:
    cid = container.id
    status = container.status

    if status != "running":
        _failure_counts.pop(cid, None)
        health = "unhealthy" if status in {"exited", "dead"} else status
    elif _probe_container(host_port):
        _failure_counts[cid] = 0
        health = "healthy"
    else:
        _failure_counts[cid] = _failure_counts.get(cid, 0) + 1
        health = (
            "unhealthy"
            if _failure_counts[cid] >= UNHEALTHY_THRESHOLD
            else "starting"
        )

    previous_health = _health_states.get(cid)
    if health != "healthy" and health != previous_health:
        log_event(
            f"Container health is {health}: {container.name} "
            f"(ID {cid[:12]}, status {status})",
            level=logging.WARNING,
        )
    _health_states[cid] = health
    return health


def _replace_unhealthy_container(container):
    container_name = container.name
    container_id = container.id
    try:
        container.remove(force=True)
    except docker.errors.NotFound:
        log_event(
            f"Unhealthy container was already removed: {container_name} "
            f"(ID {container_id[:12]})",
            level=logging.WARNING,
        )
        return None

    log_event(
        f"Unhealthy container removed: {container_name} (ID {container_id[:12]})",
        level=logging.WARNING,
    )
    _failure_counts.pop(container_id, None)
    _health_states.pop(container_id, None)

    replacement = create_container(container_name)
    log_event(
        f"Unhealthy container replaced: {container_name} "
        f"(old ID {container_id[:12]}, new ID {replacement.id[:12]})",
        level=logging.WARNING,
    )
    return replacement


def containers_list():
    containers = []
    for container in client.containers.list(all=False):
        container.reload()
        host_port = _get_host_port(container)
        containers.append(
            {
                "id": container.id,
                "name": container.name,
                "host_port": host_port,
                "status": container.status,
                "health": _evaluate_health(container, host_port),
            }
        )
    return containers


def containers_health():
    health_list = []
    for container in client.containers.list(all=True):
        container.reload()
        host_port = _get_host_port(container)
        health = _evaluate_health(container, host_port)
        if health == "unhealthy":
            container = _replace_unhealthy_container(container)
            if container is None:
                continue
            container.reload()
            host_port = _get_host_port(container)
            health = _evaluate_health(container, host_port)

        health_list.append(
            {
                "id": container.id,
                "name": container.name,
                "host_port": host_port,
                "status": container.status,
                "health": health,
            }
        )

    # Clean up counters for containers that no longer exist
    active_ids = {item["id"] for item in health_list}
    for stale_id in list(_failure_counts.keys()):
        if stale_id not in active_ids:
            del _failure_counts[stale_id]
            _health_states.pop(stale_id, None)

    return health_list


def delete_all_containers():
    for container in client.containers.list(all=True):
        try:
            container.remove(force=True)
            log_event(f"Container removed: {container.name} (ID {container.id[:12]})")
        except docker.errors.NotFound:
            pass
    _failure_counts.clear()
    _health_states.clear()