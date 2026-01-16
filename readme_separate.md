打包从服务器发送镜像到本地的方法
# 导出receiver镜像
docker save -o pandia_receiver_latest.tar johnson163/pandia_receiver:latest

# 导出sender镜像
docker save -o pandia_sender_latest.tar johnson163/pandia_sender:latest

# 导出emulator镜像
docker save -o pandia_emulator_latest.tar johnson163/pandia_emulator:latest

# 查看镜像信息
docker image inspect johnson163/pandia_receiver:latest

# 传输镜像到本地的方法
# SSH服务器信息:
# 跳板机: 别名 old_jump, IP 115.156.134.225, 用户名 nyw
# 目标服务器: 别名 wuhw, IP 192.168.0.168, 用户名 wuhw
# 连接方式: 本地机器 → 跳板机(old_jump/115.156.134.225) → 目标服务器(wuhw/192.168.0.168)

# 方法1: 使用scp通过跳板机传输 (在本地机器执行)
# 本地保存路径: /mnt/e/project/pandia/docker_images
# 方式1.1: 使用 -J 参数（推荐，SSH 7.3+）
# 传输所有tar文件
scp -J nyw@115.156.134.225 wuhw@192.168.0.168:/data2/wuhw/Workspace/docker_images_export/*.tar /mnt/e/project/pandia/docker_images/

# 方式1.2: 传输单个文件
scp -J nyw@115.156.134.225 wuhw@192.168.0.168:/data2/wuhw/Workspace/docker_images_export/johnson163_pandia_receiver_latest.tar /mnt/e/project/pandia/docker_images/
scp -J nyw@115.156.134.225 wuhw@192.168.0.168:/data2/wuhw/Workspace/docker_images_export/johnson163_pandia_sender_latest.tar /mnt/e/project/pandia/docker_images/
scp -J nyw@115.156.134.225 wuhw@192.168.0.168:/data2/wuhw/Workspace/docker_images_export/johnson163_pandia_emulator_latest.tar /mnt/e/project/pandia/docker_images/

# 方式1.3: 使用SSH别名（如果配置了SSH config）
# scp -J old_jump wuhw:/data2/wuhw/Workspace/docker_images_export/*.tar /mnt/e/project/pandia/docker_images/

# 方式1.4: 使用 ProxyCommand（兼容旧版本SSH）
scp -o ProxyCommand="ssh -W %h:%p nyw@115.156.134.225" wuhw@192.168.0.168:/data2/wuhw/Workspace/docker_images_export/*.tar /mnt/e/project/pandia/docker_images/

# 注意: 
# - 本地保存路径已设置为: /mnt/e/project/pandia/docker_images
# - 跳板机用户名: nyw (不是wuhw)
# - 目标服务器用户名: wuhw
# - 首次连接会提示确认跳板机和目标服务器的指纹，输入yes
# - 需要输入跳板机(nyw)和目标服务器(wuhw)的密码（如果使用密码认证）
# - 如果配置了SSH密钥，可以免密登录
# - 如果配置了SSH config，可以使用别名: scp -J old_jump wuhw:路径 本地路径

# 方法2: 使用rsync通过跳板机传输 (推荐，支持断点续传，在本地机器执行)
# 本地保存路径: /mnt/e/project/pandia/docker_images
# 方式2.1: 使用 -e 参数指定ssh命令
rsync -avzP -e "ssh -J nyw@115.156.134.225" wuhw@192.168.0.168:/data2/wuhw/Workspace/docker_images_export/*.tar /mnt/e/project/pandia/docker_images/

# 方式2.2: 使用SSH别名（如果配置了SSH config）
# rsync -avzP -e "ssh -J old_jump" wuhw:/data2/wuhw/Workspace/docker_images_export/*.tar /mnt/e/project/pandia/docker_images/

# 方式2.3: 使用 ProxyCommand
rsync -avzP -e "ssh -o ProxyCommand='ssh -W %h:%p nyw@115.156.134.225'" wuhw@192.168.0.168:/data2/wuhw/Workspace/docker_images_export/*.tar /mnt/e/project/pandia/docker_images/

# 方法3: 先压缩再传输 (在服务器执行压缩，在本地执行传输)
# 本地保存路径: /mnt/e/project/pandia/docker_images
# 服务器端（通过跳板机SSH连接）:
# ssh -J nyw@115.156.134.225 wuhw@192.168.0.168
# 或者使用别名: ssh wuhw (如果配置了SSH config)
# cd /data2/wuhw/Workspace/docker_images_export && tar czf docker_images.tar.gz *.tar
# 本地端:
scp -J nyw@115.156.134.225 wuhw@192.168.0.168:/data2/wuhw/Workspace/docker_images_export/docker_images.tar.gz /mnt/e/project/pandia/docker_images/
# 本地解压:
cd /mnt/e/project/pandia/docker_images && tar xzf docker_images.tar.gz
# 在本地机器上导入镜像
docker load -i 镜像文件名.tar


# 传输 drive_720p.yuv 文件到本地的方法
# 文件位置: /data2/wuhw/Workspace/Pandia/docker_mnt/media/drive_720p.yuv (大小: 6.5GB)
# 本地保存路径: /mnt/e/project/pandia/docker_images (或根据需要修改)
# 方法3: 先压缩再传输 (在服务器执行压缩，在本地执行传输)
# 服务器端（通过跳板机SSH连接）:
# ssh -J nyw@115.156.134.225 wuhw@192.168.0.168
# 或者使用别名: ssh wuhw (如果配置了SSH config)
# cd /data2/wuhw/Workspace/Pandia/docker_mnt/media && tar czf drive_720p.yuv.tar.gz drive_720p.yuv
# 本地端:
scp -J nyw@115.156.134.225 wuhw@192.168.0.168:/data2/wuhw/Workspace/Pandia/docker_mnt/media/drive_720p.yuv.tar.gz /mnt/e/project/pandia/docker_images/
# 本地解压:
cd /mnt/e/project/pandia/docker_images && tar xzf drive_720p.yuv.tar.gz


一、
开始进行第一步的分布式，需要完成分容器传输。将sender和reciever分到两个容器内启动并进行数据传输。
根据pandia源代码可以直接进行对env_container.py进行完善。
python -m pandia.agent.env_container
增加等待时间可以解决很多连接问题


遇到的问题
两个函数参数错误
多次运行的时候需要考虑端口是否被完全释放
关注一下sender reciever webrtc三者的创建启动的时序问题
经常遇到端口被占用或者未被监听的情况，是代码的问题吗？
经常的错误发生在socket路径未设置或者未正确设置

本地----服务器
Server-Side Changes (receiver)
拆分容器启动逻辑：在 pandia/agent/env_container.py 把 start_containers() 拆成 start_receiver_container() 和 start_sender_container()，让服务器只复用前半段（receiver 部分）。例如把 177:270:/data2/wuhw/Workspace/Pandia/pandia/agent/env_container.py 中的 receiver 启动代码抽成函数并暴露一个 start_remote_receiver()，接受 --receiver-only CLI flag。
新增 CLI 解析（在文件顶部或 if __name__ == "__main__": 末尾）读取 --receiver-only、--receiver-ip。
start_receiver_container() 完成后把 self.receiver_container_ip 写进一个可共享的位置（如 /tmp/pandia/receiver_ip.json 或 Redis），方便本地脚本读取。
落地运行脚本：添加 scripts/run_remote_receiver.sh 或更新 containers/receiver/controller.py 所在目录的启动脚本（日后只需 bash scripts/run_remote_receiver.sh --gpu all --media /data2/...）。脚本内容基本复用 docker run ... johnson163/pandia_receiver ... 那段命令，只保留必要卷挂载和环境变量，端口映射 (-p 9000:9000 -p 8443:8443) 改成宿主机对外暴露，必要时 --network host。
端口/数据路径配置：在服务器 /data2/wuhw/Workspace/Pandia/docker_mnt 下准备 media、traffic_shell 等目录并确认 controller 用到的 socket/日志路径存在（见 183:200 的卷挂载）。如需不同目录，在新增脚本里改成变量，并把路径同步到说明文档 readme_separate.md。
本地改动（sender）
参数化 receiver 地址：在 pandia/containers/sender/sb3_client_emulator.py（或 rllib_client.py，看你使用哪一个）中添加命令行参数 --receiver-host、--receiver-port；默认从 os.environ["RECEIVER_HOST"] 读取。现在 env_container.py 把容器内 IP 注入 RECEIVER_IP，你需要让脚本支持手动指定公网/隧道地址。
独立 sender 启动脚本：在根目录或 containers/sender 下加 run_remote_sender.sh，封装以下步骤：
从参数读取 RECEIVER_HOST。
docker run --rm -e RECEIVER_IP=${RECEIVER_HOST} ... johnson163/pandia_sender python -m sb3_client_emulator。
若你在 WSL 里本地运行 Python 版本，也可在 pandia/train/train_sb3_container.py 中添加 --remote-receiver 开关，跳过 start_receiver_container() 并直接把 config["receiver_host"] 写入环境变量后只起 sender 容器。
控制 socket 调整：目前 sender/host 通过 /tmp/pandia/sockets/<cid> 的 UNIX socket 通讯，只能在同一台机器生效。分机部署时需要把控制通道改成 TCP/UDP。常见做法：
在 pandia/agent/env_container.py 里新增 self.ctrl_socket = socket.socket(AF_INET, SOCK_DGRAM)，端口号通过配置文件决定；sender 端的 sb3_client_emulator.py 同样改为连接服务器 IP。你可以在 OBS_SOCKET_PATH/CTRL_SOCKET_PATH 的环境变量处增加一个模式判断：若路径以 tcp:// 开头就走 TCP，若以 /tmp 开头则沿用原有 UNIX socket。
修改位置：137:170（socket 初始化）、248:271（向 sender 注入 socket 信息）。在 sender 端查找 OBS_SOCKET_PATH、CTRL_SOCKET_PATH 的使用点，通常在 pandia/containers/sender/pandia/... 的管道读写逻辑里，添加 TCP 读写实现。
配置与文档
在 readme_separate.md 增补“服务器开启 receiver / 本地 sender”章节，记下：
服务器启动脚本名、需要开放的端口、如何检查 docker logs。
本地 sender 启动命令、需要的 SSH 隧道（示例 ssh -J ... -L 9000:192.168.0.168:9000 ...）。
常见错误（端口被占用、socket 路径不对）以及排查命令。
调试要点
端口占用：新增一段 bash 函数（写进 scripts/run_remote_receiver.sh）在 docker run 前执行 lsof -ti:9000 -sTCP:LISTEN | xargs -r kill -9 或提醒用户手动释放。
容器等待时间：在 env_container.py 中 start_sender_container() 之前增加 time.sleep(10) 或重试逻辑，确保服务端 ready；也可以把等待部分抽成 wait_for_receiver_ready(receiver_host, port=9999)，远端部署时调用同一函数但传入公网地址。
日志落盘：确保 docker run 时加 -e SENDER_LOG=/tmp/sender.log（已有）且把 /tmp/pandia/logs 挂载出来，便于跨机器查看。
按这些步骤改完后，你就有：服务器端一个只负责 receiver 的脚本；本地 sender/训练代码可以通过配置指定要连接的服务器，控制通道也支持跨主机通信，边训练边排查端口问题。