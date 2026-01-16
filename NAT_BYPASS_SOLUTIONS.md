# 无sudo权限下的NAT/端口转发解决方案

## 📋 问题分析

**场景**：
- Receiver在主机B (192.168.0.168)，无sudo权限
- 需要通过主机A (115.156.134.79) 访问Receiver
- 无法在主机A上配置iptables端口转发

## 🔧 解决方案

### 方案1: SSH隧道（推荐，无需sudo）

**原理**：通过SSH建立隧道，将外部访问转发到内网

#### 在主机A上建立SSH隧道

```bash
# 从主机A建立到主机B的SSH隧道
# 将外部访问 115.156.134.79:9999 转发到 192.168.0.168:9999

ssh -N -L 9999:192.168.0.168:9999 -L 9998:192.168.0.168:9998 user@localhost
# 或者如果主机A可以SSH到主机B
ssh -N -L 9999:192.168.0.168:9999 -L 9998:192.168.0.168:9998 user@192.168.0.168
```

**优点**：
- ✅ 不需要sudo权限
- ✅ 不需要修改iptables
- ✅ 配置简单
- ✅ 可以设置自动重连

**缺点**：
- ⚠️ 需要SSH访问权限
- ⚠️ SSH连接断开后需要重新建立

#### 使用autossh保持连接

```bash
# 安装autossh（如果可用）
# sudo apt-get install autossh  # 需要sudo安装，但运行不需要sudo

# 使用autossh自动重连
autossh -M 20000 -N -L 9999:192.168.0.168:9999 -L 9998:192.168.0.168:9998 user@192.168.0.168
```

#### 在后台运行

```bash
# 使用nohup在后台运行
nohup ssh -N -L 9999:192.168.0.168:9999 -L 9998:192.168.0.168:9998 user@192.168.0.168 &

# 或者使用screen/tmux
screen -S webrtc_tunnel
ssh -N -L 9999:192.168.0.168:9999 -L 9998:192.168.0.168:9998 user@192.168.0.168
# Ctrl+A, D 分离
```

### 方案2: 使用socat（如果可用）

**原理**：使用socat进行端口转发

#### 在主机A上运行socat

```bash
# 如果主机A上有socat（可能需要安装，但运行可能不需要sudo）
# TCP端口转发
socat TCP-LISTEN:9999,fork,reuseaddr TCP:192.168.0.168:9999 &
socat TCP-LISTEN:9998,fork,reuseaddr TCP:192.168.0.168:9998 &

# UDP端口转发（WebRTC媒体）
socat UDP-LISTEN:10000,fork,reuseaddr UDP:192.168.0.168:10000 &
# 注意：UDP需要为每个端口单独配置，或者使用端口范围
```

**优点**：
- ✅ 不需要sudo（如果端口>1024）
- ✅ 轻量级

**缺点**：
- ⚠️ UDP端口需要逐个配置
- ⚠️ 可能需要在主机A上安装socat

### 方案3: 使用nc (netcat) 进行简单转发

**原理**：使用netcat进行端口转发

```bash
# TCP转发（需要保持运行）
while true; do
    nc -l -p 9999 -c "nc 192.168.0.168 9999"
done
```

**缺点**：
- ⚠️ 每次连接需要重新建立
- ⚠️ 不适合WebRTC的持续连接

### 方案4: 修改receiver_start.py使用反向连接

**原理**：让Receiver主动连接到外部服务器，建立反向隧道

#### 使用SSH反向隧道

在主机B上（Receiver端）：

```bash
# 建立反向SSH隧道
ssh -N -R 9999:localhost:9999 -R 9998:localhost:9998 user@115.156.134.79
```

在主机A上配置SSH：

```bash
# 编辑 /etc/ssh/sshd_config（需要sudo，但可以请管理员配置一次）
GatewayPorts yes
```

**优点**：
- ✅ Receiver端不需要sudo
- ✅ 配置一次后自动工作

**缺点**：
- ⚠️ 需要管理员在主机A上配置一次SSH

### 方案5: 使用ngrok/类似工具（如果有）

**原理**：使用内网穿透工具

```bash
# 如果可以使用ngrok等工具
ngrok tcp 9999
# 会得到一个公网地址，如 tcp://0.tcp.ngrok.io:12345
```

**缺点**：
- ⚠️ 需要外部服务
- ⚠️ 可能有流量限制

### 方案6: 修改代码逻辑 - 使用WebSocket代理

**原理**：通过WebSocket代理WebRTC信令

如果无法直接转发TCP/UDP，可以考虑：
1. 使用WebSocket代理WebRTC信令（TCP 9999）
2. 媒体流仍然通过UDP，但使用TURN服务器

**实现复杂度**：较高

## 🎯 推荐方案：SSH隧道

### 完整配置步骤

#### 步骤1: 在主机A上建立SSH隧道

```bash
# 如果主机A可以SSH到主机B
ssh -N -L 9999:192.168.0.168:9999 \
        -L 9998:192.168.0.168:9998 \
        user@192.168.0.168

# 如果需要后台运行
nohup ssh -N -L 9999:192.168.0.168:9999 \
              -L 9998:192.168.0.168:9998 \
              user@192.168.0.168 > /dev/null 2>&1 &
```

#### 步骤2: 配置SSH免密登录（可选）

```bash
# 在主机A上生成密钥对（如果还没有）
ssh-keygen -t rsa

# 复制公钥到主机B
ssh-copy-id user@192.168.0.168
```

#### 步骤3: 创建启动脚本

在主机A上创建 `start_webrtc_tunnel.sh`:

```bash
#!/bin/bash
# WebRTC端口转发脚本

RECEIVER_IP="192.168.0.168"
SSH_USER="your_username"

# 检查SSH隧道是否已存在
if pgrep -f "ssh.*9999.*192.168.0.168" > /dev/null; then
    echo "SSH tunnel already exists"
    exit 0
fi

# 建立SSH隧道
ssh -N -L 9999:${RECEIVER_IP}:9999 \
        -L 9998:${RECEIVER_IP}:9998 \
        ${SSH_USER}@${RECEIVER_IP} &

echo "SSH tunnel established"
echo "Receiver accessible at: 115.156.134.79:9999"
```

#### 步骤4: 修改receiver_start.py逻辑

**修改建议**：

1. 添加 `--use-ssh-tunnel` 参数
2. 如果使用SSH隧道，返回主机A的公网IP
3. 提示用户需要在主机A上建立SSH隧道

```python
# 在start_receiver()函数中
if use_ssh_tunnel:
    log("🌐 Using SSH tunnel mode")
    log("⚠️  Please establish SSH tunnel on gateway (115.156.134.79):")
    log("   ssh -N -L 9999:192.168.0.168:9999 -L 9998:192.168.0.168:9998 user@192.168.0.168")
    receiver_ip = gateway_public_ip or "115.156.134.79"
```

## 📝 针对UDP端口的处理

**问题**：SSH隧道主要支持TCP，UDP需要特殊处理

### 选项1: 使用socat转发UDP

在主机A上（如果可用）：

```bash
# UDP端口转发（需要为常用端口配置）
socat UDP-LISTEN:10000,fork,reuseaddr UDP:192.168.0.168:10000 &
socat UDP-LISTEN:20000,fork,reuseaddr UDP:192.168.0.168:20000 &
# ... 为常用端口配置
```

### 选项2: 使用nc转发UDP

```bash
# 简单的UDP转发（每次连接）
nc -u -l -p 10000 | nc -u 192.168.0.168 10000
```

### 选项3: 依赖WebRTC的NAT穿透

- WebRTC使用STUN服务器进行NAT穿透
- 如果STUN成功，UDP流量可能可以直接建立
- TCP信令通过SSH隧道，UDP媒体通过NAT穿透

## 🔧 修改receiver_start.py的建议

### 添加SSH隧道模式

```python
# 在parse_args()中添加
parser.add_argument(
    "--use-ssh-tunnel",
    action="store_true",
    help="Use SSH tunnel for port forwarding (no sudo required). "
         "Requires SSH tunnel to be established on gateway."
)

# 在start_receiver()中
if use_ssh_tunnel:
    if not gateway_public_ip:
        log("⚠️  --use-ssh-tunnel requires --gateway-public-ip")
        gateway_public_ip = "115.156.134.79"  # 默认值
    
    log("🌐 SSH Tunnel Mode")
    log("=" * 60)
    log("⚠️  IMPORTANT: Establish SSH tunnel on gateway first!")
    log("")
    log("On gateway (115.156.134.79), run:")
    log(f"   ssh -N -L 9999:{local_ip}:9999 -L 9998:{local_ip}:9998 user@{local_ip}")
    log("")
    log("Or use the provided script:")
    log("   ./start_webrtc_tunnel.sh")
    log("")
    receiver_ip = gateway_public_ip
```

## ✅ 推荐工作流

### 1. 在主机B上启动Receiver

```bash
python -m pandia.agent.receiver_start \
    --cid test123 \
    --gateway-public-ip 115.156.134.79 \
    --use-ssh-tunnel
```

### 2. 在主机A上建立SSH隧道

```bash
# 手动建立
ssh -N -L 9999:192.168.0.168:9999 -L 9998:192.168.0.168:9998 user@192.168.0.168

# 或使用脚本
./start_webrtc_tunnel.sh
```

### 3. 从外部网络连接

```bash
# 连接到主机A的公网IP
nc -zv 115.156.134.79 9999
```

## 🎯 总结

**最佳方案**：SSH隧道
- ✅ 不需要sudo权限
- ✅ 配置简单
- ✅ 可以自动化
- ⚠️ 需要SSH访问权限
- ⚠️ UDP需要额外处理（或依赖NAT穿透）

**关键点**：
1. TCP信令（9999, 9998）通过SSH隧道转发
2. UDP媒体流可以通过STUN NAT穿透，或使用socat转发
3. 修改receiver_start.py支持SSH隧道模式，提示用户建立隧道

