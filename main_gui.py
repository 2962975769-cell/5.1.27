# 智能工作环境调节与健康助手 - 主界面模块
# Tkinter图形界面 + 多线程后台轮询

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import time
import os
from datetime import datetime
from typing import Dict, Optional, List
from queue import Queue

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

from config import UI_CONFIG, ENVIRONMENT_CONFIG, HEALTH_CONFIG
from environment_sensor import EnvironmentMonitor
from activity_monitor import ActivityMonitor
from database import DatabaseManager
from alert_engine import AlertEngine
from pomodoro import PomodoroTimer, PomodoroState
from report_generator import ReportGenerator


class AlertPopup(tk.Toplevel):
    """提醒弹窗"""
    
    def __init__(self, parent, alert_data: Dict, on_dismiss=None):
        super().__init__(parent)
        
        self.alert_data = alert_data
        self.on_dismiss = on_dismiss
        
        # 窗口配置
        self.title(alert_data.get('title', '提醒'))
        self.geometry('400x250')
        self.resizable(False, False)
        
        # 设置窗口在最前面
        self.attributes('-topmost', True)
        
        # 居中显示
        self.center_window()
        
        # 创建界面
        self._create_widgets()
        
        # 绑定关闭事件
        self.protocol("WM_DELETE_WINDOW", self._dismiss)
    
    def center_window(self):
        """居中显示窗口"""
        self.update_idletasks()
        width = self.winfo_width()
        height = self.winfo_height()
        x = (self.winfo_screenwidth() // 2) - (width // 2)
        y = (self.winfo_screenheight() // 2) - (height // 2)
        self.geometry(f'{width}x{height}+{x}+{y}')
    
    def _create_widgets(self):
        """创建界面组件"""
        # 颜色映射
        severity_colors = {
            'danger': '#F44336',
            'warning': '#FF9800',
            'info': '#2196F3',
            'normal': '#4CAF50'
        }
        
        severity_texts = {
            'danger': '危险',
            'warning': '警告',
            'info': '信息',
            'normal': '正常'
        }
        
        severity = self.alert_data.get('severity', 'warning')
        color = severity_colors.get(severity, '#FF9800')
        severity_text = severity_texts.get(severity, '警告')
        
        # 主框架
        main_frame = ttk.Frame(self, padding='20')
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题栏（带严重性标识）
        title_frame = ttk.Frame(main_frame)
        title_frame.pack(fill=tk.X, pady=(0, 10))
        
        severity_label = tk.Label(
            title_frame,
            text=f"[{severity_text}]",
            font=('Arial', 10, 'bold'),
            fg=color
        )
        severity_label.pack(side=tk.LEFT)
        
        title_label = tk.Label(
            title_frame,
            text=self.alert_data.get('title', '提醒'),
            font=('Arial', 14, 'bold')
        )
        title_label.pack(side=tk.LEFT, padx=(10, 0))
        
        # 分隔线
        separator = ttk.Separator(main_frame, orient='horizontal')
        separator.pack(fill=tk.X, pady=5)
        
        # 消息内容
        message_text = self.alert_data.get('message', '')
        message_label = tk.Label(
            main_frame,
            text=message_text,
            font=('Arial', 11),
            wraplength=340,
            justify=tk.LEFT
        )
        message_label.pack(fill=tk.X, pady=10)
        
        # 建议列表
        suggestions = self.alert_data.get('suggestions', [])
        if suggestions:
            suggestions_frame = ttk.LabelFrame(main_frame, text='建议', padding='10')
            suggestions_frame.pack(fill=tk.BOTH, expand=True, pady=5)
            
            for i, suggestion in enumerate(suggestions[:4]):
                sug_label = tk.Label(
                    suggestions_frame,
                    text=f"• {suggestion}",
                    font=('Arial', 9),
                    wraplength=320,
                    justify=tk.LEFT
                )
                sug_label.pack(anchor=tk.W, pady=2)
        
        # 按钮区域
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=(15, 0))
        
        dismiss_btn = ttk.Button(
            button_frame,
            text='我知道了',
            command=self._dismiss,
            width=15
        )
        dismiss_btn.pack(side=tk.RIGHT)
    
    def _dismiss(self):
        """关闭提醒"""
        if self.on_dismiss:
            try:
                self.on_dismiss(self.alert_data.get('type', ''))
            except Exception:
                pass
        self.destroy()


class ReportViewer(tk.Toplevel):
    """报表查看器"""
    
    def __init__(self, parent, report_generator: ReportGenerator, report_type: str = 'daily_environment'):
        super().__init__(parent)
        
        self.report_generator = report_generator
        self.report_type = report_type
        self.current_image = None
        self.current_image_path = None
        
        # 窗口配置
        self.title('报表查看器')
        self.geometry('1200x800')
        self.minsize(800, 600)
        
        # 创建界面
        self._create_widgets()
        
        # 加载报表
        self._load_report()
    
    def _create_widgets(self):
        """创建界面组件"""
        # 工具栏
        toolbar = ttk.Frame(self, padding='10')
        toolbar.pack(fill=tk.X)
        
        ttk.Label(toolbar, text='报表类型:').pack(side=tk.LEFT, padx=(0, 5))
        
        self.report_type_var = tk.StringVar(value=self.report_type)
        report_types = [
            ('每日环境趋势', 'daily_environment'),
            ('每日活动与专注度', 'daily_activity'),
            ('每周汇总', 'weekly_summary')
        ]
        
        for text, value in report_types:
            ttk.Radiobutton(
                toolbar,
                text=text,
                value=value,
                variable=self.report_type_var,
                command=self._load_report
            ).pack(side=tk.LEFT, padx=10)
        
        # 刷新按钮
        ttk.Button(
            toolbar,
            text='刷新',
            command=self._load_report
        ).pack(side=tk.RIGHT, padx=5)
        
        # 分隔线
        ttk.Separator(self, orient='horizontal').pack(fill=tk.X)
        
        # 报表显示区域（带滚动条）
        self.canvas_frame = ttk.Frame(self)
        self.canvas_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 创建画布和滚动条
        self.canvas = tk.Canvas(self.canvas_frame, bg='white')
        scrollbar_y = ttk.Scrollbar(self.canvas_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        scrollbar_x = ttk.Scrollbar(self.canvas_frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        
        self.canvas.configure(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)
        
        scrollbar_y.pack(side=tk.RIGHT, fill=tk.Y)
        scrollbar_x.pack(side=tk.BOTTOM, fill=tk.X)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # 图片显示标签
        self.image_label = ttk.Label(self.canvas)
        self.canvas.create_window((0, 0), window=self.image_label, anchor=tk.NW)
        
        # 绑定鼠标滚轮
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)
    
    def _on_mousewheel(self, event):
        """鼠标滚轮滚动"""
        self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")
    
    def _load_report(self):
        """加载报表"""
        report_type = self.report_type_var.get()
        
        # 生成报表
        if report_type == 'daily_environment':
            _, image_path = self.report_generator.generate_daily_environment_report()
        elif report_type == 'daily_activity':
            _, image_path = self.report_generator.generate_daily_activity_report()
        else:  # weekly_summary
            _, image_path = self.report_generator.generate_weekly_summary_report()
        
        if not image_path or not os.path.exists(image_path):
            self.image_label.configure(text='暂无数据或报表生成失败')
            return
        
        # 清理旧图片
        if self.current_image_path and os.path.exists(self.current_image_path):
            try:
                os.remove(self.current_image_path)
            except Exception:
                pass
        
        self.current_image_path = image_path
        
        # 加载并显示图片
        if PIL_AVAILABLE:
            try:
                image = Image.open(image_path)
                
                # 调整大小以适应窗口
                self.update_idletasks()
                canvas_width = self.canvas.winfo_width()
                
                if canvas_width > 100:
                    # 计算缩放比例
                    ratio = min(canvas_width / image.width, 1.0)
                    new_width = int(image.width * ratio)
                    new_height = int(image.height * ratio)
                    image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
                
                self.current_image = ImageTk.PhotoImage(image)
                self.image_label.configure(image=self.current_image, text='')
                
                # 更新画布滚动区域
                self.canvas.update_idletasks()
                self.canvas.configure(scrollregion=self.canvas.bbox('all'))
                
            except Exception as e:
                self.image_label.configure(text=f'图片加载失败: {e}')
        else:
            self.image_label.configure(text='请安装PIL库以查看报表图片\npip install Pillow')


class HealthAssistantApp:
    """智能工作环境调节与健康助手主应用"""
    
    def __init__(self, root: tk.Tk):
        self.root = root
        
        # 初始化核心组件
        self.db = DatabaseManager()
        self.env_monitor = EnvironmentMonitor(use_simulation=True)
        self.activity_monitor = ActivityMonitor()
        self.alert_engine = AlertEngine(self.db)
        self.pomodoro = PomodoroTimer(self.db)
        self.report_generator = ReportGenerator(self.db)
        
        # 消息队列（用于线程间通信）
        self.message_queue = Queue()
        
        # 多线程锁保护共享变量
        self._data_lock = threading.Lock()
        self._state_lock = threading.Lock()
        
        # 状态数据（受锁保护）
        self._current_env_data = {}
        self._current_activity_data = {}
        self._current_risk_level = {'level': 'low', 'score': 0}
        self._current_recommendations = []
        
        # 后台线程控制
        self._running = True
        self._polling_thread = None
        
        # 活跃的提醒弹窗
        self._active_popups = {}
        
        # 设置界面
        self._setup_ui()
        
        # 注册回调
        self._register_callbacks()
        
        # 启动后台轮询
        self._start_polling()
        
        # 开始处理消息队列
        self._process_queue()
        
        # 绑定关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
    
    @property
    def current_env_data(self):
        with self._data_lock:
            return dict(self._current_env_data)
    
    @current_env_data.setter
    def current_env_data(self, value):
        with self._data_lock:
            self._current_env_data = dict(value) if value else {}
    
    @property
    def current_activity_data(self):
        with self._data_lock:
            return dict(self._current_activity_data)
    
    @current_activity_data.setter
    def current_activity_data(self, value):
        with self._data_lock:
            self._current_activity_data = dict(value) if value else {}
    
    @property
    def current_risk_level(self):
        with self._data_lock:
            return dict(self._current_risk_level)
    
    @current_risk_level.setter
    def current_risk_level(self, value):
        with self._data_lock:
            self._current_risk_level = dict(value) if value else {'level': 'low', 'score': 0}
    
    @property
    def current_recommendations(self):
        with self._data_lock:
            return list(self._current_recommendations)
    
    @current_recommendations.setter
    def current_recommendations(self, value):
        with self._data_lock:
            self._current_recommendations = list(value) if value else []
    
    @property
    def running(self):
        with self._state_lock:
            return self._running
    
    @running.setter
    def running(self, value):
        with self._state_lock:
            self._running = value
    
    def _setup_ui(self):
        """设置用户界面"""
        # 主窗口配置
        self.root.title(UI_CONFIG['window_title'])
        self.root.geometry(UI_CONFIG['window_size'])
        self.root.minsize(900, 600)
        
        # 设置主题样式
        style = ttk.Style()
        style.theme_use('clam')
        
        # 自定义样式
        style.configure('Title.TLabel', font=('Arial', 16, 'bold'))
        style.configure('Subtitle.TLabel', font=('Arial', 12, 'bold'))
        style.configure('Value.TLabel', font=('Arial', 14, 'bold'))
        style.configure('Status.TLabel', font=('Arial', 11))
        style.configure('Card.TFrame', background='white')
        
        # 创建主布局
        self._create_main_layout()
    
    def _create_main_layout(self):
        """创建主布局"""
        # 顶部标题栏
        header_frame = ttk.Frame(self.root, padding='15')
        header_frame.pack(fill=tk.X)
        
        title_label = ttk.Label(
            header_frame,
            text='🛡️ 智能工作环境调节与健康助手',
            style='Title.TLabel'
        )
        title_label.pack(side=tk.LEFT)
        
        # 当前时间
        self.time_label = ttk.Label(
            header_frame,
            text='',
            font=('Arial', 12)
        )
        self.time_label.pack(side=tk.RIGHT)
        self._update_time()
        
        # 主内容区域（左右分栏）
        main_paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # 左侧面板（环境指标 + 健康状态）
        left_frame = ttk.Frame(main_paned)
        main_paned.add(left_frame, weight=1)
        
        # 右侧面板（番茄钟 + 建议 + 控制）
        right_frame = ttk.Frame(main_paned)
        main_paned.add(right_frame, weight=1)
        
        # ==================== 左侧面板内容 ====================
        
        # 1. 环境指标卡片
        env_frame = ttk.LabelFrame(left_frame, text='🌡️ 环境指标', padding='15')
        env_frame.pack(fill=tk.X, pady=5)
        
        # 环境指标网格
        env_grid = ttk.Frame(env_frame)
        env_grid.pack(fill=tk.BOTH, expand=True)
        
        # 温度
        self.temp_frame = self._create_sensor_card(env_grid, '温度', '°C', 0, 0)
        
        # 湿度
        self.humidity_frame = self._create_sensor_card(env_grid, '湿度', '%', 0, 1)
        
        # 光照
        self.light_frame = self._create_sensor_card(env_grid, '光照', 'lux', 1, 0)
        
        # 空气质量
        self.air_frame = self._create_sensor_card(env_grid, '空气质量', 'AQI', 1, 1)
        
        # 环境质量评分
        env_score_frame = ttk.Frame(env_frame)
        env_score_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Label(env_score_frame, text='环境质量评分:').pack(side=tk.LEFT)
        self.env_score_label = ttk.Label(
            env_score_frame,
            text='--',
            style='Value.TLabel'
        )
        self.env_score_label.pack(side=tk.LEFT, padx=10)
        
        self.env_score_bar = ttk.Progressbar(
            env_score_frame,
            length=200,
            mode='determinate'
        )
        self.env_score_bar.pack(side=tk.LEFT, padx=10)
        
        # 2. 健康风险等级卡片
        risk_frame = ttk.LabelFrame(left_frame, text='⚠️ 健康风险等级', padding='15')
        risk_frame.pack(fill=tk.X, pady=5)
        
        # 风险等级显示
        risk_display_frame = ttk.Frame(risk_frame)
        risk_display_frame.pack(fill=tk.X)
        
        self.risk_indicator = tk.Label(
            risk_display_frame,
            text='●',
            font=('Arial', 30),
            fg='#4CAF50'
        )
        self.risk_indicator.pack(side=tk.LEFT)
        
        risk_info_frame = ttk.Frame(risk_display_frame)
        risk_info_frame.pack(side=tk.LEFT, padx=15, fill=tk.Y)
        
        self.risk_level_label = ttk.Label(
            risk_info_frame,
            text='低风险',
            style='Subtitle.TLabel'
        )
        self.risk_level_label.pack(anchor=tk.W)
        
        self.risk_score_label = ttk.Label(
            risk_info_frame,
            text='风险评分: 0/100',
            style='Status.TLabel'
        )
        self.risk_score_label.pack(anchor=tk.W)
        
        # 风险因素
        risk_factors_frame = ttk.LabelFrame(risk_frame, text='风险因素', padding='10')
        risk_factors_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        
        self.risk_factors_text = scrolledtext.ScrolledText(
            risk_factors_frame,
            height=3,
            width=40,
            font=('Arial', 9),
            wrap=tk.WORD
        )
        self.risk_factors_text.pack(fill=tk.BOTH, expand=True)
        self.risk_factors_text.insert(tk.END, '暂无风险因素')
        self.risk_factors_text.config(state=tk.DISABLED)
        
        # 3. 活动统计卡片
        activity_frame = ttk.LabelFrame(left_frame, text='📊 活动统计', padding='15')
        activity_frame.pack(fill=tk.X, pady=5)
        
        activity_grid = ttk.Frame(activity_frame)
        activity_grid.pack(fill=tk.X)
        
        # 连续工作时间
        ttk.Label(activity_grid, text='连续工作:').grid(row=0, column=0, sticky=tk.W, padx=5)
        self.continuous_work_label = ttk.Label(
            activity_grid,
            text='0 分钟',
            style='Value.TLabel'
        )
        self.continuous_work_label.grid(row=0, column=1, sticky=tk.W, padx=5)
        
        # 今日工作时间
        ttk.Label(activity_grid, text='今日工作:').grid(row=0, column=2, sticky=tk.W, padx=5)
        self.today_work_label = ttk.Label(
            activity_grid,
            text='0 分钟',
            style='Value.TLabel'
        )
        self.today_work_label.grid(row=0, column=3, sticky=tk.W, padx=5)
        
        # 专注度分数
        ttk.Label(activity_grid, text='专注度:').grid(row=1, column=0, sticky=tk.W, padx=5, pady=(10, 0))
        self.focus_score_label = ttk.Label(
            activity_grid,
            text='--/100',
            style='Value.TLabel'
        )
        self.focus_score_label.grid(row=1, column=1, sticky=tk.W, padx=5, pady=(10, 0))
        
        # 活动状态
        ttk.Label(activity_grid, text='活动状态:').grid(row=1, column=2, sticky=tk.W, padx=5, pady=(10, 0))
        self.activity_status_label = ttk.Label(
            activity_grid,
            text='--',
            style='Value.TLabel'
        )
        self.activity_status_label.grid(row=1, column=3, sticky=tk.W, padx=5, pady=(10, 0))
        
        # 当前应用
        ttk.Label(activity_grid, text='当前应用:').grid(row=2, column=0, sticky=tk.W, padx=5, pady=(10, 0))
        self.current_app_label = ttk.Label(
            activity_grid,
            text='--',
            style='Status.TLabel'
        )
        self.current_app_label.grid(row=2, column=1, columnspan=3, sticky=tk.W, padx=5, pady=(10, 0))
        
        # ==================== 右侧面板内容 ====================
        
        # 1. 番茄钟卡片
        pomodoro_frame = ttk.LabelFrame(right_frame, text='⏱️ 番茄钟专注计时', padding='15')
        pomodoro_frame.pack(fill=tk.X, pady=5)
        
        # 计时器显示
        timer_display_frame = ttk.Frame(pomodoro_frame)
        timer_display_frame.pack(fill=tk.X)
        
        self.pomodoro_timer_label = ttk.Label(
            timer_display_frame,
            text='25:00',
            font=('Arial', 36, 'bold')
        )
        self.pomodoro_timer_label.pack()
        
        self.pomodoro_state_label = ttk.Label(
            timer_display_frame,
            text='空闲',
            style='Subtitle.TLabel'
        )
        self.pomodoro_state_label.pack(pady=5)
        
        # 进度条
        self.pomodoro_progress = ttk.Progressbar(
            pomodoro_frame,
            length=300,
            mode='determinate'
        )
        self.pomodoro_progress.pack(fill=tk.X, pady=10)
        
        # 统计信息
        pomodoro_stats_frame = ttk.Frame(pomodoro_frame)
        pomodoro_stats_frame.pack(fill=tk.X)
        
        ttk.Label(pomodoro_stats_frame, text='今日完成:').pack(side=tk.LEFT)
        self.pomodoro_completed_label = ttk.Label(
            pomodoro_stats_frame,
            text='0 个周期',
            style='Value.TLabel'
        )
        self.pomodoro_completed_label.pack(side=tk.LEFT, padx=10)
        
        ttk.Label(pomodoro_stats_frame, text='总计:').pack(side=tk.LEFT, padx=(20, 0))
        self.pomodoro_total_label = ttk.Label(
            pomodoro_stats_frame,
            text='0 个周期',
            style='Value.TLabel'
        )
        self.pomodoro_total_label.pack(side=tk.LEFT, padx=10)
        
        # 控制按钮
        pomodoro_buttons_frame = ttk.Frame(pomodoro_frame)
        pomodoro_buttons_frame.pack(fill=tk.X, pady=(15, 0))
        
        self.pomodoro_start_btn = ttk.Button(
            pomodoro_buttons_frame,
            text='开始专注',
            command=self._pomodoro_start_work
        )
        self.pomodoro_start_btn.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        
        self.pomodoro_pause_btn = ttk.Button(
            pomodoro_buttons_frame,
            text='暂停',
            command=self._pomodoro_pause,
            state=tk.DISABLED
        )
        self.pomodoro_pause_btn.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        
        self.pomodoro_skip_btn = ttk.Button(
            pomodoro_buttons_frame,
            text='跳过',
            command=self._pomodoro_skip,
            state=tk.DISABLED
        )
        self.pomodoro_skip_btn.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        
        # 2. 个性化建议卡片
        recommendations_frame = ttk.LabelFrame(right_frame, text='💡 个性化建议', padding='15')
        recommendations_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        self.recommendations_text = scrolledtext.ScrolledText(
            recommendations_frame,
            height=6,
            width=50,
            font=('Arial', 10),
            wrap=tk.WORD
        )
        self.recommendations_text.pack(fill=tk.BOTH, expand=True)
        self.recommendations_text.insert(tk.END, '正在分析数据，请稍候...')
        self.recommendations_text.config(state=tk.DISABLED)
        
        # 3. 功能按钮区
        buttons_frame = ttk.LabelFrame(right_frame, text='🔧 功能', padding='15')
        buttons_frame.pack(fill=tk.X, pady=5)
        
        buttons_grid = ttk.Frame(buttons_frame)
        buttons_grid.pack(fill=tk.X)
        
        # 报表按钮
        ttk.Button(
            buttons_grid,
            text='📊 查看报表',
            command=self._show_reports
        ).grid(row=0, column=0, padx=5, pady=5, sticky=tk.EW)
        
        # 喝水提醒测试
        ttk.Button(
            buttons_grid,
            text='💧 测试提醒',
            command=self._test_alert
        ).grid(row=0, column=1, padx=5, pady=5, sticky=tk.EW)
        
        # 重置统计
        ttk.Button(
            buttons_grid,
            text='🔄 重置统计',
            command=self._reset_stats
        ).grid(row=0, column=2, padx=5, pady=5, sticky=tk.EW)
        
        # 配置列权重
        for i in range(3):
            buttons_grid.columnconfigure(i, weight=1)
        
        # 状态栏
        status_frame = ttk.Frame(self.root, relief=tk.SUNKEN, padding='5')
        status_frame.pack(fill=tk.X, side=tk.BOTTOM)
        
        self.status_label = ttk.Label(
            status_frame,
            text='系统运行中...',
            style='Status.TLabel'
        )
        self.status_label.pack(side=tk.LEFT)
        
        self.db_status_label = ttk.Label(
            status_frame,
            text=f'数据库: {self.db.db_path}',
            style='Status.TLabel'
        )
        self.db_status_label.pack(side=tk.RIGHT)
    
    def _create_sensor_card(self, parent, name: str, unit: str, row: int, col: int) -> ttk.Frame:
        """创建传感器卡片"""
        frame = ttk.Frame(parent, padding='10')
        frame.grid(row=row, column=col, padx=5, pady=5, sticky=tk.NSEW)
        
        # 传感器名称
        name_label = ttk.Label(frame, text=name, style='Status.TLabel')
        name_label.pack()
        
        # 数值（带状态颜色）
        value_frame = ttk.Frame(frame)
        value_frame.pack()
        
        value_label = tk.Label(
            value_frame,
            text=f'-- {unit}',
            font=('Arial', 18, 'bold'),
            fg='#4CAF50'
        )
        value_label.pack()
        
        # 存储引用
        frame.value_label = value_label
        frame.unit = unit
        
        return frame
    
    def _register_callbacks(self):
        """注册回调函数"""
        # 环境监测回调
        self.env_monitor.register_callback(self._on_environment_update)
        
        # 活动监测回调
        self.activity_monitor.register_callback('activity_change', self._on_activity_change)
        self.activity_monitor.register_callback('inactivity', self._on_inactivity)
        self.activity_monitor.register_callback('app_change', self._on_app_change)
        
        # 提醒引擎回调
        self.alert_engine.register_callback('alert', self._on_alert)
        
        # 番茄钟回调
        self.pomodoro.register_callback('state_change', self._on_pomodoro_state_change)
        self.pomodoro.register_callback('timer_update', self._on_pomodoro_timer_update)
        self.pomodoro.register_callback('session_complete', self._on_pomodoro_session_complete)
        self.pomodoro.register_callback('session_interrupt', self._on_pomodoro_session_interrupt)
    
    def _start_polling(self):
        """启动后台轮询线程"""
        self._polling_thread = threading.Thread(target=self._polling_loop, daemon=True)
        self._polling_thread.start()
        
        # 启动活动监测
        self.activity_monitor.start()
    
    def _polling_loop(self):
        """后台轮询循环"""
        env_sample_interval = 5  # 简化：5秒采样一次（实际配置是60秒）
        activity_sample_interval = 5
        
        last_env_sample = 0
        last_activity_sample = 0
        last_db_save = 0
        
        while self.running:
            try:
                current_time = time.time()
                
                # 读取环境数据
                if current_time - last_env_sample >= env_sample_interval:
                    env_data = self.env_monitor.read_all_sensors()
                    last_env_sample = current_time
                    
                    # 计算环境质量评分
                    quality_score = self.env_monitor.get_environment_quality_score()
                    
                    # 获取当前完整环境数据
                    full_env_data = self.env_monitor.get_current_data()
                    
                    # 发送到消息队列
                    self.message_queue.put({
                        'type': 'environment',
                        'data': full_env_data,
                        'quality_score': quality_score,
                        'raw_data': env_data
                    })
                
                # 获取活动数据
                if current_time - last_activity_sample >= activity_sample_interval:
                    activity_summary = self.activity_monitor.get_activity_summary()
                    last_activity_sample = current_time
                    
                    # 发送到消息队列
                    self.message_queue.put({
                        'type': 'activity',
                        'data': activity_summary
                    })
                    
                    # 更新番茄钟活动数据
                    self.pomodoro.update_activity_data(activity_summary)
                
                # 定期保存到数据库（每分钟）
                if current_time - last_db_save >= 60:
                    self._save_to_database()
                    last_db_save = current_time
                
                time.sleep(1)
                
            except Exception as e:
                print(f"轮询错误: {e}")
                time.sleep(1)
    
    def _save_to_database(self):
        """保存数据到数据库"""
        try:
            # 保存环境数据
            if self.current_env_data:
                sensors = self.current_env_data.get('sensors', {})
                env_record = {
                    'timestamp': self.current_env_data.get('timestamp'),
                    'temperature': sensors.get('temperature', {}).get('value', 0),
                    'humidity': sensors.get('humidity', {}).get('value', 0),
                    'light': sensors.get('light', {}).get('value', 0),
                    'air_quality': sensors.get('air_quality', {}).get('value', 0),
                    'quality_score': self.env_monitor.get_environment_quality_score()
                }
                self.db.insert_environment_data(env_record)
            
            # 保存活动数据
            if self.current_activity_data:
                activity_record = {
                    'timestamp': self.current_activity_data.get('timestamp'),
                    'key_presses': self.current_activity_data.get('key_presses', 0),
                    'mouse_clicks': self.current_activity_data.get('mouse_clicks', 0),
                    'mouse_move_pixels': self.current_activity_data.get('mouse_move_pixels', 0),
                    'scroll_count': self.current_activity_data.get('scroll_count', 0),
                    'continuous_work_minutes': self.current_activity_data.get('continuous_work_minutes', 0),
                    'total_work_minutes': self.current_activity_data.get('total_work_today_minutes', 0),
                    'focus_score': self.current_activity_data.get('focus_score', 0),
                    'activity_intensity': self.current_activity_data.get('activity_intensity', 0),
                    'is_active': self.current_activity_data.get('is_active', True)
                }
                self.db.insert_activity_data(activity_record)
            
            # 保存应用使用数据
            if self.current_activity_data:
                active_app = self.current_activity_data.get('active_app', {})
                if active_app.get('process_name'):
                    app_record = {
                        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'process_name': active_app.get('process_name', ''),
                        'window_title': active_app.get('window_title', ''),
                        'duration_seconds': active_app.get('usage_seconds', 0),
                        'focus_score': self.current_activity_data.get('focus_score', 0)
                    }
                    self.db.insert_app_usage(app_record)
        
        except Exception as e:
            print(f"保存到数据库错误: {e}")
    
    def _process_queue(self):
        """处理消息队列（主线程）"""
        while not self.message_queue.empty():
            try:
                message = self.message_queue.get_nowait()
                msg_type = message.get('type')
                
                if msg_type == 'environment':
                    self._update_environment_display(message)
                
                elif msg_type == 'activity':
                    self._update_activity_display(message)
                
                elif msg_type == 'alert':
                    self._show_alert_popup(message['data'])
                
            except Exception as e:
                print(f"处理队列消息错误: {e}")
        
        # 检查提醒（每5秒）
        if self.current_env_data and self.current_activity_data:
            try:
                alerts = self.alert_engine.process_alerts(
                    self.current_activity_data,
                    self.current_env_data
                )
                
                # 更新风险等级和建议
                risk = self.alert_engine.get_health_risk_level(
                    self.current_activity_data,
                    self.current_env_data
                )
                self.current_risk_level = risk
                
                recommendations = self.alert_engine.get_recommendations(
                    self.current_activity_data,
                    self.current_env_data
                )
                self.current_recommendations = recommendations
                
                # 更新显示
                self._update_risk_display(risk)
                self._update_recommendations_display(recommendations)
                
            except Exception as e:
                print(f"检查提醒错误: {e}")
        
        # 继续调度
        self.root.after(1000, self._process_queue)
    
    def _update_environment_display(self, message: Dict):
        """更新环境数据显示"""
        self.current_env_data = message.get('data', {})
        quality_score = message.get('quality_score', 0)
        
        sensors = self.current_env_data.get('sensors', {})
        
        # 更新温度
        temp_data = sensors.get('temperature', {})
        temp_value = temp_data.get('value', 0)
        temp_status = temp_data.get('status', 'normal')
        self._update_sensor_card(self.temp_frame, temp_value, temp_status)
        
        # 更新湿度
        humidity_data = sensors.get('humidity', {})
        humidity_value = humidity_data.get('value', 0)
        humidity_status = humidity_data.get('status', 'normal')
        self._update_sensor_card(self.humidity_frame, humidity_value, humidity_status)
        
        # 更新光照
        light_data = sensors.get('light', {})
        light_value = light_data.get('value', 0)
        light_status = light_data.get('status', 'normal')
        self._update_sensor_card(self.light_frame, light_value, light_status)
        
        # 更新空气质量
        air_data = sensors.get('air_quality', {})
        air_value = air_data.get('value', 0)
        air_status = air_data.get('status', 'normal')
        self._update_sensor_card(self.air_frame, air_value, air_status)
        
        # 更新环境质量评分
        self.env_score_label.config(text=f'{quality_score}/100')
        self.env_score_bar['value'] = quality_score
        
        # 根据评分设置颜色
        if quality_score >= 70:
            self.env_score_label.config(foreground='#4CAF50')
        elif quality_score >= 40:
            self.env_score_label.config(foreground='#FF9800')
        else:
            self.env_score_label.config(foreground='#F44336')
    
    def _update_sensor_card(self, frame, value: float, status: str):
        """更新传感器卡片显示"""
        # 颜色映射
        status_colors = {
            'normal': '#4CAF50',
            'warning': '#FF9800',
            'danger': '#F44336'
        }
        
        color = status_colors.get(status, '#4CAF50')
        unit = frame.unit
        
        # 格式化显示
        if unit == 'lux':
            display_text = f'{value:.0f} {unit}'
        elif unit == 'AQI':
            display_text = f'{value:.0f} {unit}'
        else:
            display_text = f'{value:.1f} {unit}'
        
        frame.value_label.config(text=display_text, fg=color)
    
    def _update_activity_display(self, message: Dict):
        """更新活动数据显示"""
        self.current_activity_data = message.get('data', {})
        
        data = self.current_activity_data
        
        # 连续工作时间
        continuous_minutes = data.get('continuous_work_minutes', 0)
        self.continuous_work_label.config(text=f'{continuous_minutes:.1f} 分钟')
        
        # 今日工作时间
        today_minutes = data.get('total_work_today_minutes', 0)
        self.today_work_label.config(text=f'{today_minutes:.1f} 分钟')
        
        # 专注度分数
        focus_score = data.get('focus_score', 0)
        self.focus_score_label.config(text=f'{focus_score}/100')
        
        if focus_score >= 70:
            self.focus_score_label.config(foreground='#4CAF50')
        elif focus_score >= 40:
            self.focus_score_label.config(foreground='#FF9800')
        else:
            self.focus_score_label.config(foreground='#F44336')
        
        # 活动状态
        is_active = data.get('is_active', True)
        inactivity_seconds = data.get('inactivity_seconds', 0)
        
        if is_active:
            self.activity_status_label.config(text='活跃', foreground='#4CAF50')
        else:
            self.activity_status_label.config(
                text=f'不活跃 ({inactivity_seconds/60:.0f}分)',
                foreground='#FF9800'
            )
        
        # 当前应用
        active_app = data.get('active_app', {})
        app_name = active_app.get('process_name', '--')
        if app_name:
            # 显示应用名称（截取过长部分）
            display_name = app_name[:30] + '...' if len(app_name) > 30 else app_name
            self.current_app_label.config(text=display_name)
    
    def _update_risk_display(self, risk: Dict):
        """更新风险等级显示"""
        level = risk.get('level', 'low')
        score = risk.get('score', 0)
        factors = risk.get('factors', [])
        assessment = risk.get('assessment', '')
        
        # 颜色和文本映射
        level_configs = {
            'low': {'color': '#4CAF50', 'text': '低风险', 'indicator': '●'},
            'medium': {'color': '#FF9800', 'text': '中等风险', 'indicator': '●'},
            'high': {'color': '#F44336', 'text': '高风险', 'indicator': '●'}
        }
        
        config = level_configs.get(level, level_configs['low'])
        
        # 更新显示
        self.risk_indicator.config(fg=config['color'])
        self.risk_level_label.config(text=config['text'])
        self.risk_score_label.config(text=f'风险评分: {score}/100')
        
        # 更新风险因素
        self.risk_factors_text.config(state=tk.NORMAL)
        self.risk_factors_text.delete(1.0, tk.END)
        
        if factors:
            for factor in factors:
                self.risk_factors_text.insert(tk.END, f"• {factor['factor']}: {factor['details']}\n")
            self.risk_factors_text.insert(tk.END, f"\n评估: {assessment}")
        else:
            self.risk_factors_text.insert(tk.END, f"暂无风险因素\n\n评估: {assessment}")
        
        self.risk_factors_text.config(state=tk.DISABLED)
    
    def _update_recommendations_display(self, recommendations: List[Dict]):
        """更新建议显示"""
        self.recommendations_text.config(state=tk.NORMAL)
        self.recommendations_text.delete(1.0, tk.END)
        
        if recommendations:
            for i, rec in enumerate(recommendations, 1):
                category = rec.get('category', '建议')
                priority = rec.get('priority', 'medium')
                title = rec.get('title', '')
                message = rec.get('message', '')
                action = rec.get('action', '')
                
                # 优先级颜色
                priority_markers = {
                    'high': '🔴',
                    'danger': '🔴',
                    'warning': '🟡',
                    'medium': '🟡',
                    'info': '🔵',
                    'normal': '🟢'
                }
                
                marker = priority_markers.get(priority, '•')
                
                self.recommendations_text.insert(tk.END, f"{marker} [{category}] {title}\n")
                self.recommendations_text.insert(tk.END, f"   {message}\n")
                if action:
                    self.recommendations_text.insert(tk.END, f"   → 建议: {action}\n")
                self.recommendations_text.insert(tk.END, "\n")
        else:
            self.recommendations_text.insert(tk.END, "当前状态良好，继续保持！\n\n")
            self.recommendations_text.insert(tk.END, "💡 小提示:\n")
            self.recommendations_text.insert(tk.END, "• 每小时起身活动一次\n")
            self.recommendations_text.insert(tk.END, "• 记得定时喝水\n")
            self.recommendations_text.insert(tk.END, "• 使用番茄钟保持专注\n")
        
        self.recommendations_text.config(state=tk.DISABLED)
    
    def _update_time(self):
        """更新时间显示"""
        current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        self.time_label.config(text=current_time)
        self.root.after(1000, self._update_time)
    
    # ==================== 回调方法 ====================
    
    def _on_environment_update(self, data):
        """环境数据更新回调"""
        pass  # 数据通过轮询获取
    
    def _on_activity_change(self, activity_type, data):
        """活动变化回调"""
        pass  # 数据通过轮询获取
    
    def _on_inactivity(self, inactivity_seconds):
        """不活动回调"""
        pass  # 数据通过轮询获取
    
    def _on_app_change(self, process_name, window_title):
        """应用切换回调"""
        pass  # 数据通过轮询获取
    
    def _on_alert(self, alert_data: Dict):
        """提醒回调（在线程中调用）"""
        # 将提醒放入消息队列
        self.message_queue.put({
            'type': 'alert',
            'data': alert_data
        })
    
    def _show_alert_popup(self, alert_data: Dict):
        """显示提醒弹窗（在主线程调用）"""
        alert_type = alert_data.get('type', '')
        
        # 检查是否已有相同类型的弹窗显示
        if alert_type in self._active_popups:
            try:
                # 尝试刷新现有弹窗
                self._active_popups[alert_type].lift()
            except Exception:
                # 弹窗已关闭，移除引用
                del self._active_popups[alert_type]
        
        # 创建新弹窗
        def on_dismiss(alert_type):
            if alert_type in self._active_popups:
                del self._active_popups[alert_type]
            self.alert_engine.dismiss_alert(alert_type)
        
        popup = AlertPopup(self.root, alert_data, on_dismiss=on_dismiss)
        self._active_popups[alert_type] = popup
    
    def _on_pomodoro_state_change(self, status: Dict):
        """番茄钟状态变化回调"""
        self.root.after(0, lambda: self._update_pomodoro_display(status))
    
    def _on_pomodoro_timer_update(self, status: Dict):
        """番茄钟计时更新回调"""
        self.root.after(0, lambda: self._update_pomodoro_timer(status))
    
    def _on_pomodoro_session_complete(self, info: Dict):
        """番茄钟会话完成回调"""
        # 显示完成提醒
        previous_state = info.get('previous_state', '')
        
        if previous_state == 'working':
            # 工作完成，提醒休息
            alert_data = {
                'type': 'pomodoro_work_complete',
                'severity': 'info',
                'title': '🍅 专注完成！',
                'message': f'恭喜完成一个专注周期！今日已完成 {info.get("today_completed", 0)} 个周期。',
                'suggestions': [
                    '站起来活动一下',
                    '喝杯水补充水分',
                    '看看远处让眼睛休息',
                    '准备好后开始下一个周期'
                ]
            }
            self._show_alert_popup(alert_data)
            
            # 自动进入休息（可选）
            # self.pomodoro.start_break()
        
        elif previous_state in ['short_break', 'long_break']:
            # 休息完成，提醒继续工作
            alert_data = {
                'type': 'pomodoro_break_complete',
                'severity': 'info',
                'title': '☕ 休息结束',
                'message': '休息时间结束，准备好开始下一个专注周期了吗？',
                'suggestions': [
                    '点击"开始专注"继续工作',
                    '调整一下状态再开始',
                    '回顾一下刚才的工作成果'
                ]
            }
            self._show_alert_popup(alert_data)
    
    def _on_pomodoro_session_interrupt(self, status: Dict, reason: str):
        """番茄钟会话中断回调"""
        pass
    
    def _update_pomodoro_display(self, status: Dict):
        """更新番茄钟显示"""
        state = status.get('state', 'idle')
        state_text = status.get('state_text', '空闲')
        completed_cycles = status.get('completed_cycles', 0)
        today_completed = status.get('today_completed', 0)
        
        # 更新状态文本
        self.pomodoro_state_label.config(text=state_text)
        
        # 更新统计
        self.pomodoro_completed_label.config(text=f'{today_completed} 个周期')
        self.pomodoro_total_label.config(text=f'{completed_cycles} 个周期')
        
        # 更新按钮状态
        if state in ['working', 'short_break', 'long_break']:
            self.pomodoro_start_btn.config(state=tk.DISABLED, text='运行中')
            self.pomodoro_pause_btn.config(state=tk.NORMAL)
            self.pomodoro_skip_btn.config(state=tk.NORMAL)
        elif state == 'paused':
            self.pomodoro_start_btn.config(state=tk.NORMAL, text='继续')
            self.pomodoro_pause_btn.config(state=tk.DISABLED, text='已暂停')
            self.pomodoro_skip_btn.config(state=tk.NORMAL)
        else:  # idle
            self.pomodoro_start_btn.config(state=tk.NORMAL, text='开始专注')
            self.pomodoro_pause_btn.config(state=tk.DISABLED, text='暂停')
            self.pomodoro_skip_btn.config(state=tk.DISABLED, text='跳过')
    
    def _update_pomodoro_timer(self, status: Dict):
        """更新番茄钟计时器显示"""
        remaining_time = status.get('remaining_time', '25:00')
        progress = status.get('progress', 0)
        
        self.pomodoro_timer_label.config(text=remaining_time)
        self.pomodoro_progress['value'] = progress
    
    # ==================== 按钮操作方法 ====================
    
    def _pomodoro_start_work(self):
        """开始番茄钟工作"""
        current_status = self.pomodoro.get_status()
        
        if current_status['state'] == 'paused':
            self.pomodoro.resume()
        else:
            self.pomodoro.start_work()
    
    def _pomodoro_pause(self):
        """暂停番茄钟"""
        self.pomodoro.pause()
    
    def _pomodoro_skip(self):
        """跳过当前时段"""
        self.pomodoro.skip()
    
    def _show_reports(self):
        """显示报表查看器"""
        ReportViewer(self.root, self.report_generator)
    
    def _test_alert(self):
        """测试提醒"""
        test_alert = {
            'type': 'test_alert',
            'severity': 'info',
            'title': '🔔 测试提醒',
            'message': '这是一个测试提醒，用于验证提醒弹窗功能是否正常工作。',
            'suggestions': [
                '点击"我知道了"关闭此提醒',
                '实际使用中会根据真实数据生成提醒',
                '提醒类型包括：久坐、用眼过度、环境不适、喝水提醒等'
            ]
        }
        self._show_alert_popup(test_alert)
    
    def _reset_stats(self):
        """重置统计数据"""
        if messagebox.askyesno('确认', '确定要重置今日统计数据吗？'):
            self.activity_monitor.reset_daily_stats()
            self.pomodoro.reset_daily_stats()
            self.alert_engine.reset_session()
            messagebox.showinfo('提示', '统计数据已重置')
    
    def _on_close(self):
        """窗口关闭处理"""
        if messagebox.askokcancel('退出', '确定要退出智能工作环境调节与健康助手吗？'):
            self.running = False
            
            # 停止监测
            self.activity_monitor.stop()
            
            # 关闭数据库
            self.db.close()
            
            # 销毁窗口
            self.root.destroy()


def main():
    """主函数"""
    root = tk.Tk()
    
    # 设置图标（如果有的话）
    try:
        # 这里可以设置自定义图标
        pass
    except Exception:
        pass
    
    # 创建应用
    app = HealthAssistantApp(root)
    
    # 运行主循环
    root.mainloop()


if __name__ == "__main__":
    main()
