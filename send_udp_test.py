#!/usr/bin/env python3
"""
UDP测试数据发送器
从外部发送UDP数据包到Pandia receiver端口进行接收测试
"""

import socket
import time
import argparse
import random

def send_udp_packet(host, port, message, count=1, delay=1.0):
    """发送UDP数据包到指定端口"""
    try:
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        client_socket.settimeout(2.0)

        print(f"📤 发送UDP数据包到 {host}:{port}")

        for i in range(count):
            test_message = f"{message} #{i+1} [ID:{random.randint(1000,9999)}] {time.strftime('%H:%M:%S')}"

            try:
                sent = client_socket.sendto(test_message.encode('utf-8'), (host, port))
                print(f"   ✅ 发送 #{i+1}: '{test_message[:50]}...' ({sent} 字节)")

                if count > 1 and i < count - 1:
                    time.sleep(delay)

            except socket.error as e:
                print(f"   ❌ 发送失败 #{i+1}: {e}")
                break

        client_socket.close()
        return True

    except Exception as e:
        print(f"❌ 连接错误: {e}")
        return False

def test_multiple_ports(host, ports, message="UDP Reception Test from External Client"):
    """测试多个端口"""
    print(f"🔍 开始测试 {len(ports)} 个UDP端口的接收能力")
    print(f"🎯 目标主机: {host}")
    print("="*60)

    success_count = 0

    for port in ports:
        print(f"\n🎯 测试端口 {port}:")
        if send_udp_packet(host, port, message, count=2, delay=0.5):
            success_count += 1
        time.sleep(0.2)  # 端口间短暂延迟

    print("\n" + "="*60)
    print(f"📊 测试结果: {success_count}/{len(ports)} 个端口发送成功")

    if success_count == len(ports):
        print("🎉 所有端口发送成功！如果服务器正在监听，应该已经接收到数据包。")
        print("💡 检查服务器日志确认接收情况。")
    else:
        print("⚠️  部分端口发送失败，可能存在网络或防火墙问题。")

    return success_count > 0

def continuous_test(host, port, message="Continuous UDP Test", interval=2.0):
    """连续发送测试数据包"""
    print(f"🔄 开始连续UDP测试: {host}:{port}")
    print(f"⏱️  发送间隔: {interval}秒")
    print("🛑 按 Ctrl+C 停止")
    print("="*60)

    packet_count = 0

    try:
        while True:
            test_message = f"{message} #{packet_count + 1} [{time.strftime('%H:%M:%S')}]"
            send_udp_packet(host, port, test_message)
            packet_count += 1
            time.sleep(interval)

    except KeyboardInterrupt:
        print(f"\n🛑 已发送 {packet_count} 个数据包")

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='UDP测试数据发送器 - 测试接收能力')
    parser.add_argument('--host', required=True, help='目标主机IP地址')
    parser.add_argument('--port', type=int, help='目标端口')
    parser.add_argument('--ports', nargs='+', type=int, help='多个端口列表')
    parser.add_argument('--message', default='UDP Reception Test Packet', help='测试消息')
    parser.add_argument('--count', type=int, default=1, help='每个端口发送的数据包数量')
    parser.add_argument('--delay', type=float, default=1.0, help='发送间隔（秒）')
    parser.add_argument('--continuous', action='store_true', help='连续发送模式')

    args = parser.parse_args()

    print("🚀 UDP端口接收测试 - 发送器")
    print("=" * 40)

    if args.continuous:
        if not args.port:
            print("❌ 连续模式需要指定单个端口 (--port)")
            return
        continuous_test(args.host, args.port, args.message)

    elif args.ports:
        # 测试多个端口
        test_multiple_ports(args.host, args.ports, args.message)

    elif args.port:
        # 测试单个端口
        success = send_udp_packet(args.host, args.port, args.message, args.count, args.delay)
        if success:
            print("✅ UDP数据包发送完成")
            print("💡 如果服务器正在监听，应该已经接收到数据包")
        else:
            print("❌ UDP数据包发送失败")

    else:
        parser.print_help()

if __name__ == "__main__":
    main()
