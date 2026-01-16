# 跨网络 WebRTC 连接配置指南

## 📋 场景说明

- **Receiver**: 运行在远程服务器端
- **Sender**: 运行在本地
- **通信方式**: WebRTC

## ✅ 当前配置是否满足需求

### 已满足的条件

1. ✅ **Host 网络模式**: 简化 UDP 端口处理
2. ✅ **公共 STUN 服务器**: 使用 `stun.l.google.com` 进行 NAT 穿透
3. ✅ **自动检测公网 IP**: 代码会自动尝试获取服务器公网 IP

### 需要配置的部分

1. ⚠️ **防火墙规则**: 需要开放必要的端口
2. ⚠️ **服务器地址**: 建议手动指定服务器地址（IP 或域名）

## 🚀 快速开始

### 1. 在服务器端启动 Receiver

```bash
# 方法1: 自动检测公网IP
python pandia/agent/receiver_start.py --cid my_receiver

# 方法2: 手动指定服务器地址（推荐）
python pandia/agent/receiver_start.py --cid my_receiver --server-address 123.45.67.89

# 方法3: 使用域名
python pandia/agent/receiver_start.py --cid my_receiver --server-address receiver.example.com
```

### 2. 配置防火墙

#### 使用 UFW (Ubuntu/Debian)

```bash
# 开放 WebRTC 信令端口 (TCP)
sudo ufw allow 9999/tcp
sudo ufw allow 9998/tcp

# 开放 WebRTC 媒体端口范围 (UDP)
# WebRTC 使用动态 UDP 端口，通常范围是 10000-65535
sudo ufw allow 10000:65535/udp

# 或者更保守的范围（如果知道具体范围）
sudo ufw allow 10000:20000/udp
```

#### 使用 iptables

```bash
# 开放 TCP 端口
sudo iptables -A INPUT -p tcp --dport 9999 -j ACCEPT
sudo iptables -A INPUT -p tcp --dport 9998 -j ACCEPT

# 开放 UDP 端口范围
sudo iptables -A INPUT -p udp --dport 10000:65535 -j ACCEPT

# 保存规则（根据系统不同）
sudo iptables-save > /etc/iptables/rules.v4
# 或
sudo netfilter-persistent save
```

#### 使用 firewalld (CentOS/RHEL)

```bash
# 开放 TCP 端口
sudo firewall-cmd --permanent --add-port=9999/tcp
sudo firewall-cmd --permanent --add-port=9998/tcp

# 开放 UDP 端口范围
sudo firewall-cmd --permanent --add-port=10000-65535/udp

# 重载防火墙
sudo firewall-cmd --reload
```

### 3. 验证端口开放

```bash
# 检查 TCP 端口
nc -zv <server_ip> 9999
nc -zv <server_ip> 9998

# 检查 UDP 端口（从本地测试）
# 注意：UDP 是无连接的，这个测试可能不准确
nc -u -v <server_ip> 10000
```

### 4. 在本地配置 Sender

确保 sender 配置使用正确的 receiver 地址：

```python
# 在 sender 配置中使用服务器地址
RECEIVER_IP = "123.45.67.89"  # 或域名
RECEIVER_PORT = 9999
```

## 🔍 检查连接状态

### 在服务器端检查

```bash
# 检查容器是否运行
docker ps | grep receiver

# 检查端口监听状态
ss -tuln | grep 9999
ss -tuln | grep 9998

# 检查 UDP 端口
ss -uln | grep -E ':(10[0-9]{3}|[2-9][0-9]{4})'

# 查看 receiver 日志
docker logs -f sb3_receiver_<cid>
```

### 从本地测试连接

```bash
# 测试 TCP 连接（信令端口）
telnet <server_ip> 9999

# 或使用 nc
nc -zv <server_ip> 9999

# 测试 HTTP reset 端口
curl http://<server_ip>:9998
```

## ⚠️ 常见问题

### 1. 无法建立 WebRTC 连接

**可能原因：**
- 防火墙未开放 UDP 端口范围
- STUN 服务器无法访问
- NAT 类型过于严格（对称 NAT）

**解决方案：**
- 检查防火墙规则
- 确保服务器可以访问 `stun.l.google.com`
- 考虑使用 TURN 服务器（如果 STUN 失败）

### 2. 只能建立信令连接，无法传输媒体

**可能原因：**
- UDP 端口范围未开放
- 防火墙阻止了 UDP 流量

**解决方案：**
- 检查 UDP 端口范围是否开放
- 使用 `tcpdump` 或 `wireshark` 检查 UDP 流量

### 3. 自动检测的 IP 不正确

**解决方案：**
- 使用 `--server-address` 参数手动指定服务器地址
- 如果使用域名，确保 DNS 解析正确

## 📊 网络架构图

```
┌─────────────────────────────────────────────────┐
│           本地 (Sender)                         │
│                                                 │
│  ┌──────────────┐                              │
│  │   Sender     │                              │
│  │  Container   │                              │
│  └──────┬───────┘                              │
│         │                                      │
│         │ WebRTC (TCP 9999 + UDP)              │
│         │                                      │
└─────────┼──────────────────────────────────────┘
          │
          │ Internet
          │
          │ STUN: stun.l.google.com
          │
┌─────────┼──────────────────────────────────────┐
│         │                                      │
│         │ WebRTC (TCP 9999 + UDP)              │
│         │                                      │
│  ┌──────▼───────┐                             │
│  │   Receiver    │                             │
│  │  Container    │                             │
│  │ (Host Network)│                             │
│  └──────────────┘                             │
│                                                 │
│           服务器端                              │
└─────────────────────────────────────────────────┘
```

## 🔧 高级配置

### 使用自定义 STUN 服务器

```bash
python pandia/agent/receiver_start.py \
    --cid my_receiver \
    --server-address 123.45.67.89 \
    --stun-public-ip stun1.l.google.com
```

### 使用 TURN 服务器（如果需要）

如果 STUN 无法穿透 NAT，需要配置 TURN 服务器：

```bash
# 在 receiver 容器中设置 TURN 服务器环境变量
docker exec sb3_receiver_<cid> \
    export TURN_SERVER=turn.example.com:3478
```

## 📝 检查清单

在启动跨网络连接前，确保：

- [ ] Receiver 容器已启动并运行
- [ ] 服务器防火墙已开放 TCP 9998, 9999
- [ ] 服务器防火墙已开放 UDP 端口范围（10000-65535）
- [ ] 服务器可以访问 STUN 服务器（`stun.l.google.com`）
- [ ] 服务器公网 IP 或域名已配置
- [ ] Sender 配置使用正确的 receiver 地址
- [ ] 从本地可以访问服务器的 TCP 端口（9999, 9998）

## 🆘 故障排查命令

```bash
# 1. 检查容器状态
docker ps -a | grep receiver

# 2. 检查端口监听
ss -tulnp | grep -E '9999|9998'

# 3. 检查防火墙规则
sudo ufw status verbose
# 或
sudo iptables -L -n -v

# 4. 检查网络连接
netstat -an | grep -E '9999|9998'

# 5. 查看容器日志
docker logs sb3_receiver_<cid>

# 6. 测试 STUN 服务器连接
curl -v stun.l.google.com:19302
```


