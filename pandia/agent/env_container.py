import os
import socket
from struct import unpack
import time
import uuid
import docker
import threading
import gymnasium
import numpy as np
import json
from pandia import RESULTS_PATH
from pandia.agent.action import Action
from pandia.agent.env_config import ENV_CONFIG
from pandia.agent.observation import Observation
from pandia.agent.reward import reward
from pandia.constants import WEBRTC_SENDER_SB3_PORT, K, M
from pandia.agent.observation_thread import ObservationThread #change 11.3
from pandia.log_analyzer_sender import PACKET_TYPES, FrameContext, PacketContext, StreamingContext, analyze_stream
from ray import tune
from typing import Any, Optional
from docker.models.containers import Container
from pandia.log_analyzer_sender import kTimeWrapPeriod


def get_docker_client():
    """Get Docker client, trying multiple methods if needed."""
    try:
        # First try the default method
        return docker.from_env()
    except Exception as e:
        # If that fails, try explicitly specifying the socket
        if 'http+docker' in str(e) or 'URL scheme' in str(e):
            # Clear any problematic environment variables
            env_backup = os.environ.get('DOCKER_HOST')
            if env_backup:
                del os.environ['DOCKER_HOST']
            try:
                client = docker.from_env()
                return client
            except:
                # Try explicit socket path
                try:
                    return docker.DockerClient(base_url='unix://var/run/docker.sock')
                except:
                    return docker.DockerClient(base_url='unix:///var/run/docker.sock')
        raise


class ActionHistory:
    def __init__(self) -> None:
        pass

    def append(self, action: Action) -> None:
        pass

NETWORK = None
STUN: Container
TS = time.time()


def log(msg):
    print(f'[{time.time() - TS:.02f}] {msg}', flush=True)


def setup_containers():
    global NETWORK
    global STUN
    client = get_docker_client()
    try:
        NETWORK = client.networks.get('sb3_net')
    except docker.errors.NotFound: # type: ignore
        NETWORK = client.networks.create('sb3_net', driver='bridge')
    try:
        STUN = client.containers.get('sb3_stun') # type: ignore
    except Exception: # type: ignore
        os.system(f'docker run -d --network sb3_net -p 5349:5349 -p 5349:5349/udp '
                  f'-p 3478:3478 -p 3478:3478/udp '
                  f'--restart unless-stopped '
                  f'--name sb3_stun ich777/stun-turn-server')
        STUN = client.containers.get('sb3_stun') # type: ignore


class WebRTContainerEnv(gymnasium.Env):
    def __init__(self, client_id=None, rank=None, duration=None, # Exp settings
                 width=None, fps=None, # Source settings
                 bw=None,  # Network settings
                 delay=None, loss=None, # Network settings
                 action_keys=None, # Action settings
                 obs_keys=None, # Observation settings
                 monitor_durations=None, # Observation settings
                 print_step=True, print_period=2,# Logging settings
                 step_duration=None, # RL settings
                 termination_timeout=None, # Exp settings
                 channel_mode='unix', # 'unix' or 'tcp'
                 ctrl_host='127.0.0.1', ctrl_port=56000,
                 obs_host='127.0.0.1', obs_port=56001,
                 start_local_containers=True
                 ) -> None:
        super().__init__()
        # Default mappings to ENV_CONFIG
        if duration is None:
            duration = ENV_CONFIG['gym_setting']['duration']
        if width is None:
            width = ENV_CONFIG['video_source']['resolution']
        if fps is None:
            fps = ENV_CONFIG['video_source']['fps']
        if bw is None:
            bw = ENV_CONFIG['network_setting']['bandwidth']
        if delay is None:
            delay = ENV_CONFIG['network_setting']['delay']
        if loss is None:
            loss = ENV_CONFIG['network_setting']['loss']
        if action_keys is None:
            action_keys = ENV_CONFIG['action_keys']
        if obs_keys is None:
            obs_keys = ENV_CONFIG['observation_keys']
        if monitor_durations is None:
            monitor_durations = ENV_CONFIG['gym_setting']['observation_durations']
        if step_duration is None:
            step_duration = ENV_CONFIG['gym_setting']['step_duration']
        if termination_timeout is None:
            termination_timeout = 30

        self.duration = duration
        self.termination_timeout = termination_timeout
        self.channel_mode = channel_mode
        self.ctrl_host = ctrl_host
        self.ctrl_port = ctrl_port
        self.obs_host = obs_host
        self.obs_port = obs_port
        self.start_local_containers = start_local_containers

        # Source settings
        self.width = width
        self.fps = fps
        # Network settings
        self.bw0 = bw  # in kbps
        self.delay0 = delay  # in ms
        self.loss0 = loss  # in %
        self.net_params = {}
        self.net_sample = {}  # 用于存储当前网络配置（给start_webrtc使用）
        # Logging settings
        self.print_step = print_step
        self.print_period = print_period
        self.stop_event: Optional[threading.Event] = None
        self.logging_buf = []
        # RL settings
        self.step_duration = step_duration
        self.init_timeout = 30000
        self.hisory_size = 1
        # RL state
        self.step_count = 0
        self.context: StreamingContext
        self.obs_keys = list(sorted(obs_keys))
        self.monitor_durations = list(sorted(monitor_durations))
        self.observation: Observation = Observation(self.obs_keys, durations=self.monitor_durations,
                                                    history_size=self.hisory_size)
        # ENV state
        self.receiver_container: Container
        self.sender_container: Container
        self.receiver_container = None
        self.sender_container = None
        self.termination_ts = 0
        self.action_keys = list(sorted(action_keys))
        self.action_space = Action(action_keys).action_space()
        self.observation_space = \
            Observation(self.obs_keys, self.monitor_durations, self.hisory_size)\
                .observation_space()
        # Tracking
        self.start_ts = 0
        self.action_history = ActionHistory()
        self.docker_client = get_docker_client()
        self.cid = str(uuid.uuid4())[:8]

        if self.channel_mode == 'tcp':
            # 直接使用 TCP 通道（适用于远端 sender，经桥接或隧道）。
            self.control_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.control_socket.connect((self.ctrl_host, self.ctrl_port))
            self.obs_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.obs_socket.connect((self.obs_host, self.obs_port))
            self.obs_thread = ObservationThread(self.obs_socket, stream_mode=True)
            self.obs_thread.start()
        else:
            self.control_socket = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
            # 确保socket目录存在（在启动容器之前）
            socket_dir = os.path.dirname(self.obs_socket_path())
            os.makedirs(socket_dir, exist_ok=True)
            ctrl_socket_dir = os.path.dirname(self.ctrl_socket_path())
            os.makedirs(ctrl_socket_dir, exist_ok=True)
            # 先创建observer socket（sender容器启动时需要连接）
            self.obs_socket = self.create_observer()
            # 然后启动容器（可配置跳过）
            if self.start_local_containers:
                self.start_containers()
            self.obs_thread = ObservationThread(self.obs_socket)
            self.obs_thread.start()

    def log(self, msg):
        print(f'[{self.cid}, {time.time() - TS:.02f}] {msg}', flush=True)

    def obs_socket_path(self):
        return f'/tmp/pandia/sockets/{self.cid}'

    def ctrl_socket_path(self):
        return f'/tmp/pandia/sockets/{self.cid}_ctrl'

    # Paths as seen inside containers (since /tmp/pandia on host is mounted to /tmp in container)
    def cont_obs_socket_path(self):
        return f'/tmp/sockets/{self.cid}'

    def cont_ctrl_socket_path(self):
        return f'/tmp/sockets/{self.cid}_ctrl'

    def create_observer(self):
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        addr = self.obs_socket_path()
        sock.bind(addr)
        print(f'Listening on IPC socket {addr}')
        return sock

    def start_containers(self):
        cid = self.cid
        cmd = f'docker run -d --network host --name sb3_receiver_{cid} --hostname sb3_receiver_{cid} '\
              f'--runtime=nvidia --gpus all '\
              f'--cap-add=NET_ADMIN -e NVIDIA_DRIVER_CAPABILITIES=all '\
              f'-v /tmp/pandia:/tmp '\
              f'-v /data2/wuhw/Workspace/Pandia/docker_mnt/media:/app/media:ro '\
              f'-v /data2/wuhw/Workspace/Pandia/docker_mnt/traffic_shell:/app/traffic_shell:ro '\
              f'-v /data2/wuhw/Workspace/Pandia/containers/receiver:/app/receiver_scripts:ro '\
              f'--env STUN_NAME=sb3_stun '\
              f'--env PYTHONPATH=/app/receiver_scripts:/app '\
              f'johnson163/pandia_receiver python3 -u /app/receiver_scripts/controller.py'
        os.system(cmd)
        print(cmd)
        self.receiver_container = self.docker_client.containers.get(f'sb3_receiver_{cid}') # type: ignore
        # wait for receiver to be running and get IP
        self.receiver_container_ip = ''
        for i in range(30):
            try:
                self.receiver_container.reload()
                if self.receiver_container.status == 'exited':
                    exit_code = self.receiver_container.attrs['State']['ExitCode']
                    logs = self.receiver_container.logs(tail=50).decode('utf-8', errors='ignore')
                    raise Exception(
                        f'Receiver容器已退出（退出码: {exit_code}）\n'
                        f'容器日志:\n{"="*60}\n{logs}\n{"="*60}'
                    )
                nets = self.receiver_container.attrs.get('NetworkSettings', {}).get('Networks', {})
                if self.receiver_container.status == 'running' and 'sb3_net' in nets:
                    ip = nets['sb3_net'].get('IPAddress')
                    if ip:
                        self.receiver_container_ip = ip
                        print(f'✅ Receiver IP: {ip}', flush=True)
                        break
            except Exception as e:
                if '已退出' in str(e):
                    raise
                if i == 29:
                    raise Exception(f'无法获取receiver IP，容器状态: {self.receiver_container.status}')
            time.sleep(0.2)
        
        if not self.receiver_container_ip:
            raise Exception('无法获取receiver IP地址，容器可能未正确启动')
        
        # 等待receiver的WebRTC进程ready（确保receiver完全启动）
        print(f'Waiting for receiver WebRTC process to be ready...', flush=True)
        receiver_ready = False
        for i in range(20):  # 最多等待10秒（20次 * 0.5秒）
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(0.5)
                result = s.connect_ex((self.receiver_container_ip, 9999))
                s.close()
                if result == 0:
                    receiver_ready = True
                    print(f'✅ Receiver WebRTC process is ready!', flush=True)
                    break
            except Exception as e:
                pass
            time.sleep(0.5)
        
        if not receiver_ready:
            print(f'⚠️  Warning: Receiver WebRTC process may not be ready, but continuing...', flush=True)
        
        cmd = f'docker run -d --network host --name sb3_sender_{cid} --hostname sb3_sender_{cid} '\
              f'--runtime=nvidia --gpus all '\
              f'--cap-add=NET_ADMIN --env NVIDIA_DRIVER_CAPABILITIES=all '\
              f'-v /tmp/pandia:/tmp '\
              f'-v /data2/wuhw/Workspace/Pandia/docker_mnt/media:/app/media:ro '\
              f'-v /data2/wuhw/Workspace/Pandia/docker_mnt/traffic_shell:/app/traffic_shell:ro '\
              f'-v /data2/wuhw/Workspace/Pandia/containers/sender:/app/sender_scripts:ro '\
              f'--env RECEIVER_IP={self.receiver_container_ip} '\
              f'--env OBS_SOCKET_PATH={self.cont_obs_socket_path()} '\
              f'--env CTRL_SOCKET_PATH={self.cont_ctrl_socket_path()} '\
              f'--env PRINT_STEP=True -e SENDER_LOG=/tmp/sender.log --env BANDWIDTH=1000-3000 '\
              f'--env PYTHONPATH=/app/sender_scripts:/app '\
              f'johnson163/pandia_sender python -um sb3_client_emulator'
        os.system(cmd)
        print(cmd)
        self.sender_container = self.docker_client.containers.get(f'sb3_sender_{cid}') # type: ignore
        
        # 检查sender容器是否成功启动
        time.sleep(2)
        self.sender_container.reload()
        if self.sender_container.status == 'exited':
            exit_code = self.sender_container.attrs['State']['ExitCode']
            logs = self.sender_container.logs(tail=50).decode('utf-8', errors='ignore')
            raise Exception(
                f'Sender容器已退出（退出码: {exit_code}）\n'
                f'容器日志:\n{"="*60}\n{logs}\n{"="*60}'
            )
        
        print(f'✅ Sender容器已启动并运行中', flush=True)
        self.control_socket.connect(self.ctrl_socket_path())

    def send_control(self, buf: bytes):
        if self.channel_mode == 'tcp':
            pkt = len(buf).to_bytes(4, 'big') + buf
            self.control_socket.send(pkt)
        else:
            # Unix socket mode: send directly via DGRAM socket
            self.control_socket.send(buf)

    def stop_containers(self):
        print('Stopping containers...', flush=True)
        if self.sender_container:
            try:
                self.sender_container.stop(timeout=5)
            except Exception as e:
                print(f'Error stopping sender container: {e}', flush=True)
        if self.receiver_container:
            try:
                self.receiver_container.stop(timeout=5)
            except Exception as e:
                print(f'Error stopping receiver container: {e}', flush=True)
        # 等待容器完全停止
        time.sleep(0.5)

    def start_webrtc(self, bw=None, delay=None, loss=None, jitter=0):
        """启动WebRTC连接（发送命令码2，带网络配置）"""
        if bw is None:
            if isinstance(self.bw0, list):
                bw = f"{int(self.bw0[0])}-{int(self.bw0[1])}"
            else:
                bw = int(self.bw0)
        if delay is None:
            delay = self.delay0 * 1000 if isinstance(self.delay0, (int, float)) else 30  # 转换为毫秒
        if loss is None:
            loss = self.loss0 if isinstance(self.loss0, (int, float)) else 0
        
        self.net_sample['bw'] = bw
        self.net_sample['delay'] = delay
        self.net_sample['loss'] = loss
        self.net_sample['jitter'] = jitter
        
        print(f'Starting WebRTC, {self.net_sample}', flush=True)
        buf = bytearray(1)
        buf[0] = 2  # 命令码2 = 启动WebRTC（带网络配置）
        buf += json.dumps(self.net_sample).encode()
        self.send_control(buf)

    def reset(self, seed=None, options=None):
        self.context = StreamingContext(monitor_durations=self.monitor_durations)
        self.obs_thread.context = self.context
        self.action_history = ActionHistory()
        self.termination_ts = 0
        self.step_count = 0
        self.last_print_ts = 0
        self.observation = Observation(self.obs_keys, self.monitor_durations, self.hisory_size)
        self.start_ts = time.time()
        return self.observation.array(), {}

    def close(self):
        self.stop_containers()
        if os.path.exists(self.obs_socket_path()):
            os.remove(self.obs_socket_path())
        if os.path.exists(self.ctrl_socket_path()):
            os.remove(self.ctrl_socket_path())
        if self.obs_thread:
            self.obs_thread.stop()
        # 关闭控制socket
        if self.control_socket:
            try:
                self.control_socket.close()
            except:
                pass

    def step(self, action: np.ndarray):
        self.context.reset_step_context()
        act = Action.from_array(action, self.action_keys)
        self.action_history.append(act)
        buf = bytearray(Action.shm_size() + 1)
        act.write(buf)
        buf[1:] = buf[:-1]
        buf[0] = 1
        self.send_control(buf)
        if self.step_count == 0:
            self.start_webrtc()

        ts = time.time()
        while not self.context.codec_initiated:
            if time.time() - ts > self.init_timeout:
                print(f"WebRTC start timeout. Startover.", flush=True)
                self.reset()
                return self.step(action)
        ts = time.time()
        if self.step_count == 0:
            self.start_ts = ts
            print(f'WebRTC is running.', flush=True)
        time.sleep(self.step_duration)

        self.observation.append(self.context.monitor_blocks)
        truncated = time.time() - self.start_ts > self.duration
        r = reward(self.context, self.net_sample)

        if self.print_step:
            if time.time() - self.last_print_ts > self.print_period:
                self.last_print_ts = time.time()
                self.log(f'#{self.step_count}@{int((time.time() - self.start_ts))}s '
                      f'R.w.: {r:.02f}, Act.: {act}Obs.: {self.observation}')
        self.step_count += 1
        terminated = self.termination_ts > 0 and self.context.last_ts > self.termination_ts
        return self.observation.array(), r, terminated, truncated, {}


# setup_containers()  # 延迟到实际需要时再调用，避免导入时连接Docker失败
tune.register_env('WebRTContainerEnv', lambda config: WebRTContainerEnv(**config))
gymnasium.register('WebRTContainerEnv', entry_point='pandia.agent.env_container:WebRTContainerEnv', nondeterministic=True)


def cleanup_tmp_folder():
    path = '/tmp/pandia'
    for f in os.listdir(path):
        f = os.path.join(path, f)
        if os.path.isfile(f):
            os.remove(f)
        elif os.path.isdir(f):
            for ff in os.listdir(f):
                ff = os.path.join(f, ff)
                os.remove(os.path.join(f, ff))


def test():
    cleanup_tmp_folder()
    num_envs = 1
    # 如果只需要单个环境，使用single=True避免创建多个环境实例和容器
    single = True  # 改为True，避免vector env创建多个环境实例
    if single:
        envs = gymnasium.make("WebRTContainerEnv", bw=2000, duration=30)
    else:
        envs = gymnasium.vector.make("WebRTContainerEnv", num_envs=num_envs, bw=2000, duration=30)
    action = Action(ENV_CONFIG['action_keys'])
    action.bitrate = 1024
    action.pacing_rate = 2048
    action.prediction_bandwidth = 2048* K  # 设置预测带宽，例如 2048 Kbps
    actions = [action.array()] * num_envs
    episodes = 10
    try:
        for _ in range(episodes):
            envs.reset()
            while True:
                if single:
                    _, _, terminated, truncated, _ = envs.step(action.array())
                    if terminated or truncated:
                        break
                else:
                    _, _, terminated, truncated, _ = envs.step(actions)
                    if np.any(terminated) or np.any(truncated):
                        break
    except KeyboardInterrupt:
        pass
    finally:
        print('Closing environments...', flush=True)
        envs.close()
        # 额外等待一下，确保所有线程和资源都已清理
        time.sleep(0.5)
        print('Test completed.', flush=True)
    # output_dir = os.path.join(RESULTS_PATH, 'env_container')
    # if not os.path.exists(output_dir):
    #     os.makedirs(output_dir)
    # analyze_stream(env.context, output_dir=output_dir)
    exit(0)


def test0():
    """
    测试函数：手动发送停止命令到sender
    用法：需要先运行test()创建容器，然后可以手动调用此函数停止sender
    注意：此函数硬编码了socket路径，仅用于测试/调试
    """
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    addr = "/tmp/pandia/sockets/a971a2e2_ctrl"
    try:
        sock.connect(addr)
        buf = bytearray(1)
        buf[0] = 0  # 命令码0: 停止/重置
        sock.send(buf)
        print(f'✅ Successfully sent stop command to sender at {addr}')
        sock.close()
    except FileNotFoundError:
        print(f'❌ Error: Socket file not found: {addr}')
        print('   This socket path is hardcoded and may not exist.')
        print('   Make sure to run test() first to create containers.')
    except Exception as e:
        print(f'❌ Error sending command: {e}')
        try:
            sock.close()
        except:
            pass

if __name__ == '__main__':
    test()
    test0()

