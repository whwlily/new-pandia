import argparse
import os
import socket
import time
import uuid

import docker

from pandia.agent.env_container import setup_containers


TS = time.time()


def log(msg: str) -> None:
    print(f"[{time.time() - TS:.02f}] {msg}", flush=True)


def wait_for_port(ip: str, port: int, timeout: float = 10.0, interval: float = 0.5) -> bool:
    """Poll a TCP port until it is reachable or timeout happens."""
    start = time.time()
    while time.time() - start < timeout:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(interval)
            if s.connect_ex((ip, port)) == 0:
                s.close()
                return True
            s.close()
        except Exception:
            pass
        time.sleep(interval)
    return False


def stop_receiver(name: str, client: docker.DockerClient) -> None:
    """Stop and remove an existing receiver container if present."""
    try:
        c = client.containers.get(name)
    except docker.errors.NotFound:
        return
    log(f"Stopping existing receiver container: {name}")
    try:
        c.stop(timeout=5)
    except Exception as e:
        log(f"Warning: failed to stop {name}: {e}")
    try:
        c.remove(force=True)
    except Exception as e:
        log(f"Warning: failed to remove {name}: {e}")


def start_receiver(
    cid: str,
    map_ports: bool = True,
    network_name: str = "sb3_net",
    stun_name: str = "sb3_stun",
) -> str:
    """
    Start a receiver container on the server.

    Returns the receiver container IP (within docker network).
    """
    client = docker.from_env()
    name = f"sb3_receiver_{cid}"
    stop_receiver(name, client)

    # Ensure docker network & STUN container exist (reuses existing logic).
    setup_containers()

    port_flags = "-p 9998:9998 -p 9999:9999" if map_ports else ""
    cmd = (
        f"docker run -d --network {network_name} --name {name} --hostname {name} "
        f"--runtime=nvidia --gpus all "
        f"--cap-add=NET_ADMIN -e NVIDIA_DRIVER_CAPABILITIES=all "
        f"-v /tmp/pandia:/tmp "
        f"-v /data2/wuhw/Workspace/Pandia/docker_mnt/media:/app/media:ro "
        f"-v /data2/wuhw/Workspace/Pandia/docker_mnt/traffic_shell:/app/traffic_shell:ro "
        f"-v /data2/wuhw/Workspace/Pandia/containers/receiver:/app/receiver_scripts:ro "
        f"--env STUN_NAME={stun_name} "
        f"--env PYTHONPATH=/app/receiver_scripts:/app "
        f"{port_flags} "
        f"johnson163/pandia_receiver python3 -u /app/receiver_scripts/controller.py"
    )
    log(f"Launching receiver: {cmd}")
    os.system(cmd)

    # Wait until container is running and has IP.
    container = client.containers.get(name)  # type: ignore
    receiver_ip = ""
    for i in range(30):
        container.reload()
        if container.status == "exited":
            exit_code = container.attrs["State"]["ExitCode"]
            logs = container.logs(tail=50).decode("utf-8", errors="ignore")
            raise RuntimeError(
                f"Receiver container exited (code={exit_code}). "
                f"Last logs:\n{'='*40}\n{logs}\n{'='*40}"
            )
        nets = container.attrs.get("NetworkSettings", {}).get("Networks", {})
        if container.status == "running" and network_name in nets:
            ip = nets[network_name].get("IPAddress")
            if ip:
                receiver_ip = ip
                log(f"✅ Receiver IP: {ip}")
                break
        time.sleep(0.2)

    if not receiver_ip:
        raise RuntimeError("Failed to obtain receiver IP after 6s.")

    # Optionally check exposed ports from host side when mapped.
    if map_ports:
        if wait_for_port("127.0.0.1", 9999, timeout=15):
            log("✅ Host port 9999 is reachable (WebRTC listen).")
        else:
            log("⚠️  Host port 9999 not reachable within timeout; continue anyway.")
        if wait_for_port("127.0.0.1", 9998, timeout=5):
            log("✅ Host port 9998 is reachable (HTTP reset).")
        else:
            log("⚠️  Host port 9998 not reachable within timeout; continue anyway.")

    return receiver_ip


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Start a receiver container on server (standalone).",
    )
    parser.add_argument(
        "--cid",
        type=str,
        default=str(uuid.uuid4())[:8],
        help="CID suffix for container name (default: random 8 chars).",
    )
    parser.add_argument(
        "--no-port-map",
        dest="map_ports",
        action="store_false",
        help="Do not expose 9998/9999 to host.",
    )
    parser.add_argument(
        "--network",
        type=str,
        default="sb3_net",
        help="Docker network name (default: sb3_net).",
    )
    parser.add_argument(
        "--stun-name",
        type=str,
        default="sb3_stun",
        help="STUN container name (default: sb3_stun).",
    )
    parser.add_argument(
        "--stop-only",
        action="store_true",
        help="Only stop and remove the receiver container with the given cid.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    cid = args.cid
    name = f"sb3_receiver_{cid}"
    client = docker.from_env()

    if args.stop_only:
        stop_receiver(name, client)
        log(f"Receiver {name} stopped/removed.")
        return

    receiver_ip = start_receiver(
        cid=cid,
        map_ports=args.map_ports,
        network_name=args.network,
        stun_name=args.stun_name,
    )
    log(
        f"Receiver ready. "
        f"Container IP (docker network): {receiver_ip}. "
        f"Host ports: 9998 (HTTP reset), 9999 (WebRTC)."
    )


if __name__ == "__main__":
    main()

