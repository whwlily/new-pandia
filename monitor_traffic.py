#!/usr/bin/env python3
"""
实时监控Receiver和Sender之间的数据收发

使用方法:
    python monitor_traffic.py
"""

import docker
import time
import sys
from datetime import datetime

def format_time():
    return datetime.now().strftime("%H:%M:%S")

def monitor_containers():
    """监控容器日志，显示收发数据"""
    client = docker.from_env()
    
    # 获取运行中的容器
    receivers = [c for c in client.containers.list(filters={'name': 'sb3_receiver'}) if c.status == 'running']
    senders = [c for c in client.containers.list(filters={'name': 'sb3_sender'}) if c.status == 'running']
    
    if not receivers or not senders:
        print("❌ 未找到运行中的容器")
        print("   请先启动测试环境: python test_separate_env.py")
        return
    
    receiver = receivers[-1]
    sender = senders[-1]
    
    receiver_ip = receiver.attrs['NetworkSettings']['Networks']['sb3_net']['IPAddress']
    sender_ip = sender.attrs['NetworkSettings']['Networks']['sb3_net']['IPAddress']
    
    print("=" * 80)
    print(f"监控Receiver和Sender数据收发")
    print("=" * 80)
    print(f"Receiver: {receiver.name} ({receiver_ip})")
    print(f"Sender: {sender.name} ({sender_ip})")
    print(f"按 Ctrl+C 退出监控")
    print("=" * 80)
    print("")
    
    try:
        # 获取初始日志位置
        receiver_log_size = len(receiver.logs())
        sender_log_size = len(sender.logs())
        
        print("[开始监控，等待数据...]")
        print("")
        
        while True:
            # 读取Receiver新日志
            new_receiver_logs = receiver.logs(since=time.time()-1).decode('utf-8', errors='ignore')
            if new_receiver_logs.strip():
                for line in new_receiver_logs.strip().split('\n'):
                    if line.strip():
                        # 高亮显示关键信息
                        if any(keyword in line.lower() for keyword in ['received', 'packet', 'frame', 'data']):
                            print(f"[{format_time()}] 🔵 RECEIVER: {line}")
                        elif 'error' in line.lower() or 'failed' in line.lower():
                            print(f"[{format_time()}] ⚠️  RECEIVER ERROR: {line}")
                        else:
                            print(f"[{format_time()}] 📥 RECEIVER: {line}")
            
            # 读取Sender新日志
            new_sender_logs = sender.logs(since=time.time()-1).decode('utf-8', errors='ignore')
            if new_sender_logs.strip():
                for line in new_sender_logs.strip().split('\n'):
                    if line.strip():
                        # 高亮显示关键信息
                        if any(keyword in line.lower() for keyword in ['send', 'sending', 'action', 'bitrate']):
                            print(f"[{format_time()}] 🟢 SENDER: {line}")
                        elif 'error' in line.lower() or 'failed' in line.lower():
                            print(f"[{format_time()}] ⚠️  SENDER ERROR: {line}")
                        else:
                            print(f"[{format_time()}] 📤 SENDER: {line}")
            
            time.sleep(0.5)  # 每0.5秒检查一次
            
    except KeyboardInterrupt:
        print("\n\n监控已停止")

if __name__ == "__main__":
    monitor_containers()

