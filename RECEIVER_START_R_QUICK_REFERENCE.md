# receiver_start_R.py 快速参考

## 🚀 基本使用

### 启动Receiver

```bash
# 自动检测内网IP
python -m pandia.agent.receiver_start_R --cid test123

# 手动指定内网IP
python -m pandia.agent.receiver_start_R --cid test123 --local-ip 192.168.0.20

# 使用自定义STUN服务器
python -m pandia.agent.receiver_start_R --cid test123 --stun-server stun1.l.google.com
```

### 停止Receiver

```bash
python -m pandia.agent.receiver_start_R --cid test123 --stop-only
```

## 📋 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--cid` | 容器ID后缀 | 随机8字符 |
| `--local-ip` | 手动指定内网IP | 自动检测 |
| `--stun-server` | STUN服务器地址 | stun.l.google.com |
| `--stop-only` | 仅停止容器 | False |

## 📊 输出信息

启动成功后会显示：

```
📍 Local network IP: 192.168.0.20
✅ Receiver running in host network mode
   Accessible at: 192.168.0.20

💡 For Sender Configuration:
   RECEIVER_IP = "192.168.0.20"
   RECEIVER_PORT = 9999
```

**重要**：记录这个IP地址，用于配置Sender。

## ✅ 检查清单

使用 `receiver_start_R.py` 时：

- [ ] Receiver已启动并显示内网IP
- [ ] 记录了输出的IP地址
- [ ] 防火墙已配置（TCP 9999, 9998, UDP 10000-65535）
- [ ] Sender配置使用正确的Receiver IP
- [ ] 两台主机在同一局域网
- [ ] 可以从Sender主机ping通Receiver主机

## 🔧 常见问题

### Q: IP检测失败？

```bash
# 手动指定IP
python -m pandia.agent.receiver_start_R --cid test123 --local-ip <你的内网IP>
```

### Q: 如何查看当前IP？

```bash
# 在Receiver主机上
ip addr show | grep "inet " | grep -v "127.0.0.1"
```

### Q: 如何验证连接？

```bash
# 从Sender主机测试
nc -zv <receiver_ip> 9999
curl http://<receiver_ip>:9998/reset
```

## 📝 下一步

1. 启动Receiver并记录IP
2. 配置Sender使用该IP
3. 测试连接
4. 开始数据传输测试

