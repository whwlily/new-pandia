# 阿里云镜像加速器使用说明

## ❌ 错误用法

直接使用镜像地址作为镜像名（会导致403错误）：
```bash
docker pull oqmr3y0r.mirror.aliyuncs.com/instrumentisto/coturn:latest
```

## ✅ 正确用法

### 方法1：配置Docker daemon（推荐，需要管理员权限）

1. **在 `/etc/docker/daemon.json` 中添加镜像加速器**：
```json
{
    "registry-mirrors": [
        "https://oqmr3y0r.mirror.aliyuncs.com"
    ]
}
```

2. **重启Docker**：
```bash
sudo systemctl restart docker
```

3. **使用原始镜像名拉取**（Docker会自动通过加速器）：
```bash
docker pull ich777/stun-turn-server:latest
```

### 方法2：使用备选STUN镜像（如果可用）

如果 `ich777/stun-turn-server` 无法拉取，可以尝试使用其他STUN镜像：

```bash
# 尝试不同的STUN镜像
docker pull instrumentisto/coturn:latest
# 或
docker pull coturn/coturn:latest
```

### 方法3：使用现有已配置的镜像加速器

您当前已配置了多个镜像加速器：
- https://docker.m.daocloud.io/
- https://dockerproxy.com/
- https://docker.mirrors.ustc.edu.cn/
- https://docker.nju.edu.cn/

直接使用原始镜像名，Docker会自动尝试这些加速器：
```bash
docker pull ich777/stun-turn-server:latest
```

## 为什么直接使用加速器地址会失败？

阿里云镜像加速器是一个**代理服务**，不是镜像仓库。它应该配置在Docker daemon中，而不是直接作为镜像地址使用。

## 当前问题

根据错误信息，阿里云可能已经调整了镜像加速器的使用方式。建议：

1. **使用其他已配置的镜像加速器**（daoCloud, dockerproxy等）
2. **尝试备选STUN镜像**（coturn等）
3. **或联系管理员添加其他镜像加速器**

