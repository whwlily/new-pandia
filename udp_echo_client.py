#!/usr/bin/env python3
"""
UDP Echo客户端
用于测试UDP端口连通性
"""

import socket
import time
import argparse

def test_udp_connectivity(host, port, message="Hello UDP from Pandia Test", timeout=5):
    """测试UDP连通性"""
    try:
        # 创建UDP套接字
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        client_socket.settimeout(timeout)

        print(f"📤 发送测试数据到 {host}:{port}")
        print(f"📄 消息: '{message}'")

        # 发送数据
        start_time = time.time()
        client_socket.sendto(message.encode('utf-8'), (host, port))

        # 尝试接收回显
        try:
            data, addr = client_socket.recvfrom(1024)
            response_time = time.time() - start_time

            received_message = data.decode('utf-8', errors='replace')
            print("📥 收到回显响应!")
            print(f"   来自: {addr[0]}:{addr[1]}")
            print(f"   消息: '{received_message}'")
            print(".2f")
            print("✅ UDP端口可达且响应正常!")
            client_socket.close()
            return True

        except socket.timeout:
            print("⏰ 未收到响应（这是正常的，UDP是无连接协议）")
            print("📋 但数据发送成功，说明端口可能开放")
            print("💡 这可能是防火墙阻止了响应，或者服务器不支持回显")
            client_socket.close()
            return "sent_only"

    except socket.gaierror as e:
        print(f"❌ DNS解析失败: {e}")
        return False
    except socket.error as e:
        print(f"❌ 网络错误: {e}")
        return False
    except Exception as e:
        print(f"❌ 意外错误: {e}")
        return False

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='UDP Echo客户端 - 测试UDP端口连通性')
    parser.add_argument('--host', required=True, help='目标主机地址')
    parser.add_argument('--port', type=int, default=9999, help='目标端口')
    parser.add_argument('--message', default='Hello UDP from Pandia Test', help='测试消息')
    parser.add_argument('--timeout', type=int, default=5, help='超时时间（秒）')

    args = parser.parse_args()

    print("🔍 UDP端口连通性测试")
    print("=" * 40)
    print(f"🎯 目标: {args.host}:{args.port}")

    result = test_udp_connectivity(args.host, args.port, args.message, args.timeout)

    print("\n" + "=" * 40)
    if result == True:
        print("✅ 结果: UDP端口完全可达")
        print("🔓 端口开放，服务器正常响应")
    elif result == "sent_only":
        print("⚠️  结果: UDP端口部分可达")
        print("🔓 数据可以发送，但未收到响应")
        print("💡 可能是防火墙阻止响应，或服务器不支持回显")
    else:
        print("❌ 结果: UDP端口不可达")
        print("🔒 端口可能被防火墙阻止，或网络不可达")

    print("\n📖 结果解释:")
    print("• ✅ 完全可达: 端口开放，服务器工作正常")
    print("• ⚠️  部分可达: 可以发送数据，但无响应（UDP常见）")
    print("• ❌ 不可达: 无法发送数据，端口被阻止")

if __name__ == "__main__":
    main()
