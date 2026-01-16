#!/bin/bash
# WebRTC防火墙检查和配置脚本

echo "=== WebRTC 防火墙配置检查 ==="
echo ""

# 检查UFW状态
if command -v ufw &> /dev/null; then
    echo "1. 检查 UFW 防火墙状态:"
    sudo ufw status verbose | grep -E "9999|9998|10000|Status" || echo "   UFW未启用或未配置相关规则"
    echo ""
fi

# 检查iptables规则
if command -v iptables &> /dev/null; then
    echo "2. 检查 iptables 规则 (TCP 9999, 9998):"
    sudo iptables -L INPUT -n -v | grep -E "9999|9998" || echo "   未找到相关规则"
    echo ""
    
    echo "3. 检查 iptables 规则 (UDP 端口范围):"
    sudo iptables -L INPUT -n -v | grep -E "10000|udp" | head -5 || echo "   未找到UDP端口范围规则"
    echo ""
fi

# 检查端口监听状态
echo "4. 检查端口监听状态:"
echo "   TCP 9999 (WebRTC信令):"
ss -tlnp | grep :9999 || echo "   未监听"
echo "   TCP 9998 (HTTP reset):"
ss -tlnp | grep :9998 || echo "   未监听"
echo "   UDP 9999:"
ss -ulnp | grep :9999 || echo "   未监听"
echo ""

# 检查firewalld (CentOS/RHEL)
if command -v firewall-cmd &> /dev/null; then
    echo "5. 检查 firewalld 状态:"
    sudo firewall-cmd --list-all | grep -E "9999|9998|10000" || echo "   未找到相关规则"
    echo ""
fi

echo "=== 配置建议 ==="
echo ""
echo "如果上述检查显示端口未开放，请执行以下命令："
echo ""
echo "# 使用 UFW (Ubuntu/Debian):"
echo "sudo ufw allow 9999/tcp"
echo "sudo ufw allow 9998/tcp"
echo "sudo ufw allow 10000:65535/udp"
echo ""
echo "# 使用 iptables:"
echo "sudo iptables -A INPUT -p tcp --dport 9999 -j ACCEPT"
echo "sudo iptables -A INPUT -p tcp --dport 9998 -j ACCEPT"
echo "sudo iptables -A INPUT -p udp --dport 10000:65535 -j ACCEPT"
echo "sudo iptables-save > /etc/iptables/rules.v4"
echo ""
echo "# 使用 firewalld (CentOS/RHEL):"
echo "sudo firewall-cmd --permanent --add-port=9999/tcp"
echo "sudo firewall-cmd --permanent --add-port=9998/tcp"
echo "sudo firewall-cmd --permanent --add-port=10000-65535/udp"
echo "sudo firewall-cmd --reload"
echo ""


