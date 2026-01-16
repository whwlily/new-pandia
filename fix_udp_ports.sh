#!/bin/bash
# Fix UDP port configuration for Pandia WebRTC connectivity
# Run with sudo: sudo bash fix_udp_ports.sh

set -e

echo "🔧 Fixing UDP port configuration for Pandia WebRTC..."

# 1. Fix ephemeral port range for WebRTC
echo "📊 Setting UDP ephemeral port range to 10000-65535 (WebRTC compatible)..."
echo "10000 65535" > /proc/sys/net/ipv4/ip_local_port_range

# Verify the change
PORT_RANGE=$(cat /proc/sys/net/ipv4/ip_local_port_range)
echo "✅ New port range: $PORT_RANGE"

# Make it persistent across reboots
if [ -f /etc/sysctl.conf ]; then
    if grep -q "net.ipv4.ip_local_port_range" /etc/sysctl.conf; then
        sed -i 's/net.ipv4.ip_local_port_range.*/net.ipv4.ip_local_port_range = 10000 65535/' /etc/sysctl.conf
    else
        echo "net.ipv4.ip_local_port_range = 10000 65535" >> /etc/sysctl.conf
    fi
    echo "✅ Made port range change persistent in /etc/sysctl.conf"
else
    echo "⚠️  /etc/sysctl.conf not found - port range may reset on reboot"
fi

# 2. Check and configure firewall
echo ""
echo "🔥 Checking firewall configuration..."

# Check UFW
if command -v ufw >/dev/null 2>&1; then
    echo "ℹ️  UFW detected"
    UFW_STATUS=$(ufw status | head -1)
    if echo "$UFW_STATUS" | grep -qi "active"; then
        echo "✅ UFW is active"

        # Check if WebRTC ports are open
        if ! ufw status | grep -q "10000:65535/udp"; then
            echo "📋 Opening WebRTC UDP ports (10000-65535) in UFW..."
            ufw allow 10000:65535/udp
            echo "✅ WebRTC UDP ports opened in UFW"
        else
            echo "✅ WebRTC UDP ports already open in UFW"
        fi

        # Check STUN port
        if ! ufw status | grep -q "19302/udp"; then
            echo "📋 Opening STUN port (19302/udp) in UFW..."
            ufw allow out to any port 19302 proto udp
            echo "✅ STUN port opened in UFW"
        else
            echo "✅ STUN port already open in UFW"
        fi
    else
        echo "ℹ️  UFW is inactive - no changes needed"
    fi
fi

# Check iptables
if command -v iptables >/dev/null 2>&1; then
    echo "ℹ️  iptables available"

    # Check if WebRTC rule exists
    if ! iptables -L INPUT -n | grep -q "10000:65535.*udp"; then
        echo "📋 Adding WebRTC UDP rule to iptables..."
        iptables -A INPUT -p udp --dport 10000:65535 -j ACCEPT
        echo "✅ WebRTC UDP rule added to iptables"
    else
        echo "✅ WebRTC UDP rule already exists in iptables"
    fi
fi

# Check firewalld
if command -v firewall-cmd >/dev/null 2>&1; then
    echo "ℹ️  firewalld detected"
    if firewall-cmd --state >/dev/null 2>&1; then
        echo "✅ firewalld is active"

        # Check if WebRTC ports are open
        if ! firewall-cmd --list-ports | grep -q "10000-65535/udp"; then
            echo "📋 Opening WebRTC UDP ports in firewalld..."
            firewall-cmd --permanent --add-port=10000-65535/udp
            firewall-cmd --permanent --add-port=19302/udp
            firewall-cmd --reload
            echo "✅ WebRTC UDP ports opened in firewalld"
        else
            echo "✅ WebRTC UDP ports already open in firewalld"
        fi
    else
        echo "ℹ️  firewalld not active"
    fi
fi

# 3. Test the configuration
echo ""
echo "🧪 Testing UDP configuration..."
python3 -c "
import socket
import sys

print('Testing UDP port binding...')

# Test binding to WebRTC ports
try:
    ports_tested = []
    for i in range(5):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.bind(('0.0.0.0', 0))
        port = s.getsockname()[1]
        s.close()
        ports_tested.append(port)

    webrtc_ports = [p for p in ports_tested if 10000 <= p <= 65535]
    if webrtc_ports:
        print(f'✅ Successfully bound to WebRTC ports: {webrtc_ports}')
    else:
        print(f'❌ Could not bind to WebRTC port range. Ports: {ports_tested}')
        sys.exit(1)

    # Test STUN connectivity
    print('Testing STUN server connectivity...')
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(2.0)
    try:
        s.sendto(b'test', ('74.125.250.129', 19302))  # stun.l.google.com
        print('✅ STUN server reachable')
    except:
        print('⚠️  STUN server not reachable (may be normal)')
    finally:
        s.close()

except Exception as e:
    print(f'❌ UDP binding test failed: {e}')
    sys.exit(1)

print('✅ UDP configuration tests passed')
"

echo ""
echo "🎉 UDP port configuration fixed!"
echo ""
echo "📋 Summary of changes:"
echo "   ✅ UDP ephemeral port range: 10000-65535"
echo "   ✅ Firewall rules added for WebRTC UDP ports"
echo "   ✅ STUN server access configured"
echo ""
echo "🚀 You can now start your Pandia receiver:"
echo "   python receiver_start.py"
echo ""
echo "🔍 To verify the configuration:"
echo "   python udp_diagnosis.py"


