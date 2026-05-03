# 智能工作环境调节与健康助手 - 配置文件

# 环境参数配置
ENVIRONMENT_CONFIG = {
    # 温度配置（摄氏度）
    'temperature': {
        'min': 15.0,
        'max': 35.0,
        'optimal_min': 20.0,
        'optimal_max': 26.0,
        'warning_low': 18.0,
        'warning_high': 28.0
    },
    # 湿度配置（百分比）
    'humidity': {
        'min': 20.0,
        'max': 80.0,
        'optimal_min': 40.0,
        'optimal_max': 60.0,
        'warning_low': 30.0,
        'warning_high': 70.0
    },
    # 光照配置（勒克斯）
    'light': {
        'min': 0.0,
        'max': 1000.0,
        'optimal_min': 300.0,
        'optimal_max': 500.0,
        'warning_low': 150.0,
        'warning_high': 800.0
    },
    # 空气质量配置（AQI指数）
    'air_quality': {
        'min': 0.0,
        'max': 500.0,
        'optimal_max': 50.0,
        'warning_high': 100.0,
        'danger_high': 150.0
    }
}

# 健康监测配置
HEALTH_CONFIG = {
    # 久坐提醒（分钟）
    'sedentary_warning_minutes': 60,
    'sedentary_break_minutes': 5,
    # 用眼过度提醒（分钟）
    'eye_strain_warning_minutes': 45,
    'eye_break_minutes': 5,
    # 喝水提醒间隔（分钟）
    'hydration_reminder_minutes': 90,
    # 活动检测阈值（秒内无活动视为离开）
    'inactivity_threshold_seconds': 120
}

# 番茄钟配置
POMODORO_CONFIG = {
    'work_duration_minutes': 25,
    'short_break_minutes': 5,
    'long_break_minutes': 15,
    'cycles_before_long_break': 4
}

# 数据记录配置
DATA_CONFIG = {
    'environment_sample_interval_seconds': 60,  # 环境数据采样间隔
    'activity_sample_interval_seconds': 5,       # 活动数据采样间隔
    'database_name': 'health_assistant.db',
    'max_days_to_keep': 30  # 数据保留天数
}

# 界面配置
UI_CONFIG = {
    'window_title': '智能工作环境调节与健康助手',
    'window_size': '1000x700',
    'update_interval_ms': 1000,  # 界面刷新间隔
    'colors': {
        'normal': '#4CAF50',       # 绿色 - 正常
        'warning': '#FF9800',      # 橙色 - 警告
        'danger': '#F44336',       # 红色 - 危险
        'info': '#2196F3',         # 蓝色 - 信息
        'background': '#F5F5F5',   # 背景色
        'card': '#FFFFFF'          # 卡片背景色
    }
}
