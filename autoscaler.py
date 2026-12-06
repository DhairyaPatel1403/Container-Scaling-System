from containercmds.container import (
    create_container,
    delete_all_containers,
    containers_list
)
from utilities.systemlogs import log_event


def calculate_container_count(load):
    """Calculate required containers based on incoming load."""
    return max(1, (load + 9) // 10)


def scale_containers(load):
    """Scale containers according to the given load."""

    container_count = calculate_container_count(load)
    current_count = get_container_count()
    if container_count > current_count:
        action = "scaling up"
    elif container_count < current_count:
        action = "scaling down"
    else:
        action = "recreating"

    log_event(
        f"Autoscaling triggered by {load} requests in the last 10 seconds: "
        f"{action}, {current_count} -> {container_count} containers."
    )

    delete_all_containers()

    for index in range(1, container_count + 1):
        app_name = f"app_{index}"
        create_container(app_name)

    return container_count


def remove_all_containers():
    """Delete all running application containers."""
    delete_all_containers()


def get_container_count():
    """Return the current number of running application containers."""
    containers = containers_list()
    return len(containers)