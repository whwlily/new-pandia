# Receiver 部署到另一台 Linux 主机的检查清单

## ✅ 基本配置（你已经考虑的）

### 1. 防火墙配置 ✅
```bash
# 在receiver服务器上配置
sudo ufw allow 9999/tcp    # WebRTC信令
sudo ufw allow 9998/tcp    # HTTP reset
sudo ufw allow 10000:65535/udp  # WebRTC媒体端口
```

## ⚠️ 需要额外检查的配置

### 2. 网关端口转发（如果服务器在NAT后面）

**检查方法**：
```bash
# 查看服务器是否在NAT后面
ip addr show | grep "inet " | grep -v "127.0.0.1"
# 如果看到 192.168.x.x 或 10.x.x.x，说明在NAT后面
```

**如果服务器在NAT后面**：
- 需要在网关/路由器配置端口转发
- 外部访问: `公网IP:9999` → 转发到: `服务器内网IP:9999`
- 外部访问: `公网IP:9998` → 转发到: `服务器内网IP:9998`
- UDP端口范围也需要转发

**如果服务器有公网IP（直接暴露）**：
- ✅ 不需要端口转发
- ✅ 直接配置防火墙即可

### 3. 网络模式配置

确保使用host网络模式（默认）：
```bash
python -m pandia.agent.receiver_start --cid my_receiver
# 或手动指定服务器地址
python -m pandia.agent.receiver_start --cid my_receiver --server-address <公网IP或域名>
```

### 4. STUN服务器访问

确保receiver服务器可以访问STUN服务器：
```bash
# 测试STUN服务器连接
curl -v stun.l.google.com:19302
# 或
nc -zv stun.l.google.com 19302
```

### 5. Docker和GPU支持

确保新服务器上：
```bash
# Docker已安装
docker --version

# NVIDIA驱动和Docker GPU支持
nvidia-smi
docker run --rm --gpus all nvidia/cuda:11.0-base nvidia-smi

# 镜像已拉取
docker pull johnson163/pandia_receiver
```

### 6. 挂载的目录和文件

确保以下目录存在且可访问：
```bash
# 检查挂载点
ls -la /tmp/pandia
ls -la /data2/wuhw/Workspace/Pandia/docker_mnt/media
ls -la /data2/wuhw/Workspace/Pandia/docker_mnt/traffic_shell
ls -la /data2/wuhw/Workspace/Pandia/containers/receiver
```

**如果路径不同**，需要修改 `receiver_start.py` 中的挂载路径。

### 7. 公网IP/域名配置

**方法1: 自动检测（推荐先试）**
```bash
python -m pandia.agent.receiver_start --cid my_receiver
# 查看输出中的 "Auto-detected public IP"
```

**方法2: 手动指定**
```bash
# 使用IP
python -m pandia.agent.receiver_start --cid my_receiver --server-address 123.45.67.89

# 使用域名
python -m pandia.agent.receiver_start --cid my_receiver --server-address receiver.example.com
```

### 8. Sender配置

确保本地sender使用正确的receiver地址：
```python
# 在sender配置中
RECEIVER_IP = "<receiver服务器的公网IP或域名>"
RECEIVER_PORT = 9999
```

## 🔍 验证步骤

### 步骤1: 在Receiver服务器上验证

```bash
# 1. 检查容器是否运行
docker ps | grep receiver

# 2. 检查端口监听
ss -tulnp | grep -E "9999|9998"

# 3. 检查UDP端口
ss -ulnp | grep 9999

# 4. 查看容器日志
docker logs -f sb3_receiver_<cid>
```

### 步骤2: 从本地测试连接

```bash
# 测试TCP连接（信令端口）
nc -zv <receiver公网IP> 9999

# 测试HTTP reset端口
curl http://<receiver公网IP>:9998/reset

# 如果成功，说明TCP连接正常
```

### 步骤3: 测试WebRTC连接

启动sender，观察连接状态。

## ⚠️ 常见问题

### Q1: 防火墙已开放，但无法连接？

**可能原因**：
1. 服务器在NAT后面，网关未配置端口转发
2. 防火墙规则未生效
3. 服务器有多个网络接口，绑定到了错误的接口

**解决方法**：
```bash
# 检查防火墙状态
sudo ufw status verbose

# 检查实际监听的接口
ss -tlnp | grep 9999
# 应该看到 0.0.0.0:9999 或 *:9999（监听所有接口）
```

### Q2: TCP连接成功，但无法传输媒体？

**可能原因**：
1. UDP端口范围未开放
2. 网关UDP端口转发未配置
3. STUN服务器无法访问

**解决方法**：
```bash
# 检查UDP端口
sudo ufw status | grep udp

# 测试STUN服务器
curl -v stun.l.google.com:19302
```

### Q3: 容器启动失败？

**检查**：
```bash
# 查看容器日志
docker logs sb3_receiver_<cid>

# 检查镜像是否存在
docker images | grep pandia_receiver

# 检查GPU支持
docker run --rm --gpus all nvidia/cuda:11.0-base nvidia-smi
```

## 📋 完整检查清单

在部署到新服务器前，确认：

- [ ] Docker已安装并运行
- [ ] NVIDIA驱动和Docker GPU支持已配置
- [ ] `johnson163/pandia_receiver` 镜像已拉取
- [ ] 必要的目录已创建（或修改挂载路径）
- [ ] 防火墙已配置（TCP 9999, 9998, UDP 10000-65535）
- [ ] 如果服务器在NAT后面，网关端口转发已配置
- [ ] 服务器可以访问STUN服务器（stun.l.google.com）
- [ ] Receiver已启动并显示正确的公网IP
- [ ] 从本地可以访问receiver的TCP端口（9999, 9998）
- [ ] Sender配置使用正确的receiver地址

## 🎯 快速部署命令

```bash
# 1. 在新服务器上安装依赖（如果需要）
# Docker, NVIDIA驱动等

# 2. 拉取镜像
docker pull johnson163/pandia_receiver

# 3. 配置防火墙
sudo ufw allow 9999/tcp
sudo ufw allow 9998/tcp
sudo ufw allow 10000:65535/udp

# 4. 启动receiver
python -m pandia.agent.receiver_start --cid my_receiver

# 5. 记录输出的公网IP地址

# 6. 在本地配置sender使用该IP地址
```

## ✅ 总结

**如果只开放防火墙权限**：
- ✅ **基本可以工作**（如果服务器有公网IP）
- ⚠️ **需要确认**：服务器是否在NAT后面
- ⚠️ **需要确认**：网关端口转发是否配置（如果在NAT后面）
- ✅ **其他配置**：STUN访问、Docker、GPU支持等

**最关键的检查**：
1. 服务器是否有公网IP，还是在NAT后面？
2. 如果在NAT后面，网关端口转发是否配置？
3. 从本地能否访问 `公网IP:9999`？

如果这三个都确认了，应该就没问题了！

