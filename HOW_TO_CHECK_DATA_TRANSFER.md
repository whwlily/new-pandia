# 如何查看Receiver正确接收Sender发送的数据

## 快速检查方法

### 方法1：使用检查脚本

```bash
bash check_receiver_sender_data.sh
```

这会自动检查：
- 容器状态和IP地址
- 进程运行状态
- 端口监听
- 日志信息
- 网络连接

### 方法2：使用Python监控脚本（实时）

```bash
# 在一个终端运行监控
python monitor_traffic.py

# 在另一个终端运行测试
python test_separate_env.py
```

监控脚本会实时显示Receiver和Sender的日志，方便观察数据收发。

### 方法3：手动检查（详细）

#### 步骤1：确认容器运行

```bash
docker ps | grep -E "sb3_receiver|sb3_sender"
```

#### 步骤2：获取容器名称和IP

```bash
# 获取容器名称
RECEIVER=$(docker ps --filter "name=sb3_receiver" --format "{{.Names}}" | tail -1)
SENDER=$(docker ps --filter "name=sb3_sender" --format "{{.Names}}" | tail -1)

# 获取IP地址
RECEIVER_IP=$(docker inspect $RECEIVER --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')
SENDER_IP=$(docker inspect $SENDER --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')

echo "Receiver: $RECEIVER ($RECEIVER_IP)"
echo "Sender: $SENDER ($SENDER_IP)"
```

#### 步骤3：检查Receiver接收状态

```bash
# 查看Receiver进程（应该有peerconnection进程）
docker exec $RECEIVER ps aux | grep peerconnection

# 查看Receiver端口（应该监听9999用于WebRTC）
docker exec $RECEIVER netstat -tuln | grep 9999

# 查看Receiver日志（查看接收到的数据）
docker logs $RECEIVER --tail 30
```

#### 步骤4：检查Sender发送状态

```bash
# 查看Sender进程
docker exec $SENDER ps aux | grep -E "peerconnection|sb3_client"

# 查看Sender日志（查看发送的数据）
docker logs $SENDER --tail 30
```

#### 步骤5：实时监控日志

```bash
# Terminal 1: 监控Receiver
docker logs -f <receiver_container_name>

# Terminal 2: 监控Sender
docker logs -f <sender_container_name>

# Terminal 3: 运行测试
python test_separate_env.py
```

## 关键验证点

### ✅ Receiver正确接收的标志

1. **进程运行**
   ```bash
   docker exec $RECEIVER ps aux | grep peerconnection_client_headless_Release
   # 应该看到进程在运行
   ```

2. **端口监听**
   ```bash
   docker exec $RECEIVER netstat -tuln | grep 9999
   # 应该看到: tcp 0 0 0.0.0.0:9999 LISTEN
   ```

3. **日志中有接收活动**
   - Receiver日志中应该看到与WebRTC连接相关的信息
   - 没有频繁的"Connection refused"错误

4. **HTTP API响应**
   ```bash
   docker exec $RECEIVER curl http://localhost:9998/reset
   # 应该返回: OK
   ```

### ✅ Sender正确发送的标志

1. **进程运行**
   ```bash
   docker exec $SENDER ps aux | grep sb3_client_emulator
   # 应该看到: python -um sb3_client_emulator
   ```

2. **日志显示发送活动**
   - Sender日志中应该看到:
     - "Start sender with bandwidth: ..."
     - "Send rate: {...}"
     - "Received action: ..." (收到动作数据)

3. **连接到Receiver**
   - Sender日志中应该显示连接到receiver IP
   - 没有连接错误

### ✅ 数据收发的证据

#### 1. 观察测试脚本输出

运行 `python test_separate_env.py` 时，应该看到：

```
WebRTC is running.
[#步数@时间]动作, True capacity: XX Mbps, 观测数据...
```

- `True capacity` > 0 表示检测到网络流量
- 观测数据有值（不是全0）
- 奖励值正常（不是-10或其他异常值）

#### 2. 检查观测数据

在Python代码中：

```python
obs, reward, terminated, truncated, info = env.step(action)

# 检查观测数据
print(f"观测数据: {obs}")
print(f"是否有数据: {not (obs == 0).all()}")  # 应该不是全0

# 检查奖励
print(f"奖励: {reward}")
```

#### 3. 检查容器日志中的数据

```bash
# Sender发送速率
docker logs <sender_container> | grep "Send rate"

# Receiver接收数据（如果有日志输出）
docker logs <receiver_container> | grep -i "received\|frame\|packet"
```

#### 4. 网络层面验证

```bash
# 在主机上捕获容器间流量
sudo tcpdump -i docker0 -n host <receiver_ip> -c 20

# 或者使用网络工具
docker exec $SENDER ping -c 3 $RECEIVER_IP
```

## 具体检查命令（一键执行）

```bash
#!/bin/bash
RECEIVER=$(docker ps --filter "name=sb3_receiver" --format "{{.Names}}" | tail -1)
SENDER=$(docker ps --filter "name=sb3_sender" --format "{{.Names}}" | tail -1)

echo "=== Receiver状态 ==="
docker exec $RECEIVER ps aux | grep peerconnection
docker exec $RECEIVER netstat -tuln | grep 9999

echo ""
echo "=== Sender状态 ==="
docker exec $SENDER ps aux | grep sb3_client

echo ""
echo "=== 最近日志 ==="
echo "Receiver:"
docker logs $RECEIVER --tail 10
echo ""
echo "Sender:"
docker logs $SENDER --tail 10
```

## 如果发现接收异常

1. **检查网络连接**
   ```bash
   docker exec $SENDER ping $RECEIVER_IP
   ```

2. **检查WebRTC连接**
   - 查看Sender日志中是否有连接错误
   - 查看Receiver日志中是否有拒绝连接

3. **检查STUN服务器**
   ```bash
   docker logs sb3_stun --tail 20
   ```

4. **检查进程是否崩溃**
   ```bash
   docker exec $RECEIVER ps aux | grep peerconnection
   docker exec $SENDER ps aux | grep peerconnection
   ```

5. **重新启动容器**
   - 停止当前容器
   - 重新运行测试脚本

