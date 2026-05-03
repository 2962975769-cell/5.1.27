#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能工作环境调节与健康助手
============================

一个基于Python的智能工作环境监测与健康管理应用。

功能特性：
---------
1. 环境监测
   - 实时模拟室内温度、湿度、光照和空气质量数据
   - 支持通过真实传感器扩展（可接入物理传感器）
   - 环境质量综合评分

2. 用户活动监测
   - 键盘鼠标活动量统计
   - 连续工作时长监测
   - 应用使用情况追踪
   - 专注度智能评分

3. 智能提醒系统
   - 久坐提醒（60分钟）
   - 用眼过度提醒（45分钟）
   - 喝水定时提醒（90分钟）
   - 环境不适提醒（温湿度、光照、空气质量异常）
   - 智能冷却机制（避免频繁提醒）

4. 番茄钟专注计时
   - 标准番茄钟模式（25分钟工作 + 5分钟休息）
   - 长休息模式（4个周期后15分钟休息）
   - 与活动监测联动
   - 专注度历史记录

5. 数据报表系统
   - 每日环境趋势报表（Matplotlib图表）
   - 每日活动与专注度报表
   - 每周汇总报表
   - SQLite数据持久化存储

6. 多线程架构
   - 后台轮询不阻塞UI
   - 线程安全的数据库操作
   - 消息队列线程间通信

使用方法：
---------
1. 安装依赖：
   pip install -r requirements.txt

2. 运行程序：
   python main.py

作者：智能工作环境助手团队
版本：1.0.0
日期：2026-05-03
"""

import sys
import os

# 添加当前目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def check_dependencies():
    """检查依赖库"""
    missing_deps = []
    
    # 核心依赖
    try:
        import matplotlib
    except ImportError:
        missing_deps.append('matplotlib')
    
    try:
        import pynput
    except ImportError:
        missing_deps.append('pynput')
    
    try:
        import psutil
    except ImportError:
        missing_deps.append('psutil')
    
    try:
        from PIL import Image
    except ImportError:
        missing_deps.append('Pillow')
    
    if missing_deps:
        print("=" * 60)
        print("错误：缺少必要的依赖库")
        print("=" * 60)
        print("\n请运行以下命令安装依赖：")
        print(f"\n  pip install {' '.join(missing_deps)}")
        print("\n或者安装所有依赖：")
        print("\n  pip install -r requirements.txt")
        print("=" * 60)
        return False
    
    return True


def show_welcome_message():
    """显示欢迎信息"""
    print("\n" + "=" * 60)
    print("      🛡️  智能工作环境调节与健康助手  v1.0.0")
    print("=" * 60)
    print("\n功能特性：")
    print("  • 🌡️  环境监测（温度、湿度、光照、空气质量）")
    print("  • ⌨️  活动监测（键盘鼠标、应用使用、专注度）")
    print("  • ⚠️  智能提醒（久坐、用眼、喝水、环境）")
    print("  • ⏱️  番茄钟专注计时")
    print("  • 📊  数据报表（每日/每周统计图表）")
    print("\n使用提示：")
    print("  • 程序将在后台监测您的活动和环境")
    print("  • 当检测到风险时会自动弹出提醒")
    print("  • 点击界面上的按钮可以查看详细报表")
    print("  • 所有数据会自动保存到本地数据库")
    print("\n" + "=" * 60)
    print("正在启动主界面，请稍候...")
    print("=" * 60 + "\n")


def main():
    """主函数"""
    # 检查依赖
    if not check_dependencies():
        input("\n按回车键退出...")
        sys.exit(1)
    
    # 显示欢迎信息
    show_welcome_message()
    
    try:
        # 导入Tkinter和主应用
        import tkinter as tk
        from main_gui import HealthAssistantApp
        
        # 创建主窗口
        root = tk.Tk()
        
        # 设置窗口图标（如果有的话）
        try:
            # 这里可以设置自定义图标
            # root.iconbitmap('icon.ico')
            pass
        except Exception:
            pass
        
        # 创建应用实例
        app = HealthAssistantApp(root)
        
        # 运行主循环
        root.mainloop()
        
    except KeyboardInterrupt:
        print("\n\n程序被用户中断")
    except Exception as e:
        print(f"\n\n程序运行错误: {e}")
        import traceback
        traceback.print_exc()
        input("\n按回车键退出...")
        sys.exit(1)
    finally:
        print("\n感谢使用智能工作环境调节与健康助手！")


if __name__ == "__main__":
    main()
