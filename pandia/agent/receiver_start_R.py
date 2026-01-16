#!/usr/bin/env python3
"""
Receiver启动脚本 - 局域网测试版本 (R = Local Network)

专门用于同一局域网内的WebRTC测试，简化了跨网络相关功能。
适用于：本地测试、局域网内数据传输测试
"""

import argparse
import os
import socket
import subprocess
import time
import uuid
from typing import Optional

import docker


def get_docker_client():
    """Get Docker client, trying multiple methods if needed."""
    try:
        return docker.from_env()
    except Exception as e:
        if 'http+docker' in str(e) or 'URL scheme' in str(e):
            env_backup = os.environ.get('DOCKER_HOST')
            if env_backup:
                del os.environ['DOCKER_HOST']
            try:
                client = docker.from_env()
                return client
            except:
                try:
                    return docker.DockerClient(base_url='unix://var/run/docker.sock')
                except:
                    return docker.DockerClient(base_url='unix:///var/run/docker.sock')
        raise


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


def get_local_ip() -> str:
    """
    Get the local network IP address (for LAN connections).
    
    Returns:
        Local network IP address, or "127.0.0.1" if cannot be determined.
    """
    try:
        # Method 1: Connect to a remote address to determine local IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            # Connect to a non-routable address (doesn't actually send data)
            s.connect(('8.8.8.8', 80))
            local_ip = s.getsockname()[0]
            s.close()
            return local_ip
        except Exception:
            s.close()
    except Exception:
        pass
    
    # Method 2: Try to find a non-loopback interface
    try:
        import netifaces
        for interface in netifaces.interfaces():
            addrs = netifaces.ifaddresses(interface)
            if netifaces.AF_INET in addrs:
                for addr in addrs[netifaces.AF_INET]:
                    ip = addr.get('addr')
                    if ip and not ip.startswith('127.'):
                        return ip
    except ImportError:
        pass
    except Exception:
        pass
    
    # Method 3: Parse ip addr output
    try:
        result = subprocess.run(
            ['ip', 'addr', 'show'],
            capture_output=True,
            text=True,
            timeout=2.0
        )
        if result.returncode == 0:
            for line in result.stdout.split('\n'):
                if 'inet ' in line and '127.0.0.1' not in line:
                    # Extract IP from line like "    inet 192.168.0.20/24 ..."
                    parts = line.strip().split()
                    for part in parts:
                        if part.startswith('inet'):
                            continue
                        if '/' in part:
                            ip = part.split('/')[0]
                            if not ip.startswith('127.'):
                                return ip
    except Exception:
        pass
    
    return "127.0.0.1"


def check_udp_port_listening(port: int, timeout: float = 2.0) -> bool:
    """Check if a UDP port is listening on the host."""
    try:
        result = subprocess.run(
            ['ss', '-uln'],
            capture_output=True,
            text=True,
            timeout=timeout
        )
        if result.returncode == 0:
            for line in result.stdout.split('\n'):
                if f':{port}' in line or f' {port} ' in line:
                    return True
        
        result = subprocess.run(
            ['netstat', '-uln'],
            capture_output=True,
            text=True,
            timeout=timeout
        )
        if result.returncode == 0:
            for line in result.stdout.split('\n'):
                if f':{port}' in line or f' {port} ' in line:
                    return True
    except Exception:
        pass
    
    return False


def stop_receiver(name: str, client: docker.DockerClient) -> None:
    """Stop and remove an existing receiver container if present."""
    try:
        c = client.containers.get(name)
    except Exception as e:
        # 处理容器不存在的情况（兼容不同Docker库版本）
        if "not found" in str(e).lower() or "no such container" in str(e).lower():
        return
        # 如果是其他异常，重新抛出
        raise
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
    local_ip: Optional[str] = None,
    stun_public_ip: Optional[str] = None,
) -> str:
    """
    Start a receiver container for local network testing.

    Args:
        cid: Container ID suffix
        local_ip: Local network IP address. If None, will auto-detect.
        stun_public_ip: STUN server IP (default: stun.l.google.com)

    Returns:
        Local network IP address for connections.
    """
    client = get_docker_client()
    name = f"sb3_receiver_{cid}"
    stop_receiver(name, client)

    # Use public STUN server (default to Google's public STUN server)
    if stun_public_ip is None:
        stun_public_ip = "stun.l.google.com"
    
    log(f"Using STUN server: {stun_public_ip}")
    
    # Get local IP address
    if local_ip is None:
        local_ip = get_local_ip()
    
    log(f"📍 Local network IP: {local_ip}")
    log("🌐 LAN Mode: Optimized for local network testing")
    
    # Use host network mode for WebRTC
    network_flag = "--network host"
    
    cmd = (
        f"docker run -d {network_flag} --name {name} --hostname {name} "
        f"--runtime=nvidia --gpus all "
        f"--cap-add=NET_ADMIN -e NVIDIA_DRIVER_CAPABILITIES=all "
        f"-v /tmp/pandia:/tmp "
        f"-v /data2/wuhw/Workspace/Pandia/docker_mnt/media:/app/media:ro "
        f"-v /data2/wuhw/Workspace/Pandia/docker_mnt/traffic_shell:/app/traffic_shell:ro "
        f"-v /data2/wuhw/Workspace/Pandia/containers/receiver:/app/receiver_scripts:ro "
        f"--env STUN_PUBLIC_IP={stun_public_ip} "
        f"--env PYTHONPATH=/app/receiver_scripts:/app "
        f"johnson163/pandia_receiver python3 -u /app/receiver_scripts/controller.py"
    )
    log(f"Launching receiver: {cmd}")
    os.system(cmd)

    # Wait until container is running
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
        if container.status == "running":
            receiver_ip = local_ip
            log(f"✅ Receiver running in host network mode")
            log(f"   Accessible at: {receiver_ip}")
            break
        time.sleep(0.2)

    if not receiver_ip:
        raise RuntimeError("Failed to start receiver container after 6s.")

    # Check if WebRTC ports are reachable
    log("🔍 Checking WebRTC ports...")
    if wait_for_port("127.0.0.1", 9999, timeout=15):
        log("✅ Port 9999 is reachable (WebRTC signaling TCP).")
    else:
        log("⚠️  Port 9999 not reachable within timeout; continue anyway.")
    
    if wait_for_port("127.0.0.1", 9998, timeout=5):
        log("✅ Port 9998 is reachable (HTTP reset TCP).")
    else:
        log("⚠️  Port 9998 not reachable within timeout; continue anyway.")
    
    # Check UDP ports
    if check_udp_port_listening(9999):
        log("✅ UDP port 9999 appears to be listening.")
    else:
        log("ℹ️  UDP port 9999 not detected (may use dynamic ports).")
    
    # LAN-specific connection information
    log("")
    log("=" * 60)
    log("🌐 Local Network (LAN) Connection Information")
    log("=" * 60)
    log(f"📍 Receiver IP Address: {receiver_ip}")
    log(f"🔌 WebRTC Signaling: {receiver_ip}:9999 (TCP)")
    log(f"🔄 HTTP Reset API: {receiver_ip}:9998 (TCP)")
    log(f"🎥 Media Transport: {receiver_ip}:[dynamic UDP ports]")
    log("")
    log("💡 For Sender Configuration:")
    log(f"   RECEIVER_IP = \"{receiver_ip}\"")
    log(f"   RECEIVER_PORT = 9999")
    log("")
    log("✅ Ready for local network testing!")
    log("=" * 60)

    return receiver_ip


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Start a receiver container for local network (LAN) testing.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Auto-detect local IP
  python receiver_start_R.py --cid test123

  # Specify local IP manually
  python receiver_start_R.py --cid test123 --local-ip 192.168.0.20

  # Use custom STUN server
  python receiver_start_R.py --cid test123 --stun-server stun1.l.google.com
        """
    )
    parser.add_argument(
        "--cid",
        type=str,
        default=str(uuid.uuid4())[:8],
        help="CID suffix for container name (default: random 8 chars).",
    )
    parser.add_argument(
        "--local-ip",
        type=str,
        default=None,
        help="Local network IP address. If not specified, will auto-detect.",
    )
    parser.add_argument(
        "--stun-server",
        type=str,
        default=None,
        dest="stun_public_ip",
        help="STUN server IP/domain (default: stun.l.google.com).",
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
    client = get_docker_client()

    if args.stop_only:
        stop_receiver(name, client)
        log(f"Receiver {name} stopped/removed.")
        return

    receiver_ip = start_receiver(
        cid=cid,
        local_ip=args.local_ip,
        stun_public_ip=args.stun_public_ip,
    )
    
    log("")
    log("📋 Summary:")
    log(f"   Container: {name}")
    log(f"   Receiver IP: {receiver_ip}")
    log(f"   Network Mode: Host (LAN optimized)")
    log(f"   Ports: 9998 (HTTP reset), 9999 (WebRTC signaling), UDP (dynamic)")
    log("")
    log("✅ Receiver is ready for local network testing!")


if __name__ == "__main__":
    main()

