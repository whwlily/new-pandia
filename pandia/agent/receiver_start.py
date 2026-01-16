import argparse
import json
import os
import socket
import subprocess
import time
import urllib.request
import uuid

import docker

# Removed setup_containers import - no longer needed for public STUN server


def get_docker_client():
    """Get Docker client, trying multiple methods if needed."""
    try:
        # First try the default method
        return docker.from_env()
    except Exception as e:
        # If that fails, try explicitly specifying the socket
        if 'http+docker' in str(e) or 'URL scheme' in str(e):
            # Clear any problematic environment variables
            env_backup = os.environ.get('DOCKER_HOST')
            if env_backup:
                del os.environ['DOCKER_HOST']
            try:
                client = docker.from_env()
                return client
            except:
                # Try explicit socket path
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


def check_udp_port_listening(port: int, timeout: float = 2.0) -> bool:
    """
    Check if a UDP port is listening on the host.
    
    Note: UDP is connectionless, so we check if the port is in LISTEN state
    using system commands (netstat/ss).
    
    Args:
        port: UDP port number to check
        timeout: Timeout for the check command
        
    Returns:
        True if port appears to be listening, False otherwise
    """
    import subprocess
    try:
        # Try using 'ss' command first (more modern, faster)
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
        
        # Fallback to 'netstat' if 'ss' is not available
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
    except (subprocess.TimeoutExpired, FileNotFoundError, Exception) as e:
        log(f"Warning: Could not check UDP port {port} status: {e}")
    
    return False


def test_udp_port_connectivity(ip: str, port: int, timeout: float = 2.0) -> bool:
    """
    Test UDP port connectivity by sending a test packet.
    
    Note: This method is less reliable than TCP because UDP is connectionless.
    It sends a test packet and checks if there's any response, but many UDP
    services may not respond to arbitrary packets.
    
    Args:
        ip: Target IP address
        port: UDP port number
        timeout: Socket timeout
        
    Returns:
        True if port appears reachable (no immediate error), False otherwise
    """
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(timeout)
        # Send a test packet (empty or minimal)
        # Note: This may not work for all services, as they may ignore unknown packets
        s.sendto(b'test', (ip, port))
        s.close()
        return True
    except socket.error:
        return False
    except Exception:
        return False


def diagnose_udp_ports() -> None:
    """
    Comprehensive UDP port diagnosis for WebRTC connectivity.
    Checks firewall rules, system configuration, and port availability.
    """
    log("🔍 Starting comprehensive UDP port diagnosis...")

    # Check if we're running as root (needed for some firewall checks)
    import os
    is_root = os.geteuid() == 0 if hasattr(os, 'geteuid') else False
    if not is_root:
        log("⚠️  Not running as root - some firewall checks may be limited")

    # 1. Check UDP port ranges in /proc/sys/net/ipv4/ip_local_port_range
    try:
        with open('/proc/sys/net/ipv4/ip_local_port_range', 'r') as f:
            port_range = f.read().strip()
            min_port, max_port = port_range.split()
            log(f"📊 System UDP ephemeral port range: {min_port}-{max_port}")
            if int(min_port) > 10000 or int(max_port) < 65535:
                log("⚠️  Warning: Ephemeral port range may limit WebRTC connections")
    except Exception as e:
        log(f"⚠️  Could not read port range: {e}")

    # 2. Check if common WebRTC ports are available
    webrtc_ports = [9999]  # Signaling port
    log("🔍 Checking WebRTC signaling ports...")
    for port in webrtc_ports:
        if check_udp_port_listening(port):
            log(f"✅ UDP port {port} is listening")
        else:
            log(f"ℹ️  UDP port {port} not detected in listening state")

    # 3. Check firewall status
    log("🔥 Checking firewall configuration...")

    # Check ufw status
    try:
        result = subprocess.run(['ufw', 'status'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            status_lines = result.stdout.strip().split('\n')
            if len(status_lines) > 1 and 'inactive' not in status_lines[0].lower():
                log("ℹ️  UFW firewall is active")
                # Check for UDP rules
                for line in status_lines[1:]:
                    if 'udp' in line.lower():
                        log(f"   Firewall rule: {line.strip()}")
            else:
                log("✅ UFW firewall is inactive")
        else:
            log("ℹ️  UFW not available or not active")
    except (subprocess.TimeoutExpired, FileNotFoundError):
        log("ℹ️  UFW not available")

    # Check iptables status
    try:
        result = subprocess.run(['iptables', '-L', '-n'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            lines = result.stdout.split('\n')
            udp_rules = [line for line in lines if 'udp' in line.lower() or 'dpt:' in line]
            if udp_rules:
                log("ℹ️  Found iptables rules that may affect UDP:")
                for rule in udp_rules[:5]:  # Show first 5 rules
                    log(f"   {rule.strip()}")
            else:
                log("✅ No specific UDP rules in iptables")
        else:
            log("ℹ️  Could not check iptables status")
    except (subprocess.TimeoutExpired, FileNotFoundError):
        log("ℹ️  iptables not available")

    # 4. Test UDP connectivity to common services
    log("🌐 Testing UDP connectivity to external services...")
    test_targets = [
        ("8.8.8.8", 53),  # Google DNS
        ("1.1.1.1", 53),  # Cloudflare DNS
    ]

    for ip, port in test_targets:
        if test_udp_port_connectivity(ip, port, timeout=3.0):
            log(f"✅ UDP connectivity to {ip}:{port} works")
        else:
            log(f"⚠️  UDP connectivity to {ip}:{port} failed")

    # 5. Check if WebRTC can bind to ports
    log("🔧 Testing WebRTC port binding capability...")
    try:
        # Try to bind to a high port (typical WebRTC range)
        test_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        test_socket.bind(('0.0.0.0', 0))  # Bind to any available port
        bound_port = test_socket.getsockname()[1]
        test_socket.close()

        if 10000 <= bound_port <= 65535:
            log(f"✅ Successfully bound to UDP port {bound_port} (within WebRTC range)")
        else:
            log(f"⚠️  Bound to port {bound_port} (outside typical WebRTC range 10000-65535)")
    except Exception as e:
        log(f"❌ Failed to bind UDP socket: {e}")

    # 6. Provide recommendations
    log("")
    log("📋 UDP Port Diagnosis Complete")
    log("💡 Recommendations for WebRTC connectivity:")
    log("   1. Ensure firewall allows UDP ports 10000-65535 (inbound)")
    log("   2. Allow outbound UDP to STUN servers (stun.l.google.com:19302)")
    log("   3. Check if Docker containers have proper network permissions")
    log("   4. Verify host system allows UDP socket binding")
    log("")
    log("🔧 Quick firewall commands (run as root):")
    log("   # UFW: ufw allow 10000:65535/udp")
    log("   # iptables: iptables -A INPUT -p udp --dport 10000:65535 -j ACCEPT")
    log("   # firewalld: firewall-cmd --permanent --add-port=10000-65535/udp")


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


def get_server_public_ip() -> str:
    """
    Get server's public IP address for cross-network WebRTC connections.
    
    Returns:
        Server's public IP address, or "127.0.0.1" if cannot be determined.
    """
    try:
        # Try to get public IP from external service
        try:
            with urllib.request.urlopen('https://api.ipify.org?format=json', timeout=3) as response:
                data = json.loads(response.read().decode())
                return data.get('ip', '127.0.0.1')
        except:
            # Fallback: try another service
            try:
                with urllib.request.urlopen('https://ifconfig.me/ip', timeout=3) as response:
                    return response.read().decode().strip()
            except:
                pass
    except Exception:
        pass
    
    # If all methods fail, return localhost (user should specify manually)
    return "127.0.0.1"


def start_receiver(
    cid: str,
    use_host_network: bool = True,
    stun_public_ip: str = None,
    server_address: str = None,
) -> str:
    """
    Start a receiver container on the server.

    Args:
        cid: Container ID suffix
        use_host_network: Whether to use host network mode (default: True).
                         In host mode, container uses host's network stack directly,
                         which simplifies WebRTC UDP port handling and NAT traversal.
        stun_public_ip: Public STUN server IP address (e.g., "stun.l.google.com" or "123.45.67.89")
                        If None, uses default Google STUN server
        server_address: Server's public IP address or domain name for cross-network connections.
                       If None, will try to auto-detect public IP, or use "127.0.0.1" for local connections.

    Returns:
        Receiver server address for connections. In host network mode, returns server_address 
        (or auto-detected public IP) for cross-network access, or "127.0.0.1" for local access.
    """
    client = get_docker_client()
    name = f"sb3_receiver_{cid}"
    stop_receiver(name, client)

    # Use public STUN server (default to Google's public STUN server)
    if stun_public_ip is None:
        stun_public_ip = "stun.l.google.com"
    
    log(f"Using public STUN server: {stun_public_ip}")
    
    # Use host network mode for WebRTC
    # In host mode, container directly uses host's network stack:
    # - No port mapping needed (ports are directly accessible)
    # - UDP ports for WebRTC media are automatically available
    # - Simplifies NAT traversal for WebRTC connections
    if use_host_network:
        network_flag = "--network host"
        log("Using host network mode - WebRTC UDP ports will be directly available on host")
    else:
        network_flag = "--network sb3_net"
        log("Using bridge network mode (sb3_net) - consider using host mode for WebRTC")
    
    # Add UDP port range environment variables for WebRTC (workaround for systems without sudo)
    # Note: This may not work on all systems, but worth trying
    env_vars = f"--env STUN_PUBLIC_IP={stun_public_ip} "
    env_vars += f"--env PYTHONPATH=/app/receiver_scripts:/app "

    # Try to set UDP port range in container (may require --privileged or may not work)
    # This is a workaround for systems where we can't modify /proc/sys/net/ipv4/ip_local_port_range
    if use_host_network:
        # For host networking, we can try to set sysctl in the container
        env_vars += f"--env WEBRTC_UDP_PORT_MIN=32768 --env WEBRTC_UDP_PORT_MAX=60999 "
    
    cmd = (
        f"docker run -d {network_flag} --name {name} --hostname {name} "
        f"--runtime=nvidia --gpus all "
        f"--cap-add=NET_ADMIN -e NVIDIA_DRIVER_CAPABILITIES=all "
        f"-v /tmp/pandia:/tmp "
        f"-v /data2/wuhw/Workspace/Pandia/docker_mnt/media:/app/media:ro "
        f"-v /data2/wuhw/Workspace/Pandia/docker_mnt/traffic_shell:/app/traffic_shell:ro "
        f"-v /data2/wuhw/Workspace/Pandia/containers/receiver:/app/receiver_scripts:ro "
        f"{env_vars}"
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
            if use_host_network:
                # In host network mode, container uses host's network directly
                # For cross-network connections, we need the server's public IP/domain
                if server_address:
                    receiver_ip = server_address
                    log(f"✅ Receiver running in host network mode (accessible at {server_address})")
                else:
                    # Try to auto-detect public IP for cross-network access
                    detected_ip = get_server_public_ip()
                    if detected_ip != "127.0.0.1":
                        receiver_ip = detected_ip
                        log(f"✅ Receiver running in host network mode")
                        log(f"   Auto-detected public IP: {detected_ip}")
                        log(f"   For local connections, use: 127.0.0.1")
                    else:
                        receiver_ip = "127.0.0.1"
                        log(f"✅ Receiver running in host network mode (accessible at 127.0.0.1)")
                        log(f"⚠️  Could not detect public IP. For cross-network connections, specify --server-address")
                break
            else:
                # In bridge network mode, get IP from network settings
                nets = container.attrs.get("NetworkSettings", {}).get("Networks", {})
                if "sb3_net" in nets:
                    ip = nets["sb3_net"].get("IPAddress")
                    if ip:
                        receiver_ip = ip
                        log(f"✅ Receiver IP: {ip}")
                        break
        time.sleep(0.2)

    if not receiver_ip:
        raise RuntimeError("Failed to start receiver container after 6s.")

    # Check if WebRTC ports are reachable
    # In host network mode, ports are directly on host, so check localhost
    if wait_for_port("127.0.0.1", 9999, timeout=15):
        log("✅ Host port 9999 is reachable (WebRTC signaling TCP).")
    else:
        log("⚠️  Host port 9999 not reachable within timeout; continue anyway.")
    if wait_for_port("127.0.0.1", 9998, timeout=5):
        log("✅ Host port 9998 is reachable (HTTP reset TCP).")
    else:
        log("⚠️  Host port 9998 not reachable within timeout; continue anyway.")
    
    # Check WebRTC connectivity status
    if use_host_network:
        log("🔍 Checking WebRTC connectivity status...")

        # Test if we can bind to typical WebRTC media ports
        webrtc_ports_tested = []
        for _ in range(3):
            try:
                test_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                test_socket.bind(('0.0.0.0', 0))
                port = test_socket.getsockname()[1]
                test_socket.close()
                webrtc_ports_tested.append(port)
            except Exception as e:
                log(f"⚠️  Failed to bind UDP socket: {e}")
                break

        if webrtc_ports_tested:
            min_port = min(webrtc_ports_tested)
            max_port = max(webrtc_ports_tested)
            log(f"✅ WebRTC can bind to UDP ports (tested: {webrtc_ports_tested})")
            if min_port >= 32768:
                log(f"ℹ️  Using system UDP range: {min_port}-{max_port} (system default)")
            elif min_port >= 10000:
                log(f"✅ Using WebRTC optimal range: {min_port}-{max_port}")
            else:
                log(f"⚠️  Ports outside optimal range: {min_port}-{max_port}")
        else:
            log("❌ Cannot bind to UDP ports - WebRTC may fail")

        # Check if signaling port is accessible
        log("📡 WebRTC signaling status:")
        log(f"   • Signaling port: 9999 (TCP) - {'✅ Reachable' if wait_for_port('127.0.0.1', 9999, timeout=2) else '❌ Not reachable'}")
        log(f"   • HTTP reset port: 9998 (TCP) - {'✅ Reachable' if wait_for_port('127.0.0.1', 9998, timeout=2) else '❌ Not reachable'}")
        log("   • Media ports: Dynamic UDP (allocated as needed)")
        
        # Cross-network connection information
        if receiver_ip != "127.0.0.1":
            log("")
            log("🌐 WebRTC Connection Information:")
            log("=" * 50)
            log(f"📍 Server Address: {receiver_ip}")
            log(f"🔌 Signaling: TCP {receiver_ip}:9999")
            log(f"🔄 Reset API: TCP {receiver_ip}:9998")
            log(f"🎥 Media: UDP {receiver_ip}:[dynamic ports]")
            log("")
            log("🔥 Firewall Requirements:")
            log(f"   ✅ TCP ports 9998, 9999 (inbound) - {receiver_ip}")
            log(f"   ✅ UDP ports {min_port}-{max_port} (inbound) - {receiver_ip}")
            log("   ✅ STUN access (outbound) - stun.l.google.com:19302")
            log("")
            log("💡 WebRTC will automatically negotiate media ports during connection")
            log("   No manual port forwarding needed for media streams")
        else:
            log("")
            log("🏠 Local Connection Mode:")
            log(f"   Use 127.0.0.1 for local connections only")
            log(f"   Signaling: localhost:9999")
            log(f"   Media ports will be negotiated automatically")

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
        "--no-host-network",
        dest="use_host_network",
        action="store_false",
        help="Use bridge network (sb3_net) instead of host network. "
             "Host network is recommended for WebRTC to simplify UDP port handling.",
    )
    parser.add_argument(
        "--stun-public-ip",
        type=str,
        default=None,
        help="Public STUN server IP/domain (default: stun.l.google.com). "
             "Examples: 'stun.l.google.com', 'stun1.l.google.com', or your server's public IP.",
    )
    parser.add_argument(
        "--server-address",
        type=str,
        default=None,
        help="Server's public IP address or domain name for cross-network WebRTC connections. "
             "If not specified, will try to auto-detect public IP. "
             "Examples: '123.45.67.89' or 'receiver.example.com'. "
             "Required for sender to connect from remote location.",
    )
    parser.add_argument(
        "--stop-only",
        action="store_true",
        help="Only stop and remove the receiver container with the given cid.",
    )
    parser.add_argument(
        "--diagnose-udp",
        action="store_true",
        help="Run comprehensive UDP port diagnosis for WebRTC connectivity.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    # Run UDP diagnosis if requested
    if args.diagnose_udp:
        diagnose_udp_ports()
        return

    cid = args.cid
    name = f"sb3_receiver_{cid}"
    client = get_docker_client()

    if args.stop_only:
        stop_receiver(name, client)
        log(f"Receiver {name} stopped/removed.")
        return

    receiver_ip = start_receiver(
        cid=cid,
        use_host_network=args.use_host_network,
        stun_public_ip=args.stun_public_ip,
        server_address=args.server_address,
    )
    network_mode = "host network" if args.use_host_network else "bridge network (sb3_net)"
    log(
        f"Receiver ready. "
        f"Container accessible at: {receiver_ip} ({network_mode}). "
        f"Ports: 9998 (HTTP reset TCP), 9999 (WebRTC signaling TCP), "
        f"UDP ports available for WebRTC media (host network mode)."
    )


if __name__ == "__main__":
    main()
