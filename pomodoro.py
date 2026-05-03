# 智能工作环境调节与健康助手 - 番茄钟专注计时器模块
# 与活动监测联动，支持工作/休息模式切换

import threading
import time
from datetime import datetime, timedelta
from typing import Dict, Optional, Callable, List
from enum import Enum

from config import POMODORO_CONFIG, HEALTH_CONFIG
from database import DatabaseManager


class PomodoroState(Enum):
    """番茄钟状态枚举"""
    IDLE = 'idle'              # 空闲
    WORKING = 'working'         # 工作中
    SHORT_BREAK = 'short_break' # 短休息
    LONG_BREAK = 'long_break'   # 长休息
    PAUSED = 'paused'           # 暂停


class PomodoroTimer:
    """番茄钟计时器"""
    
    def __init__(self, db: Optional[DatabaseManager] = None):
        self.db = db or DatabaseManager()
        
        # 配置
        self.work_duration = POMODORO_CONFIG['work_duration_minutes'] * 60
        self.short_break_duration = POMODORO_CONFIG['short_break_minutes'] * 60
        self.long_break_duration = POMODORO_CONFIG['long_break_minutes'] * 60
        self.cycles_before_long_break = POMODORO_CONFIG['cycles_before_long_break']
        
        # 状态
        self.state: PomodoroState = PomodoroState.IDLE
        self.current_session_id: Optional[int] = None
        self.remaining_seconds: int = 0
        self.total_seconds: int = 0
        self.start_time: Optional[datetime] = None
        self.pause_time: Optional[datetime] = None
        
        # 统计
        self.completed_cycles: int = 0
        self.today_completed: int = 0
        self.session_focus_scores: List[int] = []
        
        # 回调函数
        self.on_state_change: List[Callable] = []
        self.on_timer_update: List[Callable] = []
        self.on_session_complete: List[Callable] = []
        self.on_session_interrupt: List[Callable] = []
        
        # 线程控制
        self._timer_thread: Optional[threading.Thread] = None
        self._running: bool = False
        self._lock: threading.Lock = threading.Lock()
        
        # 活动监测联动
        self._last_activity_time: datetime = datetime.now()
        self._inactivity_warning_issued: bool = False
    
    def register_callback(self, callback_type: str, callback: Callable):
        """注册回调函数"""
        callback_map = {
            'state_change': self.on_state_change,
            'timer_update': self.on_timer_update,
            'session_complete': self.on_session_complete,
            'session_interrupt': self.on_session_interrupt
        }
        
        callback_list = callback_map.get(callback_type)
        if callback_list and callback not in callback_list:
            callback_list.append(callback)
    
    def _notify_callbacks(self, callback_list: List[Callable], *args, **kwargs):
        """通知回调函数"""
        for callback in callback_list:
            try:
                callback(*args, **kwargs)
            except Exception as e:
                print(f"回调函数执行错误: {e}")
    
    def start_work(self) -> bool:
        """开始工作时段"""
        with self._lock:
            if self.state in [PomodoroState.WORKING, PomodoroState.SHORT_BREAK, PomodoroState.LONG_BREAK]:
                return False
            
            # 确定是工作还是休息
            if self.completed_cycles > 0 and self.completed_cycles % self.cycles_before_long_break == 0:
                # 应该是长休息
                self._start_session(PomodoroState.LONG_BREAK, self.long_break_duration)
            elif self.state == PomodoroState.IDLE or self.completed_cycles == 0:
                # 开始工作
                self._start_session(PomodoroState.WORKING, self.work_duration)
            else:
                # 短休息后继续工作
                self._start_session(PomodoroState.WORKING, self.work_duration)
            
            return True
    
    def start_break(self, is_long: bool = False) -> bool:
        """开始休息时段"""
        with self._lock:
            if self.state in [PomodoroState.WORKING, PomodoroState.SHORT_BREAK, PomodoroState.LONG_BREAK]:
                return False
            
            if is_long:
                self._start_session(PomodoroState.LONG_BREAK, self.long_break_duration)
            else:
                self._start_session(PomodoroState.SHORT_BREAK, self.short_break_duration)
            
            return True
    
    def _start_session(self, state: PomodoroState, duration_seconds: int):
        """开始新的计时会话（内部方法，需加锁）"""
        self.state = state
        self.total_seconds = duration_seconds
        self.remaining_seconds = duration_seconds
        self.start_time = datetime.now()
        self.pause_time = None
        self._inactivity_warning_issued = False
        self.session_focus_scores = []
        
        # 记录到数据库
        if self.db:
            try:
                session_type_map = {
                    PomodoroState.WORKING: 'work',
                    PomodoroState.SHORT_BREAK: 'short_break',
                    PomodoroState.LONG_BREAK: 'long_break'
                }
                self.current_session_id = self.db.insert_pomodoro_session({
                    'timestamp': self.start_time.strftime('%Y-%m-%d %H:%M:%S'),
                    'session_type': session_type_map.get(state, 'work'),
                    'duration_minutes': duration_seconds // 60,
                    'is_completed': False
                })
            except Exception as e:
                print(f"记录番茄钟会话失败: {e}")
        
        # 启动计时器线程
        self._running = True
        self._timer_thread = threading.Thread(target=self._timer_loop, daemon=True)
        self._timer_thread.start()
        
        # 通知状态变化
        self._notify_callbacks(self.on_state_change, self.get_status())
    
    def pause(self) -> bool:
        """暂停计时"""
        with self._lock:
            if self.state not in [PomodoroState.WORKING, PomodoroState.SHORT_BREAK, PomodoroState.LONG_BREAK]:
                return False
            
            self.pause_time = datetime.now()
            self._running = False
            self.state = PomodoroState.PAUSED
            
            self._notify_callbacks(self.on_state_change, self.get_status())
            return True
    
    def resume(self) -> bool:
        """恢复计时"""
        with self._lock:
            if self.state != PomodoroState.PAUSED:
                return False
            
            # 计算暂停期间的时间差（不计入计时）
            if self.pause_time:
                pause_duration = (datetime.now() - self.pause_time).total_seconds()
                # 不调整剩余时间，只是继续
            
            # 确定之前的状态
            # 这里简化处理，恢复到工作状态
            # 实际应该记录暂停前的状态
            self.state = PomodoroState.WORKING  # 简化
            self.pause_time = None
            self._running = True
            
            self._timer_thread = threading.Thread(target=self._timer_loop, daemon=True)
            self._timer_thread.start()
            
            self._notify_callbacks(self.on_state_change, self.get_status())
            return True
    
    def stop(self, reason: str = "用户手动停止") -> bool:
        """停止计时"""
        with self._lock:
            if self.state == PomodoroState.IDLE:
                return False
            
            self._running = False
            
            # 更新数据库记录
            if self.db and self.current_session_id:
                try:
                    actual_duration = (datetime.now() - self.start_time).total_seconds() / 60 if self.start_time else 0
                    self.db.update_pomodoro_session(self.current_session_id, {
                        'actual_duration_minutes': actual_duration,
                        'is_completed': False,
                        'interrupted_reason': reason,
                        'focus_score_avg': self._calculate_avg_focus_score()
                    })
                except Exception as e:
                    print(f"更新番茄钟记录失败: {e}")
            
            # 通知中断回调
            self._notify_callbacks(self.on_session_interrupt, self.get_status(), reason)
            
            # 重置状态
            self.state = PomodoroState.IDLE
            self.current_session_id = None
            
            self._notify_callbacks(self.on_state_change, self.get_status())
            return True
    
    def skip(self) -> bool:
        """跳过当前时段"""
        return self.stop(reason="用户跳过当前时段")
    
    def _timer_loop(self):
        """计时循环"""
        while self._running and self.remaining_seconds > 0:
            time.sleep(1)
            
            with self._lock:
                if not self._running:
                    break
                
                self.remaining_seconds -= 1
                
                # 每秒通知更新
                self._notify_callbacks(self.on_timer_update, self.get_status())
                
                # 检查是否完成
                if self.remaining_seconds <= 0:
                    self._complete_session()
                    break
    
    def _complete_session(self):
        """完成当前会话（内部方法，需在锁内调用）"""
        self._running = False
        
        # 更新数据库
        if self.db and self.current_session_id:
            try:
                actual_duration = (datetime.now() - self.start_time).total_seconds() / 60 if self.start_time else 0
                self.db.update_pomodoro_session(self.current_session_id, {
                    'actual_duration_minutes': actual_duration,
                    'is_completed': True,
                    'focus_score_avg': self._calculate_avg_focus_score()
                })
            except Exception as e:
                print(f"更新番茄钟记录失败: {e}")
        
        # 更新统计
        if self.state == PomodoroState.WORKING:
            self.completed_cycles += 1
            self.today_completed += 1
        
        # 保存之前的状态
        previous_state = self.state
        
        # 准备下一个状态
        if self.state == PomodoroState.WORKING:
            # 工作完成，进入休息
            if self.completed_cycles % self.cycles_before_long_break == 0:
                next_state = PomodoroState.LONG_BREAK
                next_duration = self.long_break_duration
            else:
                next_state = PomodoroState.SHORT_BREAK
                next_duration = self.short_break_duration
        else:
            # 休息完成，回到空闲状态等待用户开始
            self.state = PomodoroState.IDLE
            next_state = None
            next_duration = 0
        
        # 通知完成回调
        session_info = {
            'previous_state': previous_state.value,
            'next_state': next_state.value if next_state else None,
            'completed_cycles': self.completed_cycles,
            'today_completed': self.today_completed,
            'focus_score_avg': self._calculate_avg_focus_score()
        }
        self._notify_callbacks(self.on_session_complete, session_info)
        
        # 通知状态变化
        self._notify_callbacks(self.on_state_change, self.get_status())
    
    def _calculate_avg_focus_score(self) -> Optional[int]:
        """计算平均专注度分数"""
        if not self.session_focus_scores:
            return None
        return int(sum(self.session_focus_scores) / len(self.session_focus_scores))
    
    def update_activity_data(self, activity_summary: Dict):
        """更新活动数据（与活动监测联动）"""
        with self._lock:
            # 记录专注度分数
            focus_score = activity_summary.get('focus_score')
            if focus_score is not None:
                self.session_focus_scores.append(focus_score)
            
            # 检查不活动状态
            is_active = activity_summary.get('is_active', True)
            inactivity_seconds = activity_summary.get('inactivity_seconds', 0)
            
            if not is_active and inactivity_seconds > HEALTH_CONFIG['inactivity_threshold_seconds']:
                # 用户长时间不活动
                if not self._inactivity_warning_issued:
                    self._inactivity_warning_issued = True
                    # 可以在这里发出警告或暂停计时
                    # 目前只是记录，不自动暂停
    
    def get_status(self) -> Dict:
        """获取当前状态"""
        with self._lock:
            # 计算已用时间
            if self.start_time and self.state != PomodoroState.IDLE:
                if self.pause_time:
                    elapsed_seconds = (self.pause_time - self.start_time).total_seconds()
                else:
                    elapsed_seconds = (datetime.now() - self.start_time).total_seconds()
            else:
                elapsed_seconds = 0
            
            # 计算进度百分比
            if self.total_seconds > 0:
                progress = ((self.total_seconds - self.remaining_seconds) / self.total_seconds) * 100
            else:
                progress = 0
            
            # 格式化时间显示
            def format_seconds(secs: int) -> str:
                minutes = secs // 60
                seconds = secs % 60
                return f"{minutes:02d}:{seconds:02d}"
            
            return {
                'state': self.state.value,
                'state_text': self._get_state_text(),
                'remaining_seconds': self.remaining_seconds,
                'remaining_time': format_seconds(self.remaining_seconds),
                'total_seconds': self.total_seconds,
                'elapsed_seconds': int(elapsed_seconds),
                'elapsed_time': format_seconds(int(elapsed_seconds)),
                'progress': round(progress, 1),
                'completed_cycles': self.completed_cycles,
                'today_completed': self.today_completed,
                'next_cycle_is_long_break': (self.completed_cycles + 1) % self.cycles_before_long_break == 0,
                'focus_score_avg': self._calculate_avg_focus_score()
            }
    
    def _get_state_text(self) -> str:
        """获取状态文本"""
        state_texts = {
            PomodoroState.IDLE: '空闲',
            PomodoroState.WORKING: '专注工作',
            PomodoroState.SHORT_BREAK: '短休息',
            PomodoroState.LONG_BREAK: '长休息',
            PomodoroState.PAUSED: '已暂停'
        }
        return state_texts.get(self.state, '未知')
    
    def reset_daily_stats(self):
        """重置每日统计"""
        with self._lock:
            self.today_completed = 0
    
    def set_custom_duration(self, work_minutes: int = None, 
                            short_break_minutes: int = None,
                            long_break_minutes: int = None):
        """设置自定义时长"""
        with self._lock:
            if work_minutes and work_minutes > 0:
                self.work_duration = work_minutes * 60
            if short_break_minutes and short_break_minutes > 0:
                self.short_break_duration = short_break_minutes * 60
            if long_break_minutes and long_break_minutes > 0:
                self.long_break_duration = long_break_minutes * 60


# 测试代码
if __name__ == "__main__":
    print("番茄钟计时器测试")
    print("-" * 60)
    
    # 创建计时器
    timer = PomodoroTimer()
    
    # 注册回调
    def on_state_change(status):
        print(f"\n[状态变化] {status['state_text']}")
        print(f"  剩余时间: {status['remaining_time']}")
        print(f"  进度: {status['progress']}%")
        print(f"  已完成周期: {status['completed_cycles']}")
    
    def on_timer_update(status):
        # 每30秒打印一次
        if status['remaining_seconds'] % 30 == 0 and status['remaining_seconds'] > 0:
            print(f"  [计时] {status['remaining_time']} 剩余")
    
    def on_session_complete(info):
        print(f"\n[会话完成] 上一个: {info['previous_state']}")
        print(f"  下一个: {info['next_state']}")
        print(f"  今日完成: {info['today_completed']} 个周期")
        if info['focus_score_avg']:
            print(f"  平均专注度: {info['focus_score_avg']}")
    
    def on_session_interrupt(status, reason):
        print(f"\n[会话中断] 原因: {reason}")
        print(f"  当前状态: {status['state_text']}")
    
    timer.register_callback('state_change', on_state_change)
    timer.register_callback('timer_update', on_timer_update)
    timer.register_callback('session_complete', on_session_complete)
    timer.register_callback('session_interrupt', on_session_interrupt)
    
    # 测试缩短时长以便快速测试
    timer.set_custom_duration(work_minutes=1, short_break_minutes=1)
    
    print("\n1. 测试开始工作时段...")
    timer.start_work()
    
    # 运行3秒
    time.sleep(3)
    
    print("\n2. 测试暂停...")
    timer.pause()
    time.sleep(2)
    
    print("\n3. 测试恢复...")
    timer.resume()
    
    # 等待会话完成（设置的是1分钟，这里只等待5秒然后停止）
    time.sleep(5)
    
    print("\n4. 测试停止...")
    timer.stop("测试结束")
    
    print("\n测试完成!")
