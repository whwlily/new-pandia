#!/usr/bin/env python3
"""
验证分离版WebRTC环境的收发功能

使用方法:
    python verify_separate_env.py
"""

import gymnasium as gym
from pandia.agent.env_config_offline import ENV_CONFIG
from pandia.constants import M
import time
import docker

# 导入环境模块
from pandia.agent import env_emulator_offline_separate1

def check_containers():
    """检查Docker容器状态"""
    print("=" * 60)
    print("检查Docker容器状态")
    print("=" * 60)
    
    try:
        client = docker.from_env()
        
        # 检查STUN容器
        try:
            stun = client.containers.get('sb3_stun')
            stun.reload()
            print(f"✅ STUN容器: {stun.status} (ID: {stun.id[:12]})")
        except docker.errors.NotFound:
            print("❌ STUN容器不存在")
        
        # 检查运行中的receiver和sender容器
        containers = client.containers.list(all=True, filters={'name': 'sb3_receiver'})
        if containers:
            print(f"\nReceiver容器:")
            for c in containers[-3:]:  # 显示最后3个
                c.reload()
                status_icon = "✅" if c.status == 'running' else "❌"
                print(f"  {status_icon} {c.name}: {c.status}")
                if c.status == 'exited':
                    logs = c.logs(tail=3).decode('utf-8', errors='ignore')
                    print(f"    最后日志: {logs.strip()}")
        
        containers = client.containers.list(all=True, filters={'name': 'sb3_sender'})
        if containers:
            print(f"\nSender容器:")
            for c in containers[-3:]:  # 显示最后3个
                c.reload()
                status_icon = "✅" if c.status == 'running' else "❌"
                print(f"  {status_icon} {c.name}: {c.status}")
        
        # 检查网络
        try:
            net = client.networks.get('sb3_net')
            print(f"\n✅ Docker网络 sb3_net 存在")
        except docker.errors.NotFound:
            print(f"\n❌ Docker网络 sb3_net 不存在")
            
    except Exception as e:
        print(f"❌ 无法检查容器状态: {e}")

def verify_basic_functionality():
    """验证基本功能"""
    print("\n" + "=" * 60)
    print("验证环境基本功能")
    print("=" * 60)
    
    config = ENV_CONFIG.copy()
    config['gym_setting']['print_step'] = True
    config['gym_setting']['step_duration'] = 0.06
    config['gym_setting']['duration'] = 10  # 短测试
    config['gym_setting']['enable_nvenc'] = False
    config['gym_setting']['enable_nvdec'] = False
    
    net_config = {
        "bw_file_name": "02651.json",
        "delay": 20,
        "jitter": 0,
        "loss": 0,
    }
    
    try:
        print("\n[1/4] 创建环境...")
        env = gym.make(
            "WebRTCEmulatorEnv_separate1",
            config=config,
            net_config=net_config,
            curriculum_level=None
        )
        print("✅ 环境创建成功")
        
        print("\n[2/4] 重置环境...")
        obs, info = env.reset()
        print(f"✅ 环境重置成功")
        print(f"   观测空间形状: {obs.shape}")
        print(f"   动作空间: {env.action_space}")
        
        print("\n[3/4] 测试WebRTC连接（执行几步）...")
        success_steps = 0
        for i in range(5):
            action = env.action_space.sample()
            try:
                obs, reward, terminated, truncated, info = env.step(action)
                success_steps += 1
                print(f"   步骤 {i+1}: ✅ 成功 (reward: {reward:.2f})")
                if terminated or truncated:
                    print(f"   ⚠️  Episode结束: terminated={terminated}, truncated={truncated}")
                    break
            except Exception as e:
                print(f"   步骤 {i+1}: ❌ 失败: {e}")
                break
        
        print(f"\n[4/4] 测试结果:")
        if success_steps >= 3:
            print(f"✅ 成功执行 {success_steps}/5 步")
            print("✅ 收发功能基本正常")
            
            # 验证关键指标
            if hasattr(env, 'obs_thread') and hasattr(env.obs_thread, 'cur_capacity'):
                capacity = env.obs_thread.cur_capacity
                print(f"✅ 检测到网络容量: {capacity / 1024 / 1024:.2f} Mbps")
            
        else:
            print(f"⚠️  仅成功 {success_steps}/5 步，可能存在问题")
        
        print("\n清理资源...")
        env.close()
        print("✅ 清理完成")
        
        return success_steps >= 3
        
    except Exception as e:
        print(f"\n❌ 验证失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def verify_container_communication():
    """验证容器间通信"""
    print("\n" + "=" * 60)
    print("验证容器间通信")
    print("=" * 60)
    
    try:
        client = docker.from_env()
        
        # 获取运行中的容器
        receivers = [c for c in client.containers.list(filters={'name': 'sb3_receiver'}) if c.status == 'running']
        senders = [c for c in client.containers.list(filters={'name': 'sb3_sender'}) if c.status == 'running']
        
        if receivers and senders:
            receiver = receivers[-1]
            sender = senders[-1]
            
            print(f"✅ Receiver容器: {receiver.name}")
            print(f"✅ Sender容器: {sender.name}")
            
            # 检查网络连接
            try:
                receiver_ip = receiver.attrs['NetworkSettings']['Networks']['sb3_net']['IPAddress']
                sender_ip = sender.attrs['NetworkSettings']['Networks']['sb3_net']['IPAddress']
                print(f"✅ Receiver IP: {receiver_ip}")
                print(f"✅ Sender IP: {sender_ip}")
            except:
                print("⚠️  无法获取容器IP")
            
            # 检查Receiver HTTP服务
            print(f"\n检查Receiver HTTP服务...")
            try:
                result = receiver.exec_run('curl -s http://localhost:9998/reset', user='root')
                if result.exit_code == 0:
                    print("✅ Receiver HTTP API响应正常")
                else:
                    print(f"⚠️  HTTP API测试失败 (exit code: {result.exit_code})")
            except Exception as e:
                print(f"⚠️  无法测试HTTP API: {e}")
            
            # 检查端口监听
            print(f"\n检查端口监听状态...")
            try:
                result = receiver.exec_run('netstat -tuln 2>/dev/null || ss -tuln', user='root')
                output = result.output.decode('utf-8', errors='ignore')
                if '9998' in output and '9999' in output:
                    print("✅ Receiver端口监听正常 (9998, 9999)")
                else:
                    print(f"⚠️  端口监听可能有问题: {output[:100]}")
            except:
                pass
            
            # 检查容器日志中的关键信息
            print(f"\n检查容器日志...")
            receiver_logs = receiver.logs(tail=20).decode('utf-8', errors='ignore')
            sender_logs = sender.logs(tail=20).decode('utf-8', errors='ignore')
            
            if 'serving at port' in receiver_logs.lower():
                print("✅ Receiver HTTP服务日志正常")
            if 'Send rate' in sender_logs or 'Received' in sender_logs or 'Start sender' in sender_logs:
                print("✅ Sender有活动日志")
            
            # 检查WebRTC连接
            if 'peerconnection_client_headless' in sender_logs.lower() or 'webrtc' in sender_logs.lower():
                print("✅ Sender WebRTC进程相关日志存在")
            
            # 检查是否有错误
            if 'Error' in receiver_logs or 'error' in receiver_logs:
                print("⚠️  Receiver日志中有错误信息")
            if 'Error' in sender_logs or 'error' in sender_logs:
                print("⚠️  Sender日志中有错误信息")
            
            return True
        else:
            print("⚠️  未找到运行中的容器")
            if not receivers:
                print("   - 无运行中的Receiver容器")
            if not senders:
                print("   - 无运行中的Sender容器")
            return False
            
    except Exception as e:
        print(f"❌ 检查失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    print("=" * 60)
    print("分离版WebRTC环境验证工具")
    print("=" * 60)
    
    # 1. 检查容器状态
    check_containers()
    
    # 2. 验证基本功能
    basic_ok = verify_basic_functionality()
    
    # 3. 验证容器通信
    comm_ok = verify_container_communication()
    
    # 总结
    print("\n" + "=" * 60)
    print("验证总结")
    print("=" * 60)
    print(f"基本功能: {'✅ 通过' if basic_ok else '❌ 失败'}")
    print(f"容器通信: {'✅ 通过' if comm_ok else '⚠️  部分检查'}")
    
    if basic_ok:
        print("\n✅ 收发功能验证通过！")
        print("   环境可以正常使用")
    else:
        print("\n❌ 收发功能验证失败")
        print("   请检查:")
        print("   1. 容器是否正常运行")
        print("   2. 网络配置是否正确")
        print("   3. STUN服务器是否正常")

if __name__ == "__main__":
    main()

