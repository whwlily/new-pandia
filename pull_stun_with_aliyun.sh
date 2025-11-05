#!/bin/bash
# 使用阿里云镜像加速器拉取STUN镜像

ALIYUN_MIRROR="https://oqmr3y0r.mirror.aliyuncs.com"
IMAGE_NAME="ich777/stun-turn-server:latest"

echo "======================================"
echo "使用阿里云镜像加速器拉取STUN镜像"
echo "======================================"
echo "镜像: $IMAGE_NAME"
echo "阿里云加速器: $ALIYUN_MIRROR"
echo ""

# 方法1: 临时添加阿里云加速器到配置（推荐）
echo "方法1: 临时添加阿里云加速器到Docker配置"
echo "----------------------------------------"

# 检查是否需要sudo权限来修改配置文件
NEED_SUDO=false
if [ ! -w /etc/docker/daemon.json ] 2>/dev/null; then
    NEED_SUDO=true
fi

# 备份当前配置
if [ -f /etc/docker/daemon.json ]; then
    if [ "$NEED_SUDO" = true ]; then
        sudo cp /etc/docker/daemon.json /etc/docker/daemon.json.bak.$(date +%Y%m%d_%H%M%S)
    else
        cp /etc/docker/daemon.json /etc/docker/daemon.json.bak.$(date +%Y%m%d_%H%M%S)
    fi
    echo "✅ 已备份配置文件"
fi

# 使用Python临时添加阿里云加速器
if [ "$NEED_SUDO" = true ]; then
    sudo python3 << 'PYTHON_SCRIPT'
import json
import os

daemon_json = "/etc/docker/daemon.json"
aliyun_mirror = "https://oqmr3y0r.mirror.aliyuncs.com"

# 读取现有配置
if os.path.exists(daemon_json):
    with open(daemon_json, 'r') as f:
        config = json.load(f)
else:
    config = {}

# 添加镜像加速器
if 'registry-mirrors' not in config:
    config['registry-mirrors'] = []

if aliyun_mirror not in config['registry-mirrors']:
    config['registry-mirrors'].insert(0, aliyun_mirror)
    print(f"✅ 添加阿里云镜像加速器到配置")

# 保存配置
os.makedirs(os.path.dirname(daemon_json), exist_ok=True)
with open(daemon_json, 'w') as f:
    json.dump(config, f, indent='\t', ensure_ascii=False)
PYTHON_SCRIPT
else
    python3 << 'PYTHON_SCRIPT'
import json
import os

daemon_json = "/etc/docker/daemon.json"
aliyun_mirror = "https://oqmr3y0r.mirror.aliyuncs.com"

# 读取现有配置
if os.path.exists(daemon_json):
    with open(daemon_json, 'r') as f:
        config = json.load(f)
else:
    config = {}

# 添加镜像加速器
if 'registry-mirrors' not in config:
    config['registry-mirrors'] = []

if aliyun_mirror not in config['registry-mirrors']:
    config['registry-mirrors'].insert(0, aliyun_mirror)
    print(f"✅ 添加阿里云镜像加速器到配置")

# 保存配置
os.makedirs(os.path.dirname(daemon_json), exist_ok=True)
with open(daemon_json, 'w') as f:
    json.dump(config, f, indent='\t', ensure_ascii=False)
PYTHON_SCRIPT
fi

if [ $? -eq 0 ]; then
    echo "✅ 配置文件已更新"
    
    # 重启Docker服务（需要root权限，但用户可以手动执行）
    echo "正在重启Docker服务..."
    if command -v systemctl >/dev/null 2>&1; then
        if sudo -n true 2>/dev/null; then
            sudo systemctl restart docker
            echo "✅ Docker服务已重启"
        else
            echo "⚠️  需要sudo权限重启Docker服务"
            echo "   请手动执行: sudo systemctl restart docker"
            echo "   或者执行: newgrp docker （重新加载docker组权限）"
        fi
    else
        echo "⚠️  无法重启Docker服务（systemctl不可用）"
        echo "   请手动重启Docker服务"
    fi
    sleep 2
    
    echo "验证配置..."
    docker info | grep -A 10 "Registry Mirrors" | head -6
    
    echo ""
    echo "开始拉取镜像..."
    docker pull $IMAGE_NAME
    
    if [ $? -eq 0 ]; then
        echo ""
        echo "======================================"
        echo "✅ 镜像拉取成功！"
        echo "======================================"
        docker images | grep stun-turn-server
    else
        echo ""
        echo "======================================"
        echo "❌ 镜像拉取失败"
        echo "======================================"
        echo "可能原因："
        echo "1. 网络连接问题"
        echo "2. 镜像加速器配置未生效（需要重启Docker）"
        echo "3. 可以尝试手动拉取: docker pull $IMAGE_NAME"
    fi
else
    echo "❌ 无法修改配置文件"
    if [ "$NEED_SUDO" = true ]; then
        echo ""
        echo "配置文件需要root权限，请执行："
        echo "1. sudo bash pull_stun_with_aliyun.sh"
        echo "或"
        echo "2. 手动编辑 /etc/docker/daemon.json，添加:"
        echo "   \"registry-mirrors\": [\"https://oqmr3y0r.mirror.aliyuncs.com\", ...]"
        echo "3. sudo systemctl restart docker"
        echo "4. docker pull ich777/stun-turn-server:latest"
    else
        echo "未知错误，请检查文件权限"
    fi
fi

