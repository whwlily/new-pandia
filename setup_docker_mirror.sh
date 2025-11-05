#!/bin/bash
# 添加阿里云镜像加速器到Docker配置

set -e

ALIYUN_MIRROR="https://oqmr3y0r.mirror.aliyuncs.com"
DAEMON_JSON="/etc/docker/daemon.json"

echo "======================================"
echo "配置Docker镜像加速器"
echo "======================================"

# 检查是否有sudo权限
if [ "$EUID" -ne 0 ]; then 
    echo "⚠️  需要root权限，请使用sudo运行此脚本"
    echo "   用法: sudo bash setup_docker_mirror.sh"
    exit 1
fi

# 备份配置文件
if [ -f "$DAEMON_JSON" ]; then
    cp "$DAEMON_JSON" "${DAEMON_JSON}.bak"
    echo "✅ 已备份配置文件到: ${DAEMON_JSON}.bak"
else
    echo "⚠️  配置文件不存在，将创建新文件"
fi

# 使用Python处理JSON（更可靠）
python3 << PYTHON_SCRIPT
import json
import os

daemon_json = "/etc/docker/daemon.json"
aliyun_mirror = "${ALIYUN_MIRROR}"

# 读取现有配置或创建新配置
if os.path.exists(daemon_json):
    with open(daemon_json, 'r') as f:
        config = json.load(f)
else:
    config = {}

# 添加镜像加速器
if 'registry-mirrors' not in config:
    config['registry-mirrors'] = []

# 检查是否已存在
if aliyun_mirror in config['registry-mirrors']:
    print(f"ℹ️  阿里云镜像加速器已存在: {aliyun_mirror}")
else:
    # 添加到最前面（优先使用）
    config['registry-mirrors'].insert(0, aliyun_mirror)
    print(f"✅ 添加阿里云镜像加速器: {aliyun_mirror}")

# 保存配置
os.makedirs(os.path.dirname(daemon_json), exist_ok=True)
with open(daemon_json, 'w') as f:
    json.dump(config, f, indent='\t', ensure_ascii=False)

print("\n当前镜像加速器配置:")
for i, mirror in enumerate(config['registry-mirrors'], 1):
    print(f"  {i}. {mirror}")
PYTHON_SCRIPT

echo ""
echo "======================================"
echo "重启Docker服务以应用配置..."
echo "======================================"

if systemctl restart docker 2>/dev/null; then
    echo "✅ Docker服务已重启"
else
    echo "⚠️  请手动重启Docker服务:"
    echo "   sudo systemctl restart docker"
fi

echo ""
echo "======================================"
echo "验证配置..."
echo "======================================"
docker info | grep -A 10 "Registry Mirrors" || echo "无法获取镜像加速器信息"

echo ""
echo "✅ 配置完成！"
echo "现在可以运行测试: python test_separate_env.py"

