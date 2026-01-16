# 局域网测试指南 - receiver_start_R.py

## 📋 概述

`receiver_start_R.py` 是专门为**同一局域网内**的WebRTC测试设计的简化版本。

**特点**：
- ✅ 自动检测内网IP地址
- ✅ 简化配置，专注于局域网测试
- ✅ 清晰的日志输出
- ✅ 移除跨网络相关功能

## 🚀 快速开始

### 基本使用

```bash
# 自动检测内网IP并启动
python -m pandia.agent.receiver_start_R --cid test123
```

### 手动指定内网IP

```bash
# 如果自动检测失败，可以手动指定
python -m pandia.agent.receiver_start_R --cid test123 --local-ip 192.168.0.20
```

### 使用自定义STUN服务器

```bash
python -m pandia.agent.receiver_start_R --cid test123 --stun-server stun1.l.google.com
```

## 📊 输出示例

```
[0.04] Using STUN server: stun.l.google.com
[0.04] 📍 Local network IP: 192.168.0.20
[0.04] 🌐 LAN Mode: Optimized for local network testing
[0.04] Launching receiver: docker run -d ...
[4.56] ✅ Receiver running in host network mode
[4.56]    Accessible at: 192.168.0.20
[4.56] 🔍 Checking WebRTC ports...
[4.57] ✅ Port 9999 is reachable (WebRTC signaling TCP).
[4.57] ✅ Port 9998 is reachable (HTTP reset TCP).
[4.57] ✅ UDP port 9999 appears to be listening.

============================================================
🌐 Local Network (LAN) Connection Information
============================================================
📍 Receiver IP Address: 192.168.0.20
🔌 WebRTC Signaling: 192.168.0.20:9999 (TCP)
🔄 HTTP Reset API: 192.168.0.20:9998 (TCP)
🎥 Media Transport: 192.168.0.20:[dynamic UDP ports]

💡 For Sender Configuration:
   RECEIVER_IP = "192.168.0.20"
   RECEIVER_PORT = 9999

✅ Ready for local network testing!
============================================================
```

## 🔧 配置Sender

在本地配置sender时，使用输出的内网IP：

```python
# 在sender配置中
RECEIVER_IP = "192.168.0.20"  # 使用receiver_start_R输出的IP
RECEIVER_PORT = 9999
```

## ✅ 验证连接

### 从本地测试

```bash
# 测试TCP连接（使用输出的内网IP）
nc -zv 192.168.0.20 9999
curl http://192.168.0.20:9998/reset
```

### 检查容器状态

```bash
# 在receiver主机上
docker ps | grep receiver
ss -tulnp | grep -E "9999|9998"
docker logs -f sb3_receiver_<cid>
```

## 🔍 与 receiver_start.py 的区别

| 功能 | receiver_start.py | receiver_start_R.py |
|------|------------------|---------------------|
| **目标场景** | 跨网络连接 | 局域网测试 |
| **IP检测** | 公网IP | 内网IP |
| **配置复杂度** | 较高 | 较低 |
| **日志输出** | 跨网络相关提示 | 局域网优化提示 |
| **公网IP检测** | ✅ 支持 | ❌ 移除 |
| **网关端口转发提示** | ✅ 有 | ❌ 无 |

## 📋 完整参数说明

```bash
python -m pandia.agent.receiver_start_R --help
```

**参数**：
- `--cid`: 容器ID后缀（默认：随机8字符）
- `--local-ip`: 手动指定内网IP（默认：自动检测）
- `--stun-server`: STUN服务器地址（默认：stun.l.google.com）
- `--stop-only`: 仅停止并删除容器

## ⚠️ 注意事项

1. **防火墙配置**：确保防火墙开放必要端口
   ```bash
   sudo ufw allow 9999/tcp
   sudo ufw allow 9998/tcp
   sudo ufw allow 10000:65535/udp
   ```

2. **内网IP检测**：如果自动检测失败，使用 `--local-ip` 手动指定

3. **同一局域网**：确保sender和receiver在同一局域网内

4. **网络模式**：始终使用host网络模式（优化局域网性能）

## 🎯 使用场景

### 适合使用 receiver_start_R.py 的场景：

- ✅ 本地开发测试
- ✅ 同一局域网内的数据传输测试
- ✅ 实验室环境测试
- ✅ 快速验证WebRTC功能

### 不适合的场景：

- ❌ 跨网络连接（使用 `receiver_start.py`）
- ❌ 需要公网IP的场景
- ❌ 服务器部署（使用 `receiver_start.py`）

## 🆘 故障排查

### 问题1: 无法检测内网IP

**解决方法**：
```bash
# 手动指定IP
python -m pandia.agent.receiver_start_R --cid test123 --local-ip 192.168.0.20

# 或查看可用IP
ip addr show | grep "inet " | grep -v "127.0.0.1"
```

### 问题2: 无法连接

**检查**：
```bash
# 1. 检查防火墙
sudo ufw status verbose

# 2. 检查端口监听
ss -tlnp | grep 9999

# 3. 从本地测试
nc -zv <receiver内网IP> 9999
```

### 问题3: 容器启动失败

**检查**：
```bash
# 查看容器日志
docker logs sb3_receiver_<cid>

# 检查镜像
docker images | grep pandia_receiver
```

## 📝 示例工作流

```bash
# 1. 在receiver主机上启动
python -m pandia.agent.receiver_start_R --cid test123

# 2. 记录输出的IP地址（如 192.168.0.20）

# 3. 在本地配置sender
# RECEIVER_IP = "192.168.0.20"

# 4. 启动sender并测试连接

# 5. 验证数据传输
```

## ✅ 总结

`receiver_start_R.py` 是专门为局域网测试设计的简化版本：

- ✅ **简单**：自动检测内网IP，无需复杂配置
- ✅ **专注**：移除跨网络相关功能，专注于局域网
- ✅ **清晰**：优化的日志输出，便于调试
- ✅ **快速**：快速启动和测试

**推荐用于**：同一局域网内的WebRTC数据传输测试。

