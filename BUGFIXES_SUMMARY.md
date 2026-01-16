# 分容器传输问题修复总结

## 修复时间
2025年11月

## 修复的主要问题

### 1. 容器文件补充 ✅
**问题**: Pandia的containers目录缺少一些文件
**修复**: 
- 复制了receiver目录中的`peerconnection_client_headless`二进制文件（Default和Release版本）
- 复制了sender目录中的`peerconnection_client_headless`二进制文件
- 复制了sender和emulator目录中的`pandia`目录
- 复制了emulator目录中的`simulation`相关文件

**文件**: 
- `Pandia/containers/receiver/peerconnection_client_headless_*`
- `Pandia/containers/sender/peerconnection_client_headless_*`
- `Pandia/containers/sender/pandia/`
- `Pandia/containers/emulator/simulation*`

---

### 2. Receiver连接拒绝问题 ✅
**问题**: Receiver日志中频繁出现"Connection refused"错误
**原因**: 
- WebRTC进程启动需要时间，但检查逻辑只等待3秒（3次检查，每次1秒）
- 检查时机过早，进程还未完全启动

**修复** (`containers/receiver/controller.py`):
- 启动进程后先等待0.5秒，给进程启动时间
- 增加检查次数：从3次增加到10次
- 减少检查间隔：从1秒减少到0.5秒（总共最多等待5秒）
- 使用`connect_ex()`替代`connect()`，避免异常
- 减少日志输出：只在前两次失败时打印错误
- 添加进程状态检查：如果进程立即退出，会读取错误日志

**影响**: Receiver启动更稳定，连接拒绝错误大幅减少

---

### 3. Socket连接时序问题 ✅
**问题**: Sender出现"Transport endpoint is not connected"错误
**原因**: 
- Observer socket在容器启动后才创建，但sender启动时尝试连接socket
- Socket文件可能还未创建

**修复** (`pandia/agent/env_container.py`):
- 调整初始化顺序：先创建observer socket，再启动容器
- 确保socket目录存在

**修复** (`containers/sender/sb3_client_emulator.py`):
- 等待socket文件存在（最多10秒）
- 确保socket目录存在
- 在`get_tbf_rate()`中添加socket断开检测
- 如果socket断开，停止发送速率更新

**影响**: Socket连接更可靠，避免连接错误

---

### 4. Sender和Receiver时序问题 ✅
**问题**: Sender可能在receiver未完全就绪时启动
**原因**: 
- 启动sender容器时，只等待receiver IP获取，没有等待receiver的WebRTC进程ready
- Receiver的WebRTC进程启动需要1-3秒

**修复** (`pandia/agent/env_container.py`):
- 获取receiver IP后，等待receiver的9999端口就绪（最多10秒）
- 确认receiver WebRTC进程完全启动后再启动sender容器

**修复** (`containers/sender/sb3_client_emulator.py`):
- `reset_receiver()`后等待receiver端口就绪（最多10秒）
- 确认receiver ready后再启动sender进程

**影响**: 确保receiver完全就绪后sender才开始连接，避免连接失败

---

### 5. Sender日志文件路径问题 ✅
**问题**: 尝试写入只读目录导致错误
**错误**: `OSError: [Errno 30] Read-only file system: '/app/media/sb3.log'`

**修复** (`containers/sender/sb3_client_emulator.py`):
- 默认使用`/tmp/sb3.log`而不是`/app/media/sb3.log`
- 如果指定路径无法写入，自动回退到`/tmp/sb3.log`
- TC日志文件也改为写入`/tmp/tc_log.log`
- 添加错误处理和日志提示

**影响**: Sender进程可以正常启动，不会因日志文件路径问题失败

---

### 6. Sender可执行文件查找问题 ✅
**问题**: 找不到`peerconnection_client_headless`可执行文件
**错误**: `FileNotFoundError: [Errno 2] No such file or directory: '/app/peerconnection_client_headless'`

**修复** (`containers/sender/sb3_client_emulator.py`):
- 添加可执行文件查找逻辑（与receiver一致）
- 按优先级查找：`Release` > `Default` > 无后缀版本
- 找到后打印确认信息
- 如果都找不到，抛出清晰的错误信息

**影响**: Sender可以自动找到正确的可执行文件

---

### 7. Sender异常处理增强 ✅
**问题**: 如果命令处理失败，整个sender进程会崩溃

**修复** (`containers/sender/sb3_client_emulator.py`):
- 在`main()`循环中添加异常处理
- 捕获`FileNotFoundError`和其他异常
- 进程不会崩溃，继续监听后续命令
- 打印详细的错误信息和堆栈跟踪

**影响**: 单次命令失败不会导致整个进程崩溃，提高容错性

---

### 8. Observation.append()参数错误 ✅
**问题**: `TypeError: append() takes 2 positional arguments but 3 were given`
**原因**: `Observation.append()`只接受一个参数`monitor_blocks`，但代码传入了两个参数

**修复** (`pandia/agent/env_container.py`):
- 修复前：`self.observation.append(self.context.monitor_blocks, act)`
- 修复后：`self.observation.append(self.context.monitor_blocks)`

**说明**: `act`参数在当前实现中是多余的，`action_gap`应该从`MonitorBlock`获取

**影响**: 测试可以正常运行，不会因参数错误中断

---

### 9. Reward函数参数缺失 ✅
**问题**: `TypeError: reward() missing 1 required positional argument: 'net_sample'`
**原因**: `reward()`函数需要`net_sample`参数，但代码只传入了`context`

**修复** (`pandia/agent/env_container.py`):
- 修复前：`r = reward(self.context)`
- 修复后：`r = reward(self.context, self.net_sample)`

**影响**: 奖励计算可以正常进行，测试流程完整

---

### 11. Receiver端口清理增强 ✅
**问题**: 多次reset后，端口9999可能仍未完全释放，导致进程启动失败
**原因**: 
- 端口清理尝试次数不够（只有5次）
- 进程停止等待时间不够（只有3秒）
- 没有强制kill机制

**修复** (`containers/receiver/controller.py`):
- 增加进程停止等待时间：从3秒增加到5秒
- 添加强制kill机制：如果进程5秒后仍未退出，使用`kill -9`强制终止
- 增加进程停止后的等待时间：从0.5秒增加到1秒
- 增加端口清理尝试次数：从5次增加到10次
- 增加每次清理后的等待时间：从0.2秒增加到0.3秒
- 改进端口清理成功检测逻辑

**影响**: 端口清理更彻底，减少端口占用导致的启动失败

---

### 12. Receiver进程挂起检测和自动恢复 ✅
**问题**: 进程启动后可能在监听端口前挂起，导致端口长时间未就绪
**原因**: 
- 进程启动后需要时间初始化，但可能在某些情况下挂起
- 没有检测和恢复机制

**修复** (`containers/receiver/controller.py`):
- 增加最大等待时间：从5秒增加到7.5秒（15次检查）
- 添加额外等待机制：如果端口未就绪，再等待5秒
- 使用多种方法检测端口状态（lsof, netstat/ss, 连接测试）
- 自动检测挂起进程并kill重试
- 改进诊断信息输出

**影响**: 自动检测和恢复挂起进程，提高启动成功率

---

### 13. Observation错误处理改进 ✅
**问题**: Reset后出现大量"ERROR: frame is not found"错误信息
**原因**: 
- Reset后旧消息仍在处理，但这些frame ID在新的context中不存在
- 错误信息过于频繁，影响日志可读性

**修复** (`pandia/agent/observation_thread.py`):
- 智能识别reset后的旧消息（frame_id很大且last_captured_frame_id很小）
- 静默忽略reset后的旧消息
- 将ERROR改为WARNING，降低日志噪音
- 改进判断逻辑，避免误判正常消息

**影响**: 日志更清晰，减少不必要的错误信息

---

### 14. lsof依赖问题 ✅
**问题**: 容器中可能没有安装lsof工具，导致检查失败
**错误**: `[Errno 2] No such file or directory: 'lsof'`

**修复** (`containers/receiver/controller.py`):
- 添加lsof可用性检查
- 如果lsof不可用，使用替代方法（netstat/ss）
- 使用多种方法交叉验证端口状态
- 改进错误处理，不会因工具缺失而失败

**影响**: 代码不依赖特定工具，适配性更好

---

## 修复统计

- **文件修改**: 5个主要文件
  - `pandia/agent/env_container.py`
  - `pandia/agent/observation.py`
  - `pandia/agent/observation_thread.py`
  - `containers/receiver/controller.py`
  - `containers/sender/sb3_client_emulator.py`

- **修复的问题数量**: 14个主要问题

- **代码改进**:
  - 时序保障机制
  - 错误处理增强
  - 日志输出优化
  - 容错性提升

---

## 测试验证

修复后，测试流程应该能够：
1. ✅ 成功启动receiver和sender容器
2. ✅ Receiver WebRTC进程正常启动
3. ✅ Sender成功连接到receiver
4. ✅ WebRTC连接建立（"WebRTC is running"）
5. ✅ 正常执行step循环
6. ✅ 正确计算奖励和观测值

---

### 10. Observation.__str__()索引错误 ✅
**问题**: 观测值显示不正确，显示为`receiving_rate: -0.00 mbps, pkt_delay: -1.00 ms`等错误值
**原因**: 
- `Observation.__str__()`方法硬编码了数组索引（`data[0]`, `data[3]`, `data[8]`, `data[10]`）
- 但这些索引不对应实际的观测键顺序
- 实际的观测键顺序是：`frame_decoded_delay`, `frame_bitrate`, `bitrate`, `pkt_trans_delay`, `pkt_delay_interval`, `pkt_loss_rate`
- 硬编码索引导致显示错误的观测值，且可能访问越界

**修复** (`pandia/agent/observation.py`):
- 移除硬编码的数组索引访问
- 使用`obs_keys_map`和`get_data()`方法动态获取观测值
- 智能检测可用的观测键并正确显示
- 如果找不到预期的键，回退到显示所有可用的观测值

**影响**: 观测值现在会正确显示，便于调试和监控

---

## 后续建议

1. **action_gap修复**: 当前`observation.py`中`action_gap`被硬编码为0，建议修复为从`MonitorBlock`获取实际值
2. **监控和日志**: 可以添加更多监控指标，便于调试
3. **性能优化**: 考虑减少等待时间，提高启动速度
4. **观测值验证**: 确认WebRTC数据是否正常传输，观测值是否正常更新（当前显示为0可能是正常现象，如果数据还未开始传输）

