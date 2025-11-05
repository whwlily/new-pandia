import os
import numpy as np
from gymnasium import spaces
from pandia import RESULTS_PATH
from pandia.agent.env_config import ENV_CONFIG
from pandia.agent.normalization import NORMALIZATION_RANGE, dnml, nml
from pandia.constants import K, M, G
from pandia.agent.action import Action
from typing import Dict, TYPE_CHECKING, List
import time

if TYPE_CHECKING:
    from pandia.monitor.monitor_block import MonitorBlock


ONRL_OBS_KEYS = ['pkt_loss_rate', 'pkt_trans_delay', 'pkt_delay_interval', 'pkt_ack_rate', 'action_gap']
BWE_DATA = [
            "receiving_rate",
            "received_packets_num",
            "received_bytes",
            "queuing_delay",
            "delay",
            "mini_seen_delay",
            "delay_ratio",
            "delay_avg_mini_diff",
            "pkt_received_interval",
            "pkt_received_jitter",
            "pkt_loss_ratio",
            "pkt_loss_num",
            "video_pkt_ratio",
            "audio_pkt_ratio",
            "prob_pkt_ratio"
        ]
class Observation(object):
    def __init__(self, obs_keys=ENV_CONFIG['observation_keys'], 
                 durations=ENV_CONFIG['gym_setting']['observation_durations'], 
                 history_size=ENV_CONFIG['gym_setting']['history_size'],
                 boundary=ENV_CONFIG['boundary']) -> None:
        # self.obs_keys = list(sorted(obs_keys))
        self.obs_keys = list(obs_keys)
        self.history_size = history_size
        self.obs_keys_map = {k: i for i, k in enumerate(self.obs_keys)}
        self.monitor_durations = list(sorted(durations))
        self.data = np.zeros((self.history_size, len(self.monitor_durations), len(self.obs_keys)), dtype=np.float32)
        self.boundary = boundary

    def roll(self):
        # np.roll(self.data, 1, axis=0)
        self.data[1:] = self.data[:-1]

    def get_data(self, data, key, numeric=False):
        if type(key) == list:
            data_list = [self.get_data(data, k, False) for k in key]
            data_list = [d for d in data_list if d != '?']
            return ', '.join(data_list)  # type: ignore
        if key in BWE_DATA:
            return f'{data[self.obs_keys_map[key]]: .02f}'
        res = dnml(key, data[self.obs_keys_map[key]], self.boundary[key], log=False) \
            if key in self.obs_keys else '?'
        if numeric:
            return res
        if res == '?':
            return res
        elif key in ['frame_bitrate', 'pkt_egress_rate', 'pkt_ack_rate', 'pacing_rate', 
                     'bitrate', 'bandwidth']:
            return f'{res / M: .02f}'  # in mbps 
        elif key in ['frame_encoding_delay', 'frame_egress_delay', 'frame_recv_delay', 
                     'frame_decoding_delay', 'frame_decoded_delay', 'pkt_trans_delay',
                     'pkt_delay_interval']:
            return f'{res * 1000: .02f}'  # in ms
        elif res != '?' and key in ['frame_size', 'frame_height', 'frame_encoded_height', 
                                    'frame_fps', 'frame_fps_decoded', 'frame_qp', 'frame_key_count']:
            return f'{int(res)}'
        elif key in ['pkt_loss_rate']:
            return f'{res * 100: .02f}'  # in %
        return res

    def __str__(self) -> str:
        duration_index = 0
        obs_str_list = []
        get_data = self.get_data
        # Print observation of the latest step
        for history_index in range(len(self.data[:1])):
            for duration_index in range(len(self.data[history_index])):
                data = self.data[history_index][duration_index]
                res = []
                # 使用get_data方法正确显示观测值，而不是硬编码索引
                # 尝试显示常见的观测值
                display_keys = []
                # 检查哪些观测键存在
                if 'receiving_rate' in self.obs_keys_map:
                    display_keys.append('receiving_rate')
                elif 'pkt_ack_rate' in self.obs_keys_map:
                    display_keys.append('pkt_ack_rate')
                elif 'frame_bitrate' in self.obs_keys_map:
                    display_keys.append('frame_bitrate')
                elif 'bitrate' in self.obs_keys_map:
                    display_keys.append('bitrate')
                
                if 'pkt_trans_delay' in self.obs_keys_map:
                    display_keys.append('pkt_trans_delay')
                elif 'pkt_delay_interval' in self.obs_keys_map:
                    display_keys.append('pkt_delay_interval')
                elif 'queuing_delay' in self.obs_keys_map:
                    display_keys.append('queuing_delay')
                
                if 'pkt_received_jitter' in self.obs_keys_map:
                    display_keys.append('pkt_received_jitter')
                
                if 'pkt_loss_rate' in self.obs_keys_map:
                    display_keys.append('pkt_loss_rate')
                
                # 使用get_data方法显示这些键
                for key in display_keys[:4]:  # 最多显示4个
                    try:
                        val_str = get_data(data, key)
                        if val_str != '?':
                            res.append(f"{key}: {val_str}")
                    except:
                        pass
                
                # 如果没有找到任何键，显示所有可用的观测值
                if not res:
                    for key in self.obs_keys[:4]:  # 最多显示前4个
                        try:
                            val_str = get_data(data, key)
                            if val_str != '?':
                                res.append(f"{key}: {val_str}")
                        except:
                            pass
                
                obs_str_list.append(', '.join(res))
        return f'[{", ".join(obs_str_list)}]'

    def reset(self, monitor_blocks: Dict[int, 'MonitorBlock']):
        for i in range(len(self.monitor_durations)):
            self.append(monitor_blocks)

    def append(self, monitor_blocks: Dict[int, 'MonitorBlock']):
        self.roll()
        for i, dur in enumerate(self.monitor_durations):
            block = monitor_blocks[dur]
            for j ,obs_key in enumerate(self.obs_keys):
                if obs_key == 'action_gap':
                    data = 0
                else:
                    data = getattr(block, obs_key)
                if obs_key not in BWE_DATA:
                    self.data[0, i, j] = nml(obs_key, np.array([data]), self.boundary[obs_key], log=False)[0]
                else:
                    self.data[0, i, j] = np.array([data]).astype(np.float32)[0]

    def array(self) -> np.ndarray:
        return self.data.flatten()
    
    def array_bec(self) -> np.ndarray:
        # custom_order = [
        #     [i % 5, i // 5 % 2, i // 10] for i in range(5*2*12)
        # ]
        # return self.data[tuple(zip(*custom_order))]
        
        # history_size = 41
        obs_dim = len(self.obs_keys)  # 动态获取观察维度
        bec_array = np.zeros((5, 2, obs_dim), dtype=np.float32)
        # 提取 5x0xobs_dim 由 nparray 的 5x0xobs_dim 组成
        bec_array[:, 0, :] = self.data[:5, 0, :]
        # 提取 5x1xobs_dim 由 nparray 的 5x1xobs_dim 组成
        bec_array[:, 1, :] = self.data[:5, 1, :] if self.data.shape[1] > 1 else self.data[:5, 0, :]
        custom_order = [
            [i % 5, i // 5 % 2, i // 10] for i in range(5*2*obs_dim)
        ]
        return bec_array[tuple(zip(*custom_order))]
    
    def array_onrl(self) -> np.ndarray:
        # 直接返回data的扁平化版本
        return self.data.flatten()
    
    
    @staticmethod
    def from_array(array, obs_keys=ENV_CONFIG['observation_keys'], 
                   durations=ENV_CONFIG['gym_setting']['observation_durations']) -> 'Observation':
        obs = Observation(obs_keys, durations)
        obs.data = array.reshape(obs.data.shape)
        return obs

    def observation_space(self) -> spaces.Box:
        low = np.ones_like(self.array_onrl()).reshape((-1, )) * NORMALIZATION_RANGE[0]
        high = np.ones_like(self.array_onrl()).reshape((-1, )) * NORMALIZATION_RANGE[1]
        return spaces.Box(low=low, high=high, dtype=np.float32)
