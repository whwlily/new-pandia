#!/usr/bin/env python3
"""
测试分离版本的WebRTC环境（WebRTCEmulatorEnv_separate1）

使用方法:
    python test_separate_env.py

或者直接在命令行:
    cd /data2/wuhw/Workspace/Pandia
    python test_separate_env.py
"""

import gymnasium as gym
from pandia.agent.env_config_offline import ENV_CONFIG
from pandia.constants import M, K
import time

# 🔧 关键：必须导入环境模块，这样注册代码才会执行
# 这行导入会触发 env_emulator_offline_separate1.py 中的 gymnasium.register() 调用
try:
    from pandia.agent import env_emulator_offline_separate1
    print("✅ 环境模块导入成功")
except ImportError as e:
    print(f"❌ 导入环境模块失败: {e}")
    print("\n请确保:")
    print("   1. 已安装docker模块: pip install docker")
    print("   2. Python路径正确")
    raise

def main():
    print("=" * 60)
    print("启动分离版本的WebRTC环境测试")
    print("=" * 60)
    
    # ============================================
    # 步骤1: 配置环境参数
    # ============================================
    print("\n[1/5] 准备配置...")
    config = ENV_CONFIG.copy()
    
    # 基本设置
    config['network_setting']['bandwidth'] = 8 * M  # 8 Mbps
    config['gym_setting']['print_step'] = True      # 打印每步信息
    config['gym_setting']['print_period'] = 0.06    # 打印周期
    config['gym_setting']['step_duration'] = 0.06   # 每步0.06秒（60ms）
    config['gym_setting']['duration'] = 100        # 最多运行100秒
    config['gym_setting']['observation_durations'] = [0.06, 0.6]
    config['gym_setting']['history_size'] = 41
    config['gym_setting']['logging_path'] = '/tmp/pandia_separate_test.log'
    config['gym_setting']['skip_slow_start'] = 0
    config['gym_setting']['enable_nvenc'] = False    # 根据您的GPU情况调整
    config['gym_setting']['enable_nvdec'] = False
    config['gym_setting']['action_cap'] = False
    
    # ============================================
    # 步骤2: 配置网络条件
    # ============================================
    print("[2/5] 配置网络参数...")
    net_config = {
        # 方式1: 使用带宽文件（推荐，如果文件存在）
        "bw_file_name": "02651.json",  # 文件应在 /app/traffic_shell/trace_data/ 目录
        
        # 方式2: 使用数值（如果文件不存在，会使用数值模式）
        # "bw_file_name": 5000000,     # 5000 kbps（数值格式）
        
        "delay": 20,                   # 延迟：20毫秒
        "jitter": 0,                   # 抖动：0毫秒
        "loss": 0,                     # 丢包率：0%
    }
    
    print(f"   带宽文件: {net_config['bw_file_name']}")
    print(f"   延迟: {net_config['delay']}ms")
    print(f"   抖动: {net_config['jitter']}ms")
    print(f"   丢包率: {net_config['loss']}%")
    
    # ============================================
    # 步骤3: 创建环境（这一步会启动Docker容器）
    # ============================================
    print("\n[3/5] 创建环境（启动Docker容器，可能需要几秒钟）...")
    print("   正在启动Receiver和Sender容器...")
    
    try:
        env = gym.make(
            "WebRTCEmulatorEnv_separate1",  # 分离版本的环境名称
            config=config,
            net_config=net_config,
            curriculum_level=None
        )
        print("   ✅ 环境创建成功！")
    except Exception as e:
        print(f"   ❌ 环境创建失败: {e}")
        print("\n请检查:")
        print("   1. Docker是否运行: docker ps")
        print("   2. 是否安装了gymnasium: pip list | grep gymnasium")
        print("   3. 网络配置是否正确")
        return
    
    # ============================================
    # 步骤4: 重置环境
    # ============================================
    print("\n[4/5] 重置环境...")
    try:
        obs, info = env.reset()
        print(f"   ✅ 环境重置成功！")
        print(f"   观测空间形状: {obs.shape}")
        print(f"   动作空间: {env.action_space}")
    except Exception as e:
        print(f"   ❌ 环境重置失败: {e}")
        env.close()
        return
    
    # ============================================
    # 步骤5: 运行测试循环
    # ============================================
    print("\n[5/5] 开始运行测试（使用随机动作）...")
    print("-" * 60)
    
    total_reward = 0
    step_count = 0
    max_steps = 20  # 测试20步即可
    done = False
    
    try:
        while not done and step_count < max_steps:
            # 选择随机动作（实际使用时应该用您的RL模型）
            action = env.action_space.sample()
            
            # 执行一步
            obs, reward, terminated, truncated, info = env.step(action)
            
            # 记录统计
            total_reward += reward
            step_count += 1
            
            # 打印简要信息（详细日志由环境自动打印）
            if step_count % 5 == 0:
                print(f"[测试] 步数: {step_count}, 累计奖励: {total_reward:.2f}, "
                      f"当前奖励: {reward:.2f}")
            
            # 检查是否结束
            done = terminated or truncated
            if done:
                print(f"\nEpisode结束: terminated={terminated}, truncated={truncated}")
                break
                
        print("-" * 60)
        print(f"\n✅ 测试完成！")
        print(f"   总步数: {step_count}")
        print(f"   总奖励: {total_reward:.2f}")
        print(f"   平均奖励: {total_reward/step_count:.2f}")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  用户中断测试")
    except Exception as e:
        print(f"\n❌ 运行出错: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # ============================================
        # 步骤6: 清理资源
        # ============================================
        print("\n清理资源...")
        env.close()
        print("✅ 清理完成！")
    
    print("\n" + "=" * 60)
    print("测试结束")
    print("=" * 60)

if __name__ == "__main__":
    main()

