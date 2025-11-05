#!/bin/bash
# 不使用sudo的STUN镜像拉取脚本（适用于已在docker组的用户）

IMAGE_NAME="ich777/stun-turn-server:latest"

echo "======================================"
echo "拉取STUN镜像（无需sudo权限）"
echo "======================================"
echo "镜像: $IMAGE_NAME"
echo ""

# 检查docker命令是否可用
if ! command -v docker &> /dev/null; then
    echo "❌ Docker命令不可用，请检查Docker安装"
    exit 1
fi

# 检查是否在docker组
if groups | grep -q docker; then
    echo "✅ 您已在docker组，可以直接使用docker命令"
else
    echo "⚠️  您不在docker组，可能需要sudo权限"
fi

echo ""
echo "当前配置的镜像加速器："
docker info 2>/dev/null | grep -A 5 "Registry Mirrors" || echo "无法获取镜像加速器信息"

echo ""
echo "检查镜像是否已存在..."
if docker images | grep -q "ich777/stun-turn-server"; then
    echo "✅ STUN镜像已存在："
    docker images | grep "ich777/stun-turn-server"
    echo ""
    read -p "镜像已存在，是否重新拉取？(y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "跳过拉取，使用现有镜像"
        exit 0
    fi
fi

echo ""
echo "======================================"
echo "开始拉取镜像..."
echo "======================================"
echo "提示：如果拉取速度慢或超时，说明需要配置镜像加速器"
echo "      请联系管理员添加阿里云镜像加速器到 /etc/docker/daemon.json"
echo ""

# 拉取镜像
docker pull $IMAGE_NAME

if [ $? -eq 0 ]; then
    echo ""
    echo "======================================"
    echo "✅ 镜像拉取成功！"
    echo "======================================"
    docker images | grep stun-turn-server
    echo ""
    echo "现在可以运行测试: python test_separate_env.py"
else
    echo ""
    echo "======================================"
    echo "❌ 镜像拉取失败"
    echo "======================================"
    echo ""
    echo "可能的原因和解决方案："
    echo ""
    echo "1. 网络连接问题"
    echo "   - 检查网络连接"
    echo "   - 尝试: ping registry-1.docker.io"
    echo ""
    echo "2. 需要配置镜像加速器（需要管理员权限）"
    echo "   请管理员执行以下步骤："
    echo ""
    echo "   a) 编辑 /etc/docker/daemon.json，添加："
    echo "      \"registry-mirrors\": ["
    echo "          \"https://oqmr3y0r.mirror.aliyuncs.com\","
    echo "          ...现有加速器..."
    echo "      ]"
    echo ""
    echo "   b) 重启Docker: sudo systemctl restart docker"
    echo ""
    echo "3. 手动拉取（如果已有配置）"
    echo "   docker pull $IMAGE_NAME"
    echo ""
    echo "4. 或者请管理员手动拉取镜像"
    echo "   sudo docker pull $IMAGE_NAME"
fi

