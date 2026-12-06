from autoscaler import scale_containers


def process_requests(number_of_requests):
    """
    Receive the number of incoming requests
    and trigger container scaling.
    """

    container_count = scale_containers(number_of_requests)

    return container_count
