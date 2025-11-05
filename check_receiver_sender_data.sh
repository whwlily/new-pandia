#!/bin/bash
# 检查Receiver和Sender之间的数据收发

echo "=========================================="
echo "检查Receiver和Sender数据收发"
echo "=========================================="

# 获取最新的容器名称
RECEIVER_CONTAINER=$(docker ps --filter "name=sb3_receiver" --format "{{.Names}}" | tail -1)
SENDER_CONTAINER=$(docker ps --filter "name=sb3_sender" --format "{{.Names}}" | tail -1)

if [ -z "$RECEIVER_CONTAINER" ] || [ -z "$SENDER_CONTAINER" ]; then
    echo "❌ 未找到运行中的容器"
    echo "   请确保测试环境正在运行"
    exit 1
fi

echo "Receiver容器: $RECEIVER_CONTAINER"
echo "Sender容器: $SENDER_CONTAINER"
echo ""

# 获取IP地址
RECEIVER_IP=$(docker inspect $RECEIVER_CONTAINER --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')
SENDER_IP=$(docker inspect $SENDER_CONTAINER --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')

echo "Receiver IP: $RECEIVER_IP"
echo "Sender IP: $SENDER_IP"
echo ""

# 1. 检查Receiver进程状态
echo "=========================================="
echo "1. Receiver进程状态"
echo "=========================================="
docker exec $RECEIVER_CONTAINER ps aux | grep -E "peerconnection|controller" | grep -v grep

echo ""
echo "=========================================="
echo "2. Sender进程状态"
echo "=========================================="
docker exec $SENDER_CONTAINER ps aux | grep -E "peerconnection|sb3_client" | grep -v grep

# 2. 检查Receiver端口监听
echo ""
echo "=========================================="
echo "3. Receiver端口监听状态"
echo "=========================================="
docker exec $RECEIVER_CONTAINER netstat -tuln 2>/dev/null | grep -E "999[89]|LISTEN" || \
docker exec $RECEIVER_CONTAINER ss -tuln 2>/dev/null | grep -E "999[89]|LISTEN"

# 3. 检查WebRTC连接
echo ""
echo "=========================================="
echo "4. WebRTC连接状态（查看日志）"
echo "=========================================="
echo "Receiver最近日志（查看接收信息）:"
docker logs $RECEIVER_CONTAINER --tail 15 | grep -v "^$"

echo ""
echo "Sender最近日志（查看发送信息）:"
docker logs $SENDER_CONTAINER --tail 15 | grep -v "^$"

# 4. 检查数据包传输（如果可能）
echo ""
echo "=========================================="
echo "5. 网络连接测试"
echo "=========================================="
echo "从Sender ping Receiver:"
docker exec $SENDER_CONTAINER ping -c 2 $RECEIVER_IP 2>/dev/null || echo "ping失败（可能需要安装ping）"

# 5. 检查Receiver日志文件
echo ""
echo "=========================================="
echo "6. Receiver WebRTC日志文件"
echo "=========================================="
LOG_FILES=$(docker exec $RECEIVER_CONTAINER find /tmp -name "*peerconnection*" -o -name "*receiver*.log" 2>/dev/null | head -3)
if [ -n "$LOG_FILES" ]; then
    echo "找到日志文件:"
    for log in $LOG_FILES; do
        echo "  - $log"
        docker exec $RECEIVER_CONTAINER tail -5 "$log" 2>/dev/null | head -3
    done
else
    echo "未找到日志文件（可能在/tmp目录）"
fi

# 6. 检查Socket通信
echo ""
echo "=========================================="
echo "7. 检查Socket文件（在主机上）"
echo "=========================================="
OBS_SOCKETS=$(ls -la /tmp/*_obs.sock 2>/dev/null | head -3)
CTRL_SOCKETS=$(ls -la /tmp/*_ctrl.sock 2>/dev/null | head -3)

if [ -n "$OBS_SOCKETS" ]; then
    echo "观测Socket文件:"
    echo "$OBS_SOCKETS"
fi

if [ -n "$CTRL_SOCKETS" ]; then
    echo "控制Socket文件:"
    echo "$CTRL_SOCKETS"
fi

echo ""
echo "=========================================="
echo "8. 实时监控（按Ctrl+C退出）"
echo "=========================================="
echo "提示: 在另一个终端运行测试以查看实时数据"
echo ""
echo "查看Receiver实时日志:"
echo "  docker logs -f $RECEIVER_CONTAINER"
echo ""
echo "查看Sender实时日志:"
echo "  docker logs -f $SENDER_CONTAINER"
echo ""

# 总结
echo "=========================================="
echo "验证建议"
echo "=========================================="
echo "1. Receiver应该有peerconnection_client_headless_Release进程运行"
echo "2. Sender应该有sb3_client_emulator进程运行"
echo "3. Receiver应该监听9998（HTTP）和9999（WebRTC）端口"
echo "4. 日志中应该看到数据收发活动"
echo "5. 运行env.step()时应该看到观测数据和奖励"
echo ""

