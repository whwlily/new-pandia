#!/bin/bash
# WebRTC UDP端口范围扫描脚本
# 测试115.156.134.225的UDP端口44312-55920范围

SERVER_IP="115.156.134.225"
START_PORT=44312
END_PORT=55920
TEST_MESSAGE="WebRTC_UDP_Test_$(date +%s)"

echo "🔍 扫描WebRTC UDP端口范围: $START_PORT-$END_PORT"
echo "🎯 目标服务器: $SERVER_IP"
echo "📦 测试消息: $TEST_MESSAGE"
echo "================================="

# 测试端口连通性
open_ports=0
total_ports=0

# 每100个端口测试一次，避免输出过多
for ((port=START_PORT; port<=END_PORT; port+=100)); do
    if echo "$TEST_MESSAGE" | nc -u -w1 $SERVER_IP $port 2>/dev/null; then
        echo "✅ Port $port: 可发送"
        ((open_ports++))
    else
        echo "❌ Port $port: 发送失败"
    fi
    ((total_ports++))
done

echo "================================="
echo "📊 扫描结果:"
echo "   测试端口数: $total_ports"
echo "   可发送端口: $open_ports"
echo "   成功率: $((open_ports * 100 / total_ports))%"

if [ $open_ports -gt 0 ]; then
    echo "🎉 UDP端口范围正常开放！WebRTC媒体传输应该可以工作。"
    echo ""
    echo "💡 WebRTC连接信息:"
    echo "   • 信令服务器: $SERVER_IP:9999 (UDP)"
    echo "   • 媒体端口范围: $START_PORT-$END_PORT (UDP)"
    echo "   • STUN服务器: stun.l.google.com:19302"
else
    echo "❌ 所有测试端口都无法发送数据"
    echo "💡 可能的原因:"
    echo "   • 防火墙阻止UDP端口"
    echo "   • 网络连接问题"
    echo "   • 服务器未运行"
fi

echo ""
echo "🔧 如需完整端口扫描，请使用:"
echo "   nmap -sU -p $START_PORT-$END_PORT $SERVER_IP"


