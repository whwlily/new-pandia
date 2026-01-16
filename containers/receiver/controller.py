from datetime import datetime
import http.server
import json
import os
from random import random
import socket
import socketserver
import subprocess
from subprocess import DEVNULL, PIPE, Popen
import sys
import time


PROCESS = None
TS = time.time()
START_RECEIVER_RETRY_COUNT = 0  # 添加重试计数器
MAX_RETRY_ATTEMPTS = 3  # 最大重试次数


def log(msg):
    print(f'[{time.time() - TS:.02f}] {msg}', flush=True)


def start_receiver(data={}, retry_count=0):
    global PROCESS
    if PROCESS and PROCESS.poll() is None:
        # If all webrtc receivers are stated at the same time, 
        # some of they may fail to listen on the serving port
        time.sleep(random())
        PROCESS.kill()
        ts = time.time()
        while PROCESS.poll() is None:
            time.sleep(0.1)
            if time.time() - ts > 5:  # 增加等待时间到5秒
                log('Timeout waiting for receiver to stop, forcing kill')
                try:
                    PROCESS.kill()
                    time.sleep(0.2)
                    if PROCESS.poll() is None:
                        os.system(f'kill -9 {PROCESS.pid} 2>/dev/null')
                except:
                    pass
                break
        log('Receiver stopped')
        # 等待进程完全退出，确保资源释放
        time.sleep(1.0)  # 增加等待时间到1秒，确保资源完全释放
    
    # 清理端口：多次尝试，确保端口完全释放
    log('Cleaning up port 9999...')
    cleanup_success = False
    for i in range(10):  # 增加尝试次数到10次
        os.system('fuser -k 9999/tcp 2>/dev/null')
        time.sleep(0.3)  # 增加等待时间
        # 检查端口是否已释放
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.2)
            result = s.connect_ex(('localhost', 9999))
            s.close()
            if result != 0:
                # 端口已释放
                cleanup_success = True
                break
        except:
            cleanup_success = True
            break
    
    if not cleanup_success:
        log('Warning: Port 9999 may still be in use after cleanup attempts')
        # 最后尝试一次强制清理
        os.system('fuser -k 9999/tcp 2>/dev/null')
        time.sleep(0.5) 

    log(f'Reset receiver: {data}')
    # Support both STUN_PUBLIC_IP (for public STUN) and STUN_NAME (for backward compatibility)
    stun_public_ip = os.getenv('STUN_PUBLIC_IP')
    if stun_public_ip:
        # Use public STUN server directly (can be domain name or IP)
        stun_address = stun_public_ip
        stun_port = 19302 if 'google.com' in stun_public_ip else 3478  # Google STUN uses 19302
        log(f'Using public STUN server: {stun_address}:{stun_port}')
    else:
        # Fallback to old behavior (for backward compatibility)
        stun_name = os.getenv('STUN_NAME', 'stun')
        stun_address = socket.gethostbyname(stun_name)
        stun_port = 3478
        log(f'Using STUN server from DNS resolution: {stun_address}:{stun_port}')
    
    obs_host = os.getenv('OBS_HOST', '')
    obs_port = os.getenv('OBS_PORT', '')
    os.system("tc qdisc del dev eth0 root 2> /dev/null")
    # 支持delay和latency两种参数名
    delay_ms = data.get('delay', data.get('latency', 0))
    os.system(f"tc qdisc add dev eth0 root netem delay {delay_ms}ms")
    ts_str = datetime.now().strftime("%m_%d_%H_%M_%S")
    log_path = f'/tmp/{ts_str}_{socket.gethostname()}.log'
    stderr_log_path = log_path.replace('.log', '_stderr.log')
    # 检查可执行文件（优先级：Release > Default > 无后缀版本）
    executable = None
    for exe_name in ['/app/peerconnection_client_headless_Release', 
                     '/app/peerconnection_client_headless_Default',
                     '/app/peerconnection_client_headless']:
        if os.path.exists(exe_name):
            executable = exe_name
            break
    
    if executable is None:
        raise FileNotFoundError('找不到peerconnection_client_headless可执行文件')
    
    log(f'Using executable: {executable}')
    
    # 将 stderr 输出到日志文件以便调试
    stderr_file = open(stderr_log_path, 'w') if log_path else DEVNULL
    # 检查环境变量
    env = os.environ.copy()
    env['WEBRTC_CONNECT'] = f'stun:{stun_address}:{stun_port}'
    log(f'Starting process with env: WEBRTC_CONNECT={env["WEBRTC_CONNECT"]}')
    log(f'Log files: main={log_path}, stderr={stderr_log_path}')
    
    # Build command with potential WebRTC port range configuration
    cmd = [executable, '--receiving_only', '--port', '9999', '--logging_path', log_path]

    # Try to configure WebRTC UDP port range (workaround for systems without sudo)
    # Check if environment variables are set for port range configuration
    udp_min = os.environ.get('WEBRTC_UDP_PORT_MIN')
    udp_max = os.environ.get('WEBRTC_UDP_PORT_MAX')

    if udp_min and udp_max:
        log(f'Attempting to configure WebRTC UDP port range: {udp_min}-{udp_max}')
        # Try to set sysctl in container (may not work without --privileged)
        try:
            import subprocess
            result = subprocess.run(['sysctl', '-w', f'net.ipv4.ip_local_port_range={udp_min} {udp_max}'],
                                  capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                log(f'✅ Successfully set UDP port range to {udp_min}-{udp_max} in container')
            else:
                log(f'⚠️  Failed to set UDP port range: {result.stderr.strip()}')
                log('   This is expected on systems without sudo. WebRTC may still work with system defaults.')
        except Exception as e:
            log(f'⚠️  Could not configure UDP port range: {e}')
            log('   WebRTC will use system defaults (may be limited to 32768-60999)')

    PROCESS = Popen(cmd,
                    env=env,
                    stdout=DEVNULL, stderr=stderr_file, shell=False)
    
    log(f'Started peerconnection_client_headless process (PID: {PROCESS.pid})')
    
    # 给进程一些启动时间（增加初始等待时间）
    time.sleep(1.0)  # 从0.5秒增加到1秒，给进程更多时间初始化
    
    # 检查进程是否还在运行
    if PROCESS.poll() is not None:
        exit_code = PROCESS.poll()
        log(f'Error: peerconnection_client_headless process exited immediately with code {exit_code}')
        # 读取stderr日志
        try:
            # 只在 stderr_file 是真正的文件对象时才关闭
            if isinstance(stderr_file, int):
                # 如果是整数（DEVNULL），跳过关闭操作
                pass
            else:
                # 如果是文件对象，尝试关闭
                try:
                    stderr_file.close()
                except AttributeError:
                    # 如果没有close方法，也跳过
                    pass
            if os.path.exists(stderr_log_path):
                with open(stderr_log_path, 'r') as f:
                    stderr_content = f.read()
                    if stderr_content:
                        log(f'Process stderr: {stderr_content[:500]}')  # 只显示前500字符
        except Exception as e:
            log(f'Failed to read stderr log: {e}')
        raise Exception(f'peerconnection_client_headless process failed to start (exit code: {exit_code})')

    success = False
    max_attempts = 15  # 增加到15次，总共7.5秒
    check_interval = 0.5  # 减少检查间隔
    for i in range(max_attempts):
        # 首先检查进程是否还在运行
        if PROCESS.poll() is not None:
            exit_code = PROCESS.poll()
            log(f'Error: peerconnection_client_headless process exited during startup (exit code: {exit_code})')
            # 读取stderr日志
            try:
                # 只在 stderr_file 是真正的文件对象时才关闭
                if isinstance(stderr_file, int):
                    # 如果是整数（DEVNULL），跳过关闭操作
                    pass
                else:
                    # 如果是文件对象，尝试关闭
                    try:
                        stderr_file.close()
                    except AttributeError:
                        # 如果没有close方法，也跳过
                        pass
                if os.path.exists(stderr_log_path):
                    with open(stderr_log_path, 'r') as f:
                        stderr_content = f.read()
                        if stderr_content:
                            log(f'Process stderr: {stderr_content[:500]}')
            except Exception as e:
                log(f'Failed to read stderr log: {e}')
            raise Exception(f'peerconnection_client_headless process exited during startup (exit code: {exit_code})')
        
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.5)
            result = s.connect_ex(('localhost', 9999))
            s.close()
            if result == 0:
                success = True
                log(f'✅ Receiver WebRTC port 9999 is ready! (attempt {i+1}/{max_attempts})')
            break
        except Exception as e:
            if i < 3:  # 在前3次打印进度
                log(f'Waiting for port 9999... (attempt {i+1}/{max_attempts})')
            elif i == max_attempts - 1:  # 最后一次也打印
                log(f'Still waiting for port 9999... (attempt {i+1}/{max_attempts})')
        time.sleep(check_interval)
    
    if not success:
        log(f'⚠️  Warning: Receiver WebRTC port 9999 not ready after {max_attempts * check_interval}s')
        # 检查进程是否还在运行
        if PROCESS.poll() is not None:
            exit_code = PROCESS.poll()
            log(f'Error: peerconnection_client_headless process exited (exit code: {exit_code})')
            # 尝试读取错误日志
            try:
                # 只在 stderr_file 是真正的文件对象时才关闭
                if isinstance(stderr_file, int):
                    # 如果是整数（DEVNULL），跳过关闭操作出
                    pass
                else:
                    # 如果是文件对象，尝试关闭
                    try:
                        stderr_file.close()
                    except AttributeError:
                        # 如果没有close方法，也跳过
                        pass
                if os.path.exists(stderr_log_path):
                    with open(stderr_log_path, 'r') as f:
                        stderr_content = f.read()
                        if stderr_content:
                            log(f'Process stderr: {stderr_content[:500]}')
            except Exception as e:
                log(f'Failed to read stderr log: {e}')
            log('Receiver startup failed, retrying...')
            # 检查重试次数
            if retry_count >= MAX_RETRY_ATTEMPTS:
                log(f'ERROR: Maximum retry attempts ({MAX_RETRY_ATTEMPTS}) reached. Giving up.')
                raise Exception(f'Receiver startup failed after {MAX_RETRY_ATTEMPTS} retry attempts')
            
            # 等待一小段时间再重试，避免立即重试
            time.sleep(2)  # 增加等待时间到2秒
            log(f'Retrying receiver startup (attempt {retry_count + 1}/{MAX_RETRY_ATTEMPTS})...')
            start_receiver(data, retry_count=retry_count + 1)
            return
        else:
            # 进程还在运行但端口未就绪，可能是启动时间较长
            log('Process is still running but port not ready, checking diagnostics...')
            
            # 检查端口占用情况
            try:
                port_check = subprocess.run(['sh', '-c', 'netstat -tlnp 2>/dev/null | grep :9999 || ss -tlnp 2>/dev/null | grep :9999 || echo "Port 9999 not found"'], 
                                           capture_output=True, text=True, timeout=2)
                if port_check.stdout.strip():
                    log(f'Port 9999 status: {port_check.stdout.strip()[:200]}')
                else:
                    log('Port 9999 is not listening')
                
                # 使用lsof检查进程是否在监听9999端口（如果可用）
                try:
                    lsof_check = subprocess.run(['lsof', '-i', ':9999', '-p', str(PROCESS.pid)], 
                                               capture_output=True, text=True, timeout=2)
                    if lsof_check.stdout.strip():
                        log(f'Process {PROCESS.pid} is listening on port 9999 (lsof)')
                    else:
                        log(f'Process {PROCESS.pid} is NOT listening on port 9999 (lsof)')
                except FileNotFoundError:
                    log('lsof not available, skipping lsof check')
                except Exception as e:
                    log(f'lsof check failed: {e}')
            except Exception as e:
                log(f'Failed to check port status: {e}')
            
            # 检查进程的日志文件，看是否有错误信息
            try:
                # 只在 stderr_file 是真正的文件对象时才关闭
                if isinstance(stderr_file, int):
                    # 如果是整数（DEVNULL），跳过关闭操作
                    pass
                else:
                    # 如果是文件对象，尝试关闭
                    try:
                        stderr_file.close()
                    except AttributeError:
                        # 如果没有close方法，也跳过
                        pass  # 确保文件已关闭
                if os.path.exists(stderr_log_path):
                    with open(stderr_log_path, 'r') as f:
                        stderr_content = f.read()
                        if stderr_content:
                            log(f'Process stderr (last 500 chars): {stderr_content[-500:]}')
                        else:
                            log('Process stderr is empty')
                
                # 检查主日志文件
                if os.path.exists(log_path):
                    with open(log_path, 'r') as f:
                        log_content = f.read()
                        if log_content:
                            # 查找关键信息
                            lines = log_content.split('\n')
                            relevant_lines = [l for l in lines if any(keyword in l.lower() for keyword in ['error', 'fail', 'listen', 'port', 'bind', 'ready', 'start', 'listening', 'server'])]
                            if relevant_lines:
                                log(f'Process log (relevant lines): {"; ".join(relevant_lines[-15:])}')
                            # 显示最后30行日志，帮助诊断
                            last_lines = lines[-30:] if len(lines) > 30 else lines
                            log(f'Process log (last 30 lines): {" | ".join([l[:150] for l in last_lines if l.strip()])}')
                            # 特别检查是否有端口监听相关的信息
                            port_lines = [l for l in lines if '9999' in l or 'port' in l.lower() or 'listen' in l.lower()]
                            if port_lines:
                                log(f'Port-related log lines: {"; ".join(port_lines[-10:])}')
                        else:
                            log('Process log is empty')
                else:
                    log(f'Process log file not found: {log_path}')
            except Exception as e:
                log(f'Failed to read process logs: {e}')
                import traceback
                log(f'Traceback: {traceback.format_exc()}')
            
            # 检查进程状态
            try:
                ps_check = subprocess.run(['ps', 'aux'], capture_output=True, text=True, timeout=2)
                if str(PROCESS.pid) in ps_check.stdout:
                    log(f'Process {PROCESS.pid} is still running')
                else:
                    log(f'Warning: Process {PROCESS.pid} not found in ps output')
            except Exception as e:
                log(f'Failed to check process status: {e}')
            
            # 进程还在运行，再等待一段时间，可能端口还在启动中
            log('Process is running but port not ready yet, waiting additional 5 seconds...')
            additional_wait = 5
            for i in range(10):  # 再等待5秒（10次 * 0.5秒）
                time.sleep(0.5)
                # 检查进程是否退出
                if PROCESS.poll() is not None:
                    exit_code = PROCESS.poll()
                    log(f'Error: Process exited during additional wait (exit code: {exit_code})')
                    break
                # 检查端口是否就绪
                try:
                    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    s.settimeout(0.5)
                    result = s.connect_ex(('localhost', 9999))
                    s.close()
                    if result == 0:
                        log(f'✅ Port 9999 is now ready after additional wait!')
                        return  # 成功，退出函数
                except:
                    pass
            
            # 如果还是没就绪，检查进程是否还在运行
            if PROCESS.poll() is None:
                log('Warning: Port 9999 still not ready after extended wait')
                
                # 最后检查：尝试多种方法确认进程是否真的在监听9999端口
                process_listening = False
                
                # 方法1: 使用lsof（如果可用）
                try:
                    lsof_check = subprocess.run(['lsof', '-i', ':9999', '-p', str(PROCESS.pid)], 
                                               capture_output=True, text=True, timeout=2)
                    if lsof_check.stdout.strip():
                        process_listening = True
                        log(f'Process {PROCESS.pid} IS listening on port 9999 (lsof confirmed)')
                except FileNotFoundError:
                    log('lsof not available, trying alternative methods...')
                except Exception as e:
                    log(f'lsof check failed: {e}')
                
                # 方法2: 使用netstat/ss检查端口和进程的关联
                if not process_listening:
                    try:
                        # 检查9999端口是否被监听，并查看进程ID
                        port_check = subprocess.run(['sh', '-c', 
                            'netstat -tlnp 2>/dev/null | grep :9999 || ss -tlnp 2>/dev/null | grep :9999 || true'], 
                            capture_output=True, text=True, timeout=2)
                        if port_check.stdout.strip():
                            port_info = port_check.stdout.strip()
                            # 检查进程ID是否匹配
                            if str(PROCESS.pid) in port_info:
                                process_listening = True
                                log(f'Process {PROCESS.pid} IS listening on port 9999 (netstat/ss confirmed)')
                            else:
                                log(f'Port 9999 is listening but not by process {PROCESS.pid}')
                        else:
                            log(f'Port 9999 is not listening')
                    except Exception as e:
                        log(f'netstat/ss check failed: {e}')
                
                # 方法3: 直接尝试连接端口（最可靠的方法）
                if not process_listening:
                    try:
                        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                        s.settimeout(1)
                        result = s.connect_ex(('localhost', 9999))
                        s.close()
                        if result == 0:
                            # 端口可以连接，说明进程可能在监听
                            log('Port 9999 is accessible (connection test), continuing...')
                            log('Continuing anyway (process is running and port may be ready)...')
                            return
                        else:
                            log('Port 9999 is NOT accessible (connection test)')
                    except Exception as e:
                        log(f'Connection test failed: {e}')
                
                # 如果确认进程没有在监听，但在receiving_only模式下，进程可能等待sender连接后才开始监听
                # 所以只要进程在运行，就允许继续（sender连接后端口可能会ready）
                if not process_listening:
                    log(f'Process {PROCESS.pid} is NOT listening on port 9999, but process is running.')
                    log('In receiving_only mode, port may become ready after sender connects. Continuing...')
                    # 不kill进程，允许继续运行，等待sender连接
                    return
                else:
                    log('Port check may have failed, but process is actually listening. Continuing...')
                
                log('Continuing anyway (process is running)...')
            else:
                exit_code = PROCESS.poll()
                log(f'Error: Process exited during extended wait (exit code: {exit_code})')
                # 读取错误日志
                try:
                    if os.path.exists(stderr_log_path):
                        with open(stderr_log_path, 'r') as f:
                            stderr_content = f.read()
                            if stderr_content:
                                log(f'Process stderr: {stderr_content[-500:]}')
                except Exception as e:
                    log(f'Failed to read stderr log: {e}')
                log('Retrying receiver startup...')
                time.sleep(2)  # 增加等待时间
                start_receiver(data, retry_count=retry_count + 1)
                return

class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/reset':
            start_receiver()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'OK')
        else:
            log(f'Unrecognised path: {self.path}')

    def do_POST(self):
        if self.path == '/reset':
            data_str = self.rfile.read(int(self.headers['Content-Length']))
            start_receiver(json.loads(data_str))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'OK')
        else:
            log(f'Unrecognised path: {self.path}')


def main():
    start_receiver()
    PORT = 9998
    with socketserver.TCPServer(("", PORT), Handler) as httpd:
        log(f"serving at port {PORT}")
        httpd.serve_forever()

if __name__ == '__main__':
    main()
