# STUN服务器配置指南

## 📋 概述

STUN（Session Traversal Utilities for NAT）服务器用于WebRTC的NAT穿透，帮助WebRTC客户端发现其公网IP和端口。

## ✅ 所需环境和依赖

### 1. 系统要求

- **操作系统**: Linux (Ubuntu/Debian推荐)
- **Docker**: 版本 20.10+ （您当前版本：24.0.7 ✅）
- **网络**: 
  - 如果只在本地Docker网络中使用，无需公网IP
  - 如果需要外网访问，需要配置端口映射

### 2. 必需软件

- ✅ **Docker** - 已安装 (v24.0.7)
- ✅ **Docker Compose** (可选，如果使用compose)
- ✅ **网络访问** - 用于拉取Docker镜像

### 3. 端口要求

STUN服务器需要以下端口：
- **3478/tcp** - STUN协议TCP端口
- **3478/udp** - STUN协议UDP端口  
- **5349/tcp** - TURN协议TCP端口（如果使用TURN）
- **5349/udp** - TURN协议UDP端口（如果使用TURN）

确保这些端口没有被其他服务占用。

## 🚀 快速安装步骤

### 方法1: 使用Docker镜像（推荐）

项目使用预构建的Docker镜像：`ich777/stun-turn-server`

#### 步骤1: 创建Docker网络（如果需要）

```bash
# 创建专用网络（如果还没有）
docker network create sb3_net
```

#### 步骤2: 启动STUN服务器

```bash
# 启动STUN/TURN服务器容器
docker run -d \
  --name sb3_stun \
  --network sb3_net \
  --restart unless-stopped \
  -p 3478:3478 \
  -p 3478:3478/udp \
  -p 5349:5349 \
  -p 5349:5349/udp \
  ich777/stun-turn-server
```

#### 步骤3: 验证安装

```bash
# 检查容器状态
docker ps | grep stun

# 查看容器日志
docker logs sb3_stun

# 检查网络连接
docker network inspect sb3_net | grep sb3_stun

# 测试端口是否开放
netstat -tuln | grep 3478
```

### 方法2: 手动配置（高级用户）

如果需要自定义配置，可以参考：

#### 下载镜像
```bash
docker pull ich777/stun-turn-server
```

#### 查看镜像信息
```bash
docker inspect ich777/stun-turn-server
```

#### 自定义启动参数
```bash
docker run -d \
  --name sb3_stun \
  --network sb3_net \
  --restart unless-stopped \
  -p 3478:3478 \
  -p 3478:3478/udp \
  -p 5349:5349 \
  -p 5349:5349/udp \
  -e STUN_SERVER=stun:3478 \
  -e TURN_USERNAME=your_username \
  -e TURN_PASSWORD=your_password \
  ich777/stun-turn-server
```

## 🔧 配置说明

### 环境变量（可选）

`ich777/stun-turn-server` 镜像支持以下环境变量：

- `STUN_SERVER`: STUN服务器地址（默认：stun:3478）
- `TURN_USERNAME`: TURN用户名（可选）
- `TURN_PASSWORD`: TURN密码（可选）
- `REALM`: TURN realm（可选）

### 网络配置

**重要**: STUN服务器必须与其他容器在同一Docker网络中：

```bash
# 确保sb3_net网络存在
docker network create sb3_net  # 如果不存在

# 将STUN容器连接到网络
docker network connect sb3_net sb3_stun  # 如果启动时没有指定
```

## 📝 在Pandia项目中使用

### 自动配置（推荐）

在Python代码中，STUN服务器会自动配置：

```python
# 在 env_emulator_separated.py 或 env_container.py 中
def setup_containers():
    global NETWORK, STUN
    client = docker.from_env()
    try:
        NETWORK = client.networks.get('sb3_net')
    except docker.errors.NotFound:
        NETWORK = client.networks.create('sb3_net', driver='bridge')
    
    try:
        STUN = client.containers.get('sb3_stun')
    except Exception:
        os.system(f'docker run -d --rm --network sb3_net '
                  f'-p 5349:5349 -p 5349:5349/udp '
                  f'-p 3478:3478 -p 3478:3478/udp '
                  f'--name sb3_stun ich777/stun-turn-server')
        STUN = client.containers.get('sb3_stun')
```

### Receiver容器配置

在启动receiver容器时，通过环境变量指定STUN服务器：

```bash
docker run ... \
  --env STUN_NAME=sb3_stun \
  johnson163/pandia_receiver
```

receiver容器会通过DNS解析 `sb3_stun` 获取STUN服务器IP。

## ✅ 验证测试

### 1. 检查容器运行状态

```bash
docker ps | grep sb3_stun
```

应该看到类似输出：
```
CONTAINER ID   IMAGE                         STATUS
xxxxx          ich777/stun-turn-server       Up X minutes
```

### 2. 检查端口监听

```bash
# 在容器内检查
docker exec sb3_stun netstat -tuln | grep -E '3478|5349'

# 在宿主机检查
netstat -tuln | grep -E '3478|5349'
```

### 3. 检查网络连接

```bash
# 查看网络配置
docker network inspect sb3_net

# 查看STUN容器IP
docker inspect sb3_stun | grep IPAddress
```

### 4. 测试STUN服务

可以使用stun客户端工具测试：

```bash
# 安装stun客户端（可选）
sudo apt-get install stun-client  # Ubuntu/Debian

# 测试STUN
stun 127.0.0.1 3478
```

或使用Python测试：

```python
import socket

def test_stun(host='127.0.0.1', port=3478):
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(5)
        sock.connect((host, port))
        print(f"STUN服务器 {host}:{port} 可访问")
        sock.close()
        return True
    except Exception as e:
        print(f"无法连接到STUN服务器: {e}")
        return False

test_stun()
```

## 🛠️ 故障排查

### 问题1: 容器无法启动

```bash
# 查看详细错误
docker logs sb3_stun

# 检查端口占用
sudo lsof -i :3478
sudo lsof -i :5349

# 检查镜像是否存在
docker images | grep stun-turn
```

### 问题2: 无法连接到STUN服务器

```bash
# 检查容器网络
docker network inspect sb3_net

# 检查DNS解析
docker exec <receiver_container> nslookup sb3_stun

# 手动测试连接
docker exec <receiver_container> ping -c 3 sb3_stun
```

### 问题3: 端口冲突

如果3478或5349端口被占用：

```bash
# 查找占用进程
sudo lsof -i :3478
sudo lsof -i :5349

# 停止占用进程或使用其他端口
docker run ... -p 3479:3478 ...  # 使用端口映射
```

### 问题4: 网络隔离问题

如果容器无法通信：

```bash
# 确保所有容器在同一网络
docker network inspect sb3_net

# 手动连接容器到网络
docker network connect sb3_net <container_name>
```

## 📚 参考信息

### Docker镜像信息

- **镜像名称**: `ich777/stun-turn-server`
- **Docker Hub**: https://hub.docker.com/r/ich777/stun-turn-server
- **官方文档**: 查看Docker Hub页面获取最新信息

### STUN协议说明

- **RFC 5389**: STUN协议规范
- **默认端口**: 3478 (TCP和UDP)
- **用途**: NAT穿透、发现公网IP和端口

### 是否需要STUN？

**需要STUN的情况**:
- WebRTC客户端在NAT后面
- 需要NAT穿透功能
- 容器间需要可靠的ICE协商

**可能不需要STUN的情况**:
- 所有容器在同一Docker网络中且不需要NAT穿透
- 仅用于本地测试且网络配置简单
- WebRTC配置为直连模式

**注意**: 即使在同一Docker网络中，WebRTC仍可能需要STUN进行ICE协商，建议配置STUN。

## 🔄 维护命令

### 重启STUN服务器

```bash
docker restart sb3_stun
```

### 停止STUN服务器

```bash
docker stop sb3_stun
```

### 删除STUN容器

```bash
docker stop sb3_stun
docker rm sb3_stun
```

### 更新STUN镜像

```bash
docker pull ich777/stun-turn-server:latest
docker stop sb3_stun
docker rm sb3_stun
# 然后重新启动（见步骤2）
```

### 查看日志

```bash
# 实时日志
docker logs -f sb3_stun

# 最近100行日志
docker logs --tail 100 sb3_stun
```

## 📞 快速验证脚本

创建验证脚本 `verify_stun.sh`:

```bash
#!/bin/bash

echo "=== STUN服务器验证 ==="

echo "1. 检查容器状态..."
docker ps | grep sb3_stun && echo "✅ STUN容器运行中" || echo "❌ STUN容器未运行"

echo "2. 检查网络..."
docker network inspect sb3_net > /dev/null 2>&1 && echo "✅ sb3_net网络存在" || echo "❌ sb3_net网络不存在"

echo "3. 检查端口..."
netstat -tuln | grep 3478 > /dev/null && echo "✅ 端口3478已监听" || echo "❌ 端口3478未监听"

echo "4. 检查容器日志..."
docker logs --tail 5 sb3_stun 2>&1 | head -2

echo "=== 验证完成 ==="
```

运行：`chmod +x verify_stun.sh && ./verify_stun.sh`

## 🎯 总结

**最小配置要求**:
1. ✅ Docker已安装（已满足）
2. ⬜ 创建Docker网络 `sb3_net`
3. ⬜ 拉取并启动 `ich777/stun-turn-server` 镜像
4. ⬜ 配置端口映射（3478, 5349）

**一键启动命令**:
```bash
docker network create sb3_net && \
docker run -d --name sb3_stun --network sb3_net \
  -p 3478:3478 -p 3478:3478/udp \
  -p 5349:5349 -p 5349:5349/udp \
  --restart unless-stopped \
  ich777/stun-turn-server && \
echo "✅ STUN服务器配置完成！"
```

