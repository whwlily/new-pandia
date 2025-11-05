# Docker镜像加速器配置指南

## 问题
当前配置的镜像加速器在拉取 `ich777/stun-turn-server` 镜像时出现超时。

## 解决方案

### 需要管理员执行的步骤

1. **编辑Docker配置文件**
```bash
sudo nano /etc/docker/daemon.json
```

2. **在 `registry-mirrors` 数组的最前面添加阿里云镜像加速器**
```json
{
    "data-root":"/data2/docker/lib",
    "registry-mirrors": [
        "https://oqmr3y0r.mirror.aliyuncs.com",
        "https://docker.m.daocloud.io",
        "https://dockerproxy.com",
        "https://docker.mirrors.ustc.edu.cn",
        "https://docker.nju.edu.cn"
    ],
    "features": {
        "buildkit": true
    },
    "runtimes": {
        "nvidia": {
            "path": "nvidia-container-runtime",
            "runtimeArgs": []
        }
    }
}
```

3. **重启Docker服务**
```bash
sudo systemctl restart docker
```

4. **验证配置**
```bash
docker info | grep -A 10 "Registry Mirrors"
```

应该能看到阿里云镜像加速器在列表最前面。

5. **拉取镜像**
```bash
docker pull ich777/stun-turn-server:latest
```

## 当前配置的镜像加速器
- https://docker.m.daocloud.io/
- https://dockerproxy.com/
- https://docker.mirrors.ustc.edu.cn/
- https://docker.nju.edu.cn/

这些加速器可能在某些网络环境下无法正常工作，建议添加阿里云镜像加速器作为备用。

## 阿里云镜像加速器地址
```
https://oqmr3y0r.mirror.aliyuncs.com
```

