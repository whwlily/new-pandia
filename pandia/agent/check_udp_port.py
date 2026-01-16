#!/usr/bin/env python3
"""
UDP端口检查工具

提供多种方法检查UDP端口的开放和可用性。
由于UDP是无连接协议，检查方式与TCP不同。
"""

import argparse
import socket
import subprocess
import sys
import time


def check_udp_port_listening(port: int) -> bool:
    """
    检查UDP端口是否在监听状态（使用系统命令）。
    
    Args:
        port: 要检查的UDP端口号
        
    Returns:
        True if port is listening, False otherwise
    """
    print(f"检查UDP端口 {port} 是否在监听...")
    
    # 方法1: 使用 ss 命令（推荐，更快）
    try:
        result = subprocess.run(
            ['ss', '-uln'],
            capture_output=True,
            text=True,
            timeout=2.0
        )
        if result.returncode == 0:
            for line in result.stdout.split('\n'):
                if f':{port}' in line or f' {port} ' in line:
                    print(f"✅ 使用 'ss' 命令: 端口 {port} 正在监听")
                    print(f"   详情: {line.strip()}")
                    return True
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass
    
    # 方法2: 使用 netstat 命令（备选）
    try:
        result = subprocess.run(
            ['netstat', '-uln'],
            capture_output=True,
            text=True,
            timeout=2.0
        )
        if result.returncode == 0:
            for line in result.stdout.split('\n'):
                if f':{port}' in line or f' {port} ' in line:
                    print(f"✅ 使用 'netstat' 命令: 端口 {port} 正在监听")
                    print(f"   详情: {line.strip()}")
                    return True
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass
    
    print(f"❌ 端口 {port} 未在监听状态")
    return False


def test_udp_port_connectivity(ip: str, port: int, timeout: float = 2.0) -> bool:
    """
    测试UDP端口的连通性（发送测试数据包）。
    
    注意：UDP是无连接的，此方法只能测试端口是否可达，
    但不能确定服务是否响应（很多UDP服务会忽略未知数据包）。
    
    Args:
        ip: 目标IP地址
        port: UDP端口号
        timeout: 超时时间（秒）
        
    Returns:
        True if port appears reachable, False otherwise
    """
    print(f"测试UDP端口连通性: {ip}:{port}...")
    
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(timeout)
        # 发送测试数据包
        s.sendto(b'UDP_TEST', (ip, port))
        s.close()
        print(f"✅ 成功发送UDP数据包到 {ip}:{port}")
        print("   注意: 这只能说明端口可达，不能确定服务是否响应")
        return True
    except socket.error as e:
        print(f"❌ UDP端口 {ip}:{port} 不可达: {e}")
        return False
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False


def check_udp_port_range(start_port: int, end_port: int) -> None:
    """
    检查一个UDP端口范围内的所有监听端口。
    
    Args:
        start_port: 起始端口
        end_port: 结束端口
    """
    print(f"扫描UDP端口范围 {start_port}-{end_port}...")
    
    try:
        result = subprocess.run(
            ['ss', '-uln'],
            capture_output=True,
            text=True,
            timeout=5.0
        )
        if result.returncode == 0:
            listening_ports = []
            for line in result.stdout.split('\n'):
                for port in range(start_port, end_port + 1):
                    if f':{port}' in line or f' {port} ' in line:
                        if port not in listening_ports:
                            listening_ports.append(port)
                            print(f"  ✅ 端口 {port} 正在监听")
            
            if not listening_ports:
                print(f"  ℹ️  在范围 {start_port}-{end_port} 内没有发现监听端口")
            else:
                print(f"  📊 共发现 {len(listening_ports)} 个监听端口")
    except Exception as e:
        print(f"❌ 扫描失败: {e}")


def show_all_udp_listening_ports() -> None:
    """显示所有正在监听的UDP端口。"""
    print("显示所有正在监听的UDP端口...")
    
    try:
        result = subprocess.run(
            ['ss', '-ulnp'],
            capture_output=True,
            text=True,
            timeout=5.0
        )
        if result.returncode == 0:
            lines = [line for line in result.stdout.split('\n') if line.strip()]
            if len(lines) > 1:  # 第一行是表头
                print("\n监听的UDP端口:")
                for line in lines[1:]:
                    print(f"  {line}")
            else:
                print("  ℹ️  没有发现监听的UDP端口")
    except FileNotFoundError:
        # 尝试使用 netstat
        try:
            result = subprocess.run(
                ['netstat', '-ulnp'],
                capture_output=True,
                text=True,
                timeout=5.0
            )
            if result.returncode == 0:
                print("\n监听的UDP端口:")
                for line in result.stdout.split('\n'):
                    if 'udp' in line.lower() and 'LISTEN' in line:
                        print(f"  {line}")
        except Exception as e:
            print(f"❌ 无法获取UDP端口列表: {e}")
    except Exception as e:
        print(f"❌ 获取UDP端口列表失败: {e}")


def main():
    parser = argparse.ArgumentParser(
        description="UDP端口检查工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  # 检查特定端口是否在监听
  python check_udp_port.py --port 9999
  
  # 测试UDP端口连通性
  python check_udp_port.py --test 127.0.0.1 9999
  
  # 扫描端口范围
  python check_udp_port.py --range 10000 20000
  
  # 显示所有监听的UDP端口
  python check_udp_port.py --list-all
        """
    )
    
    parser.add_argument(
        '--port', '-p',
        type=int,
        help='检查特定UDP端口是否在监听'
    )
    
    parser.add_argument(
        '--test', '-t',
        nargs=2,
        metavar=('IP', 'PORT'),
        help='测试UDP端口连通性 (IP PORT)'
    )
    
    parser.add_argument(
        '--range', '-r',
        nargs=2,
        metavar=('START', 'END'),
        type=int,
        help='扫描UDP端口范围 (START END)'
    )
    
    parser.add_argument(
        '--list-all', '-l',
        action='store_true',
        help='显示所有正在监听的UDP端口'
    )
    
    args = parser.parse_args()
    
    if args.port:
        check_udp_port_listening(args.port)
    elif args.test:
        ip, port = args.test
        test_udp_port_connectivity(ip, int(port))
    elif args.range:
        start, end = args.range
        check_udp_port_range(start, end)
    elif args.list_all:
        show_all_udp_listening_ports()
    else:
        parser.print_help()
        print("\n💡 提示: 使用命令行工具检查UDP端口:")
        print("   ss -uln | grep <port>        # 检查特定端口")
        print("   netstat -uln | grep <port>    # 备选方法")
        print("   nc -u -v <ip> <port>         # 测试UDP连通性")


if __name__ == '__main__':
    main()


