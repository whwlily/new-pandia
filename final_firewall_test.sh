#!/bin/bash
# 最终防火墙UDP接收测试

echo "🔥 最终防火墙UDP接收测试"
echo "=========================="

SERVER_IP="115.156.134.225"
TEST_PORT=44312

echo "🎯 测试目标: $SERVER_IP:$TEST_PORT (UDP)"
echo ""

# 步骤1: 启动接收服务器
echo "📡 步骤1: 启动UDP接收服务器..."
python3 test_udp_reception.py --ports $TEST_PORT > firewall_test_server.log 2>&1 &
SERVER_PID=$!
echo "服务器PID: $SERVER_PID"
sleep 3

# 步骤2: 发送本地测试
echo ""
echo "🏠 步骤2: 本地测试 (验证服务器工作)..."
python3 send_udp_test.py --host 127.0.0.1 --port $TEST_PORT --message "Local Test" --count 1 >/dev/null 2>&1
sleep 2

# 检查本地接收结果
LOCAL_RECEIVED=$(grep -c "收到" firewall_test_server.log 2>/dev/null || echo "0")
echo "本地接收结果: $LOCAL_RECEIVED 个数据包"

# 步骤3: 发送外部测试
echo ""
echo "🌐 步骤3: 外部测试 (验证防火墙)..."
echo "📤 发送外部UDP数据包..."
python3 send_udp_test.py --host $SERVER_IP --port $TEST_PORT --message "Firewall Test" --count 3 >/dev/null 2>&1
sleep 5

# 步骤4: 检查接收结果
echo ""
echo "📊 步骤4: 分析结果..."
EXTERNAL_RECEIVED=$(grep -c "Firewall Test" firewall_test_server.log 2>/dev/null || echo "0")
TOTAL_RECEIVED=$(grep -c "收到" firewall_test_server.log 2>/dev/null || echo "0")

echo "测试结果:"
echo "• 本地数据包接收: $LOCAL_RECEIVED"
echo "• 外部数据包接收: $((TOTAL_RECEIVED - LOCAL_RECEIVED))"
echo "• 总接收数据包: $TOTAL_RECEIVED"

# 停止服务器
kill $SERVER_PID 2>/dev/null
sleep 1

echo ""
echo "🔥 防火墙诊断结论:"
echo "=========================="

EXTERNAL_COUNT=$((TOTAL_RECEIVED - LOCAL_RECEIVED))

if [ "$LOCAL_RECEIVED" -gt 0 ] && [ "$EXTERNAL_COUNT" -gt 0 ]; then
    echo "✅ 防火墙配置正确！"
    echo "✅ UDP端口可以接收外部数据包"
    echo "✅ WebRTC媒体传输应该正常工作"
elif [ "$LOCAL_RECEIVED" -gt 0 ] && [ "$EXTERNAL_COUNT" -eq 0 ]; then
    echo "❌ 防火墙阻止外部UDP数据包！"
    echo "❌ 需要开放UDP端口 44312-55920"
    echo "💡 建议管理员执行:"
    echo "   sudo iptables -I INPUT -p udp --dport 44312:55920 -j ACCEPT"
else
    echo "❓ 测试结果不确定"
    echo "💡 可能需要重新运行测试"
fi

echo ""
echo "📄 详细日志保存在: firewall_test_server.log"
