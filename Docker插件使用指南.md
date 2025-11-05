# Docker 插件使用指南

## 安装 Docker 插件

1. 打开 Cursor/VS Code
2. 按 `Ctrl+Shift+X`（Mac: `Cmd+Shift+X`）打开扩展商店
3. 搜索"Docker"
4. 安装 Microsoft 官方 Docker 插件
5. 重启编辑器

---

## 检查容器是否正确启动

### 步骤 1：打开 Docker 侧边栏

- 左侧栏点击 Docker 图标（蓝鲸图标的那个）

### 步骤 2：查看容器列表

展开 **CONTAINERS** 节点，应该看到：

**✅ 正确的双容器**：
```
sb3_receiver_abc123 (绿色图标)  ← Running
sb3_sender_abc123 (绿色图标)     ← Running
```

**❌ 错误的单容器或停止**：
```
sb3_emulator_abc123 (绿色图标)  ← 只有一个容器
或
sb3_sender_xxx (灰色图标)       ← 容器已停止
```

### 步骤 3：检查容器状态

**绿色图标** = 运行中 (Running)
**灰色图标** = 停止/退出 (Exited/Stopped)

### 步骤 4：查看容器详情

1. 右键容器 → **Inspect**
2. 查看容器详细信息：
   - **State.Status**: Running/Exited
   - **NetworkSettings**: IP 地址、网络配置
   - **Config.Env**: 环境变量（如 RECEIVER_IP）

---

## 查看容器日志

### 方式 1：通过插件（推荐）

1. 找到容器 `sb3_sender_xxx`
2. 右键点击
3. 选择 **"Show Logs"**
4. 日志会显示在底部面板

**正常日志示例**：
```
Starting WebRTC...
Connected to sb3_receiver_abc123
Received action: ...
```

### 方式 2：通过终端

```bash
# 实时查看日志
docker logs -f sb3_sender_xxx

# 查看最近 50 行
docker logs --tail 50 sb3_sender_xxx
```

---

## 进入容器内部

### 方式 1：通过插件

1. 右键容器
2. 选择 **"Attach Shell"** 或 **"Attach Terminal"**
3. 在容器内执行命令

### 方式 2：通过终端

```bash
# 进入容器
docker exec -it sb3_sender_xxx /bin/bash

# 查看进程
ps aux | grep peerconnection

# 检查环境变量
env | grep RECEIVER_IP

# 测试网络连接
ping sb3_receiver_xxx
```

---

## 验证双容器连接

### 检查 1：网络连接

```bash
# 查看 Docker 网络
docker network inspect sb3_net
```

应该看到两个容器都在 `sb3_net` 网络中，并且有 IP 地址。

### 检查 2：容器间通信

在 sender 容器中：
```bash
# 进入 sender 容器
docker exec -it sb3_sender_xxx /bin/bash

# 测试连接 receiver
ping -c 3 sb3_receiver_xxx

# 测试 HTTP 连接（receiver 控制端口）
curl http://sb3_receiver_xxx:9998/reset
```

### 检查 3：环境变量

在 sender 容器中：
```bash
# 检查 RECEIVER_IP 是否正确
echo $RECEIVER_IP

# 应该显示 receiver 容器的 IP 地址
```

---

## 常见问题排查

### 问题 1：只有一个容器运行

**原因**：可能还在使用单容器模式

**解决**：
1. 检查代码使用的是 `WebRTCEmulatorEnv` 还是 `WebRTContainerEnv`
2. 确认 `start_containers()` 方法已实现

### 问题 2：容器已停止

**原因**：容器启动失败

**解决**：
1. 查看容器日志：右键 → Show Logs
2. 检查错误信息
3. 确认网络、镜像是否正确

### 问题 3：无法连接

**原因**：网络配置问题

**解决**：
1. 检查 `sb3_net` 网络是否存在：`docker network ls`
2. 检查容器是否在同一网络：`docker network inspect sb3_net`
3. 确认 STUN 服务器已启动：`docker ps | grep stun`

---

## 快速检查清单

运行以下命令快速诊断：

```bash
# 1. 查看所有 Pandia 相关容器
docker ps -a | grep sb3

# 2. 检查网络
docker network inspect sb3_net

# 3. 查看容器 IP
docker inspect sb3_sender_xxx | grep IPAddress
docker inspect sb3_receiver_xxx | grep IPAddress

# 4. 查看容器日志
docker logs sb3_sender_xxx --tail 20
docker logs sb3_receiver_xxx --tail 20
```

---

## 插件特性总结

- ✅ 可视化容器状态
- ✅ 一键启动/停止容器
- ✅ 实时查看日志
- ✅ 进入容器内部
- ✅ 查看容器详细信息
- ✅ 管理 Docker 镜像
- ✅ 监控资源使用

