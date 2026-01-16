#!/bin/bash
# Quick UDP fix for Pandia WebRTC - Run with sudo
# Usage: sudo bash quick_fix.sh

echo "🔧 Quick UDP Port Fix for Pandia WebRTC"
echo "========================================"

# Fix ephemeral port range
echo "📊 Fixing UDP ephemeral port range..."
echo "10000 65535" > /proc/sys/net/ipv4/ip_local_port_range

# Make it persistent
echo "net.ipv4.ip_local_port_range = 10000 65535" >> /etc/sysctl.conf

echo "✅ Port range fixed: $(cat /proc/sys/net/ipv4/ip_local_port_range)"
echo "✅ Configuration saved to /etc/sysctl.conf"

echo ""
echo "🎉 UDP ports should now work for WebRTC!"
echo "🚀 Start your receiver:"
echo "   python pandia/agent/receiver_start.py --server-address YOUR_IP"


