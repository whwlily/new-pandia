#!/usr/bin/env python3
"""
UDP端口接收测试服务器
用于测试Pandia receiver的UDP端口接收能力
"""

import socket
import threading
import time
import signal
import sys
from datetime import datetime

class UDPReceiverTest:
    def __init__(self, port_range_start=44312, port_range_end=55920):
        self.port_range_start = port_range_start
        self.port_range_end = port_range_end
        self.sockets = {}
        self.received_packets = {}
        self.running = False
        self.threads = []

    def create_socket_for_port(self, port):
        """为指定端口创建UDP监听socket"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(('0.0.0.0', port))
            sock.settimeout(0.1)  # 100ms超时，便于检查停止信号
            self.sockets[port] = sock
            self.received_packets[port] = []
            return True
        except Exception as e:
            print(f"❌ 无法绑定端口 {port}: {e}")
            return False

    def listen_on_port(self, port):
        """监听指定端口的数据包"""
        sock = self.sockets[port]
        print(f"👂 开始监听端口 {port}...")

        while self.running:
            try:
                data, addr = sock.recvfrom(1024)
                timestamp = datetime.now().strftime('%H:%M:%S.%f')[:-3]
                packet_info = {
                    'timestamp': timestamp,
                    'from': f"{addr[0]}:{addr[1]}",
                    'data': data.decode('utf-8', errors='replace')[:100],  # 限制数据长度
                    'size': len(data)
                }
                self.received_packets[port].append(packet_info)

                print(f"📦 [{timestamp}] 端口{port} 收到来自 {addr[0]}:{addr[1]} 的数据包")
                print(f"   📄 数据: '{packet_info['data']}' ({len(data)} 字节)")

            except socket.timeout:
                continue  # 正常超时，继续监听
            except Exception as e:
                if self.running:  # 只在还在运行时报告错误
                    print(f"⚠️  端口{port} 监听出错: {e}")

        print(f"🛑 停止监听端口 {port}")

    def start_listening(self, ports_to_test=None):
        """开始监听指定端口"""
        if ports_to_test is None:
            # 默认测试一些关键端口
            ports_to_test = [44312, 45000, 50000, 55000, 55920]

        self.running = True
        print(f"🚀 启动UDP接收测试服务器")
        print(f"📡 监听端口范围: {self.port_range_start}-{self.port_range_end}")
        print(f"🎯 测试端口: {ports_to_test}")
        print(f"🌐 服务器IP: {self._get_external_ip()}")
        print("="*60)

        # 创建并启动监听线程
        for port in ports_to_test:
            if self.create_socket_for_port(port):
                thread = threading.Thread(target=self.listen_on_port, args=(port,))
                thread.daemon = True
                thread.start()
                self.threads.append(thread)

        print("✅ 所有端口监听已启动")
        print("💡 从外部发送UDP数据包到这些端口来测试接收能力")
        print("🛑 按 Ctrl+C 停止测试")
        return len([p for p in ports_to_test if p in self.sockets])

    def _get_external_ip(self):
        """获取外部IP地址"""
        try:
            import urllib.request
            with urllib.request.urlopen('https://api.ipify.org?format=json', timeout=5) as response:
                import json
                data = json.loads(response.read().decode())
                return data.get('ip', 'unknown')
        except:
            return '无法检测外部IP'

    def get_stats(self):
        """获取接收统计"""
        stats = {}
        for port, packets in self.received_packets.items():
            stats[port] = {
                'packet_count': len(packets),
                'total_bytes': sum(p['size'] for p in packets),
                'last_packet': packets[-1] if packets else None
            }
        return stats

    def print_stats(self):
        """打印接收统计"""
        stats = self.get_stats()
        print("\n📊 UDP接收测试统计:")
        print("="*60)

        total_packets = 0
        total_bytes = 0

        for port, stat in stats.items():
            packet_count = stat['packet_count']
            bytes_count = stat['total_bytes']
            total_packets += packet_count
            total_bytes += bytes_count

            status = "✅" if packet_count > 0 else "⏳"
            print(f"{status} 端口 {port}: {packet_count} 个数据包, {bytes_count} 字节")

            if stat['last_packet']:
                last = stat['last_packet']
                print(f"   📅 最后数据包: {last['timestamp']} 来自 {last['from']}")

        print("="*60)
        print(f"📈 总计: {total_packets} 个数据包, {total_bytes} 字节")

        if total_packets > 0:
            print("🎉 成功接收到外部UDP数据包！端口接收能力正常。")
        else:
            print("⏳ 尚未接收到数据包，请从外部发送测试数据。")

    def stop(self):
        """停止监听"""
        self.running = False
        print("\n🛑 正在停止UDP接收测试...")

        # 等待线程结束
        for thread in self.threads:
            thread.join(timeout=1.0)

        # 关闭所有socket
        for sock in self.sockets.values():
            try:
                sock.close()
            except:
                pass

        print("✅ UDP接收测试已停止")

def signal_handler(signum, frame):
    """处理信号"""
    global receiver
    if receiver:
        receiver.stop()
    sys.exit(0)

def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description='UDP端口接收测试服务器')
    parser.add_argument('--ports', nargs='+', type=int, help='要测试的端口列表')
    parser.add_argument('--range-start', type=int, default=44312, help='端口范围开始')
    parser.add_argument('--range-end', type=int, default=55920, help='端口范围结束')

    args = parser.parse_args()

    global receiver
    receiver = UDPReceiverTest(args.range_start, args.range_end)

    # 设置信号处理
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # 确定要测试的端口
    ports_to_test = args.ports if args.ports else None

    if receiver.start_listening(ports_to_test):
        try:
            while True:
                time.sleep(5)  # 每5秒打印一次统计
                receiver.print_stats()
                print("\n💡 继续监听中... (按 Ctrl+C 停止)")

        except KeyboardInterrupt:
            pass
        finally:
            receiver.stop()
    else:
        print("❌ 无法启动任何端口监听")

if __name__ == "__main__":
    main()
