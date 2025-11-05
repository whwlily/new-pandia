# 分离版WebRTC环境验证指南

## 快速验证方法

### 方法1：使用验证脚本（推荐）

```bash
cd /data2/wuhw/Workspace/Pandia
python verify_separate_env.py
```

这个脚本会自动检查：
- ✅ Docker容器状态（STUN, Receiver, Sender）
- ✅ 容器间网络连接
- ✅ HTTP API响应
- ✅ WebRTC进程状态
- ✅ 实际运行几步测试

### 方法2：手动验证步骤

#### 步骤1：检查容器状态

```bash
docker ps | grep -E "sb3_receiver|sb3_sender|sb3_stun"
```

应该看到3个容器都在运行（STATUS为Up）：
- `sb3_stun` - STUN服务器
- `sb3_receiver_xxx` - Receiver容器
- `sb3_sender_xxx` - Sender容器

#### 步骤2：检查Receiver服务

```bash
# 检查HTTP API
docker exec <receiver_container_name> curl -s http://localhost:9998/reset

# 应该返回: OK
```

```bash
# 检查端口监听
docker exec <receiver_container_name> netstat -tuln | grep -E "999[89]"

# 应该看到:
# tcp  0  0  0.0.0.0:9998  LISTEN  (HTTP API)
# tcp  0  0  0.0.0.0:9999  LISTEN  (WebRTC接收)
```

#### 步骤3：检查进程状态

```bash
# 检查Receiver进程
docker exec <receiver_container_name> ps aux | grep peerconnection

# 应该看到: /app/peerconnection_client_headless_Release --receiving_only ...
```

```bash
# 检查Sender进程
docker exec <sender_container_name> ps aux | grep -E "peerconnection|sb3_client"

# 应该看到: python -um sb3_client_emulator
```

#### 步骤4：检查容器日志

```bash
# Receiver日志
docker logs <receiver_container_name> --tail 20

# 应该看到:
# - "serving at port 9998" (HTTP服务启动)
# - "Reset receiver: {...}" (接收重置请求)
```

```bash
# Sender日志
docker logs <sender_container_name> --tail 20

# 应该看到:
# - "Start sender with bandwidth: ..." (发送器启动)
# - "Send rate: {...}" (速率信息)
```

#### 步骤5：测试实际运行

```bash
# 运行简短测试
python test_separate_env.py
```

观察输出，应该看到：
- ✅ 容器启动成功
- ✅ WebRTC连接建立
- ✅ 有观测数据和奖励输出

### 方法3：检查关键指标

#### 验证WebRTC连接建立

```bash
# 查看Sender日志中的连接信息
docker logs <sender_container_name> | grep -i "webrtc\|connection\|peerconnection"

# 查看Receiver日志中的接收信息
docker logs <receiver_container_name> | grep -i "connection\|received"
```

#### 验证数据收发

```bash
# 检查网络流量（在主机上）
sudo tcpdump -i docker0 host <receiver_ip> -c 10

# 或检查容器间ping
docker exec <sender_container_name> ping -c 3 <receiver_ip>
```

#### 验证观测数据

运行测试脚本时，观察输出中的：
- `观测空间形状`: 应该有数值（不是None）
- `True capacity`: 应该有带宽值（Mbps）
- `奖励值`: 应该有正常的奖励输出（不是-10或异常值）

## 成功标志

如果以下条件都满足，说明收发功能正常：

### ✅ 容器层面
- [ ] 3个容器都在运行（STUN, Receiver, Sender）
- [ ] Receiver HTTP API响应正常（返回OK）
- [ ] Receiver监听端口9998和9999
- [ ] 两个容器都在sb3_net网络中

### ✅ 进程层面
- [ ] Receiver运行 `peerconnection_client_headless_Release`
- [ ] Sender运行 `sb3_client_emulator`
- [ ] 进程没有崩溃或退出

### ✅ 功能层面
- [ ] 能够成功执行 `env.step(action)`
- [ ] 能接收到观测数据（obs不为空）
- [ ] 能计算奖励（reward值正常）
- [ ] 网络容量检测正常（cur_capacity > 0）

### ✅ 日志层面
- [ ] Receiver日志显示"serving at port 9998"
- [ ] Sender日志显示"Start sender"和"Send rate"
- [ ] 没有严重的错误信息

## 常见问题排查

### 问题1：Receiver容器退出

**症状**: 容器启动后立即退出（Exit code: 1）

**检查**:
```bash
docker logs <receiver_container_name>
```

**可能原因**:
- 找不到可执行文件 → 已修复（使用修改后的controller.py）
- STUN服务器连接失败 → 检查STUN容器是否运行

### 问题2：Sender无法连接Receiver

**症状**: Sender日志显示连接错误

**检查**:
```bash
# 获取Receiver IP
docker inspect <receiver_container_name> | grep IPAddress

# 从Sender容器ping Receiver
docker exec <sender_container_name> ping <receiver_ip>
```

### 问题3：无观测数据

**症状**: obs为空或全0

**检查**:
- Socket文件是否创建: `ls -l /tmp/*_obs.sock`
- Sender是否在发送数据: `docker logs <sender_container_name>`
- Observer线程是否运行: 检查Python进程

### 问题4：WebRTC连接未建立

**症状**: 一直等待codec_initiated

**检查**:
```bash
# 检查Sender日志
docker logs <sender_container_name> | grep -i "webrtc\|peerconnection"

# 检查Receiver日志
docker logs <receiver_container_name> | grep -i "peerconnection"
```

## 性能验证

如果基本功能正常，可以验证性能：

```python
import time
import gymnasium as gym
from pandia.agent.env_config_offline import ENV_CONFIG
from pandia.agent import env_emulator_offline_separate1

config = ENV_CONFIG.copy()
net_config = {"bw_file_name": "02651.json", "delay": 20, "jitter": 0, "loss": 0}

env = gym.make("WebRTCEmulatorEnv_separate1", config=config, net_config=net_config)
obs, _ = env.reset()

start_time = time.time()
for i in range(100):
    action = env.action_space.sample()
    obs, reward, done, truncated, _ = env.step(action)
    if done or truncated:
        break
    
elapsed = time.time() - start_time
print(f"执行100步耗时: {elapsed:.2f}秒")
print(f"平均每步: {elapsed/100*1000:.2f}ms")
env.close()
```

正常情况：每步应该接近配置的 `step_duration`（如60ms）。

