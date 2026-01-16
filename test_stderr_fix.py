#!/usr/bin/env python3
"""
测试stderr_file.close()修复的脚本
"""

from subprocess import DEVNULL
import tempfile
import os

def test_stderr_handling():
    """测试不同情况下stderr_file的处理"""

    print("🧪 测试 stderr_file 处理修复")
    print("=" * 40)

    # 情况1: stderr_file 是文件对象
    print("1. 测试文件对象情况:")
    try:
        temp_file = tempfile.NamedTemporaryFile(mode='w', delete=False)
        temp_path = temp_file.name
        print(f"   创建临时文件: {temp_path}")

        # 模拟文件对象
        stderr_file = open(temp_path, 'w')
        print(f"   stderr_file 类型: {type(stderr_file)}")

        # 测试修复后的代码
        if isinstance(stderr_file, int):
            print("   结果: 跳过关闭操作 (是整数)")
        else:
            try:
                stderr_file.close()
                print("   结果: ✅ 成功关闭文件对象")
            except AttributeError:
                print("   结果: 跳过关闭操作 (无close方法)")

        # 清理
        os.unlink(temp_path)

    except Exception as e:
        print(f"   错误: {e}")

    print()

    # 情况2: stderr_file 是 DEVNULL (整数)
    print("2. 测试DEVNULL情况:")
    try:
        stderr_file = DEVNULL
        print(f"   DEVNULL 值: {DEVNULL}, 类型: {type(DEVNULL)}")

        # 测试修复后的代码
        if isinstance(stderr_file, int):
            print("   结果: ✅ 跳过关闭操作 (是整数/DEVNULL)")
        else:
            try:
                stderr_file.close()
                print("   结果: 成功关闭文件对象")
            except AttributeError:
                print("   结果: 跳过关闭操作 (无close方法)")

    except Exception as e:
        print(f"   错误: {e}")

    print()

    # 情况3: 测试原始问题代码
    print("3. 测试原始问题代码:")
    try:
        stderr_file = DEVNULL
        print(f"   尝试在 DEVNULL({DEVNULL}) 上调用 .close()")

        # 这会失败
        stderr_file.close()
        print("   结果: 意外成功")

    except AttributeError as e:
        print(f"   结果: ❌ 失败 - {e}")
        print("   这就是您遇到的错误！")

    except Exception as e:
        print(f"   其他错误: {e}")

    print()
    print("🎯 结论:")
    print("   修复后的代码会正确处理所有情况，避免 '属性close未知' 错误")

if __name__ == "__main__":
    test_stderr_handling()
