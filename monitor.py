import json
import os
from datetime import datetime
from urllib.request import urlopen

import pandas as pd
import streamlit as st
import docker
import re
from datetime import datetime

from autoscaler import get_container_count
from containercmds.container import containers_health
from utilities.systemlogs import get_recent_events

MAX_POINTS = 120  # Keep the most recent minute of samples.
REQUEST_COUNT_URL = (
	os.getenv("LOADBALANCER_API_URL", "http://localhost:3000").rstrip("/")
	+ "/request-count"
)


def get_live_request_count():
	with urlopen(REQUEST_COUNT_URL, timeout=2) as response:
		payload = json.load(response)

	request_count = payload["request_count"]
	if isinstance(request_count, bool) or not isinstance(request_count, int):
		raise ValueError("The request-count endpoint returned a non-integer count")

	return request_count


def _health_display(health):
	return {
		"healthy": ("🟢", "Healthy"),
		"unhealthy": ("🔴", "Unhealthy"),
		"starting": ("🟡", "Starting"),
		"none": ("⚪", "No health check"),
		"unknown": ("⚪", "Unknown"),
	}.get(health, ("⚪", health.replace("_", " ").title()))


def _state_display(status):
	return {
		"running": ("🟢", "Running"),
		"restarting": ("🟡", "Restarting"),
		"created": ("🟡", "Created"),
		"paused": ("🟡", "Paused"),
		"exited": ("🔴", "Exited"),
		"dead": ("🔴", "Dead"),
	}.get(status, ("⚪", status.replace("_", " ").title()))


@st.fragment(run_every=0.5)
def render_monitor():
	if "monitor_history" not in st.session_state:
		st.session_state.monitor_history = []

	try:
		request_count = get_live_request_count()
	except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
		st.error(f"Could not read the live request count: {exc}")
		return

	container_count = get_container_count()
	st.session_state.monitor_history.append(
		{
			"Time": datetime.now(),
			"Requests": request_count,
			"Containers": container_count,
		}
	)
	st.session_state.monitor_history = st.session_state.monitor_history[-MAX_POINTS:]

	metrics = st.columns(2)
	metrics[0].metric("Requests in the current 10-second window", request_count)
	metrics[1].metric("Running containers", container_count)

	history = pd.DataFrame(st.session_state.monitor_history).set_index("Time")
	charts = st.columns(2)
	with charts[0]:
		st.subheader("Requests over time")
		st.line_chart(history["Requests"])
	with charts[1]:
		st.subheader("Running containers over time")
		st.line_chart(history["Containers"])


@st.fragment(run_every=2)
def render_healthboard():
	st.subheader("Container health")

	try:
		containers = containers_health()
	except docker.errors.DockerException as exc:
		st.error(f"Could not retrieve container health: {exc}")
		return

	if not containers:
		st.info("No containers found.")
		return

	healthy_count = sum(container["health"] == "healthy" for container in containers)
	unhealthy_count = sum(container["health"] == "unhealthy" for container in containers)
	running_count = sum(container["status"] == "running" for container in containers)

	summary = st.columns(4)
	summary[0].metric("Total", len(containers))
	summary[1].metric("Running", running_count)
	summary[2].metric("Healthy", healthy_count)
	summary[3].metric("Unhealthy", unhealthy_count)

	cards = st.columns(3)
	for index, container in enumerate(containers):
		health_icon, health_label = _health_display(container["health"])
		state_icon, state_label = _state_display(container["status"])

		with cards[index % len(cards)].container(border=True):
			st.markdown(f"**{container['name']}**")
			st.markdown(f"{health_icon} **{health_label}**")
			st.caption(f"{state_icon} {state_label} · ID `{container['id'][:12]}`")


def format_log_time(ts_str: str) -> str:
    """Turns '2026-12-06 17:25:19' into '17:25:19 · Dec 06' for easier scanning."""
    try:
        dt = datetime.strptime(ts_str.strip(), "%Y-%m-%d %H:%M:%S")
        return dt.strftime("%H:%M:%S · %b %d")
    except ValueError:
        return ts_str.strip()

def highlight_ids(text: str) -> str:
    """Wraps container names and hex IDs in backticks so they stand out."""
    text = re.sub(r"\b([a-zA-Z0-9_-]+_\d+)\b", r"`\1`", text)
    text = re.sub(r"\b([0-9a-f]{12})\b", r"`\1`", text)
    return text

@st.fragment(run_every=1)
def render_system_logs():
    try:
        events = get_recent_events()
    except OSError as exc:
        st.error(f"Could not read system logs: {exc}")
        return

    if not events:
        st.info("No system events yet.")
        return

    for event in reversed(events):
        # 1. Parse timestamp, level, and message cleanly
        if isinstance(event, dict):
            timestamp = str(event.get("timestamp", ""))
            level = str(event.get("level", "INFO")).upper()
            message = str(event.get("message", ""))
        else:
            parts = str(event).split(" | ", 2)
            if len(parts) == 3:
                timestamp, level, message = parts[0], parts[1].strip().upper(), parts[2]
            else:
                timestamp, level, message = "", "INFO", str(event)

        # 2. Style badge & time
        badge = ":orange-badge[WARNING]" if "WARN" in level else ":blue-badge[INFO]"
        time_display = format_log_time(timestamp) if timestamp else ""
        formatted_msg = highlight_ids(message)

        # 3. Render compact log row
        with st.container(border=True):
            col_meta, col_msg = st.columns([1.4, 4], vertical_alignment="center")
            with col_meta:
                st.markdown(f"{badge}  \n:gray[{time_display}]")
            with col_msg:
                st.markdown(formatted_msg)

st.markdown(
	"""
	<style>
	[data-testid="stMainBlockContainer"] {
		max-width: none;
		width: 100%;
		padding-left: 50px;
		padding-right: 50px;
	}
	</style>
	""",
	unsafe_allow_html=True,
)

left, right = st.columns([0.7, 0.3], gap="small")

with left:
	render_monitor()
	render_healthboard()

with right:
	with st.container(height=800):
		st.write("System logs")
		render_system_logs()

