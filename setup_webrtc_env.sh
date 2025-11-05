#!/bin/bash

# Pandia WebRTC 环境快速安装脚本
# 适用于 Ubuntu 22.04 LTS

set -e  # 遇到错误立即退出

echo "========================================="
echo "Pandia WebRTC 环境安装脚本"
echo "========================================="
echo ""

# 检查是否为 root 用户
if [ "$EUID" -eq 0 ]; then 
   echo "错误: 请不要使用 root 用户运行此脚本"
   exit 1
fi

# 函数：检查命令是否存在
check_command() {
    if command -v $1 &> /dev/null; then
        echo "✓ $1 已安装"
        return 0
    else
        echo "✗ $1 未安装"
        return 1
    fi
}

# 检查系统
echo "1. 检查系统环境..."
echo "   操作系统: $(lsb_release -ds)"
echo "   架构: $(uname -m)"
echo ""

# 步骤 1: 安装 Docker
echo "2. 安装 Docker..."
if check_command docker; then
    echo "   Docker 已安装，跳过"
else
    echo "   正在安装 Docker..."
    curl -fsSL https://get.docker.com -o get-docker.sh
    sudo sh get-docker.sh
    sudo usermod -aG docker $USER
    echo "   请重新登录以使用户组更改生效"
fi
echo ""

# 步骤 2: 安装 NVIDIA Docker（如果需要）
echo "3. 检查 NVIDIA GPU..."
if command -v nvidia-smi &> /dev/null; then
    echo "   检测到 NVIDIA GPU"
    nvidia-smi --query-gpu=name --format=csv,noheader
    echo ""
    if ! check_command nvidia-docker; then
        echo "   安装 NVIDIA Docker..."
        distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
        curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
        curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | \
            sudo tee /etc/apt/sources.list.d/nvidia-docker.list
        sudo apt update
        sudo apt install -y nvidia-docker2
        sudo systemctl restart docker
        echo "   NVIDIA Docker 安装完成"
    else
        echo "   NVIDIA Docker 已安装"
    fi
else
    echo "   未检测到 NVIDIA GPU（将使用 CPU 模式）"
fi
echo ""

# 步骤 3: 安装基础工具
echo "4. 安装基础工具..."
sudo apt update
sudo apt install -y \
    build-essential \
    git \
    wget \
    curl \
    python3.8 \
    python3.8-dev \
    python3-pip \
    python3-venv
echo ""

# 步骤 4: 安装 Miniconda
echo "5. 安装 Miniconda..."
if check_command conda; then
    echo "   Conda 已安装"
else
    echo "   正在安装 Miniconda..."
    cd ~
    wget -q https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh
    bash Miniconda3-latest-Linux-x86_64.sh -b -p $HOME/miniconda3
    rm Miniconda3-latest-Linux-x86_64.sh
    
    # 添加到 PATH
    if ! grep -q "miniconda3" ~/.bashrc; then
        echo 'export PATH="$HOME/miniconda3/bin:$PATH"' >> ~/.bashrc
    fi
    
    export PATH="$HOME/miniconda3/bin:$PATH"
    conda init bash
    echo "   Conda 安装完成，请重新打开终端"
fi
echo ""

# 步骤 5: 创建 conda 环境
echo "6. 创建 Pandia conda 环境..."
if [ -d "$HOME/miniconda3/envs/pandia" ]; then
    echo "   环境 'pandia' 已存在"
else
    echo "   正在创建环境 'pandia'..."
    $HOME/miniconda3/bin/conda create -n pandia python=3.8.17 -y
    echo "   环境创建完成"
fi
echo ""

# 步骤 6: 拉取 Docker 镜像
echo "7. 拉取 Pandia Docker 镜像..."
docker pull johnson163/pandia_emulator || echo "   警告: 无法拉取 emulator 镜像"
docker pull johnson163/pandia_sender || echo "   警告: 无法拉取 sender 镜像"
docker pull johnson163/pandia_receiver || echo "   警告: 无法拉取 receiver 镜像"
echo ""

# 步骤 7: 安装 Python 依赖
echo "8. 安装 Python 依赖..."
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# 激活 conda 环境并安装依赖
$HOME/miniconda3/envs/pandia/bin/pip install -r requirements.txt

echo ""
echo "========================================="
echo "安装完成！"
echo "========================================="
echo ""
echo "下一步:"
echo "1. 重新打开终端或运行: source ~/.bashrc"
echo "2. 激活环境: conda activate pandia"
echo "3. 运行测试: python -m pandia.agent.env_emulator_offline"
echo ""
echo "如果遇到问题，请查看 WEBRTC_SETUP.md"
echo ""


