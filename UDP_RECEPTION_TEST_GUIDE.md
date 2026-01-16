# 🔍 Pandia UDP端口接收测试指南

## 🎯 测试目标

测试您的Pandia receiver容器是否能**接收**来自外部的UDP数据包。这对于WebRTC媒体传输至关重要。

## 📋 测试原理

1. **服务器端**: 运行UDP监听服务器，绑定到WebRTC媒体端口范围
2. **客户端**: 从外部发送UDP数据包到这些端口
3. **验证**: 检查服务器是否接收到数据包

## 🚀 快速测试步骤

### 步骤1: 在服务器上启动UDP接收测试

```bash
cd /data2/wuhw/Workspace/Pandia

# 启动UDP接收测试服务器（测试关键端口）
python test_udp_reception.py --ports 44312 45000 50000 55000 55920
```

启动后会显示：
```
🚀 启动UDP接收测试服务器
📡 监听端口范围: 44312-55920
🎯 测试端口: [44312, 45000, 50000, 55000, 55920]
🌐 服务器IP: 115.156.134.225
```

### 步骤2: 从外部发送UDP测试数据包

在**另一台机器**上运行：

```bash
cd /data2/wuhw/Workspace/Pandia

# 测试单个端口
python send_udp_test.py --host 115.156.134.225 --port 44312

# 测试多个端口
python send_udp_test.py --host 115.156.134.225 --ports 44312 45000 50000 55000 55920

# 连续发送测试（按Ctrl+C停止）
python send_udp_test.py --host 115.156.134.225 --port 44312 --continuous
```

### 步骤3: 观察服务器接收结果

服务器会实时显示接收到的数据包：
```
📦 [14:30:25.123] 端口44312 收到来自 192.168.1.100:54321 的数据包
   📄 数据: 'UDP Reception Test Packet #1 [ID:1234] 14:30:25' (45 字节)
```

## 🛠️ 命令行工具测试

### 使用netcat (Linux/Mac)
```bash
# 发送UDP数据包
echo "Test from netcat" | nc -u 115.156.134.225 44312

# 或者使用ncat
echo "Test from ncat" | ncat -u 115.156.134.225 44312
```

### 使用PowerShell (Windows)
```powershell
$udpClient = New-Object System.Net.Sockets.UdpClient
$udpClient.Connect("115.156.134.225", 44312)
$bytes = [System.Text.Encoding]::ASCII.GetBytes("Test from PowerShell")
$udpClient.Send($bytes, $bytes.Length)
$udpClient.Close()
```

### 使用Python (跨平台)
```python
import socket
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.sendto(b"Test from Python", ("115.156.134.225", 44312))
sock.close()
```

## 📊 测试结果解读

### ✅ 成功情况
```
📦 [14:30:25.123] 端口44312 收到来自 192.168.1.100:54321 的数据包
   📄 数据: 'UDP Reception Test Packet #1' (32 字节)

📊 UDP接收测试统计:
✅ 端口 44312: 5 个数据包, 160 字节
🎉 成功接收到外部UDP数据包！端口接收能力正常。
```

### ❌ 失败情况
```
📊 UDP接收测试统计:
⏳ 端口 44312: 0 个数据包, 0 字节
⏳ 尚未接收到数据包，请从外部发送测试数据。
```

## 🔧 故障排除

### 如果接收失败

1. **检查防火墙**
   ```bash
   # 检查UDP端口是否开放（需要管理员权限）
   sudo iptables -L INPUT -n | grep "dpt:44312"

   # 如果没有规则，添加：
   sudo iptables -I INPUT -p udp --dport 44312 -j ACCEPT
   ```

2. **检查服务器进程**
   ```bash
   # 确认UDP接收测试服务器正在运行
   ps aux | grep test_udp_reception

   # 检查端口绑定
   netstat -uln | grep :44312
   ```

3. **检查网络连通性**
   ```bash
   # 测试基本UDP连通性
   python send_udp_test.py --host 115.156.134.225 --port 44312 --message "Basic connectivity test"
   ```

4. **检查外部网络**
   ```bash
   # 从外部确认能访问服务器
   ping 115.156.134.225

   # 检查是否有VPN或代理干扰
   ```

## 🎯 WebRTC相关测试

### 测试WebRTC信令端口 (9999)
```bash
# 服务器端
python test_udp_reception.py --ports 9999

# 客户端
python send_udp_test.py --host 115.156.134.225 --port 9999 --message "WebRTC Signaling Test"
```

### 测试完整媒体端口范围
```bash
# 测试更多端口（可能需要一些时间）
python test_udp_reception.py --ports $(seq 44312 1000 55920)
```

## 💡 重要说明

1. **UDP特性**: UDP是无连接协议，接收测试需要服务器主动监听端口
2. **端口范围**: WebRTC使用动态端口，测试覆盖主要范围即可
3. **防火墙**: 确保UDP端口在服务器防火墙中开放
4. **网络环境**: 测试应在与实际使用相同的网络环境中进行

## 📈 性能测试

### 测试数据包接收率
```bash
# 发送大量数据包测试
python send_udp_test.py --host 115.156.134.225 --port 44312 --count 100 --delay 0.1

# 服务器会显示接收统计
```

### 测试并发端口
```bash
# 同时测试多个端口
python test_udp_reception.py --ports 44312 44313 44314 44315 44316 &
sleep 2
python send_udp_test.py --host 115.156.134.225 --ports 44312 44313 44314 44315 44316
```

## 🎉 成功标准

- ✅ 服务器能接收来自外部IP的数据包
- ✅ 数据包内容完整无损
- ✅ 多个端口都能正常接收
- ✅ 接收延迟在合理范围内（<100ms）

如果所有测试都通过，说明您的Pandia receiver的UDP端口接收能力完全正常！


