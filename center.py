
import atexit

import streamlit as st
import streamlit.components.v1 as components

from containercmds.container import (
    build_app_image,
    containers_list,
    create_container,
    remove_app_image,
)
from autoscaler import remove_all_containers, get_container_count
from loadbalancer import get_request_count


st.set_page_config(page_title="Container Manager", layout="centered")


@st.cache_resource
def _initialize_app_image():
    image = build_app_image()
    atexit.register(remove_app_image)
    return image


_initialize_app_image()

st.title("Container Manager")

if "app_container_count" not in st.session_state:
    st.session_state.app_container_count = 0


# Delete all containers
if st.button("Delete all containers", type="secondary"):
    try:
        remove_all_containers()

        st.session_state.app_container_count = 0

        st.success("All containers deleted.")

    except Exception as exc:
        st.error(f"Could not delete containers: {exc}")


if st.button("Rebuild image and restart containers", type="primary"):
    try:
        container_count = max(get_container_count(), 1)
        build_app_image()
        remove_all_containers()

        for index in range(1, container_count + 1):
            create_container(f"app_{index}")

        st.session_state.app_container_count = container_count
        st.success(f"Image rebuilt and {container_count} container(s) restarted.")
    except Exception as exc:
        st.error(f"Could not rebuild the image and restart containers: {exc}")


# App preview
st.subheader("App preview")

containers = containers_list()

preview_port = 3000

if preview_port:
    preview_url = f"http://localhost:{preview_port}"

    components.html(
        f"""
        <style>
          button {{
            font-size: 12px;
            padding: 4px 8px;
            margin-bottom: 6px;
            cursor: pointer;
          }}
          iframe {{
            width: 100%;
            height: 400px;
            border: 0;
          }}
        </style>

        <button id="refresh-preview">Refresh</button>
        <iframe id="app-preview" src="{preview_url}"></iframe>

        <script>
          const preview = document.getElementById("app-preview");

          document.getElementById("refresh-preview").addEventListener("click", () => {{
            const url = new URL("{preview_url}");
            url.searchParams.set("_refresh", Date.now());
            preview.src = url.toString();
          }});
        </script>
        """,
        height=430,
        scrolling=True,
    )
else:
    st.info("Start a container to preview the app.")


# Container information
st.subheader("Containers")
st.json(containers)
