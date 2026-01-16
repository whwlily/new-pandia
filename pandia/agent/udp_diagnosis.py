#!/usr/bin/env python3
"""
UDP Port Diagnosis Tool for Pandia WebRTC Connectivity

This script provides comprehensive diagnosis of UDP port configuration
for WebRTC media transport in Pandia receiver setup.

Usage:
    python udp_diagnosis.py
    sudo python udp_diagnosis.py  # For full firewall checks
"""

import socket
import subprocess
import time
import sys

TS = time.time()

def log(msg: str) -> None:
    print(f"[{time.time() - TS:.02f}] {msg}", flush=True)


def check_udp_port_listening(port: int, timeout: float = 2.0) -> bool:
    """Check if a UDP port is listening on the host."""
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
    """Test UDP port connectivity by sending a test packet."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(timeout)
        s.sendto(b'test', (ip, port))
        s.close()
        return True
    except socket.error:
        return False
    except Exception:
        return False


def diagnose_udp_ports() -> None:
    """Comprehensive UDP port diagnosis for WebRTC connectivity."""
    log("🔍 Starting comprehensive UDP port diagnosis for Pandia WebRTC...")

    # Check if we're running as root (needed for some firewall checks)
    import os
    is_root = os.geteuid() == 0 if hasattr(os, 'geteuid') else False
    if not is_root:
        log("⚠️  Not running as root - some firewall checks may be limited")
        log("   For full diagnosis, run: sudo python udp_diagnosis.py")
    else:
        log("✅ Running as root - full firewall checks enabled")

    # 1. Check UDP port ranges in /proc/sys/net/ipv4/ip_local_port_range
    try:
        with open('/proc/sys/net/ipv4/ip_local_port_range', 'r') as f:
            port_range = f.read().strip()
            min_port, max_port = port_range.split()
            log(f"📊 System UDP ephemeral port range: {min_port}-{max_port}")
            if int(min_port) > 10000 or int(max_port) < 65535:
                log("⚠️  Warning: Ephemeral port range may limit WebRTC connections")
                log("   WebRTC typically needs ports 10000-65535")
            else:
                log("✅ Ephemeral port range is suitable for WebRTC")
    except Exception as e:
        log(f"⚠️  Could not read port range: {e}")

    # 2. Check if common WebRTC ports are available
    webrtc_ports = [9999]  # Signaling port
    log("🔍 Checking WebRTC signaling ports...")
    for port in webrtc_ports:
        if check_udp_port_listening(port):
            log(f"✅ UDP port {port} is listening (WebRTC signaling)")
        else:
            log(f"ℹ️  UDP port {port} not detected in listening state (may use dynamic ports)")

    # 3. Check firewall status
    log("🔥 Checking firewall configuration...")

    # Check ufw status
    try:
        result = subprocess.run(['ufw', 'status'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            status_lines = result.stdout.strip().split('\n')
            if len(status_lines) > 1 and 'inactive' not in status_lines[0].lower():
                log("ℹ️  UFW firewall is active")
                udp_allowed = False
                # Check for UDP rules
                for line in status_lines[1:]:
                    if 'udp' in line.lower() and ('allow' in line.lower() or 'accept' in line.lower()):
                        log(f"   ✅ UDP rule: {line.strip()}")
                        udp_allowed = True

                if not udp_allowed:
                    log("⚠️  No UDP allow rules found in UFW")
                    log("   WebRTC needs: ufw allow 10000:65535/udp")
                else:
                    # Check if WebRTC port range is covered
                    webrtc_range_allowed = False
                    for line in status_lines[1:]:
                        if '10000:65535' in line and 'udp' in line.lower():
                            webrtc_range_allowed = True
                            break
                    if not webrtc_range_allowed:
                        log("⚠️  WebRTC port range (10000-65535) may not be fully open")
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
                for rule in udp_rules[:10]:  # Show first 10 rules
                    if rule.strip():
                        log(f"   {rule.strip()}")
            else:
                log("✅ No specific UDP rules in iptables")
        else:
            log("ℹ️  Could not check iptables status")
    except (subprocess.TimeoutExpired, FileNotFoundError):
        log("ℹ️  iptables not available")

    # Check firewalld status
    try:
        result = subprocess.run(['firewall-cmd', '--state'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0 and 'running' in result.stdout:
            log("ℹ️  firewalld is active")
            # Check UDP ports
            result = subprocess.run(['firewall-cmd', '--list-ports'], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                ports = result.stdout.strip()
                if ports:
                    udp_ports = [p for p in ports.split() if '/udp' in p]
                    if udp_ports:
                        log("   Current UDP ports open:")
                        for port in udp_ports:
                            log(f"   ✅ {port}")
                    else:
                        log("⚠️  No UDP ports explicitly open in firewalld")
                else:
                    log("⚠️  No ports open in firewalld")
        else:
            log("ℹ️  firewalld not active")
    except (subprocess.TimeoutExpired, FileNotFoundError):
        log("ℹ️  firewalld not available")

    # 4. Test UDP connectivity to common services
    log("🌐 Testing UDP connectivity to external services...")
    test_targets = [
        ("8.8.8.8", 53, "Google DNS"),
        ("1.1.1.1", 53, "Cloudflare DNS"),
        ("208.67.222.222", 53, "OpenDNS"),
    ]

    connectivity_ok = 0
    for ip, port, service in test_targets:
        if test_udp_port_connectivity(ip, port, timeout=3.0):
            log(f"✅ UDP connectivity to {service} ({ip}:{port}) works")
            connectivity_ok += 1
        else:
            log(f"⚠️  UDP connectivity to {service} ({ip}:{port}) failed")

    if connectivity_ok == 0:
        log("❌ No external UDP connectivity - check firewall and network config")
    elif connectivity_ok < len(test_targets):
        log("⚠️  Partial UDP connectivity - some services unreachable")
    else:
        log("✅ Full UDP connectivity to external services")

    # 5. Test STUN server connectivity (critical for WebRTC)
    log("🎯 Testing STUN server connectivity (critical for WebRTC)...")
    stun_servers = [
        ("stun.l.google.com", 19302),
        ("stun1.l.google.com", 19302),
        ("stun2.l.google.com", 19302),
    ]

    stun_ok = 0
    for host, port in stun_servers:
        try:
            # Resolve hostname first
            ip = socket.gethostbyname(host)
            if test_udp_port_connectivity(ip, port, timeout=3.0):
                log(f"✅ STUN server {host}:{port} ({ip}) reachable")
                stun_ok += 1
            else:
                log(f"⚠️  STUN server {host}:{port} ({ip}) not reachable")
        except Exception as e:
            log(f"⚠️  Could not resolve/test STUN server {host}: {e}")

    if stun_ok == 0:
        log("❌ No STUN servers reachable - WebRTC NAT traversal will fail")
    else:
        log(f"✅ {stun_ok}/{len(stun_servers)} STUN servers reachable")

    # 6. Check if WebRTC can bind to ports
    log("🔧 Testing WebRTC port binding capability...")
    try:
        # Try to bind to several ports in WebRTC range
        bound_ports = []
        for _ in range(5):
            test_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            test_socket.bind(('0.0.0.0', 0))  # Bind to any available port
            bound_port = test_socket.getsockname()[1]
            test_socket.close()
            bound_ports.append(bound_port)

        webrtc_ports = [p for p in bound_ports if 10000 <= p <= 65535]
        if webrtc_ports:
            log(f"✅ Successfully bound to WebRTC ports: {webrtc_ports[:3]}...")
        else:
            log(f"⚠️  Bound to ports {bound_ports} (outside WebRTC range 10000-65535)")

        # Check if we can bind to a specific high port
        test_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            test_socket.bind(('0.0.0.0', 50000))  # Test WebRTC range port
            test_socket.close()
            log("✅ Can bind to WebRTC port 50000")
        except Exception as e:
            log(f"⚠️  Cannot bind to WebRTC port 50000: {e}")

    except Exception as e:
        log(f"❌ Failed to bind UDP sockets: {e}")

    # 7. Check Docker networking if Docker is available
    try:
        result = subprocess.run(['docker', 'ps'], capture_output=True, timeout=5)
        if result.returncode == 0:
            log("🐳 Docker is available")
            # Check if any pandia containers are running
            result = subprocess.run(['docker', 'ps', '--filter', 'name=pandia'],
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0 and 'pandia' in result.stdout:
                log("✅ Pandia containers detected")
            else:
                log("ℹ️  No running Pandia containers detected")
        else:
            log("ℹ️  Docker not available or not running")
    except (subprocess.TimeoutExpired, FileNotFoundError):
        log("ℹ️  Docker not available")

    # 8. Provide comprehensive recommendations
    log("")
    log("📋 UDP Port Diagnosis Complete")
    log("💡 Recommendations for Pandia WebRTC connectivity:")

    issues_found = []

    # Check ephemeral port range
    try:
        with open('/proc/sys/net/ipv4/ip_local_port_range', 'r') as f:
            port_range = f.read().strip()
            min_port, max_port = port_range.split()
            if int(min_port) > 10000:
                issues_found.append("ephemeral port range")
    except:
        pass

    # Check firewall status
    if not is_root:
        issues_found.append("run as root for full checks")

    log("")
    log("🔧 Quick Fix Commands (run as root):")

    if issues_found:
        log("   # Address identified issues:")
        for issue in issues_found:
            if "ephemeral" in issue:
                log("   echo '10000 65535' > /proc/sys/net/ipv4/ip_local_port_range")
            elif "root" in issue:
                log("   sudo python udp_diagnosis.py  # Re-run with sudo")

    log("")
    log("   # Firewall configuration (choose your firewall):")
    log("   ## UFW:")
    log("   sudo ufw allow 10000:65535/udp")
    log("   sudo ufw allow out to any port 19302 proto udp  # STUN")
    log("")
    log("   ## iptables:")
    log("   sudo iptables -A INPUT -p udp --dport 10000:65535 -j ACCEPT")
    log("   sudo iptables -A OUTPUT -p udp --dport 19302 -j ACCEPT")
    log("")
    log("   ## firewalld:")
    log("   sudo firewall-cmd --permanent --add-port=10000-65535/udp")
    log("   sudo firewall-cmd --permanent --add-port=19302/udp")
    log("   sudo firewall-cmd --reload")
    log("")
    log("   # Test again after fixes:")
    log("   python udp_diagnosis.py")
    log("")
    log("🚀 After fixing UDP issues, restart your Pandia receiver:")
    log("   python receiver_start.py --cid your_container_id")


def main():
    """Main entry point."""
    print("🔍 Pandia UDP Port Diagnosis Tool")
    print("=" * 50)
    diagnose_udp_ports()


if __name__ == "__main__":
    main()


