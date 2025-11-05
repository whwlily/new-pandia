# Emulator 收发分离方案

## 📋 项目概述

将当前 `emulator` 容器中的收发功能分离到两个独立的容器中：一个 `sender` 容器负责发送，一个 `receiver` 容器负责接收。

## 🔍 当前架构分析

### 当前实现（Emulator）

**位置**: `pandia/agent/env_emulator.py`

**架构特点**:
- ✅ 单个容器运行 `johnson163/pandia_emulator`
- ✅ 容器内执行 `sb3_client.py`（Python客户端）
- ✅ `sb3_client.py` 启动 `/app/simulation_video_save` 进程
  - 该进程**同时包含sender和receiver**，通过localhost通信
- ✅ 使用 `tc` (traffic control) 在本地回环接口 (`lo`) 上做网络整形
- ✅ 通过Unix Domain Socket进行IPC通信：
  - `OBS_SOCKET_PATH`: 观测数据通信
  - `CTRL_SOCKET_PATH`: 控制命令通信

**关键代码位置**:
```
containers/emulator/sb3_client.py:95-104
subprocess.Popen(['/app/simulation_video_save', ...])
```

**网络通信**:
- Sender和Receiver在容器内的localhost上通信
- 网络限制通过tc在lo接口上实现

### 参考实现（Container模式）

**位置**: `pandia/agent/env_container.py`

**架构特点**:
- ✅ 已经实现分离架构
- ✅ 使用Docker网络 (`sb3_net`) 连接容器
- ✅ Sender容器运行 `peerconnection_client_headless`（纯sender）
- ✅ Receiver容器运行 `controller.py` + `peerconnection_client_headless --receiving_only`（纯receiver）
- ✅ 可选STUN服务器（container模式使用，但分离方案默认不使用，简化配置）

**关键差异**:
- `emulator` 使用 `simulation_video_save`（集成模式）
- `container` 使用 `peerconnection_client_headless`（分离模式）

## 🎯 分离方案设计

### 方案架构

```
┌─────────────────────────────────────────────────────────────┐
│                     Host (Python 环境)                       │
│                                                               │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  env_emulator_separated.py (新的环境类)               │   │
│  │  - 启动和管理两个容器                                  │   │
│  │  - 通过Docker网络连接容器                               │   │
│  │  - 使用共享卷进行IPC通信                               │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
                        │
        ┌───────────────┼───────────────┐
        │               │               │
        ▼               ▼               ▼
┌──────────────┐  ┌──────────────┐
│  Sender      │  │  Receiver    │
│  Container   │  │  Container   │
│              │  │              │
│ - sb3_client │  │ - controller │
│   (修改版)    │  │   + receiver │
│ - peerconn   │  │ - peerconn   │
│   _headless  │  │   _headless  │
│              │  │   (receive)   │
└──────────────┘  └──────────────┘
        │               │
        └───────┬───────┘
                │
        ┌───────▼───────┐
        │  Docker网络    │
        │  (sb3_net)    │
        └───────────────┘
```

### 核心改动点

#### 1. 创建新的环境类

**文件**: `pandia/agent/env_emulator_separated.py` (新建)

**功能**:
- 参考 `env_container.py` 的架构
- 适配 `emulator` 的使用场景（网络仿真、tc控制等）
- 保持与 `WebRTCEmulatorEnv` 相同的接口

**关键实现**:
```python
class WebRTCEmulatorSeparatedEnv(WebRTCEnv):
    def __init__(self, ...):
        # 1. 调用setup_network()创建Docker网络（STUN可选，默认不使用）
        # 2. 启动Receiver容器（使用johnson163/pandia_receiver）
        # 3. 等待receiver启动，获取receiver IP
        # 4. 启动Sender容器（需要修改版sb3_client）
        # 5. 设置IPC通信（共享卷挂载，保持emulator的socket路径格式）
    
    def setup_network(self, use_stun=False):
        """初始化Docker网络（STUN可选）"""
        if self.docker_client is None:
            return
        
        # 创建或获取网络
        try:
            self.network = self.docker_client.networks.get('sb3_net')
        except docker.errors.NotFound:
            self.network = self.docker_client.networks.create('sb3_net', driver='bridge')
            print("✅ 创建了Docker网络 sb3_net")
        
        # STUN服务器（可选，默认不使用）
        if use_stun:
            try:
                self.stun_container = self.docker_client.containers.get('sb3_stun')
                print("✅ STUN服务器已存在")
            except Exception:
                cmd = (f'docker run -d --rm --network sb3_net '
                       f'-p 5349:5349 -p 5349:5349/udp '
                       f'-p 3478:3478 -p 3478:3478/udp '
                       f'--name sb3_stun ich777/stun-turn-server')
                os.system(cmd)
                time.sleep(1)
                self.stun_container = self.docker_client.containers.get('sb3_stun')
                print("✅ 启动了STUN服务器")
    
    def start_containers(self):
        # Receiver容器配置（保持与emulator相同的挂载路径）
        # ⚠️ 注意：不使用STUN时，不设置 STUN_NAME 环境变量
        receiver_cmd = f'docker run -d --rm \
            --network sb3_net \
            --name sb3_receiver_{uuid} \
            --hostname sb3_receiver_{uuid} \
            --runtime=nvidia --gpus all \
            --cap-add=NET_ADMIN \
            --env NVIDIA_DRIVER_CAPABILITIES=all \
            -v /tmp:/tmp \
            -v /data2/wuhw/Workspace/Pandia/docker_mnt/media:/app/media \
            -v /data2/wuhw/Workspace/Pandia/docker_mnt/traffic_shell:/app/traffic_shell \
            johnson163/pandia_receiver'
        
        # 如果需要STUN，添加：--env STUN_NAME=sb3_stun
        
        # 等待receiver启动，获取IP（需要重试机制）
        time.sleep(2)  # 给receiver更多时间启动
        
        # 获取receiver IP（需要重试机制，避免网络延迟）
        max_retries = 10
        for retry in range(max_retries):
            try:
                receiver_ip = get_container_ip(f'sb3_receiver_{uuid}')
                if receiver_ip:
                    break
            except Exception as e:
                if retry == max_retries - 1:
                    raise Exception(f'Cannot get receiver IP after {max_retries} retries: {e}')
                time.sleep(0.5)
        
        # Sender容器配置（关键：挂载sender脚本目录）
        sender_cmd = f'docker run -d --rm \
            --network sb3_net \
            --name sb3_sender_{uuid} \
            --hostname sb3_sender_{uuid} \
            --runtime=nvidia --gpus all \
            --cap-add=NET_ADMIN \
            --env NVIDIA_DRIVER_CAPABILITIES=all \
            -v /tmp:/tmp \
            -v /data2/wuhw/Workspace/Pandia/docker_mnt/media:/app/media \
            -v /data2/wuhw/Workspace/Pandia/docker_mnt/traffic_shell:/app/traffic_shell \
            -v /data2/wuhw/Workspace/Pandia/containers/sender:/app/sender_scripts \
            --env RECEIVER_IP={receiver_ip} \
            --env OBS_SOCKET_PATH={obs_socket_path} \
            --env CTRL_SOCKET_PATH={ctrl_socket_path} \
            --env BANDWIDTH={bandwidth} \
            --env DELAY={delay} \
            --env LOSS={loss} \
            --env PYTHONPATH=/app/sender_scripts:/app:$PYTHONPATH \
            johnson163/pandia_sender python -um sb3_client_emulator'
        
        # 注意：socket路径保持emulator格式：/tmp/{uuid}_ctrl.sock 和 /tmp/{uuid}_obs.sock
        # 而非container格式：/tmp/pandia/sockets/{cid}*
```

#### 2. 修改Sender容器的客户端代码

**原因**: 
- 当前 `containers/sender/sb3_client.py` 使用 `peerconnection_client_headless`
- 需要适配 `emulator` 的使用场景（tc网络仿真、traffic_shell等）
- **关键差异**: emulator使用命令码2启动（带配置），而sender/sb3_client.py只支持命令码0和1

**方案A（推荐）**: 创建新的客户端脚本

**文件**: `containers/sender/sb3_client_emulator.py` (新建，基于现有代码)

**关键改动**:
```python
# 修改前（emulator/sb3_client.py使用simulation_video_save）:
subprocess.Popen(['/app/simulation_video_save', ...])

# 修改后（使用peerconnection_client_headless，连接到receiver容器）:
subprocess.Popen(['/app/peerconnection_client_headless',
                  '--server', self.receiver_ip,  # 改为receiver容器IP
                  '--obs_socket', self.obs_socket_path,
                  ...])
```

**需要保留的功能**:
- ✅ tc网络整形（但改为在容器间网络上，而非localhost）
- ✅ traffic_shell支持（使用`/app/traffic_shell/tc.sh`脚本）
- ✅ 共享内存Action通信
- ✅ Unix Socket IPC通信
- ✅ 与观测线程的集成
- ✅ **命令码2支持**：需要添加对命令码2的处理（启动WebRTC并配置网络参数）

**命令码协议差异**:
- **emulator模式**: 
  - 命令码0: 停止
  - 命令码1: 发送动作
  - 命令码2: 启动（带网络配置：bw, delay, loss, jitter）
- **container模式**: 
  - 命令码0: reset（重置sender和receiver）
  - 命令码1: 发送动作
  - **缺少命令码2的支持**

**需要实现的额外功能**:
```python
# 在datagram_received中需要添加：
elif data[0] == 2:
    config = json.loads(data[1:].decode()) if len(data) > 1 else {}
    print(f'Received start command: {config}', flush=True)
    
    # ⚠️ 关键问题：config['bw']的格式处理
    # emulator模式可能发送：
    # - 文件名字符串（如"02651.json"）如果使用文件模式
    # - 数值（字节数）如果使用数值模式
    # 需要检查并转换
    
    bw = config.get('bw', '02651.json')
    if isinstance(bw, (int, float)):
        # 如果是数值，转换为文件名（需要预定义映射）或直接使用tc
        # 或者使用固定文件名，但通过tc限制带宽
        # 建议：在分离模式下，使用数值直接配置tc，不使用文件
        bw_value_kbps = int(bw / 1024)  # 转换为kbps
        # 使用tc直接限制，不使用traffic_shell文件
        self.setup_network_by_value(bw_value_kbps, config['delay'], config['loss'], config.get('jitter', 0))
    else:
        # 如果是文件名，使用traffic_shell脚本
        self.setup_network_by_file(bw, config['delay'], config['loss'], config.get('jitter', 0))
    
    # 1. 重置receiver（如果需要）
    self.reset_receiver(config.get('delay', 0))
    # 2. 启动sender
    self.start_sender()
```

**需要注意的区别**:
- Emulator模式：tc在`lo`接口，sender/receiver通过localhost通信
- 分离模式：tc在容器网络接口（如`eth0`），sender连接到receiver IP
- `get_tbf_rate`函数需要从检查`lo`接口改为检查容器网络接口（如`eth0`）

**文件注入方式**:
- **选项1（推荐）**: 通过卷挂载，将`sb3_client_emulator.py`挂载到容器中
  ```bash
  -v /data2/wuhw/Workspace/Pandia/containers/sender:/app/sender_scripts
  --env PYTHONPATH=/app/sender_scripts:$PYTHONPATH
  python -um sb3_client_emulator
  ```
- **选项2**: 在构建新镜像时添加文件（但用户要求不修改镜像，此选项仅作参考）

#### 3. Receiver容器配置

**无需修改**: Receiver容器 (`johnson163/pandia_receiver`) 已经支持：
- ✅ 独立的controller.py
- ✅ `peerconnection_client_headless --receiving_only`
- ✅ STUN服务器支持
- ✅ HTTP控制接口（端口9998）

**可能需要**:
- 支持tc网络限制（如果需要模拟网络延迟/丢包）
- 支持traffic_shell脚本

#### 4. 网络配置

**Docker网络**:
```python
# 创建专用网络（可复用env_container.py的逻辑）
network = docker_client.networks.get('sb3_net')  # 或创建
```

**网络限制迁移**:
- **当前**: tc在容器内的`lo`接口上
- **分离后**: 
  - Option 1: 在网络命名空间层面限制（复杂）
  - Option 2: 在每个容器的eth0上分别限制（推荐）
  - Option 3: 使用Docker网络插件限制（需额外配置）

**tc配置迁移**:
```python
# Emulator模式（lo接口，使用traffic_shell脚本）
os.system("/app/traffic_shell/tc.sh bw_file delay loss jitter")
# tc.sh内部在lo接口上配置

# 分离模式选项A：直接tc命令（容器网络接口）
# Sender容器（限制出站带宽）
os.system("tc qdisc del dev eth0 root 2> /dev/null")
os.system(f"tc qdisc add dev eth0 root tbf rate {bw}kbit burst 1000kb minburst 1540 latency 250ms")
# Receiver容器（如果需要延迟，限制入站）
os.system("tc qdisc del dev eth0 root 2> /dev/null")  
os.system(f"tc qdisc add dev eth0 root netem delay {delay}ms")

# 分离模式选项B：继续使用traffic_shell脚本（不推荐，复杂）
# 需要修改tc.sh脚本，将接口从lo改为eth0，或者创建新脚本
# 方案：创建tc_eth0.sh脚本，基于tc.sh但使用eth0接口
# ⚠️ 注意：如果env_emulator发送的bw是数值而非文件名，无法直接使用此方案

**推荐方案（数值模式，直接用tc）**:
```python
def setup_network_by_value(self, bw_kbps, delay_ms, loss_percent, jitter_ms=0):
    """直接使用tc命令配置网络限制，不使用traffic_shell文件"""
    # 清理现有规则
    os.system("tc qdisc del dev eth0 root 2> /dev/null")
    
    # 配置带宽限制（TBF）
    os.system(f"tc qdisc add dev eth0 root tbf "
              f"rate {bw_kbps}kbit "
              f"burst {min(1000, bw_kbps)}kb "
              f"minburst 1540 "
              f"latency 250ms")
    
    # 如果需要延迟和丢包，添加netem
    if delay_ms > 0 or loss_percent > 0 or jitter_ms > 0:
        delay_str = f"{delay_ms}ms"
        if jitter_ms > 0:
            delay_str += f" {jitter_ms}ms"
        loss_str = f"{loss_percent}%" if loss_percent > 0 else ""
        
        os.system(f"tc qdisc change dev eth0 root netem "
                  f"delay {delay_str} " + (f"loss {loss_str}" if loss_str else ""))
```
```

**重要**: `get_tbf_rate`函数需要修改网络接口
```python
# 修改前（emulator/containers/emulator/sb3_client.py:147）
cmd = ["tc", "-s", "qdisc", "show", "dev", "lo"]

# 修改后（分离模式）
cmd = ["tc", "-s", "qdisc", "show", "dev", "eth0"]  # 检查容器网络接口
```

#### 5. IPC通信机制

**保持现有机制**:
- ✅ Unix Domain Socket (`/tmp/*.sock`)
- ✅ 通过卷挂载 (`-v /tmp:/tmp`) 共享socket文件
- ✅ 观测线程 (`ObservationThread`)
- ✅ 共享内存 (`SharedMemory`)

**Socket路径统一**:
- **emulator模式**: `/tmp/{uuid}_ctrl.sock` 和 `/tmp/{uuid}_obs.sock`
- **container模式**: `/tmp/pandia/sockets/{cid}` 和 `/tmp/pandia/sockets/{cid}_ctrl`
- **分离模式**: **保持emulator路径格式**（`/tmp/{uuid}_ctrl.sock`），以兼容现有代码

**需要确保**:
- 两个容器都挂载相同的`/tmp`卷（`-v /tmp:/tmp`）
- 两个容器都能访问相同的socket路径
- 权限设置正确 (`os.chmod(socket_path, 0o777)`)
- **注意**: Receiver容器虽然不使用这些socket，但仍需挂载以便调试和一致性

#### 6. STUN服务器（可选，默认不使用）

**简化方案（推荐，先尝试）**: 
- **不使用STUN**：两个容器在同一Docker网络中，可以直接通信
- sender通过 `--server {receiver_ip}` 直接连接
- receiver不需要STUN_NAME环境变量

**如果连接失败，再启用STUN**:
```python
# 在setup_network中启用STUN
self.setup_network(use_stun=True)

# receiver容器添加环境变量
--env STUN_NAME=sb3_stun
```

**STUN服务器启动（仅在use_stun=True时）**:
```python
docker run -d --rm \
    --network sb3_net \
    -p 5349:5349 -p 5349:5349/udp \
    -p 3478:3478 -p 3478:3478/udp \
    --name sb3_stun \
    ich777/stun-turn-server
```

**注意**: 
- ⚠️ **默认方案不使用STUN**，简化配置
- 如果测试时WebRTC无法连接，再启用STUN
- 使用STUN的好处：更符合真实网络环境，ICE协商更稳定

## 📝 实施步骤

### 阶段1: 创建分离环境类

1. **复制基础代码**
   ```bash
   cp pandia/agent/env_emulator.py pandia/agent/env_emulator_separated.py
   ```

2. **修改容器启动逻辑**
   - 参考 `env_container.py` 的 `start_containers()` 方法
   - 创建Docker网络
   - 启动Receiver容器
   - 启动Sender容器
   - 获取容器IP地址

3. **修改容器停止逻辑**
   - 停止两个容器
   - 清理资源

### 阶段2: 创建Sender客户端适配器

1. **创建新的客户端脚本**
   ```bash
   # 基于 containers/sender/sb3_client.py
   cp containers/sender/sb3_client.py containers/sender/sb3_client_emulator.py
   ```

2. **适配关键功能**
   - 从 `RECEIVER_IP` 环境变量获取receiver地址
   - 修改为使用 `peerconnection_client_headless` 替代 `simulation_video_save`
   - **添加命令码2支持**（启动命令，带网络配置）
   - **处理网络参数格式**：
     - 检测bw是数值还是文件名
     - 如果是数值：直接用tc限制（推荐，简化实现）
     - 如果是文件名：使用traffic_shell脚本
   - 添加receiver reset功能（通过HTTP API）
   - 修改tc网络整形（从lo改为容器网络接口eth0）
   - 修改`get_tbf_rate`检查eth0而非lo接口
   - 保留IPC通信机制（保持emulator的socket路径格式）
   - **注意**：分离模式下建议不使用traffic_shell文件模式，改用直接tc命令更简单可靠

3. **测试tc网络限制**
   - 确保tc在容器间网络上正常工作
   - 验证网络限制效果

### 阶段3: 验证和测试

1. **功能验证**
   - 启动两个容器
   - 验证WebRTC连接建立
   - 验证网络限制生效
   - 验证IPC通信正常

2. **性能对比**
   - 对比分离前后性能
   - 检查是否有额外延迟

3. **资源清理**
   - 确保容器正确停止
   - 清理临时文件

## 🔧 技术细节

### Docker命令示例

**启动Receiver容器**:
```bash
docker run -d --rm \
    --network sb3_net \
    --name sb3_receiver_test \
    --hostname sb3_receiver_test \
    --runtime=nvidia --gpus all \
    --cap-add=NET_ADMIN \
    --env NVIDIA_DRIVER_CAPABILITIES=all \
    -v /tmp:/tmp \
    -v /data2/wuhw/Workspace/Pandia/docker_mnt/media:/app/media \
    -v /data2/wuhw/Workspace/Pandia/docker_mnt/traffic_shell:/app/traffic_shell \
    johnson163/pandia_receiver
    
    # ⚠️ 简化版本：不使用STUN，不设置 STUN_NAME 环境变量
```

**启动Sender容器**:
```bash
docker run -d --rm \
    --network sb3_net \
    --name sb3_sender_test \
    --hostname sb3_sender_test \
    --runtime=nvidia --gpus all \
    --cap-add=NET_ADMIN \
    --env NVIDIA_DRIVER_CAPABILITIES=all \
    -v /tmp:/tmp \
    -v /data2/wuhw/Workspace/Pandia/docker_mnt/media:/app/media \
    -v /data2/wuhw/Workspace/Pandia/docker_mnt/traffic_shell:/app/traffic_shell \
    -v /data2/wuhw/Workspace/Pandia/containers/sender:/app/sender_scripts \
    --env RECEIVER_IP=<receiver_container_ip> \
    --env OBS_SOCKET_PATH=/tmp/test_obs.sock \
    --env CTRL_SOCKET_PATH=/tmp/test_ctrl.sock \
    --env BANDWIDTH=1000-3000 \
    --env DELAY=0 \
    --env LOSS=0 \
    --env PYTHONPATH=/app/sender_scripts:/app:$PYTHONPATH \
    johnson163/pandia_sender python -um sb3_client_emulator
```

**关键点**:
- 必须挂载`containers/sender`目录以访问`sb3_client_emulator.py`
- 设置`PYTHONPATH`以确保能正确导入模块
- Socket路径使用emulator格式（`/tmp/{uuid}_*.sock`）

### 获取容器IP

```python
def get_container_ip(container_name):
    container = docker_client.containers.get(container_name)
    return container.attrs['NetworkSettings']['Networks']['sb3_net']['IPAddress']
```

### 网络限制迁移示例

**Emulator模式（单容器，lo接口）**:
```python
# containers/emulator/sb3_client.py
os.system("/app/traffic_shell/tc.sh bw_file delay loss jitter")
# tc.sh 内部在 lo 接口上配置
```

**分离模式（两容器，容器网络）**:
```python
# Sender容器（带宽限制）
os.system("tc qdisc del dev eth0 root 2> /dev/null")
os.system(f"tc qdisc add dev eth0 root tbf rate {bw}kbit burst 1000kb minburst 1540 latency 250ms")

# 如果使用traffic_shell脚本，需要修改脚本使用eth0而非lo
# 或者创建新脚本 tc_eth0.sh

# Receiver容器（延迟/丢包限制，如果需要）
os.system("tc qdisc del dev eth0 root 2> /dev/null")
os.system(f"tc qdisc add dev eth0 root netem delay {delay}ms loss {loss}%")

# get_tbf_rate函数修改
def get_tbf_rate(sock):
    cmd = ["tc", "-s", "qdisc", "show", "dev", "eth0"]  # 从lo改为eth0
    # ... 其余代码相同
```

## ⚠️ 注意事项

### 1. 不修改已有镜像

✅ **可以做的**:
- 创建新的Python脚本文件
- 创建新的环境类
- 使用现有的Docker镜像（`johnson163/pandia_sender`, `johnson163/pandia_receiver`）

❌ **不可以做的**:
- 修改 `containers/emulator/sb3_client.py`（如果它会被打包到镜像中）
- 修改 `containers/receiver/controller.py`（如果它会被打包到镜像中）
- 修改已发布的Docker镜像

**解决方案**:
- **推荐方案**: 创建新文件`sb3_client_emulator.py`，通过卷挂载到容器中
  - 文件位置: `containers/sender/sb3_client_emulator.py`
  - 挂载方式: `-v /data2/wuhw/Workspace/Pandia/containers/sender:/app/sender_scripts`
  - 运行方式: `python -um sb3_client_emulator`（通过PYTHONPATH导入）
- 如果代码在镜像中，但不满足需求，也需要创建新脚本文件通过挂载注入
- **不能修改**: 镜像中已打包的原始文件（如`containers/sender/sb3_client.py`如果已打包）

### 2. 兼容性考虑

**保持接口一致**:
- `WebRTCEmulatorSeparatedEnv` 应该与 `WebRTCEmulatorEnv` 有相同的接口
- 可以注册为新的gym环境：`gymnasium.register('WebRTCEmulatorSeparatedEnv', ...)`

**渐进式迁移**:
- 保留原有的 `WebRTCEmulatorEnv` 作为备选
- 允许通过配置选择使用哪种模式

### 3. 网络限制的挑战

**问题**: 
- Emulator模式中，tc在`lo`接口上限制，sender和receiver在同一容器内通信
- 分离模式中，需要在容器间网络上限制

**解决方案**:
- **方案1**: 在每个容器的eth0上分别配置tc（推荐）
  - Sender: 限制出站带宽
  - Receiver: 限制入站延迟/丢包（如果需要）
- **方案2**: 使用Docker网络插件（如`tc`网络驱动）
- **方案3**: 在host上配置网络限制（复杂，不推荐）

### 4. IPC通信

**确保socket可访问**:
- 两个容器必须挂载相同的卷（`-v /tmp:/tmp`）
- **保持socket路径格式一致**: 使用emulator格式（`/tmp/{uuid}_ctrl.sock`）而非container格式
- 确保socket文件权限正确（`os.chmod(socket_path, 0o777)`）
- 考虑socket文件的清理时机（在close()方法中）

**潜在问题**:
- Receiver容器实际上不需要访问这些socket，但为了一致性仍挂载
- 如果路径不一致，会导致观测线程无法接收数据

### 5. 资源管理

**容器生命周期**:
- 确保两个容器同时启动和停止
- 处理容器启动失败的情况
- 清理孤立的容器

## 🎯 预期效果

### 优势

1. **架构清晰**
   - Sender和Receiver职责分离
   - 更符合实际部署场景

2. **扩展性**
   - 可以独立扩展sender或receiver
   - 可以部署到不同机器

3. **调试便利**
   - 可以分别查看sender和receiver的日志
   - 可以独立调试每个组件

4. **复用现有代码**
   - Receiver容器已存在且可用
   - 可以参考`env_container.py`的实现

### 潜在问题

1. **网络延迟**
   - 容器间通信可能比localhost略慢
   - 但通常可以忽略

2. **资源开销**
   - 需要运行两个容器
   - 内存和CPU占用略高

3. **复杂度增加**
   - 需要管理两个容器的生命周期
   - 需要配置Docker网络

## 📚 参考资源

- `pandia/agent/env_container.py` - 分离架构的参考实现
- `pandia/agent/env_emulator.py` - 当前emulator实现
- `containers/sender/sb3_client.py` - Sender客户端参考
- `containers/receiver/controller.py` - Receiver控制器参考
- `pandia/constants.py` - 端口和常量定义

## 🔄 后续优化

1. **网络限制优化**
   - 使用更精确的网络仿真
   - 支持更复杂的网络拓扑

2. **监控和日志**
   - 统一的日志收集
   - 性能监控

3. **自动化测试**
   - 容器启动测试
   - 网络连接测试
   - IPC通信测试

## ⚠️ 关键问题清单

实施前必须确认和解决的问题：

### ✅ 必须解决的关键问题

1. **命令码协议不匹配** ⚠️
   - ❌ emulator使用命令码2启动（带网络配置）
   - ❌ sender/sb3_client.py不支持命令码2
   - ✅ **解决方案**: 在`sb3_client_emulator.py`中添加命令码2处理

2. **网络参数格式不匹配** ⚠️⚠️⚠️ **严重问题**
   - ❌ `env_emulator.py`的`start_webrtc()`发送的`net_sample['bw']`可能是：
     - **数值格式**（字节数）：通过`sample_net_params()`生成，如`{'bw': 3000000, 'delay': 0.02, 'loss': 0}`
     - **文件名格式**（字符串）：如`env_emulator_offline.py`直接传入`"02651.json"`
   - ❌ `sb3_client.py`的`start_simulator()`期望bw是**文件名字符串**（如`"02651.json"`）
   - ✅ **解决方案**: 
     - 方案A（推荐）：在分离模式下，统一使用数值格式，不使用traffic_shell文件，直接用tc限制带宽
     - 方案B：检测bw类型，如果是数值则创建临时配置文件或使用固定文件
     - 方案C：修改`env_emulator_separated.py`的`start_webrtc()`，确保发送文件名字符串

3. **网络接口变更** ⚠️
   - ❌ emulator: tc在`lo`接口
   - ❌ 分离模式: tc需要在`eth0`接口
   - ✅ **解决方案**: 修改tc命令和`get_tbf_rate`函数检查eth0

4. **Socket路径格式** ⚠️
   - ❌ container模式: `/tmp/pandia/sockets/{cid}*`
   - ✅ emulator模式: `/tmp/{uuid}_*.sock`
   - ✅ **解决方案**: 保持emulator格式以兼容现有代码

5. **文件注入机制** ⚠️
   - ❌ `sb3_client_emulator.py`不在镜像中
   - ✅ **解决方案**: 通过卷挂载`containers/sender`目录

6. **Traffic Shell脚本适配** ⚠️
   - ❌ `tc.sh`脚本可能硬编码使用`lo`接口
   - ✅ **解决方案**: 创建`tc_eth0.sh`或修改脚本参数

7. **Receiver Reset机制** ⚠️
   - ❌ emulator模式: 直接启动simulation_video_save（包含receiver）
   - ✅ 分离模式: 需要通过HTTP API调用receiver的reset
   - ✅ **解决方案**: 在`sb3_client_emulator.py`中添加reset_receiver方法

8. **STUN服务器初始化** ⚠️ **（可选，默认不使用）**
   - ✅ container模式有全局`setup_containers()`函数（使用STUN）
   - ❌ emulator模式没有STUN服务器
   - ✅ **简化方案**: 先不使用STUN，两个容器在同一Docker网络直接通信
   - ✅ **如果连接失败**: 再启用STUN（通过`use_stun=True`参数）

### 📝 需要验证的功能点

- [ ] Docker网络创建（sb3_net）
- [ ] STUN服务器（可选，仅在使用STUN时验证）
- [ ] 容器启动顺序和依赖关系（receiver先启动，获取IP后启动sender）
- [ ] WebRTC直接连接（不使用STUN时，验证连接是否成功）
- [ ] Receiver IP获取机制（重试逻辑是否足够）
- [ ] WebRTC连接建立（sender能否连接到receiver）
- [ ] 网络限制生效（tc限制是否正确应用）
- [ ] IPC通信正常（socket文件创建和访问）
- [ ] 观测数据接收（ObservationThread能否正常工作）
- [ ] 共享内存通信（Action数据传输）
- [ ] 命令码2处理（启动命令是否正确执行）
- [ ] 网络参数格式转换（数值vs文件名）
- [ ] 资源清理（容器停止和socket清理）
- [ ] offline版本的特殊处理（文件名格式）

### 🐛 潜在陷阱

1. **容器IP获取时机**
   - Receiver容器启动后需要等待一段时间才能获取IP
   - 需要添加重试机制

2. **网络接口名称**
   - 不同Docker网络配置下，接口名称可能不是`eth0`
   - 需要动态检测或配置

3. **STUN服务器需求（可选）**
   - ✅ **简化方案（推荐）**: 不使用STUN，两个容器在同一Docker网络直接通信
   - ✅ 如果连接成功，就不需要STUN
   - ⚠️ 如果WebRTC连接失败，再启用STUN（`use_stun=True`）
   - WebRTC的ICE机制在直连模式下也能工作（使用host candidates）

4. **网络参数格式转换**
   - `env_emulator.py`发送的bw可能是数值（字节）或文件名
   - 需要检测格式并正确转换
   - 建议在分离模式下统一使用数值+tc，避免依赖traffic_shell文件

5. **Traffic Shell脚本参数**
   - 确认`tc.sh`的参数格式和接口选择方式
   - 可能需要修改脚本或创建新脚本
   - 如果使用数值模式，可以跳过traffic_shell，直接用tc命令

6. **环境变量传递**
   - 确保所有必要的环境变量都正确传递
   - 特别注意`RECEIVER_IP`、`OBS_SOCKET_PATH`、`CTRL_SOCKET_PATH`

7. **offline版本的特殊性**
   - `env_emulator_offline.py`使用文件名格式（如"02651.json"）
   - `env_emulator.py`使用数值格式
   - 需要确保分离方案兼容两种格式
   - **建议**: 优先实现数值模式，offline版本可以适配或保持单独实现

8. **容器启动时序**
   - Receiver需要完全启动后才能获取IP
   - 需要足够的等待时间和重试机制
   - 当前方案中的`time.sleep(1)`可能不够，建议增加重试逻辑

