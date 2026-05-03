# 智能工作环境调节与健康助手 - 用户活动监测模块
# 监测键盘鼠标活动、连续工作时长、应用使用情况

import time
import threading
from datetime import datetime, timedelta
from typing import Dict, Optional, Callable
from collections import defaultdict

try:
    from pynput import keyboard, mouse
    PYNPUT_AVAILABLE = True
except ImportError:
    PYNPUT_AVAILABLE = False
    print("警告: pynput 库未安装，键盘鼠标监测功能将不可用")
    print("请运行: pip install pynput")

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    print("警告: psutil 库未安装，应用监测功能将不可用")
    print("请运行: pip install psutil")

from config import HEALTH_CONFIG


class ActivityMonitor:
    """用户活动监测器"""
    
    def __init__(self):
        # 键盘鼠标活动统计
        self.key_press_count: int = 0
        self.mouse_click_count: int = 0
        self.mouse_move_distance: float = 0.0
        self.scroll_count: int = 0
        
        # 活动时间统计
        self.last_activity_time: datetime = datetime.now()
        self.session_start_time: datetime = datetime.now()
        self.continuous_work_seconds: float = 0.0
        self.total_work_seconds_today: float = 0.0
        
        # 应用使用统计
        self.active_window_title: str = ""
        self.active_process_name: str = ""
        self.app_usage_seconds: Dict[str, float] = defaultdict(float)
        self.current_app_start_time: datetime = datetime.now()
        
        # 监听器
        self.keyboard_listener: Optional[keyboard.Listener] = None
        self.mouse_listener: Optional[mouse.Listener] = None
        self.last_mouse_position: Optional[tuple] = None
        
        # 后台线程
        self._monitor_thread: Optional[threading.Thread] = None
        self._running: bool = False
        self._lock: threading.Lock = threading.Lock()
        
        # 回调函数
        self.on_activity_change: list[Callable] = []
        self.on_inactivity: list[Callable] = []
        self.on_app_change: list[Callable] = []
        
        # 统计周期重置
        self.last_reset_date: datetime = datetime.now().date()
        
        # 鼠标位置历史（用于计算移动距离）
        self._mouse_positions: list = []
    
    def register_callback(self, callback_type: str, callback: Callable):
        """注册回调函数"""
        if callback_type == 'activity_change':
            if callback not in self.on_activity_change:
                self.on_activity_change.append(callback)
        elif callback_type == 'inactivity':
            if callback not in self.on_inactivity:
                self.on_inactivity.append(callback)
        elif callback_type == 'app_change':
            if callback not in self.on_app_change:
                self.on_app_change.append(callback)
    
    def _on_key_press(self, key):
        """键盘按键回调"""
        with self._lock:
            self.key_press_count += 1
            self.last_activity_time = datetime.now()
            self._update_continuous_work()
        
        # 通知回调
        for callback in self.on_activity_change:
            try:
                callback('keyboard', key)
            except Exception as e:
                print(f"回调错误: {e}")
    
    def _on_mouse_click(self, x, y, button, pressed):
        """鼠标点击回调"""
        if pressed:
            with self._lock:
                self.mouse_click_count += 1
                self.last_activity_time = datetime.now()
                self._update_continuous_work()
            
            # 通知回调
            for callback in self.on_activity_change:
                try:
                    callback('mouse_click', (x, y, button))
                except Exception as e:
                    print(f"回调错误: {e}")
    
    def _on_mouse_move(self, x, y):
        """鼠标移动回调"""
        with self._lock:
            if self.last_mouse_position:
                # 计算移动距离（像素）
                dx = x - self.last_mouse_position[0]
                dy = y - self.last_mouse_position[1]
                distance = (dx ** 2 + dy ** 2) ** 0.5
                self.mouse_move_distance += distance
            
            self.last_mouse_position = (x, y)
            self.last_activity_time = datetime.now()
            self._update_continuous_work()
    
    def _on_mouse_scroll(self, x, y, dx, dy):
        """鼠标滚动回调"""
        with self._lock:
            self.scroll_count += 1
            self.last_activity_time = datetime.now()
            self._update_continuous_work()
    
    def _update_continuous_work(self):
        """更新连续工作时长（内部使用，需加锁）"""
        now = datetime.now()
        inactivity_threshold = HEALTH_CONFIG['inactivity_threshold_seconds']
        
        # 检查是否超过不活动阈值
        time_since_last_activity = (now - self.last_activity_time).total_seconds()
        
        if time_since_last_activity > inactivity_threshold:
            # 重置连续工作时长
            self.continuous_work_seconds = 0.0
        else:
            # 累加连续工作时长
            self.continuous_work_seconds += 5  # 假设5秒采样间隔
    
    def _get_active_window(self) -> tuple:
        """获取当前活动窗口信息"""
        if not PSUTIL_AVAILABLE:
            return ("未知应用", "unknown")
        
        try:
            # Windows系统
            import ctypes
            user32 = ctypes.windll.user32
            
            # 获取前台窗口句柄
            hwnd = user32.GetForegroundWindow()
            
            # 获取窗口标题
            length = user32.GetWindowTextLengthW(hwnd)
            title = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, title, length + 1)
            
            # 获取进程ID
            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            
            # 获取进程名
            try:
                process = psutil.Process(pid.value)
                process_name = process.name()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                process_name = "unknown"
            
            return (title.value if title.value else "无标题", process_name)
        
        except Exception as e:
            return ("未知应用", "unknown")
    
    def _monitor_loop(self):
        """后台监测循环"""
        while self._running:
            try:
                # 检查日期变化，重置每日统计
                self._check_daily_reset()
                
                # 获取当前活动窗口
                window_title, process_name = self._get_active_window()
                
                with self._lock:
                    # 检查是否切换了应用
                    if process_name != self.active_process_name:
                        # 记录上一个应用的使用时间
                        if self.active_process_name:
                            usage_seconds = (datetime.now() - self.current_app_start_time).total_seconds()
                            self.app_usage_seconds[self.active_process_name] += usage_seconds
                        
                        # 更新当前应用
                        self.active_window_title = window_title
                        self.active_process_name = process_name
                        self.current_app_start_time = datetime.now()
                        
                        # 通知应用切换回调
                        for callback in self.on_app_change:
                            try:
                                callback(process_name, window_title)
                            except Exception as e:
                                print(f"应用切换回调错误: {e}")
                    
                    # 检查不活动状态
                    now = datetime.now()
                    inactivity_seconds = (now - self.last_activity_time).total_seconds()
                    inactivity_threshold = HEALTH_CONFIG['inactivity_threshold_seconds']
                    
                    if inactivity_seconds > inactivity_threshold:
                        # 触发不活动回调
                        for callback in self.on_inactivity:
                            try:
                                callback(inactivity_seconds)
                            except Exception as e:
                                print(f"不活动回调错误: {e}")
                        
                        # 重置连续工作时长
                        self.continuous_work_seconds = 0.0
                    else:
                        # 更新连续工作时长和今日总工作时长
                        self.continuous_work_seconds += 5
                        self.total_work_seconds_today += 5
                
                # 通知活动状态变化回调（定期）
                for callback in self.on_activity_change:
                    try:
                        callback('periodic', self.get_activity_summary())
                    except Exception as e:
                        pass
                
                time.sleep(5)  # 5秒采样间隔
                
            except Exception as e:
                print(f"监测循环错误: {e}")
                time.sleep(1)
    
    def _check_daily_reset(self):
        """检查是否需要重置每日统计"""
        today = datetime.now().date()
        if today != self.last_reset_date:
            with self._lock:
                # 保存昨日数据（可选）
                self._save_yesterday_data()
                
                # 重置今日统计
                self.key_press_count = 0
                self.mouse_click_count = 0
                self.mouse_move_distance = 0.0
                self.scroll_count = 0
                self.total_work_seconds_today = 0.0
                self.app_usage_seconds = defaultdict(float)
                self.session_start_time = datetime.now()
                self.last_reset_date = today
    
    def _save_yesterday_data(self):
        """保存昨日数据（钩子方法）"""
        pass
    
    def start(self):
        """启动监测器"""
        if self._running:
            return
        
        self._running = True
        self.session_start_time = datetime.now()
        self.last_activity_time = datetime.now()
        
        # 启动键盘监听器
        if PYNPUT_AVAILABLE:
            self.keyboard_listener = keyboard.Listener(
                on_press=self._on_key_press
            )
            self.keyboard_listener.start()
            
            self.mouse_listener = mouse.Listener(
                on_click=self._on_mouse_click,
                on_move=self._on_mouse_move,
                on_scroll=self._on_mouse_scroll
            )
            self.mouse_listener.start()
        
        # 启动后台监测线程
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True
        )
        self._monitor_thread.start()
        
        print("活动监测器已启动")
    
    def stop(self):
        """停止监测器"""
        self._running = False
        
        # 停止监听器
        if self.keyboard_listener:
            self.keyboard_listener.stop()
        if self.mouse_listener:
            self.mouse_listener.stop()
        
        # 等待线程结束
        if self._monitor_thread and self._monitor_thread.is_alive():
            self._monitor_thread.join(timeout=2)
        
        print("活动监测器已停止")
    
    def get_activity_summary(self) -> Dict:
        """获取活动统计摘要"""
        with self._lock:
            now = datetime.now()
            inactivity_seconds = (now - self.last_activity_time).total_seconds()
            
            # 计算专注度分数（基于活动强度）
            activity_intensity = self._calculate_activity_intensity()
            
            # 获取前5个使用最多的应用
            sorted_apps = sorted(
                self.app_usage_seconds.items(),
                key=lambda x: x[1],
                reverse=True
            )[:5]
            
            return {
                'timestamp': now.isoformat(),
                'session_start': self.session_start_time.isoformat(),
                'continuous_work_minutes': round(self.continuous_work_seconds / 60, 1),
                'total_work_today_minutes': round(self.total_work_seconds_today / 60, 1),
                'key_presses': self.key_press_count,
                'mouse_clicks': self.mouse_click_count,
                'mouse_move_pixels': round(self.mouse_move_distance, 0),
                'scroll_count': self.scroll_count,
                'inactivity_seconds': round(inactivity_seconds, 1),
                'is_active': inactivity_seconds < HEALTH_CONFIG['inactivity_threshold_seconds'],
                'activity_intensity': activity_intensity,
                'focus_score': self._calculate_focus_score(activity_intensity),
                'active_app': {
                    'process_name': self.active_process_name,
                    'window_title': self.active_window_title,
                    'usage_seconds': round((now - self.current_app_start_time).total_seconds(), 1)
                },
                'top_apps': [
                    {'process': app, 'minutes': round(sec / 60, 1)}
                    for app, sec in sorted_apps
                ]
            }
    
    def _calculate_activity_intensity(self) -> float:
        """计算活动强度（0.0-1.0）"""
        # 基于最近的活动量计算强度
        # 这里使用简单的归一化方法
        # 实际应用中可以使用更复杂的算法
        
        # 基准值（假设的最大值）
        max_key_presses_per_minute = 200
        max_mouse_clicks_per_minute = 50
        max_mouse_move_per_minute = 10000
        
        # 计算强度分量
        key_intensity = min(self.key_press_count / max_key_presses_per_minute, 1.0)
        click_intensity = min(self.mouse_click_count / max_mouse_clicks_per_minute, 1.0)
        move_intensity = min(self.mouse_move_distance / max_mouse_move_per_minute, 1.0)
        
        # 加权平均
        intensity = (
            key_intensity * 0.4 +
            click_intensity * 0.3 +
            move_intensity * 0.3
        )
        
        return round(intensity, 2)
    
    def _calculate_focus_score(self, activity_intensity: float) -> int:
        """计算专注度分数（0-100）"""
        # 基于活动强度和连续工作时间计算专注度
        
        # 活动强度分量（0-60分）
        intensity_score = activity_intensity * 60
        
        # 连续性分量（0-40分）
        # 连续工作25分钟（番茄钟时间）为最佳
        optimal_continuous_minutes = 25
        continuous_minutes = self.continuous_work_seconds / 60
        
        if continuous_minutes < 5:
            # 刚开始，连续性分数较低
            continuity_score = (continuous_minutes / 5) * 40
        elif continuous_minutes <= optimal_continuous_minutes:
            # 最佳区间
            continuity_score = 40
        else:
            # 超过最佳时间，分数逐渐下降
            excess = continuous_minutes - optimal_continuous_minutes
            continuity_score = max(0, 40 - (excess / 10) * 20)
        
        # 检查不活动状态
        inactivity_seconds = (datetime.now() - self.last_activity_time).total_seconds()
        if inactivity_seconds > HEALTH_CONFIG['inactivity_threshold_seconds']:
            # 长时间不活动，专注度为0
            return 0
        
        total_score = intensity_score + continuity_score
        return int(round(total_score, 0))
    
    def get_health_warnings(self) -> list:
        """获取健康警告"""
        warnings = []
        summary = self.get_activity_summary()
        
        # 检查久坐
        sedentary_threshold = HEALTH_CONFIG['sedentary_warning_minutes']
        if summary['continuous_work_minutes'] >= sedentary_threshold:
            warnings.append({
                'type': 'sedentary',
                'message': f'您已连续工作 {summary["continuous_work_minutes"]:.0f} 分钟，建议起身活动一下',
                'severity': 'warning' if summary['continuous_work_minutes'] < sedentary_threshold + 30 else 'danger'
            })
        
        # 检查用眼过度
        eye_strain_threshold = HEALTH_CONFIG['eye_strain_warning_minutes']
        if summary['continuous_work_minutes'] >= eye_strain_threshold:
            warnings.append({
                'type': 'eye_strain',
                'message': f'您已连续用眼 {summary["continuous_work_minutes"]:.0f} 分钟，建议远眺休息',
                'severity': 'warning'
            })
        
        return warnings
    
    def reset_daily_stats(self):
        """强制重置每日统计"""
        with self._lock:
            self._save_yesterday_data()
            self.key_press_count = 0
            self.mouse_click_count = 0
            self.mouse_move_distance = 0.0
            self.scroll_count = 0
            self.total_work_seconds_today = 0.0
            self.app_usage_seconds = defaultdict(float)
            self.session_start_time = datetime.now()


# 测试代码
if __name__ == "__main__":
    monitor = ActivityMonitor()
    
    print("活动监测器测试（运行10秒）")
    print("-" * 60)
    
    # 注册回调
    def on_activity(activity_type, data):
        if activity_type == 'keyboard':
            print(f"键盘活动: {data}")
        elif activity_type == 'mouse_click':
            print(f"鼠标点击: {data}")
    
    def on_app_change(process_name, window_title):
        print(f"应用切换: {process_name} - {window_title[:50]}")
    
    monitor.register_callback('activity_change', on_activity)
    monitor.register_callback('app_change', on_app_change)
    
    # 启动监测
    monitor.start()
    
    try:
        for i in range(10):
            time.sleep(1)
            summary = monitor.get_activity_summary()
            print(f"\n第 {i+1} 秒:")
            print(f"  连续工作: {summary['continuous_work_minutes']:.1f} 分钟")
            print(f"  今日工作: {summary['total_work_today_minutes']:.1f} 分钟")
            print(f"  专注度分数: {summary['focus_score']}/100")
            print(f"  活动状态: {'活跃' if summary['is_active'] else '不活跃'}")
            print(f"  当前应用: {summary['active_app']['process_name']}")
            
            # 检查健康警告
            warnings = monitor.get_health_warnings()
            if warnings:
                print("  健康警告:")
                for w in warnings:
                    print(f"    - [{w['severity']}] {w['message']}")
    
    except KeyboardInterrupt:
        print("\n测试中断")
    finally:
        monitor.stop()
