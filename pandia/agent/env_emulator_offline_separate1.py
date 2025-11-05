import json
import os
import socket
import docker
import time
import uuid
import gymnasium
from matplotlib import pyplot as plt
import numpy as np
import re
import shutil
from pandia import BIN_PATH, RESULTS_PATH
from pandia.agent.action import Action
from pandia.agent.env import WebRTCEnv
from pandia.agent.env_config_offline import ENV_CONFIG
from pandia.agent.observation_thread import ObservationThread
from pandia.agent.reward import reward
from pandia.analysis.stream_illustrator import DPI, FIG_EXTENSION, generate_diagrams
from pandia.constants import M, K
from datetime import datetime
from scipy.ndimage import uniform_filter1d
from pandia.agent.q_network import q_network, q_ensemble, gmm_policy
from scipy.stats import norm
from scipy.optimize import minimize
import subprocess
import matplotlib.animation as animation
import onnxruntime as ort

class WebRTCEmulatorEnv_separate1(WebRTCEnv):
    def __init__(self, config=ENV_CONFIG, net_config={}, curriculum_level=0) -> None: 
        super().__init__(config, curriculum_level)
        # Exp settings
        self.uuid = str(uuid.uuid4())[:8]
        self.termination_timeout = 3
        # Logging settings
        self.logging_path = config['gym_setting'].get('logging_path', None)
        self.sb3_logging_path = config['gym_setting'].get('sb3_logging_path', None)
        self.obs_logging_path = config['gym_setting'].get('obs_logging_path', None)
        self.enable_own_logging = config['gym_setting'].get('enable_own_logging', False)
        if self.enable_own_logging:
            self.logging_path = f'{self.logging_path}.{self.uuid}'
            self.sb3_logging_path = f'{self.sb3_logging_path}.{self.uuid}'
        # RL settings
        self.init_timeout = 10
        # Tracking
        self.bad_reward_count = 0
        try:
            self.docker_client = docker.from_env()
        except Exception as e:
            print(f"Warning: Docker client initialization failed: {e}")
            print("Continuing without Docker support...")
            self.docker_client = None
        self.control_socket = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.obs_socket = self.create_observer()
        self.obs_thread = ObservationThread(self.obs_socket, logging_path=self.obs_logging_path)
        self.obs_thread.start()
        
        # 🔧 分离模式：设置网络（默认启动STUN，因为receiver需要它），启动两个容器
        self.setup_network(use_stun=True)  # receiver容器需要STUN服务器才能正常启动
        self.start_containers()
        
        self.monitor_data = []
        # network settings
        self.net_config = net_config
        
        # 🔧 添加容器引用
        self.receiver_container = None
        self.sender_container = None
        self.receiver_container_ip = None
        self.network = None

    def setup_network(self, use_stun=True):
        """初始化Docker网络和STUN服务器
        
        注意：receiver容器的controller.py需要STUN服务器才能正常启动，
        所以默认需要启动STUN服务器。
        """
        if self.docker_client is None:
            return
        
        # 创建或获取网络
        try:
            self.network = self.docker_client.networks.get('sb3_net')
            print("✅ Docker网络 sb3_net 已存在")
        except docker.errors.NotFound:
            self.network = self.docker_client.networks.create('sb3_net', driver='bridge')
            print("✅ 创建了Docker网络 sb3_net")
        
        # STUN服务器（receiver容器需要它）
        if use_stun:
            try:
                self.stun_container = self.docker_client.containers.get('sb3_stun')
                # 检查容器是否在运行
                self.stun_container.reload()
                if self.stun_container.status != 'running':
                    # 容器存在但未运行，删除并重新启动
                    print("⚠️  STUN容器存在但未运行，重新启动...")
                    try:
                        self.stun_container.remove(force=True)
                    except:
                        pass
                    raise Exception("STUN容器未运行，需要重新创建")
                print("✅ STUN服务器已存在并运行中")
            except (docker.errors.NotFound, Exception):
                # 使用Docker Python API启动STUN容器
                print("正在启动STUN服务器...")
                
                # 尝试多个STUN镜像（按优先级排序）
                # 注意：由于网络问题，优先使用已验证可用的镜像
                # 如果某个镜像拉取失败，会自动尝试下一个
                stun_images = [
                    'instrumentisto/coturn:latest',        # 优先：已验证可拉取的coturn镜像
                    'ich777/stun-turn-server:latest',      # 备选1: 原始STUN服务器镜像
                    'coturn/coturn:latest',                # 备选2: 官方coturn镜像
                ]
                
                stun_container_started = False
                last_error = None
                
                for stun_image in stun_images:
                    try:
                        print(f"  尝试使用镜像: {stun_image}")
                        # 先检查镜像是否存在
                        try:
                            self.docker_client.images.get(stun_image)
                            print(f"  ✅ 镜像已存在: {stun_image}")
                        except docker.errors.ImageNotFound:
                            print(f"  ⚠️  镜像不存在，尝试拉取: {stun_image}")
                            print(f"  ℹ️  使用docker pull命令拉取（将自动使用已配置的镜像加速器）")
                            try:
                                # 使用subprocess调用docker pull，这样可以自动使用Docker daemon配置的镜像加速器
                                # 这比直接用docker Python库更可靠，因为会使用系统配置的加速器
                                import subprocess
                                pull_cmd = ['docker', 'pull', stun_image]
                                result = subprocess.run(
                                    pull_cmd,
                                    capture_output=True,
                                    text=True,
                                    timeout=300  # 5分钟超时
                                )
                                
                                if result.returncode == 0:
                                    print(f"  ✅ 镜像拉取成功: {stun_image}")
                                    # 拉取成功后，重新获取镜像对象
                                    self.docker_client.images.get(stun_image)
                                else:
                                    error_msg = result.stderr.strip() if result.stderr else result.stdout.strip()
                                    raise Exception(f"docker pull失败: {error_msg}")
                                    
                            except subprocess.TimeoutExpired:
                                error_str = "拉取超时（超过5分钟）"
                                print(f"  ❌ {error_str}")
                                print(f"  💡 提示: 网络连接较慢，请检查:")
                                print(f"     1. Docker daemon是否已配置镜像加速器")
                                print(f"     2. 网络连接是否正常")
                                print(f"     3. 可以手动拉取: docker pull {stun_image}")
                                last_error = Exception(error_str)
                                continue
                            except Exception as pull_error:
                                error_str = str(pull_error)
                                print(f"  ❌ 镜像拉取失败: {error_str}")
                                
                                # 如果拉取失败且提示超时，建议用户配置镜像加速器
                                if 'timeout' in error_str.lower() or 'connection' in error_str.lower():
                                    print(f"  💡 提示: 网络连接失败，建议:")
                                    print(f"     1. 添加阿里云镜像加速器到 /etc/docker/daemon.json:")
                                    print(f"        \"registry-mirrors\": [\"https://oqmr3y0r.mirror.aliyuncs.com\", ...]")
                                    print(f"     2. 重启Docker: sudo systemctl restart docker")
                                    print(f"     3. 或手动拉取: docker pull {stun_image}")
                                
                                last_error = pull_error
                                continue  # 尝试下一个镜像
                        
                        # 启动容器
                        # 不同的STUN镜像可能需要不同的启动参数
                        container_kwargs = {
                            'image': stun_image,
                            'name': 'sb3_stun',
                            'network': 'sb3_net',
                            'ports': {
                                '5349/tcp': 5349,
                                '5349/udp': 5349,
                                '3478/tcp': 3478,
                                '3478/udp': 3478,
                            },
                            'detach': True,
                            'remove': False,
                        }
                        
                        # 对于coturn镜像，可能需要额外的环境变量或命令
                        if 'coturn' in stun_image.lower():
                            # coturn镜像通常会自动启动，但可以添加环境变量
                            container_kwargs['environment'] = {
                                'EXTERNAL_IP': '',  # 如果知道公网IP可以设置
                            }
                        
                        self.stun_container = self.docker_client.containers.run(**container_kwargs)
                        time.sleep(2)  # 等待STUN服务器启动
                        print(f"✅ 使用镜像 {stun_image} 启动了STUN服务器")
                        stun_container_started = True
                        break
                        
                    except docker.errors.APIError as e:
                        # 如果容器名已存在，尝试获取
                        if 'already in use' in str(e).lower() or 'already exists' in str(e).lower():
                            try:
                                self.stun_container = self.docker_client.containers.get('sb3_stun')
                                print("✅ STUN服务器已存在")
                                stun_container_started = True
                                break
                            except:
                                pass
                        last_error = e
                        continue  # 尝试下一个镜像
                    except Exception as e:
                        last_error = e
                        continue  # 尝试下一个镜像
                
                if not stun_container_started:
                    error_msg = f'启动STUN服务器失败，已尝试所有镜像源。\n'
                    error_msg += f'最后错误: {last_error}\n'
                    error_msg += f'\n请手动拉取STUN镜像:\n'
                    error_msg += f'  docker pull ich777/stun-turn-server\n'
                    error_msg += f'或者配置Docker镜像加速器: https://help.aliyun.com/document_detail/60750.html\n'
                    error_msg += f'或者使用国内镜像源手动拉取镜像'
                    raise Exception(error_msg)
        else:
            print("⚠️  警告: 不使用STUN服务器，receiver容器可能无法正常启动")

    def start_containers(self):
        """启动receiver和sender两个容器"""
        if self.docker_client is None:
            raise Exception("Docker client not available")
        
        uuid = self.uuid
        
        # 🔧 步骤1: 启动Receiver容器（使用Docker Python API）
        container_name = f'sb3_receiver_{uuid}'
        print(f"启动Receiver容器: {container_name}")
        print('============================================')
        
        try:
            # 使用Docker Python API直接启动容器
            # 注意：对于GPU支持，根据docker库版本不同可能需要不同的参数
            # 尝试使用device_requests（docker>=4.4.0）或只使用runtime
            try:
                # 尝试使用device_requests方式（新版本docker库）
                from docker.types import DeviceRequest
                device_requests = [DeviceRequest(count=-1, capabilities=[['gpu']])]
                use_device_requests = True
            except (ImportError, AttributeError):
                # 如果device_requests不可用，回退到只使用runtime
                device_requests = None
                use_device_requests = False
            
            run_kwargs = {
                'image': 'johnson163/pandia_receiver',
                'command': 'python3 -u /app/receiver_scripts/controller.py',  # 使用挂载的修改后的controller.py
                'name': container_name,
                'hostname': container_name,
                'network': 'sb3_net',
                'runtime': 'nvidia',
                'cap_add': ['NET_ADMIN'],
                'environment': {
                    'NVIDIA_DRIVER_CAPABILITIES': 'all',
                    'STUN_NAME': 'sb3_stun',  # receiver需要STUN服务器名称
                    'PYTHONPATH': '/app/receiver_scripts:/app',
                },
                'volumes': {
                    '/tmp': {'bind': '/tmp', 'mode': 'rw'},
                    '/data2/wuhw/Workspace/Pandia/docker_mnt/media': {'bind': '/app/media', 'mode': 'rw'},
                    '/data2/wuhw/Workspace/Pandia/docker_mnt/traffic_shell': {'bind': '/app/traffic_shell', 'mode': 'rw'},
                    '/data2/wuhw/Workspace/Pandia/containers/receiver': {'bind': '/app/receiver_scripts', 'mode': 'ro'},  # 挂载修改后的controller.py
                },
            }
            
            if use_device_requests:
                run_kwargs['device_requests'] = device_requests
            # 如果device_requests不可用，仅通过runtime='nvidia'来支持GPU
            
            self.receiver_container = self.docker_client.containers.run(
                detach=True,
                auto_remove=False,
                **run_kwargs
            )
            print(f'✅ 容器已创建: {self.receiver_container.id[:12]}')
        except docker.errors.APIError as e:
            # 如果容器已存在，先删除再创建
            try:
                old_container = self.docker_client.containers.get(container_name)
                old_container.remove(force=True)
                print(f'⚠️  删除已存在的容器: {container_name}')
                # 重新运行（递归调用）
                return self.start_containers()
            except docker.errors.NotFound:
                raise Exception(f'启动Receiver容器失败: {e}')
        
        # 🔧 步骤2: 等待容器启动并获取IP
        print('等待容器启动...')
        max_retries = 20
        receiver_ip = None
        
        for retry in range(max_retries):
            try:
                # 等待容器启动
                time.sleep(1 if retry == 0 else 0.5)
                
                # 刷新容器状态
                self.receiver_container.reload()
                
                # 检查容器状态
                if self.receiver_container.status == 'exited':
                    # 容器已退出，查看日志和退出码
                    exit_code = self.receiver_container.attrs['State']['ExitCode']
                    logs = self.receiver_container.logs(tail=50).decode('utf-8', errors='ignore')
                    raise Exception(
                        f'容器已退出（退出码: {exit_code}）。\n'
                        f'容器日志:\n{"="*60}\n{logs}\n{"="*60}'
                    )
                
                if self.receiver_container.status != 'running':
                    print(f'[重试 {retry+1}/{max_retries}] 容器状态: {self.receiver_container.status}，等待启动...')
                    continue
                
                # 容器正在运行，尝试获取IP地址
                network_info = self.receiver_container.attrs.get('NetworkSettings', {}).get('Networks', {})
                if 'sb3_net' in network_info:
                    receiver_ip = network_info['sb3_net'].get('IPAddress', '')
                    if receiver_ip:
                        break
                    else:
                        print(f'[重试 {retry+1}/{max_retries}] 容器运行中，但IP地址尚未分配...')
                else:
                    print(f'[重试 {retry+1}/{max_retries}] 等待网络配置...')
                        
            except docker.errors.NotFound:
                raise Exception(f'容器 {container_name} 不存在（可能被意外删除）')
            except Exception as e:
                if '容器已退出' in str(e):
                    raise  # 重新抛出退出异常
                if retry == max_retries - 1:
                    raise Exception(f'无法获取receiver IP，重试{max_retries}次后失败: {e}')
                print(f'[重试 {retry+1}/{max_retries}] 获取容器信息失败: {e}，继续重试...')
        
        if not receiver_ip:
            raise Exception(f'无法获取receiver IP地址，容器可能未正确启动')
        
        self.receiver_container_ip = receiver_ip
        print(f"✅ Receiver IP: {receiver_ip}")
        
        # 🔧 步骤3: 启动Sender容器（使用Docker Python API）
        sender_name = f'sb3_sender_{uuid}'
        print(f"启动Sender容器: {sender_name}")
        print('============================================')
        
        # 准备环境变量
        sender_env = {
            'RECEIVER_IP': receiver_ip,
            'OBS_SOCKET_PATH': self.obs_socket_path,
            'CTRL_SOCKET_PATH': self.ctrl_socket_path,
            'BANDWIDTH': '1000-3000',
            'DELAY': '0',
            'LOSS': '0',
            'PYTHONPATH': '/app/sender_scripts:/app',
            'NVIDIA_DRIVER_CAPABILITIES': 'all',
        }
        if self.enable_nvenc:
            sender_env['NVENC'] = '1'
        if self.enable_nvdec:
            sender_env['NVDEC'] = '1'
        
        try:
            # 同样处理GPU参数兼容性
            try:
                from docker.types import DeviceRequest
                device_requests = [DeviceRequest(count=-1, capabilities=[['gpu']])]
                use_device_requests = True
            except (ImportError, AttributeError):
                device_requests = None
                use_device_requests = False
            
            sender_run_kwargs = {
                'image': 'johnson163/pandia_sender',
                'command': 'python -um sb3_client_emulator',
                'name': sender_name,
                'hostname': sender_name,
                'network': 'sb3_net',
                'runtime': 'nvidia',
                'cap_add': ['NET_ADMIN'],
                'environment': sender_env,
                'volumes': {
                    '/tmp': {'bind': '/tmp', 'mode': 'rw'},
                    '/data2/wuhw/Workspace/Pandia/docker_mnt/media': {'bind': '/app/media', 'mode': 'rw'},
                    '/data2/wuhw/Workspace/Pandia/docker_mnt/traffic_shell': {'bind': '/app/traffic_shell', 'mode': 'rw'},
                    '/data2/wuhw/Workspace/Pandia/containers/sender': {'bind': '/app/sender_scripts', 'mode': 'ro'},  # 只读挂载
                },
            }
            
            if use_device_requests:
                sender_run_kwargs['device_requests'] = device_requests
            
            self.sender_container = self.docker_client.containers.run(
                detach=True,
                auto_remove=False,
                **sender_run_kwargs
            )
            print(f'✅ Sender容器已创建: {self.sender_container.id[:12]}')
        except docker.errors.APIError as e:
            # 如果容器已存在，先删除再创建
            try:
                old_container = self.docker_client.containers.get(sender_name)
                old_container.remove(force=True)
                print(f'⚠️  删除已存在的容器: {sender_name}')
                # 重新运行
                return self.start_containers()
            except docker.errors.NotFound:
                raise Exception(f'启动Sender容器失败: {e}')
        
        # 🔧 步骤4: 等待sender容器启动并连接socket
        
        # 等待容器启动
        print('等待Sender容器启动...')
        time.sleep(2)
        self.sender_container.reload()
        if self.sender_container.status != 'running':
            # 如果容器退出，查看日志
            logs = self.sender_container.logs(tail=50).decode('utf-8', errors='ignore')
            raise Exception(
                f'Sender容器状态为 {self.sender_container.status}，非running状态。\n'
                f'容器日志:\n{"="*60}\n{logs}\n{"="*60}'
            )
        
        # 连接控制socket（保持原有逻辑）
        print(f'连接控制socket: {self.ctrl_socket_path}')
        ts = time.time()
        max_wait = 10  # 增加等待时间到10秒
        connected = False
        while time.time() - ts < max_wait:
            try:
                self.control_socket.connect(self.ctrl_socket_path)
                connected = True
                break
            except FileNotFoundError:
                time.sleep(0.2)
            except ConnectionRefusedError:
                time.sleep(0.2)
        if not connected:
            # 如果连接失败，查看容器日志
            try:
                logs = self.sender_container.logs(tail=50).decode('utf-8', errors='ignore')
                raise Exception(
                    f'无法连接到 {self.ctrl_socket_path}（等待{max_wait}秒）\n'
                    f'Sender容器日志:\n{"="*60}\n{logs}\n{"="*60}'
                )
            except:
                raise Exception(f'无法连接到 {self.ctrl_socket_path}（等待{max_wait}秒）')
        
        self.container_start_ts = time.time()
        print("✅ 容器启动完成")

    def stop_containers(self):
        """停止receiver和sender容器并删除"""
        if self.sender_container:
            try:
                self.sender_container.reload()
                if self.sender_container.status == 'running':
                    self.sender_container.stop(timeout=5)
                self.sender_container.remove(force=True)
                print(f'✅ Sender容器已停止并删除')
            except docker.errors.NotFound:
                pass  # 容器已不存在
            except Exception as e:
                print(f'⚠️  停止Sender容器时出错: {e}')
        
        if self.receiver_container:
            try:
                self.receiver_container.reload()
                if self.receiver_container.status == 'running':
                    self.receiver_container.stop(timeout=5)
                self.receiver_container.remove(force=True)
                print(f'✅ Receiver容器已停止并删除')
            except docker.errors.NotFound:
                pass  # 容器已不存在
            except Exception as e:
                print(f'⚠️  停止Receiver容器时出错: {e}')

    @property
    def container_name(self):
        # 如果需要这个方法，返回sender容器名（与原始逻辑兼容）
        return f'sb3_sender_{self.uuid}'

    @property
    def ctrl_socket_path(self):
        return f'/tmp/{self.uuid}_ctrl.sock'

    @property
    def obs_socket_path(self):
        return f'/tmp/{self.uuid}_obs.sock'

    def log(self, msg):
        print(f'[{self.uuid}, {time.time() - self.start_ts:.02f}] {msg}', flush=True)

    def start_webrtc(self, bw="06251.json", delay=30, loss=0, jitter=0):
        """启动WebRTC连接（保持原有逻辑，发送命令码2）"""
        # self.sample_net_params()
        self.net_sample['bw'] = bw
        self.net_sample['delay'] = delay
        self.net_sample['loss'] = loss
        self.net_sample['jitter'] = jitter
        print(f'Starting WebRTC, {self.net_sample}', flush=True)
        buf = bytearray(1)
        buf[0] = 2  # 命令码2 = 启动WebRTC（带网络配置）
        buf += json.dumps(self.net_sample).encode()
        self.control_socket.send(buf)

    def stop_webrtc(self):
        """停止WebRTC连接"""
        print('Stopping WebRTC...', flush=True)
        buf = bytearray(1)
        buf[0] = 0  # 命令码0 = 停止
        self.control_socket.send(buf)
        
    def create_observer(self):
        """创建观测socket（保持原有逻辑）"""
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        sock.bind(self.obs_socket_path)
        print(f'Listening on IPC socket {self.obs_socket_path}')
        return sock

    def reset(self, seed=None, options=None):
        """重置环境（保持原有逻辑）"""
        ans = super().reset(seed, options)
        self.stop_webrtc()
        self.obs_thread.context = self.context
        self.last_print_ts = 0
        self.bad_reward_count = 0
        self.start_ts = time.time()
        return ans

    def close(self):
        """关闭环境，清理资源"""
        self.stop_containers()  # 改名：stop_container -> stop_containers
        if os.path.exists(self.obs_socket_path):
            os.remove(self.obs_socket_path)
        if os.path.exists(self.ctrl_socket_path):
            os.remove(self.ctrl_socket_path)
        self.obs_thread.stop()

    def step(self, action: np.ndarray):
        """强化学习的每一步（从原始文件复制，保持不变）"""
        limit = Action.action_limit(self.action_keys, limit=self.action_limit)
        action = np.clip(action, limit.low, limit.high)
        self.context.reset_step_context()
        act = Action.from_array(action, self.action_keys)
        action_capped = False
        if self.action_cap:
            # Avoid over-sending by limiting the bitrate to the network bandwidth
            if act.bitrate > self.net_sample['bw'] * self.action_cap:
                act.bitrate = self.net_sample['bw'] * self.action_cap
                action_capped = True  
        self.actions.append(act)
        buf = bytearray(Action.shm_size() + 1)
        act.write(buf)
        buf[1:] = buf[:-1]
        buf[0] = 1  # 命令码1 = 发送动作
        self.control_socket.send(buf)

        if self.step_count == 0:
            self.start_webrtc(bw=self.net_config["bw_file_name"], delay=self.net_config["delay"], loss=self.net_config["loss"], jitter=self.net_config["jitter"])
        ts = time.time()
        while not self.context.codec_initiated:
            if time.time() - ts > self.init_timeout:
                print(f"WebRTC start timeout. Startover.", flush=True)
                self.reset()
                return self.step(act.array())
            time.sleep(.1)
        ts = time.time()
        if self.step_count == 0:
            self.start_ts = ts
            print(f'WebRTC is running.', flush=True)
        time.sleep(self.step_duration)
        if self.step_count == 0:
            time.sleep(self.skip_slow_start)

        for mb in self.context.monitor_blocks.values():
            mb.update_ts(time.time() - self.obs_thread.ts_offset)

        self.observation.append(self.context.monitor_blocks)
        r = reward(self.context, self.net_sample)
        r_detail = None  # reward函数只返回一个值

        if self.print_step and time.time() - self.last_print_ts > self.print_period:
            self.last_print_ts = time.time()
            # 展示
            self.log(f'#{self.step_count}@{int((time.time() - self.start_ts))}s, '
                    f'{act}{"(C)" if action_capped else ""}, '
                    f'True capacity: {self.obs_thread.cur_capacity / K:.02f}Mbps, '
                    f'{self.observation}')
            
        self.step_count += 1
        if r <= -10:
            self.bad_reward_count += 1
        else:
            self.bad_reward_count = 0
        terminated = self.bad_reward_count > 1000
        truncated = self.step_count > self.step_limit
        return self.observation.array_bec(), r, terminated, truncated, {} # 返回空字典作为info


gymnasium.register('WebRTCEmulatorEnv_separate1', entry_point='pandia.agent.env_emulator_offline_separate1:WebRTCEmulatorEnv_separate1', 
                   nondeterministic=False)
