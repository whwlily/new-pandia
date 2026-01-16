# 局域网测试 - IP配置指南

## 📋 需要修改的IP配置

在局域网环境下测试时，**只需要修改Sender的配置**，Receiver会自动检测内网IP。

## 🔧 配置步骤

### 步骤1: 启动Receiver（自动检测IP）

在Receiver主机上运行：

```bash
python -m pandia.agent.receiver_start_R --cid test123
```

**输出示例**：
```
📍 Local network IP: 192.168.0.20
✅ Receiver running in host network mode
   Accessible at: 192.168.0.20

💡 For Sender Configuration:
   RECEIVER_IP = "192.168.0.20"
   RECEIVER_PORT = 9999
```

**记录这个IP地址**（如 `192.168.0.20`）

### 步骤2: 配置Sender

根据你的使用场景，修改Sender配置：

#### 场景A: 使用 env_container.py

在 `env_container.py` 中，Sender通过 `receiver_container_ip` 连接：

```python
# env_container.py 第292行附近
'--env RECEIVER_IP={self.receiver_container_ip} '
```

**修改方法**：

**方法1**: 如果使用 `env_container.py` 的 `start_containers()` 方法：
- 代码会自动获取receiver的IP
- **不需要手动修改**（如果receiver在同一台机器上）
- 如果receiver在另一台机器上，需要修改获取IP的逻辑

**方法2**: 如果receiver在另一台主机上，修改 `env_container.py`：

```python
# 在 start_containers() 方法中
# 找到获取receiver IP的部分（约第249行）
# 如果receiver在另一台主机，直接设置IP：

# 方式1: 修改为固定IP
self.receiver_container_ip = "192.168.0.20"  # 使用receiver_start_R输出的IP

# 方式2: 从环境变量读取
self.receiver_container_ip = os.getenv('RECEIVER_IP', '192.168.0.20')
```

#### 场景B: 直接使用Sender容器

如果直接启动sender容器，通过环境变量配置：

```bash
docker run ... \
  --env RECEIVER_IP=192.168.0.20 \
  ...
```

#### 场景C: 使用配置文件

如果有配置文件，修改：

```python
# config.py 或类似文件
RECEIVER_IP = "192.168.0.20"  # 使用receiver_start_R输出的IP
RECEIVER_PORT = 9999
```

## 📝 具体修改位置

### 1. env_container.py 修改

如果receiver在另一台主机上，修改 `env_container.py`：

```python
# 在 WebRTContainerEnv.start_containers() 方法中
# 约第221-264行

# 找到这部分代码：
# self.receiver_container_ip = ''
# for i in range(30):
#     ...

# 如果receiver在另一台主机，可以这样修改：

# 方式1: 直接设置IP（最简单）
self.receiver_container_ip = "192.168.0.20"  # 使用receiver_start_R输出的IP
log(f"Using remote receiver at: {self.receiver_container_ip}")

# 方式2: 从环境变量读取（更灵活）
receiver_ip = os.getenv('RECEIVER_IP')
if receiver_ip:
    self.receiver_container_ip = receiver_ip
    log(f"Using receiver from env: {self.receiver_container_ip}")
else:
    # 原有的自动获取逻辑
    # ...
```

### 2. 命令行参数方式

如果支持命令行参数，启动时指定：

```bash
# 假设有 --receiver-ip 参数
python your_sender_script.py --receiver-ip 192.168.0.20
```

### 3. 环境变量方式

```bash
# 设置环境变量
export RECEIVER_IP=192.168.0.20
export RECEIVER_PORT=9999

# 然后启动sender
python your_sender_script.py
```

## ✅ 完整工作流

### 在Receiver主机上：

```bash
# 1. 启动receiver
python -m pandia.agent.receiver_start_R --cid test123

# 2. 记录输出的IP（如 192.168.0.20）
```

### 在Sender主机上：

```bash
# 方式1: 设置环境变量
export RECEIVER_IP=192.168.0.20

# 方式2: 修改代码中的IP
# 编辑 env_container.py 或配置文件

# 方式3: 使用命令行参数（如果支持）
# python your_script.py --receiver-ip 192.168.0.20

# 启动sender
python your_sender_script.py
```

## 🔍 验证配置

### 1. 检查Receiver IP

在Receiver主机上确认IP：

```bash
# 查看receiver输出的IP
docker logs sb3_receiver_test123 | grep "Receiver IP Address"

# 或直接查看网络接口
ip addr show | grep "inet " | grep -v "127.0.0.1"
```

### 2. 从Sender主机测试连接

```bash
# 测试TCP连接
nc -zv 192.168.0.20 9999

# 测试HTTP reset
curl http://192.168.0.20:9998/reset
```

### 3. 检查Sender配置

确认Sender使用的IP地址：

```python
# 在sender代码中打印
print(f"Connecting to receiver at: {receiver_ip}:{receiver_port}")
```

## ⚠️ 注意事项

### 1. IP地址可能变化

如果使用DHCP，IP地址可能会变化：
- **解决方法1**: 使用静态IP
- **解决方法2**: 每次启动时重新获取IP
- **解决方法3**: 使用主机名（如果支持DNS解析）

### 2. 防火墙配置

确保Receiver主机的防火墙开放端口：

```bash
sudo ufw allow 9999/tcp
sudo ufw allow 9998/tcp
sudo ufw allow 10000:65535/udp
```

### 3. 网络连通性

确保两台主机在同一局域网且可以互相访问：

```bash
# 从sender主机ping receiver主机
ping 192.168.0.20

# 从receiver主机ping sender主机
ping <sender_ip>
```

## 📋 快速检查清单

在局域网测试前，确认：

- [ ] Receiver已启动并显示内网IP
- [ ] 记录了Receiver的IP地址（如 `192.168.0.20`）
- [ ] Sender配置已修改为Receiver的IP地址
- [ ] 防火墙已配置（Receiver主机）
- [ ] 两台主机可以互相ping通
- [ ] 从Sender可以访问Receiver的9999端口

## 🎯 总结

**需要修改的IP**：
- ✅ **Sender配置中的Receiver IP地址**
- ❌ **Receiver不需要修改**（自动检测）

**修改位置**：
1. `env_container.py` 中的 `receiver_container_ip`
2. 或环境变量 `RECEIVER_IP`
3. 或配置文件中的IP设置

**关键点**：
- Receiver会自动检测并显示内网IP
- 只需要将这个IP配置到Sender中
- 确保两台主机在同一局域网

