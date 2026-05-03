# 智能工作环境调节与健康助手 - 数据库模块
# 使用SQLite存储历史数据

import sqlite3
import os
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from contextlib import contextmanager

from config import DATA_CONFIG


class DatabaseManager:
    """数据库管理器 - 线程安全的SQLite操作"""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, db_path: Optional[str] = None):
        if self._initialized:
            return
        
        self._initialized = True
        self._local = threading.local()
        self.db_path = db_path or os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            DATA_CONFIG['database_name']
        )
        self._create_tables()
        self._cleanup_old_data()
    
    def _get_connection(self) -> sqlite3.Connection:
        """获取当前线程的数据库连接"""
        if not hasattr(self._local, 'connection'):
            self._local.connection = sqlite3.connect(
                self.db_path,
                check_same_thread=False,
                isolation_level=None
            )
            self._local.connection.row_factory = sqlite3.Row
        return self._local.connection
    
    @contextmanager
    def get_cursor(self):
        """获取数据库游标的上下文管理器"""
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            yield cursor
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
    
    def _create_tables(self):
        """创建数据库表"""
        with self.get_cursor() as cursor:
            # 环境数据表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS environment_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    temperature REAL NOT NULL,
                    humidity REAL NOT NULL,
                    light REAL NOT NULL,
                    air_quality REAL NOT NULL,
                    quality_score INTEGER,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建环境数据索引
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_environment_timestamp 
                ON environment_data(timestamp)
            ''')
            
            # 活动数据表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS activity_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    key_presses INTEGER NOT NULL DEFAULT 0,
                    mouse_clicks INTEGER NOT NULL DEFAULT 0,
                    mouse_move_pixels REAL NOT NULL DEFAULT 0,
                    scroll_count INTEGER NOT NULL DEFAULT 0,
                    continuous_work_minutes REAL NOT NULL DEFAULT 0,
                    total_work_minutes REAL NOT NULL DEFAULT 0,
                    focus_score INTEGER NOT NULL DEFAULT 0,
                    activity_intensity REAL NOT NULL DEFAULT 0,
                    is_active BOOLEAN NOT NULL DEFAULT 1,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建活动数据索引
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_activity_timestamp 
                ON activity_data(timestamp)
            ''')
            
            # 应用使用数据表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS app_usage (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    process_name TEXT NOT NULL,
                    window_title TEXT,
                    duration_seconds REAL NOT NULL DEFAULT 0,
                    focus_score INTEGER,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建应用使用索引
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_app_usage_timestamp 
                ON app_usage(timestamp)
            ''')
            
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_app_usage_process 
                ON app_usage(process_name)
            ''')
            
            # 提醒记录表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    reminder_type TEXT NOT NULL,
                    message TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    is_dismissed BOOLEAN NOT NULL DEFAULT 0,
                    dismissed_at DATETIME,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建提醒记录索引
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_reminders_timestamp 
                ON reminders(timestamp)
            ''')
            
            # 番茄钟记录表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS pomodoro_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    session_type TEXT NOT NULL,
                    duration_minutes INTEGER NOT NULL,
                    actual_duration_minutes REAL,
                    is_completed BOOLEAN NOT NULL DEFAULT 0,
                    interrupted_reason TEXT,
                    focus_score_avg INTEGER,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # 创建番茄钟索引
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_pomodoro_timestamp 
                ON pomodoro_sessions(timestamp)
            ''')
            
            print(f"数据库初始化完成: {self.db_path}")
    
    def _cleanup_old_data(self):
        """清理过期数据"""
        max_days = DATA_CONFIG['max_days_to_keep']
        cutoff_date = datetime.now() - timedelta(days=max_days)
        cutoff_str = cutoff_date.strftime('%Y-%m-%d %H:%M:%S')
        
        with self.get_cursor() as cursor:
            # 删除过期的环境数据
            cursor.execute(
                'DELETE FROM environment_data WHERE timestamp < ?',
                (cutoff_str,)
            )
            
            # 删除过期的活动数据
            cursor.execute(
                'DELETE FROM activity_data WHERE timestamp < ?',
                (cutoff_str,)
            )
            
            # 删除过期的应用使用数据
            cursor.execute(
                'DELETE FROM app_usage WHERE timestamp < ?',
                (cutoff_str,)
            )
            
            # 删除过期的提醒记录
            cursor.execute(
                'DELETE FROM reminders WHERE timestamp < ?',
                (cutoff_str,)
            )
            
            # 删除过期的番茄钟记录
            cursor.execute(
                'DELETE FROM pomodoro_sessions WHERE timestamp < ?',
                (cutoff_str,)
            )
    
    # ==================== 环境数据操作 ====================
    
    def insert_environment_data(self, data: Dict) -> int:
        """插入环境数据"""
        timestamp = data.get('timestamp', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        
        with self.get_cursor() as cursor:
            cursor.execute('''
                INSERT INTO environment_data 
                (timestamp, temperature, humidity, light, air_quality, quality_score)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                timestamp,
                data.get('temperature', 0),
                data.get('humidity', 0),
                data.get('light', 0),
                data.get('air_quality', 0),
                data.get('quality_score', 50)
            ))
            return cursor.lastrowid
    
    def get_environment_data(self, 
                             start_time: Optional[datetime] = None,
                             end_time: Optional[datetime] = None,
                             limit: int = 1000) -> List[Dict]:
        """获取环境数据"""
        query = 'SELECT * FROM environment_data WHERE 1=1'
        params = []
        
        if start_time:
            query += ' AND timestamp >= ?'
            params.append(start_time.strftime('%Y-%m-%d %H:%M:%S'))
        
        if end_time:
            query += ' AND timestamp <= ?'
            params.append(end_time.strftime('%Y-%m-%d %H:%M:%S'))
        
        query += ' ORDER BY timestamp DESC LIMIT ?'
        params.append(limit)
        
        with self.get_cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_daily_environment_summary(self, date: Optional[datetime] = None) -> Dict:
        """获取每日环境数据摘要"""
        if date is None:
            date = datetime.now()
        
        start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = date.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        with self.get_cursor() as cursor:
            cursor.execute('''
                SELECT 
                    COUNT(*) as record_count,
                    AVG(temperature) as avg_temperature,
                    MIN(temperature) as min_temperature,
                    MAX(temperature) as max_temperature,
                    AVG(humidity) as avg_humidity,
                    MIN(humidity) as min_humidity,
                    MAX(humidity) as max_humidity,
                    AVG(light) as avg_light,
                    AVG(air_quality) as avg_air_quality,
                    AVG(quality_score) as avg_quality_score
                FROM environment_data
                WHERE timestamp BETWEEN ? AND ?
            ''', (
                start_of_day.strftime('%Y-%m-%d %H:%M:%S'),
                end_of_day.strftime('%Y-%m-%d %H:%M:%S')
            ))
            
            row = cursor.fetchone()
            return dict(row) if row else {}
    
    # ==================== 活动数据操作 ====================
    
    def insert_activity_data(self, data: Dict) -> int:
        """插入活动数据"""
        timestamp = data.get('timestamp', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        
        with self.get_cursor() as cursor:
            cursor.execute('''
                INSERT INTO activity_data 
                (timestamp, key_presses, mouse_clicks, mouse_move_pixels, 
                 scroll_count, continuous_work_minutes, total_work_minutes,
                 focus_score, activity_intensity, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                timestamp,
                data.get('key_presses', 0),
                data.get('mouse_clicks', 0),
                data.get('mouse_move_pixels', 0),
                data.get('scroll_count', 0),
                data.get('continuous_work_minutes', 0),
                data.get('total_work_minutes', 0),
                data.get('focus_score', 0),
                data.get('activity_intensity', 0),
                data.get('is_active', True)
            ))
            return cursor.lastrowid
    
    def get_activity_data(self,
                          start_time: Optional[datetime] = None,
                          end_time: Optional[datetime] = None,
                          limit: int = 1000) -> List[Dict]:
        """获取活动数据"""
        query = 'SELECT * FROM activity_data WHERE 1=1'
        params = []
        
        if start_time:
            query += ' AND timestamp >= ?'
            params.append(start_time.strftime('%Y-%m-%d %H:%M:%S'))
        
        if end_time:
            query += ' AND timestamp <= ?'
            params.append(end_time.strftime('%Y-%m-%d %H:%M:%S'))
        
        query += ' ORDER BY timestamp DESC LIMIT ?'
        params.append(limit)
        
        with self.get_cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_daily_activity_summary(self, date: Optional[datetime] = None) -> Dict:
        """获取每日活动数据摘要"""
        if date is None:
            date = datetime.now()
        
        start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = date.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        with self.get_cursor() as cursor:
            cursor.execute('''
                SELECT 
                    COUNT(*) as record_count,
                    SUM(key_presses) as total_key_presses,
                    SUM(mouse_clicks) as total_mouse_clicks,
                    SUM(mouse_move_pixels) as total_mouse_move,
                    SUM(scroll_count) as total_scrolls,
                    AVG(focus_score) as avg_focus_score,
                    MAX(total_work_minutes) as max_total_work,
                    AVG(activity_intensity) as avg_activity_intensity
                FROM activity_data
                WHERE timestamp BETWEEN ? AND ?
            ''', (
                start_of_day.strftime('%Y-%m-%d %H:%M:%S'),
                end_of_day.strftime('%Y-%m-%d %H:%M:%S')
            ))
            
            row = cursor.fetchone()
            return dict(row) if row else {}
    
    # ==================== 应用使用数据操作 ====================
    
    def insert_app_usage(self, data: Dict) -> int:
        """插入应用使用数据"""
        timestamp = data.get('timestamp', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        
        with self.get_cursor() as cursor:
            cursor.execute('''
                INSERT INTO app_usage 
                (timestamp, process_name, window_title, duration_seconds, focus_score)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                timestamp,
                data.get('process_name', ''),
                data.get('window_title', ''),
                data.get('duration_seconds', 0),
                data.get('focus_score', 0)
            ))
            return cursor.lastrowid
    
    def get_app_usage_summary(self,
                               start_time: Optional[datetime] = None,
                               end_time: Optional[datetime] = None) -> List[Dict]:
        """获取应用使用统计"""
        if start_time is None:
            start_time = datetime.now().replace(hour=0, minute=0, second=0)
        
        if end_time is None:
            end_time = datetime.now()
        
        with self.get_cursor() as cursor:
            cursor.execute('''
                SELECT 
                    process_name,
                    COUNT(*) as usage_count,
                    SUM(duration_seconds) as total_duration_seconds,
                    AVG(focus_score) as avg_focus_score
                FROM app_usage
                WHERE timestamp BETWEEN ? AND ?
                GROUP BY process_name
                ORDER BY total_duration_seconds DESC
            ''', (
                start_time.strftime('%Y-%m-%d %H:%M:%S'),
                end_time.strftime('%Y-%m-%d %H:%M:%S')
            ))
            
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    # ==================== 提醒记录操作 ====================
    
    def insert_reminder(self, data: Dict) -> int:
        """插入提醒记录"""
        timestamp = data.get('timestamp', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        
        with self.get_cursor() as cursor:
            cursor.execute('''
                INSERT INTO reminders 
                (timestamp, reminder_type, message, severity)
                VALUES (?, ?, ?, ?)
            ''', (
                timestamp,
                data.get('reminder_type', ''),
                data.get('message', ''),
                data.get('severity', 'warning')
            ))
            return cursor.lastrowid
    
    def get_reminders(self,
                      start_time: Optional[datetime] = None,
                      end_time: Optional[datetime] = None,
                      reminder_type: Optional[str] = None,
                      limit: int = 100) -> List[Dict]:
        """获取提醒记录"""
        query = 'SELECT * FROM reminders WHERE 1=1'
        params = []
        
        if start_time:
            query += ' AND timestamp >= ?'
            params.append(start_time.strftime('%Y-%m-%d %H:%M:%S'))
        
        if end_time:
            query += ' AND timestamp <= ?'
            params.append(end_time.strftime('%Y-%m-%d %H:%M:%S'))
        
        if reminder_type:
            query += ' AND reminder_type = ?'
            params.append(reminder_type)
        
        query += ' ORDER BY timestamp DESC LIMIT ?'
        params.append(limit)
        
        with self.get_cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    # ==================== 番茄钟记录操作 ====================
    
    def insert_pomodoro_session(self, data: Dict) -> int:
        """插入番茄钟记录"""
        timestamp = data.get('timestamp', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        
        with self.get_cursor() as cursor:
            cursor.execute('''
                INSERT INTO pomodoro_sessions 
                (timestamp, session_type, duration_minutes, actual_duration_minutes,
                 is_completed, interrupted_reason, focus_score_avg)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                timestamp,
                data.get('session_type', 'work'),
                data.get('duration_minutes', 25),
                data.get('actual_duration_minutes', None),
                data.get('is_completed', False),
                data.get('interrupted_reason', None),
                data.get('focus_score_avg', None)
            ))
            return cursor.lastrowid
    
    def update_pomodoro_session(self, session_id: int, updates: Dict) -> bool:
        """更新番茄钟记录"""
        if not updates:
            return False
        
        set_clauses = []
        params = []
        
        for key, value in updates.items():
            set_clauses.append(f'{key} = ?')
            params.append(value)
        
        params.append(session_id)
        
        with self.get_cursor() as cursor:
            cursor.execute(
                f'UPDATE pomodoro_sessions SET {", ".join(set_clauses)} WHERE id = ?',
                params
            )
            return cursor.rowcount > 0
    
    def get_pomodoro_sessions(self,
                               start_time: Optional[datetime] = None,
                               end_time: Optional[datetime] = None,
                               session_type: Optional[str] = None,
                               limit: int = 100) -> List[Dict]:
        """获取番茄钟记录"""
        query = 'SELECT * FROM pomodoro_sessions WHERE 1=1'
        params = []
        
        if start_time:
            query += ' AND timestamp >= ?'
            params.append(start_time.strftime('%Y-%m-%d %H:%M:%S'))
        
        if end_time:
            query += ' AND timestamp <= ?'
            params.append(end_time.strftime('%Y-%m-%d %H:%M:%S'))
        
        if session_type:
            query += ' AND session_type = ?'
            params.append(session_type)
        
        query += ' ORDER BY timestamp DESC LIMIT ?'
        params.append(limit)
        
        with self.get_cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_daily_pomodoro_summary(self, date: Optional[datetime] = None) -> Dict:
        """获取每日番茄钟统计"""
        if date is None:
            date = datetime.now()
        
        start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = date.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        with self.get_cursor() as cursor:
            cursor.execute('''
                SELECT 
                    COUNT(*) as total_sessions,
                    SUM(CASE WHEN session_type = 'work' THEN 1 ELSE 0 END) as work_sessions,
                    SUM(CASE WHEN session_type = 'short_break' THEN 1 ELSE 0 END) as short_break_sessions,
                    SUM(CASE WHEN session_type = 'long_break' THEN 1 ELSE 0 END) as long_break_sessions,
                    SUM(CASE WHEN is_completed = 1 THEN 1 ELSE 0 END) as completed_sessions,
                    AVG(focus_score_avg) as avg_focus_score
                FROM pomodoro_sessions
                WHERE timestamp BETWEEN ? AND ?
            ''', (
                start_of_day.strftime('%Y-%m-%d %H:%M:%S'),
                end_of_day.strftime('%Y-%m-%d %H:%M:%S')
            ))
            
            row = cursor.fetchone()
            return dict(row) if row else {}
    
    # ==================== 综合统计 ====================
    
    def get_weekly_summary(self, end_date: Optional[datetime] = None) -> Dict:
        """获取每周统计摘要"""
        if end_date is None:
            end_date = datetime.now()
        
        start_date = end_date - timedelta(days=7)
        
        daily_summaries = []
        for i in range(7):
            date = start_date + timedelta(days=i)
            env_summary = self.get_daily_environment_summary(date)
            activity_summary = self.get_daily_activity_summary(date)
            pomodoro_summary = self.get_daily_pomodoro_summary(date)
            
            daily_summaries.append({
                'date': date.strftime('%Y-%m-%d'),
                'environment': env_summary,
                'activity': activity_summary,
                'pomodoro': pomodoro_summary
            })
        
        return {
            'start_date': start_date.strftime('%Y-%m-%d'),
            'end_date': end_date.strftime('%Y-%m-%d'),
            'daily_summaries': daily_summaries
        }
    
    def close(self):
        """关闭数据库连接"""
        if hasattr(self._local, 'connection'):
            self._local.connection.close()
            delattr(self._local, 'connection')


# 测试代码
if __name__ == "__main__":
    print("数据库模块测试")
    print("-" * 60)
    
    # 创建数据库管理器
    db = DatabaseManager(':memory:')  # 使用内存数据库测试
    
    # 测试插入环境数据
    print("\n1. 测试插入环境数据...")
    env_data = {
        'temperature': 23.5,
        'humidity': 55.0,
        'light': 400.0,
        'air_quality': 35.0,
        'quality_score': 85
    }
    env_id = db.insert_environment_data(env_data)
    print(f"   插入成功，ID: {env_id}")
    
    # 测试插入活动数据
    print("\n2. 测试插入活动数据...")
    activity_data = {
        'key_presses': 150,
        'mouse_clicks': 30,
        'mouse_move_pixels': 5000,
        'scroll_count': 20,
        'continuous_work_minutes': 30.5,
        'total_work_minutes': 120.0,
        'focus_score': 75,
        'activity_intensity': 0.65,
        'is_active': True
    }
    activity_id = db.insert_activity_data(activity_data)
    print(f"   插入成功，ID: {activity_id}")
    
    # 测试插入应用使用数据
    print("\n3. 测试插入应用使用数据...")
    app_data = {
        'process_name': 'chrome.exe',
        'window_title': 'Google Chrome',
        'duration_seconds': 600,
        'focus_score': 80
    }
    app_id = db.insert_app_usage(app_data)
    print(f"   插入成功，ID: {app_id}")
    
    # 测试查询
    print("\n4. 测试查询数据...")
    env_records = db.get_environment_data(limit=10)
    print(f"   环境数据记录数: {len(env_records)}")
    
    activity_records = db.get_activity_data(limit=10)
    print(f"   活动数据记录数: {len(activity_records)}")
    
    # 测试每日摘要
    print("\n5. 测试每日摘要...")
    env_summary = db.get_daily_environment_summary()
    print(f"   环境摘要: {env_summary}")
    
    activity_summary = db.get_daily_activity_summary()
    print(f"   活动摘要: {activity_summary}")
    
    print("\n测试完成!")
