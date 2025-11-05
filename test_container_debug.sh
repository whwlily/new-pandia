#!/bin/bash
# 测试容器内容并诊断问题

echo "=== 测试 Receiver 容器 ==="
docker run --rm \
  --network sb3_net \
  -v /data2/wuhw/Workspace/Pandia/containers/receiver:/app/receiver_scripts:ro \
  --env STUN_NAME=sb3_stun \
  --env PYTHONPATH=/app/receiver_scripts:/app \
  johnson163/pandia_receiver \
  python3 -c "
import os
print('STUN_NAME:', os.getenv('STUN_NAME'))
print('PYTHONPATH:', os.getenv('PYTHONPATH'))

# 检查可执行文件
for exe in ['/app/peerconnection_client_headless_Release', 
            '/app/peerconnection_client_headless_Default',
            '/app/peerconnection_client_headless']:
    if os.path.exists(exe):
        print(f'找到可执行文件: {exe}')
        break
else:
    print('错误：找不到可执行文件')

# 检查 controller.py
controller_path = '/app/receiver_scripts/controller.py'
if os.path.exists(controller_path):
    print(f'找到 controller.py: {controller_path}')
else:
    print(f'错误：找不到 {controller_path}')

# 测试 STUN 解析
import socket
try:
    stun_ip = socket.gethostbyname('sb3_stun')
    print(f'STUN IP: {stun_ip}')
except Exception as e:
    print(f'STUN 解析失败: {e}')
"

echo ""
echo "=== 测试 Sender 容器 ==="
docker run --rm \
  --network sb3_net \
  -v /data2/wuhw/Workspace/Pandia/containers/sender:/app/sender_scripts:ro \
  --env PYTHONPATH=/app/sender_scripts:/app \
  johnson163/pandia_sender \
  python3 -c "
import os
print('PYTHONPATH:', os.getenv('PYTHONPATH'))

# 检查 sb3_client_emulator
import sys
sys.path.insert(0, '/app/sender_scripts')
try:
    import sb3_client_emulator
    print('成功导入 sb3_client_emulator')
except Exception as e:
    print(f'导入失败: {e}')
"



