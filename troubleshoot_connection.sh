#!/bin/bash
# Pandia WebRTC连接故障排除脚本

echo "🔍 Pandia WebRTC连接故障排除"
echo "================================="

SERVER_IP="115.156.134.225"
echo "🎯 目标服务器: $SERVER_IP"

echo ""
echo "1️⃣ 检查本地服务状态..."
docker ps | grep sb3_receiver && echo "✅ Receiver容器运行正常" || echo "❌ Receiver容器未运行"

echo ""
echo "2️⃣ 检查端口监听状态..."
netstat -tlnp 2>/dev/null | grep :9999 && echo "✅ TCP 9999端口正在监听" || echo "❌ TCP 9999端口未监听"
netstat -tlnp 2>/dev/null | grep :9998 && echo "✅ TCP 9998端口正在监听" || echo "❌ TCP 9998端口未监听"

echo ""
echo "3️⃣ 测试本地连通性..."
nc -zv localhost 9999 2>/dev/null && echo "✅ 本地TCP 9999连接成功" || echo "❌ 本地TCP 9999连接失败"
nc -zv localhost 9998 2>/dev/null && echo "✅ 本地TCP 9998连接成功" || echo "❌ 本地TCP 9998连接失败"

echo ""
echo "4️⃣ 测试外部连通性..."
echo "   TCP 9999: $(nc -zv $SERVER_IP 9999 2>&1 | grep -o "succeeded\|failed" || echo "测试失败")"
echo "   TCP 9998: $(nc -zv $SERVER_IP 9998 2>&1 | grep -o "succeeded\|failed" || echo "测试失败")"

echo ""
echo "5️⃣ 检查网络接口..."
ip route show | head -3

echo ""
echo "🔧 修复建议:"
echo "如果外部连接失败，请让系统管理员执行："
echo "  sudo iptables -I INPUT -p tcp --dport 9999 -j ACCEPT"
echo "  sudo iptables -I INPUT -p tcp --dport 9998 -j ACCEPT"
echo "  sudo iptables -I INPUT -p udp --dport 44312:55920 -j ACCEPT"

echo ""
echo "📞 如需进一步帮助，请提供上述测试的完整输出"


