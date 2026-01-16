import argparse
import os
import time
import uuid

import docker

from pandia.agent.env_container import setup_containers


TS = time.time()


def log(msg: str) -> None:
    print(f"[{time.time() - TS:.02f}] {msg}", flush=True)


def stop_sender(name: str, client: docker.DockerClient) -> None:
    """Stop and remove an existing sender container if present."""
    try:
        c = client.containers.get(name)
    except docker.errors.NotFound:
        return
    log(f"Stopping existing sender container: {name}")
    try:
        c.stop(timeout=5)
    except Exception as e:
        log(f"Warning: failed to stop {name}: {e}")
    try:
        c.remove(force=True)
    except Exception as e:
        log(f"Warning: failed to remove {name}: {e}")


def start_sender(
    cid: str,
    receiver_ip: str,
    host_obs_socket: str,
    host_ctrl_socket: str,
    network_name: str = "sb3_net",
    env_overrides: dict | None = None,
) -> None:
    """
    Start a sender container on the server or local host.
    """
    client = docker.from_env()
    name = f"sb3_sender_{cid}"
    stop_sender(name, client)

    # Ensure docker network & STUN container exist (reuses existing logic).
    setup_containers()

    # Ensure socket directories exist on host.
    for p in (host_obs_socket, host_ctrl_socket):
        d = os.path.dirname(p)
        if d:
            os.makedirs(d, exist_ok=True)

    # Container-visible socket paths (because /tmp/pandia is mounted to /tmp).
    cont_obs_socket = "/tmp" + host_obs_socket.replace("/tmp/pandia", "")
    cont_ctrl_socket = "/tmp" + host_ctrl_socket.replace("/tmp/pandia", "")

    env = {
        "RECEIVER_IP": receiver_ip,
        "OBS_SOCKET_PATH": cont_obs_socket,
        "CTRL_SOCKET_PATH": cont_ctrl_socket,
        "PRINT_STEP": "True",
        "SENDER_LOG": "/tmp/sender.log",
        "BANDWIDTH": "1000-3000",
        "PYTHONPATH": "/app/sender_scripts:/app",
    }
    if env_overrides:
        env.update(env_overrides)

    cmd = (
        f"docker run -d --network {network_name} --name {name} --hostname {name} "
        f"--runtime=nvidia --gpus all "
        f"--cap-add=NET_ADMIN --env NVIDIA_DRIVER_CAPABILITIES=all "
        f"-v /tmp/pandia:/tmp "
        f"-v /data2/wuhw/Workspace/Pandia/docker_mnt/media:/app/media:ro "
        f"-v /data2/wuhw/Workspace/Pandia/docker_mnt/traffic_shell:/app/traffic_shell:ro "
        f"-v /data2/wuhw/Workspace/Pandia/containers/sender:/app/sender_scripts:ro "
    )
    # Add env flags.
    env_flags = " ".join([f"--env {k}={v}" for k, v in env.items()])
    cmd = f"{cmd}{env_flags} johnson163/pandia_sender python -um sb3_client_emulator"

    log(f"Launching sender: {cmd}")
    os.system(cmd)

    # Wait and check container status.
    time.sleep(2)
    container = client.containers.get(name)  # type: ignore
    container.reload()
    if container.status == "exited":
        exit_code = container.attrs["State"]["ExitCode"]
        logs = container.logs(tail=80).decode("utf-8", errors="ignore")
        raise RuntimeError(
            f"Sender container exited (code={exit_code}). "
            f"Last logs:\n{'='*40}\n{logs}\n{'='*40}"
        )
    log("✅ Sender container is running.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Start a sender container (standalone).",
    )
    parser.add_argument(
        "--cid",
        type=str,
        default=str(uuid.uuid4())[:8],
        help="CID suffix for container name (default: random 8 chars).",
    )
    parser.add_argument(
        "--receiver-ip",
        type=str,
        required=True,
        help="Receiver host/IP (e.g., server public IP or tunneled localhost).",
    )
    parser.add_argument(
        "--obs-socket",
        type=str,
        default=None,
        help="Host path for obs socket (default: /tmp/pandia/sockets/<cid>).",
    )
    parser.add_argument(
        "--ctrl-socket",
        type=str,
        default=None,
        help="Host path for ctrl socket (default: /tmp/pandia/sockets/<cid>_ctrl).",
    )
    parser.add_argument(
        "--network",
        type=str,
        default="sb3_net",
        help="Docker network name (default: sb3_net).",
    )
    parser.add_argument(
        "--stop-only",
        action="store_true",
        help="Only stop and remove the sender container with the given cid.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    cid = args.cid
    name = f"sb3_sender_{cid}"
    host_obs_socket = args.obs_socket or f"/tmp/pandia/sockets/{cid}"
    host_ctrl_socket = args.ctrl_socket or f"/tmp/pandia/sockets/{cid}_ctrl"

    client = docker.from_env()

    if args.stop_only:
        stop_sender(name, client)
        log(f"Sender {name} stopped/removed.")
        return

    start_sender(
        cid=cid,
        receiver_ip=args.receiver_ip,
        host_obs_socket=host_obs_socket,
        host_ctrl_socket=host_ctrl_socket,
        network_name=args.network,
    )
    log(
        f"Sender ready. "
        f"Receiver IP: {args.receiver_ip}. "
        f"Obs socket (host): {host_obs_socket}. "
        f"Ctrl socket (host): {host_ctrl_socket}."
    )


if __name__ == "__main__":
    main()

