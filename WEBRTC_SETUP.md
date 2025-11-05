# WebRTC 环境配置和源码下载方案

本项目通过 Docker 容器使用自定义的 WebRTC，所以您不需要在本地直接编译 WebRTC。以下提供了完整的配置方案。

---

## 方案 1：使用 Docker 镜像（推荐 - 最简单）

项目已经提供了预编译的 Docker 镜像，您可以直接使用，无需编译 WebRTC。

### 1. 系统要求

- **操作系统**: Ubuntu 22.04 LTS 或更高版本
- **Python**: Python 3.8.17
- **Docker**: 已安装并运行
- **NVIDIA GPU**: （可选）如果需要硬件编解码
- **内存**: 建议至少 8GB
- **磁盘空间**: 至少 50GB

### 2. 安装系统依赖

```bash
# 更新系统
sudo apt update
sudo apt upgrade -y

# 安装基础工具
sudo apt install -y build-essential git wget curl

# 安装 Docker（如果未安装）
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# 将用户添加到 docker 组
sudo usermod -aG docker $USER

# 安装 NVIDIA Docker（如果需要 GPU 支持）
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | \
  sudo tee /etc/apt/sources.list.d/nvidia-docker.list
sudo apt update
sudo apt install -y nvidia-docker2
sudo systemctl restart docker

# 安装 Python 和 pip
sudo apt install -y python3.8 python3.8-dev python3-pip

# 安装 conda（推荐用于 Python 环境管理）
wget https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh
bash Miniconda3-latest-Linux-x86_64.sh -b
~/.bashrc # 重新加载环境变量
```

### 3. 安装 Python 依赖

```bash
# 创建 conda 环境
conda create -n pandia python=3.8.17 -y
conda activate pandia

# 安装项目依赖
cd ~/Workspace/Pandia
pip install -r requirements.txt
```

### 4. 使用预编译的 Docker 镜像

项目使用的预编译镜像位于 Docker Hub，可以直接拉取：

```bash
# 拉取 WebRTC 容器镜像
docker pull johnson163/pandia_emulator
docker pull johnson163/pandia_sender
docker pull johnson163/pandia_receiver
```

现在您可以开始使用项目了！

---

## 方案 2：从源码编译 WebRTC（可选）

如果您需要修改 WebRTC 或想要完全控制构建过程，可以按照以下步骤编译。

### 1. 安装 WebRTC 编译依赖

```bash
# 安装基础编译工具
sudo apt update
sudo apt install -y \
    build-essential \
    git \
    curl \
    python3 \
    ninja-build \
    pkg-config \
    libgtk-3-dev \
    libx11-dev \
    libxext-dev \
    libxrender-dev \
    libxtst6 \
    libxi6 \
    libnss3-dev \
    libasound2-dev \
    libpulse-dev \
    libdrm2 \
    libgbm1 \
    libxkbcommon-dev \
    libpci-dev \
    libatk-bridge2.0-dev \
    libgtk-3-dev \
    libxss1 \
    libgdk-pixbuf2.0-dev

# 安装 depot_tools
cd ~
git clone https://chromium.googlesource.com/chromium/tools/depot_tools.git
export PATH="$PATH:$(pwd)/depot_tools"
echo 'export PATH="$PATH:$(pwd)/depot_tools"' >> ~/.bashrc
source ~/.bashrc
```

### 2. 下载 WebRTC 源码

```bash
# 创建目录结构
mkdir -p ~/Workspace
cd ~/Workspace

# 获取 WebRTC 源码（这个过程可能需要 30-60 分钟，下载约 10GB）
fetch --nohooks webrtc

# 进入源码目录
cd src

# 拉取自定义的 Pandia 修改
git remote add pandia https://github.com/johnson-li/webrtc.git
git fetch pandia
git checkout -b pandia pandia/pandia
```

### 3. 安装 WebRTC 特定依赖

```bash
cd ~/Workspace/src

# 更新依赖（这会安装更多的系统包）
gclient sync

# 安装额外依赖
./build/install-build-deps.sh
```

### 4. 编译 WebRTC

```bash
# 切换到 Pandia 目录
cd ~/Workspace/Pandia

# 运行编译脚本
bash compile.sh
```

编译过程可能需要 30-60 分钟，取决于您的 CPU 性能。

---

## 方案 3：混合方案（使用预编译但本地开发）

如果您主要使用预编译版本，但偶尔需要调试或修改容器：

### 1. 克隆并准备源码（用于查看和参考）

```bash
# 如果只需要查看 WebRTC 源码结构
mkdir -p ~/Workspace
cd ~/Workspace
git clone https://github.com/johnson-li/webrtc.git
cd webrtc
git checkout pandia
```

### 2. 使用 Docker 进行开发

```bash
# 本地构建容器（如果需要修改）
cd ~/Workspace/Pandia
docker compose build

# 或直接使用预编译镜像
docker run --rm -it johnson163/pandia_emulator bash
```

---

## 快速验证安装

### 测试 Python 环境

```bash
# 激活环境
conda activate pandia

# 测试导入
python -c "import pandia; print('Pandia installed successfully!')"
python -c "import docker; print('Docker Python library installed!')"
```

### 测试 Docker

```bash
# 测试基础 Docker
docker run hello-world

# 测试 NVIDIA Docker（如果有 GPU）
docker run --rm --gpus all nvidia/cuda:11.0-base nvidia-smi
```

### 测试 Pandia

```bash
cd ~/Workspace/Pandia
conda activate pandia

# 运行简单测试
python -m pandia.agent.env_emulator_offline

# 或运行完整训练（这会启动 Docker 容器）
python -m pandia.train.train_sb3_simple_simulator
```

---

## 常用命令

### 管理 Docker 容器

```bash
# 查看运行的容器
docker ps

# 查看所有容器
docker ps -a

# 停止所有 Pandia 容器
docker ps -q --filter "ancestor=johnson163/pandia_emulator" | xargs docker stop

# 清理未使用的容器和镜像
docker system prune -a
```

### 查看日志

```bash
# 查看容器日志
docker logs <container_name>

# 实时跟踪日志
docker logs -f <container_name>
```

### 进入容器调试

```bash
# 进入运行中的容器
docker exec -it <container_name> /bin/bash

# 或直接启动交互式容器
docker run --rm -it --cap-add=NET_ADMIN johnson163/pandia_emulator /bin/bash
```

---

## 故障排除

### 1. Docker 权限问题

```bash
# 将用户添加到 docker 组
sudo usermod -aG docker $USER
# 重新登录
```

### 2. NVIDIA Docker 问题

```bash
# 验证 NVIDIA Docker 安装
docker run --rm --gpus all nvidia/cuda:11.0-base nvidia-smi

# 如果失败，重新安装
sudo apt remove nvidia-docker2
sudo apt autoremove
# 重新按照安装步骤
```

### 3. Python 依赖冲突

```bash
# 重新创建 conda 环境
conda deactivate
conda remove -n pandia --all
conda create -n pandia python=3.8.17 -y
conda activate pandia
pip install -r requirements.txt
```

### 4. 网络问题（git 拉取失败）

```bash
# 配置 git 代理（如果需要）
git config --global http.proxy http://proxy.example.com:8080
git config --global https.proxy https://proxy.example.com:8080
```

---

## 推荐工作流程

1. **开发阶段**: 使用方案 1（Docker 镜像），专注于 Python 代码开发
2. **调试阶段**: 使用方案 3（混合），可以进入容器查看 WebRTC 行为
3. **修改 WebRTC**: 使用方案 2（完整编译），进行 WebRTC 底层修改

---

## 相关资源

- **WebRTC 官方文档**: https://webrtc.org/
- **项目 GitHub**: https://github.com/whwlily/pandia
- **WebRTC 修改版**: https://github.com/johnson-li/webrtc/tree/pandia
- **Docker Hub**: https://hub.docker.com/u/johnson163

---

## 注意事项

1. **磁盘空间**: WebRTC 源码和编译产物需要大量空间（约 50-100GB）
2. **编译时间**: 首次编译 WebRTC 可能需要 1-2 小时
3. **网络要求**: 下载源码需要稳定的网络连接
4. **GPU 支持**: 硬件编解码需要 NVIDIA GPU 和相应的驱动


