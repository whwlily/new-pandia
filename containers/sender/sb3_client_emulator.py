import json
from datetime import datetime
from multiprocessing import shared_memory
import os
import socket
import subprocess
import time
import re
import threading
import requests
from pandia.agent.action import Action
from pandia.agent.env_config import ENV_CONFIG
from pandia.agent.utils import sample
from pandia.constants import K, M, WEBRTC_RECEIVER_CONTROLLER_PORT, WEBRTC_SENDER_SB3_PORT

TS = time.time()

def parse_rangable_int(value):
    """解析可范围化的整数值（如"1000-3000"或直接整数）"""
    if type(value) is str and '-' in value:
        return [int(v) for v in value.split('-')]
    else:
        return int(value)

def parse_rangable(value):
    """解析可范围化的值（字符串范围或直接值）"""
    if type(value) is str and '-' in value:
        return [v for v in value.split('-')]
    else:
        return value

def is_numeric(value):
    """判断值是否为数值（int/float或数字字符串）"""
    if isinstance(value, (int, float)):
        return True
    if isinstance(value, str):
        # 检查是否为纯数字字符串
        try:
            float(value)
            return True
        except ValueError:
            return False
    return False


class ClientProtocol():
    def __init__(self) -> None:
        super().__init__()
        self.shm = shared_memory.SharedMemory(name="pandia", create=True, 
                                              size=Action.shm_size())
        self.process_sender = None
        self.tc_process = None
        
        # 环境变量配置
        self.bw = parse_rangable(os.getenv('BANDWIDTH', 3000))
        self.delay = parse_rangable(os.getenv('DELAY', 0))
        self.loss = parse_rangable(os.getenv('LOSS', 0))
        self.height = os.getenv('WIDTH', 720)
        self.fps = int(os.getenv('FPS', 25))
        self.receiver_ip = os.getenv('RECEIVER_IP', '127.0.0.1')
        
        # Socket路径（使用emulator格式，从环境变量获取）
        self.obs_socket_path = os.getenv('OBS_SOCKET_PATH', '')
        self.ctrl_socket_path = os.getenv('CTRL_SOCKET_PATH', '')
        self.logging_path = os.getenv('LOGGING_PATH', '')
        self.sb3_logging_path = os.getenv('SB3_LOGGING_PATH', '')
        
        # 清理旧的日志文件
        if self.logging_path and os.path.exists(self.logging_path):
            try:
                os.remove(self.logging_path)
            except Exception:
                pass
        if self.sb3_logging_path and os.path.exists(self.sb3_logging_path):
            try:
                os.remove(self.sb3_logging_path)
            except Exception:
                pass
        
        print(f'bw: {self.bw}, delay: {self.delay}, loss: {self.loss}, '
              f'obs_socket_path: {self.obs_socket_path}, '
              f'ctrl_socket_path: {self.ctrl_socket_path}, '
              f'receiver_ip: {self.receiver_ip}', flush=True)

    def wait_receiver_ready(self, timeout=10, check_interval=0.5):
        """等待receiver的WebRTC端口（9999）就绪"""
        print(f'Waiting for receiver WebRTC port to be ready (timeout: {timeout}s)...', flush=True)
        start_time = time.time()
        check_count = 0
        while time.time() - start_time < timeout:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(1)
                result = s.connect_ex((self.receiver_ip, 9999))
                s.close()
                if result == 0:
                    elapsed = time.time() - start_time
                    print(f'✅ Receiver WebRTC port is ready! (took {elapsed:.2f}s)', flush=True)
                    return True
                check_count += 1
                # 每5次检查打印一次进度（每2.5秒）
                if check_count % 5 == 0:
                    elapsed = time.time() - start_time
                    print(f'Still waiting for receiver port 9999... ({elapsed:.1f}s/{timeout}s)', flush=True)
            except Exception as e:
                pass
            time.sleep(check_interval)
        elapsed = time.time() - start_time
        print(f'⚠️  Warning: Receiver WebRTC port not ready after {elapsed:.1f}s (timeout: {timeout}s)', flush=True)
        return False

    def reset_receiver(self, delay=None):
        """通过HTTP API重置receiver，并等待receiver完全就绪"""
        if delay is None:
            delay = sample(self.delay) if isinstance(self.delay, list) else self.delay
        print(f'Reset receiver with delay: {delay} ms', flush=True)
        try:
            r = requests.post(f'http://{self.receiver_ip}:{WEBRTC_RECEIVER_CONTROLLER_PORT}/reset', 
                             json={'latency': delay}, timeout=5)
            print(f'Reset received: {r.text}', flush=True)
            # 等待receiver的WebRTC端口就绪（增加等待时间到20秒，给receiver更多启动时间）
            if not self.wait_receiver_ready(timeout=20):
                print(f'Warning: Receiver may not be fully ready after 20s, but continuing...', flush=True)
                print(f'This may cause connection issues. Please check receiver logs.', flush=True)
        except Exception as e:
            print(f'Failed to reset receiver: {e}', flush=True)

    def stop_sender(self):
        """停止sender进程"""
        if self.process_sender and self.process_sender.poll() is None:
            try:
                self.process_sender.terminate()
                self.process_sender.wait(timeout=3)
                print("[stop_sender] Sender process terminated.", flush=True)
            except Exception as e:
                print(f"[stop_sender] Failed to terminate sender: {e}", flush=True)
                self.process_sender.kill()
            self.process_sender = None

    def stop_tc(self):
        """停止tc进程"""
        if self.tc_process and self.tc_process.poll() is None:
            try:
                self.tc_process.terminate()
                self.tc_process.wait(timeout=3)
                print("[stop_tc] TC process terminated.", flush=True)
            except Exception as e:
                print(f"[stop_tc] Failed to terminate tc: {e}", flush=True)
                self.tc_process.kill()
            self.tc_process = None

    def setup_tc_network(self, bw, delay, loss, jitter):
        """
        配置网络限制（tc命令）
        
        参数:
        - bw: 带宽（可能是数值（字节）或文件名字符串）
        - delay: 延迟（毫秒）
        - loss: 丢包率（百分比）
        - jitter: 抖动（毫秒）
        """
        # 清理旧的tc配置
        os.system("tc qdisc del dev eth0 root 2> /dev/null")
        
        # 判断bw是数值还是文件名
        if is_numeric(bw):
            # 数值模式：直接使用tc命令
            # bw可能是字节，需要转换为kbit
            if isinstance(bw, str):
                bw_val = float(bw)
            else:
                bw_val = float(bw)
            
            # 如果值很大（可能是字节），转换为kbit
            if bw_val > 10000:  # 假设大于10k的值是字节
                bw_kbit = int(bw_val / K)
            else:
                bw_kbit = int(bw_val)
            
            print(f'Setting up tc with numeric bandwidth: {bw_kbit} kbit, delay: {delay}ms, loss: {loss}%, jitter: {jitter}ms', flush=True)
            
            # 基本TBF（Token Bucket Filter）限制带宽
            tc_cmd = f"tc qdisc add dev eth0 root tbf rate {bw_kbit}kbit burst 1000kb minburst 1540 latency 250ms"
            os.system(tc_cmd)
            
            # 添加延迟和丢包（如果有）
            if delay > 0 or loss > 0 or jitter > 0:
                # 使用netem添加延迟、丢包和抖动
                netem_params = []
                if delay > 0:
                    if jitter > 0:
                        netem_params.append(f"delay {delay}ms {jitter}ms")
                    else:
                        netem_params.append(f"delay {delay}ms")
                if loss > 0:
                    netem_params.append(f"loss {loss}%")
                
                if netem_params:
                    # 需要在TBF之后添加netem
                    # 先删除root，然后添加新的层次结构
                    os.system("tc qdisc del dev eth0 root 2> /dev/null")
                    # 添加netem作为root，TBF作为子队列
                    netem_cmd = f"tc qdisc add dev eth0 root handle 1: netem {' '.join(netem_params)}"
                    os.system(netem_cmd)
                    tbf_cmd = f"tc qdisc add dev eth0 parent 1:1 handle 2: tbf rate {bw_kbit}kbit burst 1000kb minburst 1540 latency 250ms"
                    os.system(tbf_cmd)
        else:
            # 文件名模式：使用traffic_shell脚本
            bw_file = "/app/traffic_shell/trace_data/" + bw if not bw.startswith('/') else bw
            print(f'Setting up tc with traffic file: {bw_file}, delay: {delay}ms, loss: {loss}%, jitter: {jitter}ms', flush=True)
            
            os.system("chmod +x /app/traffic_shell/tc.sh")
            # 注意：/app/traffic_shell可能是只读挂载，所以日志文件应该写入/tmp目录
            tc_log_path = '/tmp/tc_log.log'
            try:
                tc_log_file = open(tc_log_path, 'w')
            except (OSError, PermissionError) as e:
                print(f'Warning: Cannot write to {tc_log_path}, using DEVNULL: {e}', flush=True)
                tc_log_file = subprocess.DEVNULL
            
            self.tc_process = subprocess.Popen(
                ["/app/traffic_shell/tc.sh", str(bw_file), str(delay), str(loss), str(jitter)],
                stdout=tc_log_file,
                stderr=tc_log_file
            )
            
            # 注意：traffic_shell脚本可能默认使用lo接口，需要检查脚本是否支持eth0

    def start_simulator(self, bw="02651.json", delay=30, loss=0, jitter=0):
        """
        启动WebRTC模拟器（支持命令码2调用）
        
        参数:
        - bw: 带宽（可能是数值或文件名）
        - delay: 延迟（毫秒）
        - loss: 丢包率（百分比）
        - jitter: 抖动（毫秒）
        """
        print(f'Start simulator with bw: {bw}, delay: {delay}ms, loss: {loss}%, jitter: {jitter}ms', flush=True)
        
        # ==== 1. 清理旧的进程 ====
        self.stop_sender()
        self.stop_tc()
        
        # ==== 2. 配置网络限制（tc） ====
        self.setup_tc_network(bw, delay, loss, jitter)
        
        # ==== 3. 启动get_tbf_rate线程（发送速率信息到观察器） ====
        if self.obs_socket_path:
            # 确保socket目录存在
            socket_dir = os.path.dirname(self.obs_socket_path)
            if socket_dir and not os.path.exists(socket_dir):
                try:
                    os.makedirs(socket_dir, exist_ok=True)
                except Exception as e:
                    print(f"Warning: Failed to create socket directory {socket_dir}: {e}", flush=True)
            
            # 等待socket文件存在
            max_wait = 10
            waited = 0
            while not os.path.exists(self.obs_socket_path) and waited < max_wait:
                time.sleep(0.5)
                waited += 0.5
                if waited % 2 == 0:  # 每2秒打印一次
                    print(f"Waiting for obs socket file: {self.obs_socket_path}...", flush=True)
            
            if os.path.exists(self.obs_socket_path):
                obs_sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
                try:
                    obs_sock.connect(self.obs_socket_path)
                    print(f"Connected to obs socket: {self.obs_socket_path}", flush=True)
                    get_tbf_rate(obs_sock)
                except Exception as e:
                    print(f"Failed to connect to obs socket: {e}", flush=True)
                    try:
                        obs_sock.close()
                    except:
                        pass
            else:
                print(f"Warning: Obs socket file not found after {max_wait}s: {self.obs_socket_path}", flush=True)
        
        # ==== 4. 重置receiver ====
        self.reset_receiver(delay=delay)
        
        # ==== 5. 启动sender进程 ====
        # 注意：/app/media是只读挂载，所以日志文件应该写入/tmp目录
        if self.sb3_logging_path and self.sb3_logging_path.strip():
            # 如果指定了路径，使用指定路径
            log_file_path = self.sb3_logging_path
        else:
            # 否则使用/tmp目录
            log_file_path = '/tmp/sb3.log'
        
        try:
            log_file = open(log_file_path, 'w')
            print(f'Logging sender process to: {log_file_path}', flush=True)
        except (OSError, PermissionError) as e:
            # 如果无法写入，使用/tmp目录
            print(f'Warning: Cannot write to {log_file_path}, using /tmp/sb3.log instead: {e}', flush=True)
            log_file_path = '/tmp/sb3.log'
            try:
                log_file = open(log_file_path, 'w')
                print(f'Logging sender process to: {log_file_path}', flush=True)
            except Exception as e2:
                print(f'Warning: Cannot write to /tmp/sb3.log either: {e2}, using DEVNULL', flush=True)
                log_file = subprocess.DEVNULL
        
        ts_str = datetime.now().strftime("%m_%d_%H_%M_%S")
        log_path = f'/tmp/{ts_str}_{socket.gethostname()}.log'
        
        # 检查可执行文件（优先级：Release > Default > 无后缀版本）
        executable = None
        for exe_name in ['/app/peerconnection_client_headless_Release', 
                         '/app/peerconnection_client_headless_Default',
                         '/app/peerconnection_client_headless']:
            if os.path.exists(exe_name):
                executable = exe_name
                print(f'Found executable: {executable}', flush=True)
                break
        
        if executable is None:
            raise FileNotFoundError('找不到peerconnection_client_headless可执行文件（已检查Release、Default和无后缀版本）')
        
        self.process_sender = subprocess.Popen(
            [executable,
             '--server', self.receiver_ip,
             '--obs_socket', self.obs_socket_path,
             '--width', str(self.height), '--fps', str(self.fps),
             '--logging_path', log_path,
             '--force_fieldtrials=WebRTC-FlexFEC-03-Advertised/Enabled/WebRTC-FlexFEC-03/Enabled/WebRTC-FrameDropper/Disabled',
             '--path', '/app/media'],
             stdout=log_file, stderr=log_file, shell=False)
        
        print(f'Started sender process (PID: {self.process_sender.pid})', flush=True)
        
        # 检查进程是否立即退出（启动失败）
        time.sleep(0.5)
        if self.process_sender.poll() is not None:
            exit_code = self.process_sender.poll()
            print(f'Error: Sender process exited immediately with code {exit_code}', flush=True)
            # 如果日志文件是文件对象，尝试读取错误信息
            if log_file != subprocess.DEVNULL and hasattr(log_file, 'name'):
                try:
                    log_file.flush()
                    if os.path.exists(log_file.name):
                        with open(log_file.name, 'r') as f:
                            error_content = f.read()
                            if error_content:
                                print(f'Sender process stderr/stdout: {error_content[:500]}', flush=True)
                except Exception as e:
                    print(f'Failed to read log file: {e}', flush=True)
            raise Exception(f'Sender process failed to start (exit code: {exit_code})')
    
    def datagram_received(self, data: bytes, addr) -> None:
        """处理接收到的UDP数据包（控制命令）"""
        # 命令码0: 停止/重置
        if data[0] == 0:
            print(f'[{time.time() - TS:.02f}] Received kill/reset command', flush=True)
            self.stop_sender()
            self.stop_tc()
            # 可以选择性地重置receiver
            # self.reset_receiver()
        
        # 命令码1: 发送动作数据
        elif data[0] == 1:
            data = data[1:]
            data_str = ''.join('{:02x}'.format(x) for x in data[:16])
            print(f'[{time.time() - TS:.02f}] Received action: {data_str}', flush=True)
            assert len(data) == len(self.shm.buf), f'Invalid action size: {len(data)} != {len(self.shm.buf)}'
            self.shm.buf[:] = data[:]
        
        # 命令码2: 启动模拟器（带网络配置）⭐ 关键功能
        elif data[0] == 2:
            config = json.loads(data[1:].decode()) if len(data) > 1 else {}
            print(f'[{time.time() - TS:.02f}] Received start command: {config}', flush=True)
            self.start_simulator(
                config.get('bw', '02651.json'),
                config.get('delay', 30),
                config.get('loss', 0),
                config.get('jitter', 0)
            )
        else:
            print(f'Unknown command: {data[0]}', flush=True)



def get_tbf_rate(sock):
    """
    获取TBF速率并通过socket发送给观察器
    修改为检查eth0接口而非lo接口
    """
    try:
        # 执行 tc 命令获取 TBF 速率（使用eth0而非lo）
        cmd = ["tc", "-s", "qdisc", "show", "dev", "eth0"]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, text=True, timeout=1)
        output = result.stdout

        # 正则匹配速率（示例输出：rate 1Mbit）
        match = re.search(r"qdisc tbf .*? rate (\d+)(\w+)", output)
        if match:
            rate_val = int(match.group(1))
            rate_unit = match.group(2)
            # 统一转换为kbit
            if rate_unit == 'Mbit':
                rate_val = rate_val * 1000
            elif rate_unit == 'Gbit':
                rate_val = rate_val * 1000000
            rate = {"rate": rate_val}
        else:
            rate = {"rate": 0}
        
        buf = bytearray(1)
        buf[0] = 4  # 命令码4: 速率信息
        buf += json.dumps(rate).encode()
        
        # 检查socket是否仍然连接
        try:
            sock.send(buf)
            print(f'[{time.time() - TS:.02f}] Send rate: {rate}', flush=True)
        except (OSError, BrokenPipeError, ConnectionError) as e:
            # Socket已断开，停止发送
            print(f'[get_tbf_rate] Socket disconnected, stopping rate updates: {e}', flush=True)
            return
        
    except Exception as e:
        print(f'[get_tbf_rate] Error: {e}', flush=True)
        # 即使出错也继续定时发送（下次可能成功）
    
    # 每60ms发送一次（模拟原emulator行为）
    threading.Timer(0.06, get_tbf_rate, [sock]).start()


def main():
    """主函数"""
    client = ClientProtocol()
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    ctrl_sock_path = client.ctrl_socket_path
    print(f'[{time.time() - TS:.02f}] Connecting to {ctrl_sock_path}...', flush=True)
    
    # 确保socket文件不存在（避免绑定失败）
    if os.path.exists(ctrl_sock_path):
        try:
            os.unlink(ctrl_sock_path)
        except:
            pass
    
    sock.bind(ctrl_sock_path)
    os.chmod(ctrl_sock_path, 0o777)
    print(f'[{time.time() - TS:.02f}] Socket bound to {ctrl_sock_path}', flush=True)
    
    while True:
        try:
            data, addr = sock.recvfrom(1024)
            client.datagram_received(data, addr)
        except FileNotFoundError as e:
            print(f'[{time.time() - TS:.02f}] Critical error: {e}', flush=True)
            print(f'[{time.time() - TS:.02f}] Sender cannot start, but continuing to listen for commands...', flush=True)
            # 不退出进程，继续监听，等待后续命令
        except Exception as e:
            print(f'[{time.time() - TS:.02f}] Error processing command: {e}', flush=True)
            import traceback
            traceback.print_exc()
            # 继续监听，不退出进程


if __name__ == '__main__':
    main()
