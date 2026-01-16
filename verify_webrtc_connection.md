# WebRTC 跨网络连接验证指南

## 📋 当前状态分析

根据你的输出：
- ✅ Receiver已成功启动
- ✅ 自动检测到公网IP: `115.156.134.225`
- ✅ TCP端口9999和9998已就绪
- ✅ UDP端口9999在监听
- ⚠️ **需要配置防火墙开放UDP端口范围**

## 🔍 为什么需要UDP端口？

### WebRTC的通信机制

WebRTC使用**双通道**通信：

1. **TCP通道（9999端口）**: 
   - 用于信令（signaling）
   - 交换SDP（Session Description Protocol）
   - 协商连接参数
   - **只能建立连接，不能传输媒体**

2. **UDP通道（动态端口）**:
   - 用于实际媒体传输（音频/视频数据）
   - 使用动态端口范围（通常10000-65535）
   - **这是真正的数据传输通道**

### 昨天的问题

如果只开放了TCP端口：
- ✅ Sender可以连接到Receiver（TCP信令成功）
- ✅ 可以交换SDP信息
- ❌ **但无法传输媒体数据（UDP被阻止）**
- ❌ 连接建立但看不到视频/音频

## ✅ 现在能否通信？

**答案：取决于防火墙配置**

### 当前配置状态

✅ **已完成**：
- Receiver在host网络模式运行
- TCP端口9999和9998已开放
- UDP端口9999在监听
- 公网IP已检测到：`115.156.134.225`

⚠️ **需要确认**：
- 防火墙是否开放UDP端口范围（10000-65535）

## 🚀 配置步骤

### 1. 检查当前防火墙状态

```bash
# 运行检查脚本
./check_firewall_webrtc.sh

# 或手动检查
sudo ufw status verbose
# 或
sudo iptables -L -n -v | grep -E "9999|9998|udp"
```

### 2. 配置防火墙（选择一种方法）

#### 方法A: UFW (Ubuntu/Debian推荐)

```bash
# 开放TCP端口
sudo ufw allow 9999/tcp
sudo ufw allow 9998/tcp

# 开放UDP端口范围（重要！）
sudo ufw allow 10000:65535/udp

# 如果UFW未启用，先启用
sudo ufw enable

# 检查状态
sudo ufw status verbose
```

#### 方法B: iptables

```bash
# 开放TCP端口
sudo iptables -A INPUT -p tcp --dport 9999 -j ACCEPT
sudo iptables -A INPUT -p tcp --dport 9998 -j ACCEPT

# 开放UDP端口范围（重要！）
sudo iptables -A INPUT -p udp --dport 10000:65535 -j ACCEPT

# 保存规则
sudo iptables-save > /etc/iptables/rules.v4
# 或
sudo netfilter-persistent save
```

#### 方法C: firewalld (CentOS/RHEL)

```bash
sudo firewall-cmd --permanent --add-port=9999/tcp
sudo firewall-cmd --permanent --add-port=9998/tcp
sudo firewall-cmd --permanent --add-port=10000-65535/udp
sudo firewall-cmd --reload
```

### 3. 验证配置

#### 从本地测试TCP连接

```bash
# 测试WebRTC信令端口
telnet 115.156.134.225 9999
# 或
nc -zv 115.156.134.225 9999

# 测试HTTP reset端口
curl http://115.156.134.225:9998/reset
```

#### 测试UDP端口（从本地）

```bash
# 注意：UDP是无连接的，这个测试可能不准确
# 但可以检查防火墙是否阻止
nc -u -v 115.156.134.225 10000
```

#### 在服务器端检查

```bash
# 检查端口监听状态
ss -tulnp | grep -E "9999|9998"

# 检查UDP端口
ss -ulnp | grep -E "9999|10000"
```

## 🔧 Sender配置

确保你的本地sender使用正确的receiver地址：

```python
# 在sender配置中
RECEIVER_IP = "115.156.134.225"  # 使用检测到的公网IP
RECEIVER_PORT = 9999
```

## 📊 连接流程验证

### 正常连接流程：

1. **信令阶段（TCP）**:
   ```
   Sender (本地) → TCP 9999 → Receiver (115.156.134.225)
   ✅ 交换SDP信息
   ✅ 协商媒体参数
   ```

2. **媒体传输阶段（UDP）**:
   ```
   Sender (本地) → UDP 动态端口 → Receiver (115.156.134.225)
   ✅ 传输音频/视频数据
   ✅ 实时媒体流
   ```

### 如果UDP端口未开放：

1. **信令阶段（TCP）**:
   ```
   ✅ 成功连接
   ✅ SDP交换成功
   ```

2. **媒体传输阶段（UDP）**:
   ```
   ❌ UDP数据包被防火墙阻止
   ❌ 无法传输媒体
   ❌ 连接建立但无视频/音频
   ```

## 🧪 完整测试步骤

### 1. 在服务器端

```bash
# 启动receiver
python -m pandia.agent.receiver_start --cid test123

# 检查容器状态
docker ps | grep receiver

# 检查端口监听
ss -tulnp | grep -E "9999|9998"
```

### 2. 配置防火墙

```bash
# 使用UFW
sudo ufw allow 10000:65535/udp
sudo ufw status verbose
```

### 3. 从本地测试

```bash
# 测试TCP连接
nc -zv 115.156.134.225 9999

# 启动sender（使用正确的receiver地址）
# 确保sender配置使用: 115.156.134.225:9999
```

### 4. 监控连接

在服务器端监控UDP流量：

```bash
# 监控UDP连接
sudo tcpdump -i any -n udp and portrange 10000-65535

# 或使用ss查看UDP连接
watch -n 1 'ss -unp | grep -E "10000|20000|30000"'
```

## ⚠️ 常见问题

### Q: TCP连接成功但看不到视频？

**A**: 这是典型的UDP端口未开放问题。检查防火墙是否开放UDP端口范围。

### Q: 如何确认UDP端口已开放？

**A**: 
1. 检查防火墙规则：`sudo ufw status verbose`
2. 从本地发送UDP测试包
3. 在服务器端监控UDP流量：`sudo tcpdump -i any udp`

### Q: UDP端口范围太大，安全吗？

**A**: 
- WebRTC需要动态端口，这是标准做法
- 可以限制范围（如10000-20000），但可能影响某些连接
- 建议使用应用层安全措施（TLS/DTLS）

## ✅ 检查清单

在测试连接前，确保：

- [ ] Receiver已启动并运行
- [ ] TCP端口9999和9998已开放
- [ ] **UDP端口范围10000-65535已开放**（重要！）
- [ ] 服务器可以访问STUN服务器（`stun.l.google.com`）
- [ ] Sender配置使用正确的receiver地址（`115.156.134.225`）
- [ ] 从本地可以访问服务器的TCP端口

## 🎯 总结

**当前状态**：
- ✅ 配置基本正确
- ⚠️ **需要配置防火墙开放UDP端口范围**

**下一步**：
1. 运行 `./check_firewall_webrtc.sh` 检查防火墙
2. 根据检查结果配置防火墙（开放UDP 10000-65535）
3. 从本地测试连接
4. 监控UDP流量确认数据传输

配置好UDP端口后，本地sender和服务器receiver应该可以正常通信了！


