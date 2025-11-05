#!/bin/bash

echo "=== STUN服务器配置脚本 ==="

# 1. 创建Docker网络（如果不存在）
echo "1. 检查/创建Docker网络 sb3_net..."
docker network inspect sb3_net > /dev/null 2>&1
if [ $? -ne 0 ]; then
    docker network create sb3_net
    echo "   ✅ 网络 sb3_net 已创建"
else
    echo "   ✅ 网络 sb3_net 已存在"
fi

# 2. 检查STUN容器是否已存在
echo "2. 检查STUN容器..."
if docker ps -a | grep -q sb3_stun; then
    echo "   ⚠️  STUN容器已存在，正在重启..."
    docker stop sb3_stun 2>/dev/null
    docker rm sb3_stun 2>/dev/null
fi

# 3. 拉取镜像（如果需要）
echo "3. 检查STUN镜像..."
if ! docker images | grep -q ich777/stun-turn-server; then
    echo "   正在拉取镜像 ich777/stun-turn-server..."
    docker pull ich777/stun-turn-server
fi

# 4. 启动STUN容器
echo "4. 启动STUN服务器容器..."
docker run -d \
  --name sb3_stun \
  --network sb3_net \
  --restart unless-stopped \
  -p 3478:3478 \
  -p 3478:3478/udp \
  -p 5349:5349 \
  -p 5349:5349/udp \
  ich777/stun-turn-server

# 5. 验证
echo "5. 验证安装..."
sleep 2
if docker ps | grep -q sb3_stun; then
    echo "   ✅ STUN服务器运行成功！"
    echo ""
    echo "容器信息:"
    docker ps | grep sb3_stun
    echo ""
    echo "网络信息:"
    docker network inspect sb3_net | grep -A 5 sb3_stun
else
    echo "   ❌ STUN服务器启动失败，请检查日志:"
    docker logs sb3_stun
    exit 1
fi

echo ""
echo "=== 配置完成 ==="
echo "STUN服务器地址: sb3_stun (在Docker网络sb3_net中)"
echo "端口: 3478 (STUN), 5349 (TURN)"
echo ""
echo "查看日志: docker logs -f sb3_stun"
echo "停止服务: docker stop sb3_stun"

