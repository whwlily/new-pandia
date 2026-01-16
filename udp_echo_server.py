#!/usr/bin/env python3
"""
简单的UDP Echo服务器
用于测试外部UDP端口连通性
"""

import socket
import time
import threading
import signal
import sys

class UDPEchoServer:
    def __init__(self, port=9999):
        self.port = port
        self.server_socket = None
        self.running = False

    def start(self):
        """启动UDP echo服务器"""
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind(('0.0.0.0', self.port))

            self.running = True
            print(f"🔊 UDP Echo服务器启动在端口 {self.port}")
            print("📡 服务器将回显接收到的所有UDP数据包")
            print(f"🌐 外部测试地址: {self._get_external_ip()}:{self.port}")
            print("🛑 按 Ctrl+C 停止服务器")
            # 启动监听线程
            self.listen_thread = threading.Thread(target=self._listen)
            self.listen_thread.daemon = True
            self.listen_thread.start()

        except Exception as e:
            print(f"❌ 启动UDP服务器失败: {e}")
            return False

        return True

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

    def _listen(self):
        """监听UDP数据包"""
        packet_count = 0

        while self.running:
            try:
                self.server_socket.settimeout(1.0)  # 1秒超时，允许检查running状态
                data, addr = self.server_socket.recvfrom(1024)

                packet_count += 1
                timestamp = time.strftime('%H:%M:%S')

                print(f"📦 [{timestamp}] 收到数据包 #{packet_count} 从 {addr[0]}:{addr[1]}")
                print(f"   📄 数据: {data[:50].decode('utf-8', errors='replace')}..." if len(data) > 50 else f"   📄 数据: {data.decode('utf-8', errors='replace')}")
                print(f"   📏 大小: {len(data)} 字节")

                # 回显数据
                self.server_socket.sendto(data, addr)
                print("   ✅ 已回显数据包")
                print()

            except socket.timeout:
                continue  # 正常超时，继续监听
            except Exception as e:
                if self.running:  # 只在还在运行时报告错误
                    print(f"⚠️  处理数据包时出错: {e}")

    def stop(self):
        """停止服务器"""
        self.running = False
        if self.server_socket:
            self.server_socket.close()
        print("🛑 UDP Echo服务器已停止")

def signal_handler(signum, frame):
    """处理信号"""
    global server
    if server:
        server.stop()
    sys.exit(0)

def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description='UDP Echo服务器 - 用于测试外部UDP连通性')
    parser.add_argument('--port', type=int, default=9999, help='监听端口 (默认: 9999)')
    parser.add_argument('--test', action='store_true', help='运行本地测试')

    args = parser.parse_args()

    global server
    server = UDPEchoServer(args.port)

    # 设置信号处理
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    if server.start():
        print("\n" + "="*60)
        print("🎯 外部测试指令:")
        print("="*60)
        print("1. 在另一台机器上运行测试客户端:")
        print(f"   python udp_echo_client.py --host {server._get_external_ip()} --port {args.port}")
        print()
        print("2. 或使用netcat (Linux/Mac):")
        print(f"   echo 'Hello UDP' | nc -u -w1 {server._get_external_ip()} {args.port}")
        print()
        print("3. 或使用ncat (Windows):")
        print(f"   echo Hello UDP | ncat -u {server._get_external_ip()} {args.port}")
        print()
        print("4. 或使用PowerShell (Windows):")
        print(f'''   $udpClient = New-Object System.Net.Sockets.UdpClient
   $udpClient.Connect("{server._get_external_ip()}", {args.port})
   $bytes = [System.Text.Encoding]::ASCII.GetBytes("Hello UDP")
   $udpClient.Send($bytes, $bytes.Length)
   $udpClient.Close()''')
        print()
        print("5. 在线UDP端口扫描:")
        print(f"   https://www.yougetsignal.com/tools/open-ports/ (输入: {server._get_external_ip()} 端口: {args.port})")
        print("="*60)

        if args.test:
            print("🧪 运行本地测试...")
            time.sleep(1)
            test_client()

        # 保持运行
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            server.stop()

if __name__ == "__main__":
    main()
