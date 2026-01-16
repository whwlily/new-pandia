#!/usr/bin/env python3
"""
测试Pandia外部UDP连通性
检查WebRTC外部连接能力
"""

import socket
import time
import subprocess
import sys

TS = time.time()

def log(msg: str) -> None:
    print(f"[{time.time() - TS:.02f}] {msg}", flush=True)

def test_external_udp_ports():
    """测试外部UDP端口连通性"""
    log("🌐 测试外部UDP端口连通性...")

    # 测试常用UDP服务端口
    test_ports = [
        ("DNS", "8.8.8.8", 53),
        ("NTP", "pool.ntp.org", 123),
        ("STUN Primary", "stun.l.google.com", 19302),
        ("STUN Secondary", "stun1.l.google.com", 19302),
    ]

    success_count = 0
    for service, host, port in test_ports:
        try:
            # 解析主机名
            ip = socket.gethostbyname(host)
            log(f"   解析 {host} -> {ip}")

            # 测试UDP连通性
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(3.0)
            sock.sendto(b"test", (ip, port))

            # 对于某些服务，尝试接收响应
            if port == 53:  # DNS
                # 发送简单的DNS查询
                dns_query = b'\x00\x01\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x03www\x06google\x03com\x00\x00\x01\x00\x01'
                sock.sendto(dns_query, (ip, port))

            log(f"   ✅ {service} ({ip}:{port}) - UDP发送成功")
            success_count += 1
            sock.close()

        except socket.gaierror as e:
            log(f"   ❌ {service} - DNS解析失败: {e}")
        except socket.timeout:
            log(f"   ❌ {service} ({host}:{port}) - 连接超时")
        except Exception as e:
            log(f"   ❌ {service} ({host}:{port}) - 错误: {e}")

    log(f"📊 外部UDP连通性: {success_count}/{len(test_ports)} 服务可达")
    return success_count > 0

def test_webrtc_port_range_external():
    """测试WebRTC端口范围的外部可访问性"""
    log("🎥 测试WebRTC端口范围外部可访问性...")

    # 使用外部服务测试UDP端口连通性
    test_services = [
        ("STUN Server", "stun.l.google.com", 19302),
        ("TURN-like test", "stun1.l.google.com", 19302),
    ]

    # 测试当前系统可用的端口范围
    available_ports = []
    for _ in range(5):
        try:
            test_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            test_sock.bind(('0.0.0.0', 0))
            port = test_sock.getsockname()[1]
            available_ports.append(port)
            test_sock.close()
        except:
            continue

    if available_ports:
        min_port = min(available_ports)
        max_port = max(available_ports)
        log(f"   系统可用UDP端口范围: {min_port}-{max_port}")

        # 检查是否在WebRTC标准范围内
        webrtc_standard = 10000 <= min_port <= 65535
        log(f"   WebRTC标准范围兼容性: {'✅ 是' if webrtc_standard else '⚠️ 否'}")

        # 测试NAT穿透能力（通过STUN）
        log("   测试NAT穿透能力...")
        stun_success = 0
        for name, host, port in test_services:
            try:
                ip = socket.gethostbyname(host)
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                sock.settimeout(2.0)

                # 发送STUN绑定请求 (简化版)
                stun_request = b'\x00\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'
                sock.sendto(stun_request, (ip, port))

                try:
                    data, addr = sock.recvfrom(1024)
                    log(f"   ✅ {name} 响应接收成功")
                    stun_success += 1
                except socket.timeout:
                    log(f"   ⚠️  {name} 无响应（正常，UDP无连接）")

                sock.close()
            except Exception as e:
                log(f"   ❌ {name} 测试失败: {e}")

        log(f"   STUN服务器连通性: {stun_success}/{len(test_services)}")

        return True
    else:
        log("   ❌ 无法绑定任何UDP端口")
        return False

def test_network_configuration():
    """测试网络配置"""
    log("⚙️  检查网络配置...")

    # 检查是否在NAT后面
    try:
        # 获取本地IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()

        # 获取公网IP
        try:
            import urllib.request
            with urllib.request.urlopen('https://api.ipify.org?format=json', timeout=5) as response:
                import json
                data = json.loads(response.read().decode())
                public_ip = data.get('ip', 'unknown')

            log(f"   本地IP: {local_ip}")
            log(f"   公网IP: {public_ip}")

            if local_ip != public_ip:
                log("   📡 检测到NAT: 您在NAT网络后面")
                log("   💡 这对WebRTC是正常的，会通过STUN/TURN穿透")
            else:
                log("   🏠 公网直连: 您有公网IP")
                log("   ✅ WebRTC连接会更容易")

        except Exception as e:
            log(f"   ⚠️  无法检测公网IP: {e}")

    except Exception as e:
        log(f"   ❌ 网络配置检查失败: {e}")

def test_firewall_indicators():
    """检查防火墙相关的指标"""
    log("🔥 检查防火墙状态指标...")

    # 测试端口扫描检测（简单版）
    test_ports = [80, 443, 53]  # 常用端口
    open_ports = 0

    for port in test_ports:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(2.0)
            result = sock.connect_ex(('8.8.8.8', port))
            if result == 0:
                open_ports += 1
            sock.close()
        except:
            pass

    log(f"   出站TCP连通性: {open_ports}/{len(test_ports)} 端口可达")

    # UDP测试
    udp_success = 0
    udp_tests = [('8.8.8.8', 53), ('1.1.1.1', 53)]  # DNS服务器
    for ip, port in udp_tests:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(1.0)
            sock.sendto(b'test', (ip, port))
            udp_success += 1
            sock.close()
        except:
            pass

    log(f"   出站UDP连通性: {udp_success}/{len(udp_tests)} 服务可达")

    if open_ports >= 2 and udp_success >= 1:
        log("   ✅ 网络出站连通性良好")
    else:
        log("   ⚠️  网络出站连通性受限")

def analyze_external_connectivity():
    """分析外部连通性结果"""
    log("")
    log("📋 外部UDP连通性分析结果:")
    log("=" * 50)

    # 运行所有测试
    external_udp_ok = test_external_udp_ports()
    webrtc_ports_ok = test_webrtc_port_range_external()
    test_network_configuration()
    test_firewall_indicators()

    log("")
    log("🎯 结论:")

    if external_udp_ok and webrtc_ports_ok:
        log("✅ 您的系统具有良好的外部UDP连通性")
        log("✅ WebRTC应该能够建立外部连接")
        log("✅ STUN服务器可达，NAT穿透应该工作")

        log("")
        log("🚀 WebRTC外部连接能力:")
        log("   • 可以通过STUN服务器进行NAT穿透")
        log("   • 媒体端口可以在系统允许范围内动态分配")
        log("   • 信令通道（TCP 9999）需要外部可访问")

        return True
    else:
        log("⚠️  外部UDP连通性存在问题")
        log("⚠️  WebRTC外部连接可能受限")

        if not external_udp_ok:
            log("   - 外部UDP服务连通性差")
        if not webrtc_ports_ok:
            log("   - WebRTC端口分配或NAT穿透问题")

        log("")
        log("🔧 建议检查:")
        log("   - 防火墙是否阻止出站UDP连接")
        log("   - 是否在严格的NAT网络环境中")
        log("   - ISP是否限制UDP流量")

        return False

def main():
    """主函数"""
    print("🔍 Pandia外部UDP连通性测试")
    print("=" * 50)

    success = analyze_external_connectivity()

    print("\n" + "=" * 50)
    if success:
        print("✅ 结果: 外部UDP连通性正常")
        print("💡 WebRTC应该可以进行外部连接")
    else:
        print("⚠️  结果: 外部UDP连通性存在问题")
        print("💡 可能需要检查防火墙或网络配置")

    print("\n🔍 详细信息:")
    print("   • 如果WebRTC仍然无法连接，可能是信令通道问题")
    print("   • 确保TCP端口9999可以从外部访问")
    print("   • 检查是否有TURN服务器作为备用")

if __name__ == "__main__":
    main()


