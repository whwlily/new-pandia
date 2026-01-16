# Receiver 部署到另一台 Linux 主机的配置指南

## 📋 场景说明

- **Receiver**: 运行在另一台 Linux 主机上（不是服务器，可能是个人电脑、工作站等）
- **Sender**: 运行在本地
- **通信方式**: WebRTC

## 🔍 网络场景分析

### 场景1: 同一局域网（最简单）

```
┌─────────────────────────────────────────┐
│  同一局域网 (192.168.0.x)                │
│                                          │
│  ┌──────────────┐    ┌──────────────┐  │
│  │ 本地主机      │    │ 另一台主机    │  │
│  │ Sender       │◄──►│ Receiver     │  │
│  │ 192.168.0.10 │    │ 192.168.0.20 │  │
│  └──────────────┘    └──────────────┘  │
│                                          │
└─────────────────────────────────────────┘
```

**配置**：
- ✅ 使用内网IP即可（如 `192.168.0.20`）
- ✅ 只需配置防火墙
- ✅ 不需要网关端口转发
- ✅ 不需要公网IP

### 场景2: 不同网络（跨网络）

```
┌──────────────────┐         ┌──────────────────┐
│  本地网络         │         │  另一台主机网络   │
│  (如家庭网络)     │         │  (如办公室网络)   │
│                  │         │                  │
│  Sender          │         │  Receiver        │
│  192.168.1.10    │         │  192.168.0.20    │
└────────┬─────────┘         └────────┬─────────┘
         │                            │
         │ Internet                    │
         │                            │
   公网IP: xxx.xxx.xxx.xxx      公网IP: yyy.yyy.yyy.yyy
```

**配置**：
- ⚠️ 需要公网IP或VPN
- ⚠️ 需要网关端口转发（如果在NAT后面）
- ✅ 需要配置防火墙

## 🚀 配置步骤

### 步骤1: 确定网络场景

在另一台主机上运行：

```bash
# 查看网络配置
ip addr show | grep "inet " | grep -v "127.0.0.1"

# 查看公网IP
curl https://api.ipify.org

# 查看网关
ip route show default
```

**判断**：
- 如果两台主机在同一局域网（IP前三位相同，如都是 `192.168.0.x`）→ **场景1**
- 如果两台主机在不同网络 → **场景2**

### 步骤2: 在另一台主机上配置防火墙

```bash
# 开放WebRTC端口
sudo ufw allow 9999/tcp    # WebRTC信令
sudo ufw allow 9998/tcp    # HTTP reset
sudo ufw allow 10000:65535/udp  # WebRTC媒体端口

# 检查状态
sudo ufw status verbose
```

### 步骤3: 启动Receiver

#### 场景1: 同一局域网

```bash
# 在另一台主机上启动
python -m pandia.agent.receiver_start --cid my_receiver

# 查看输出的IP地址（应该是内网IP，如 192.168.0.20）
# 或者手动指定内网IP
python -m pandia.agent.receiver_start --cid my_receiver --server-address 192.168.0.20
```

#### 场景2: 不同网络

```bash
# 在另一台主机上启动
python -m pandia.agent.receiver_start --cid my_receiver

# 查看输出的公网IP
# 或者手动指定公网IP
python -m pandia.agent.receiver_start --cid my_receiver --server-address <公网IP>
```

**如果另一台主机在NAT后面**：
- 需要在网关配置端口转发
- 外部访问: `公网IP:9999` → 转发到: `内网IP:9999`

### 步骤4: 配置Sender

#### 场景1: 同一局域网

```python
# 在本地sender配置中
RECEIVER_IP = "192.168.0.20"  # 另一台主机的内网IP
RECEIVER_PORT = 9999
```

#### 场景2: 不同网络

```python
# 在本地sender配置中
RECEIVER_IP = "<另一台主机的公网IP>"  # 或域名
RECEIVER_PORT = 9999
```

## ✅ 验证连接

### 从本地测试

#### 场景1: 同一局域网

```bash
# 测试TCP连接
nc -zv 192.168.0.20 9999
curl http://192.168.0.20:9998/reset
```

#### 场景2: 不同网络

```bash
# 测试TCP连接
nc -zv <公网IP> 9999
curl http://<公网IP>:9998/reset
```

### 在另一台主机上检查

```bash
# 检查容器状态
docker ps | grep receiver

# 检查端口监听
ss -tulnp | grep -E "9999|9998"

# 查看容器日志
docker logs -f sb3_receiver_<cid>
```

## ⚠️ 常见问题

### Q1: 同一局域网，但无法连接？

**可能原因**：
1. 防火墙未开放
2. 主机防火墙阻止了连接
3. 网络隔离（VLAN等）

**解决方法**：
```bash
# 在另一台主机上检查防火墙
sudo ufw status verbose

# 检查端口是否监听
ss -tlnp | grep 9999
# 应该看到 0.0.0.0:9999 或 *:9999
```

### Q2: 不同网络，TCP连接成功但无法传输媒体？

**可能原因**：
1. UDP端口范围未开放
2. 网关UDP端口转发未配置
3. 对称NAT问题

**解决方法**：
```bash
# 检查UDP端口
sudo ufw status | grep udp

# 如果使用对称NAT，可能需要TURN服务器
```

### Q3: 如何判断是否在同一局域网？

```bash
# 在本地主机
ip addr show | grep "inet " | grep -v "127.0.0.1"
# 例如：inet 192.168.0.10/24

# 在另一台主机
ip addr show | grep "inet " | grep -v "127.0.0.1"
# 例如：inet 192.168.0.20/24

# 如果IP前三位相同（192.168.0），说明在同一局域网
```

## 📋 完整检查清单

### 基本配置

- [ ] Docker已安装（另一台主机）
- [ ] NVIDIA驱动和GPU支持（如果需要）
- [ ] `johnson163/pandia_receiver` 镜像已拉取
- [ ] 防火墙已配置（TCP 9999, 9998, UDP 10000-65535）
- [ ] Receiver已启动

### 网络配置

- [ ] 确定网络场景（同一局域网 vs 不同网络）
- [ ] 如果同一局域网：使用内网IP
- [ ] 如果不同网络：使用公网IP或VPN
- [ ] 如果在NAT后面：配置网关端口转发
- [ ] 从本地可以访问receiver的TCP端口

### Sender配置

- [ ] Sender配置使用正确的receiver地址
- [ ] 如果同一局域网：使用内网IP
- [ ] 如果不同网络：使用公网IP

## 🎯 快速部署（同一局域网场景）

```bash
# 在另一台主机上

# 1. 配置防火墙
sudo ufw allow 9999/tcp
sudo ufw allow 9998/tcp
sudo ufw allow 10000:65535/udp

# 2. 启动receiver
python -m pandia.agent.receiver_start --cid my_receiver

# 3. 记录输出的IP地址（内网IP）

# 4. 在本地配置sender使用该IP
```

## 🎯 快速部署（不同网络场景）

```bash
# 在另一台主机上

# 1. 配置防火墙
sudo ufw allow 9999/tcp
sudo ufw allow 9998/tcp
sudo ufw allow 10000:65535/udp

# 2. 检查是否在NAT后面
ip addr show | grep "inet " | grep -v "127.0.0.1"
curl https://api.ipify.org

# 3. 如果在NAT后面，配置网关端口转发
# （在网关管理界面配置）

# 4. 启动receiver
python -m pandia.agent.receiver_start --cid my_receiver

# 5. 记录输出的公网IP地址

# 6. 在本地配置sender使用该公网IP
```

## ✅ 总结

**如果只是另一台主机（不是服务器）**：

### 同一局域网场景：
- ✅ **最简单**：只需配置防火墙，使用内网IP
- ✅ **不需要**：公网IP、网关端口转发
- ✅ **应该没问题**

### 不同网络场景：
- ⚠️ **需要**：公网IP或VPN
- ⚠️ **可能需要**：网关端口转发（如果在NAT后面）
- ✅ **配置好后应该没问题**

**关键**：先确定是同一局域网还是不同网络，然后按相应场景配置。

