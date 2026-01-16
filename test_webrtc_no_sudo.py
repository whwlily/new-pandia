#!/usr/bin/env python3
"""
WebRTC Connectivity Test (No sudo required)
Tests current system's WebRTC capabilities without requiring root access.
"""

import socket
import time
import subprocess
import os

TS = time.time()

def log(msg: str) -> None:
    print(f"[{time.time() - TS:.02f}] {msg}", flush=True)

def test_current_port_range():
    """Test what UDP ports we can currently bind to."""
    log("🔍 Testing current UDP port binding capabilities...")

    successful_binds = []
    failed_binds = 0

    # Test binding to ports in different ranges
    test_ranges = [
        ("WebRTC Standard", 10000, 11000, 50),  # Standard WebRTC range
        ("System Current", 32768, 33768, 50),   # Current system range
        ("High Range", 60000, 61000, 50),       # Higher range
    ]

    for range_name, start_port, end_port, step in test_ranges:
        log(f"   Testing {range_name} range ({start_port}-{end_port})...")
        range_success = 0

        for port in range(start_port, min(end_port, start_port + step)):
            try:
                test_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                test_socket.bind(('0.0.0.0', port))
                test_socket.close()
                successful_binds.append(port)
                range_success += 1
            except OSError:
                failed_binds += 1
                continue

        log(f"   ✅ {range_name}: {range_success}/{step} ports available")

    log(f"📊 Summary: {len(successful_binds)} ports available, {failed_binds} failed")

    # Analyze available ranges
    if successful_binds:
        min_port = min(successful_binds)
        max_port = max(successful_binds)
        log(f"🎯 Available UDP port range: {min_port}-{max_port}")

        if min_port >= 32768:
            log("⚠️  Ports only available in system range (32768+), WebRTC may be limited")
        elif min_port >= 10000:
            log("✅ Good WebRTC port availability detected")
        else:
            log("✅ Excellent port availability (including low ports)")

    return successful_binds

def test_webrtc_simulation():
    """Simulate WebRTC-like UDP behavior."""
    log("🎬 Simulating WebRTC UDP traffic patterns...")

    try:
        # Create multiple UDP sockets (like WebRTC does)
        sockets = []
        ports_used = []

        for i in range(5):  # WebRTC typically uses multiple ports
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                sock.bind(('0.0.0.0', 0))  # Let system assign port
                port = sock.getsockname()[1]
                ports_used.append(port)
                sockets.append(sock)
                log(f"   ✅ Bound to port {port}")
            except OSError as e:
                log(f"   ❌ Failed to bind socket {i+1}: {e}")

        # Test sending data (like WebRTC media packets)
        if sockets:
            try:
                test_data = b"WebRTC test packet"
                # Send to a dummy address (won't actually go anywhere)
                sockets[0].sendto(test_data, ('127.0.0.1', 9998))
                log("   ✅ UDP send test successful")
            except Exception as e:
                log(f"   ❌ UDP send test failed: {e}")

        # Cleanup
        for sock in sockets:
            try:
                sock.close()
            except:
                pass

        if ports_used:
            log(f"🎯 WebRTC simulation successful - used ports: {ports_used}")

            # Check if ports are in good range for WebRTC
            good_ports = [p for p in ports_used if 10000 <= p <= 65535]
            if len(good_ports) == len(ports_used):
                log("✅ All ports in WebRTC-compatible range")
            elif good_ports:
                log(f"⚠️  Some ports in WebRTC range: {good_ports}")
            else:
                log("❌ No ports in WebRTC-compatible range (10000-65535)")

        return len(ports_used) > 0

    except Exception as e:
        log(f"❌ WebRTC simulation failed: {e}")
        return False

def test_network_connectivity():
    """Test basic network connectivity."""
    log("🌐 Testing network connectivity...")

    test_targets = [
        ("Localhost TCP", "127.0.0.1", 9999, "tcp"),
        ("Localhost UDP", "127.0.0.1", 53, "udp"),
        ("Google DNS", "8.8.8.8", 53, "udp"),
    ]

    success_count = 0

    for name, host, port, proto in test_targets:
        try:
            if proto == "tcp":
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(2.0)
                result = sock.connect_ex((host, port))
                sock.close()
                if result == 0:
                    log(f"   ✅ {name}: {host}:{port}")
                    success_count += 1
                else:
                    log(f"   ❌ {name}: {host}:{port} (connection failed)")
            else:  # udp
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                sock.settimeout(2.0)
                sock.sendto(b"test", (host, port))
                log(f"   ✅ {name}: {host}:{port} (send successful)")
                success_count += 1
                sock.close()
        except Exception as e:
            log(f"   ❌ {name}: {host}:{port} - {e}")

    log(f"📊 Network connectivity: {success_count}/{len(test_targets)} successful")
    return success_count > 0

def check_docker_networking():
    """Check Docker networking setup."""
    log("🐳 Checking Docker networking...")

    try:
        # Check if Docker is available
        result = subprocess.run(['docker', 'ps'], capture_output=True, timeout=5)
        if result.returncode != 0:
            log("   ❌ Docker not available or not running")
            return False

        log("   ✅ Docker is available")

        # Check if we can run containers with network admin
        # This is just a capability check, not actually running anything
        log("   ℹ️  Container networking will be tested when receiver starts")

        return True

    except (subprocess.TimeoutExpired, FileNotFoundError):
        log("   ❌ Docker not available")
        return False

def provide_recommendations():
    """Provide recommendations based on test results."""
    log("")
    log("📋 Recommendations for Pandia WebRTC (No sudo access):")
    log("")
    log("🔧 Immediate Actions:")
    log("   1. Try starting receiver - it may work with current system limits")
    log("   2. Use --server-address parameter for cross-network connections")
    log("   3. Monitor logs for WebRTC connection issues")
    log("")
    log("🎯 If WebRTC fails:")
    log("   - Contact system administrator to fix UDP port range")
    log("   - Or deploy on a system where you have sudo access")
    log("   - Consider using VPN or different network configuration")
    log("")
    log("🚀 Start receiver:")
    log("   python pandia/agent/receiver_start.py --server-address YOUR_IP")
    log("")
    log("🔍 Monitor logs:")
    log("   docker logs sb3_receiver_CONTAINER_NAME")

def main():
    """Run all tests."""
    print("🧪 Pandia WebRTC Connectivity Test (No sudo required)")
    print("=" * 60)

    tests_passed = 0
    total_tests = 4

    # Run tests
    if test_current_port_range():
        tests_passed += 1

    if test_webrtc_simulation():
        tests_passed += 1

    if test_network_connectivity():
        tests_passed += 1

    if check_docker_networking():
        tests_passed += 1

    log("")
    log(f"📊 Test Results: {tests_passed}/{total_tests} tests passed")

    if tests_passed >= 3:
        log("✅ System appears ready for Pandia WebRTC (may have limitations)")
    elif tests_passed >= 2:
        log("⚠️  System may work but with WebRTC limitations")
    else:
        log("❌ Significant issues detected - WebRTC likely to fail")

    provide_recommendations()

if __name__ == "__main__":
    main()


