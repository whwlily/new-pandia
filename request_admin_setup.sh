#!/bin/bash
cat << 'EOF'
========================================
Docker镜像加速器配置请求
========================================

用户: wuhw
时间: $(date)
需求: 添加阿里云镜像加速器以拉取STUN镜像

当前问题:
- 现有镜像加速器在拉取 ich777/stun-turn-server 时超时
- 需要添加阿里云镜像加速器: https://oqmr3y0r.mirror.aliyuncs.com

请管理员执行以下操作:
----------------------------------------
1. 编辑配置文件:
   sudo nano /etc/docker/daemon.json

2. 在 registry-mirrors 数组最前面添加:
   "https://oqmr3y0r.mirror.aliyuncs.com"

   完整配置示例:
   {
       "registry-mirrors": [
           "https://oqmr3y0r.mirror.aliyuncs.com",
           "https://docker.m.daocloud.io",
           "https://dockerproxy.com",
           "https://docker.mirrors.ustc.edu.cn",
           "https://docker.nju.edu.cn"
       ]
   }

3. 保存文件并重启Docker:
   sudo systemctl restart docker

4. 验证配置:
   docker info | grep -A 10 "Registry Mirrors"

5. 测试拉取镜像:
   docker pull ich777/stun-turn-server:latest

完成后，用户可以运行:
   python test_separate_env.py

========================================
EOF
