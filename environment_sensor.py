# 智能工作环境调节与健康助手 - 环境传感器模块
# 支持模拟数据和真实传感器扩展

import random
import time
from datetime import datetime
from typing import Dict, Optional, Callable
from abc import ABC, abstractmethod

from config import ENVIRONMENT_CONFIG


class BaseSensor(ABC):
    """传感器基类 - 支持扩展真实传感器"""
    
    def __init__(self, sensor_type: str):
        self.sensor_type = sensor_type
        self.last_value: float = 0.0
        self.last_update: datetime = datetime.now()
    
    @abstractmethod
    def read(self) -> float:
        """读取传感器值"""
        pass
    
    def get_status(self) -> Dict:
        """获取传感器状态"""
        return {
            'type': self.sensor_type,
            'value': self.last_value,
            'last_update': self.last_update.isoformat()
        }


class SimulatedSensor(BaseSensor):
    """模拟传感器 - 生成真实波动的模拟数据"""
    
    def __init__(self, sensor_type: str, 
                 initial_value: Optional[float] = None,
                 volatility: float = 0.5):
        super().__init__(sensor_type)
        self.config = ENVIRONMENT_CONFIG.get(sensor_type, {})
        
        # 设置初始值
        if initial_value is not None:
            self.last_value = initial_value
        else:
            # 使用最优范围的中间值作为初始值
            optimal_min = self.config.get('optimal_min', 20)
            optimal_max = self.config.get('optimal_max', 26)
            self.last_value = (optimal_min + optimal_max) / 2
        
        self.volatility = volatility  # 波动率
        self.daily_trend = 0.0  # 日趋势（模拟白天/夜晚变化）
    
    def _apply_constraints(self, value: float) -> float:
        """应用范围约束"""
        min_val = self.config.get('min', 0)
        max_val = self.config.get('max', 100)
        return max(min_val, min(max_val, value))
    
    def _get_time_factor(self) -> float:
        """获取时间因子 - 模拟一天中的变化趋势"""
        hour = datetime.now().hour
        # 简单的日周期模拟：白天（9-17点）较高，夜晚较低
        if 9 <= hour < 17:
            return 1.0  # 白天
        elif 17 <= hour < 22:
            return 0.8  # 傍晚
        else:
            return 0.5  # 夜晚
    
    def read(self) -> float:
        """读取模拟传感器值"""
        # 基于时间的趋势因子
        time_factor = self._get_time_factor()
        
        # 随机波动
        random_change = random.uniform(-self.volatility, self.volatility)
        
        # 缓慢回归到最优值
        optimal_min = self.config.get('optimal_min', 20)
        optimal_max = self.config.get('optimal_max', 26)
        optimal_value = (optimal_min + optimal_max) / 2
        regression = (optimal_value - self.last_value) * 0.01  # 1%的回归率
        
        # 计算新值
        new_value = self.last_value + random_change + regression
        
        # 应用范围约束
        self.last_value = self._apply_constraints(new_value)
        self.last_update = datetime.now()
        
        return self.last_value


class EnvironmentMonitor:
    """环境监测器 - 整合所有环境传感器"""
    
    def __init__(self, use_simulation: bool = True):
        self.use_simulation = use_simulation
        self.sensors: Dict[str, BaseSensor] = {}
        
        # 初始化传感器
        self._init_sensors()
        
        # 回调函数列表 - 用于数据更新通知
        self.on_data_update: list[Callable] = []
    
    def _init_sensors(self):
        """初始化所有环境传感器"""
        sensor_types = ['temperature', 'humidity', 'light', 'air_quality']
        
        for sensor_type in sensor_types:
            if self.use_simulation:
                # 使用模拟传感器
                if sensor_type == 'temperature':
                    self.sensors[sensor_type] = SimulatedSensor(
                        sensor_type, initial_value=23.0, volatility=0.3
                    )
                elif sensor_type == 'humidity':
                    self.sensors[sensor_type] = SimulatedSensor(
                        sensor_type, initial_value=50.0, volatility=1.0
                    )
                elif sensor_type == 'light':
                    self.sensors[sensor_type] = SimulatedSensor(
                        sensor_type, initial_value=400.0, volatility=20.0
                    )
                elif sensor_type == 'air_quality':
                    self.sensors[sensor_type] = SimulatedSensor(
                        sensor_type, initial_value=35.0, volatility=2.0
                    )
            else:
                # TODO: 这里可以接入真实传感器
                # 例如：self.sensors[sensor_type] = RealSensor(sensor_type)
                pass
    
    def register_callback(self, callback: Callable):
        """注册数据更新回调函数"""
        if callback not in self.on_data_update:
            self.on_data_update.append(callback)
    
    def read_all_sensors(self) -> Dict[str, float]:
        """读取所有传感器数据"""
        data = {}
        for sensor_type, sensor in self.sensors.items():
            data[sensor_type] = sensor.read()
        
        # 通知所有回调函数
        for callback in self.on_data_update:
            try:
                callback(data)
            except Exception as e:
                print(f"回调函数执行错误: {e}")
        
        return data
    
    def get_current_data(self) -> Dict:
        """获取当前所有环境数据（包含状态信息）"""
        data = {
            'timestamp': datetime.now().isoformat(),
            'sensors': {}
        }
        
        for sensor_type, sensor in self.sensors.items():
            data['sensors'][sensor_type] = {
                'value': sensor.last_value,
                'status': self._get_sensor_status(sensor_type, sensor.last_value)
            }
        
        return data
    
    def _get_sensor_status(self, sensor_type: str, value: float) -> str:
        """
        获取传感器状态
        返回: 'normal' | 'warning' | 'danger'
        """
        config = ENVIRONMENT_CONFIG.get(sensor_type, {})
        
        if sensor_type == 'air_quality':
            # 空气质量特殊处理（值越低越好）
            optimal_max = config.get('optimal_max', 50)
            warning_high = config.get('warning_high', 100)
            danger_high = config.get('danger_high', 150)
            
            if value <= optimal_max:
                return 'normal'
            elif value <= warning_high:
                return 'warning'
            else:
                return 'danger'
        else:
            # 其他传感器有最优范围
            optimal_min = config.get('optimal_min', 20)
            optimal_max = config.get('optimal_max', 26)
            warning_low = config.get('warning_low', 18)
            warning_high = config.get('warning_high', 28)
            
            if optimal_min <= value <= optimal_max:
                return 'normal'
            elif warning_low <= value <= warning_high:
                return 'warning'
            else:
                return 'danger'
    
    def get_environment_quality_score(self) -> int:
        """
        计算环境质量综合评分（0-100）
        基于所有传感器的状态进行加权计算
        """
        total_score = 0
        weights = {
            'temperature': 0.25,
            'humidity': 0.25,
            'light': 0.20,
            'air_quality': 0.30
        }
        
        for sensor_type, sensor in self.sensors.items():
            status = self._get_sensor_status(sensor_type, sensor.last_value)
            weight = weights.get(sensor_type, 0.25)
            
            if status == 'normal':
                total_score += 100 * weight
            elif status == 'warning':
                total_score += 60 * weight
            else:  # danger
                total_score += 30 * weight
        
        return int(total_score)
    
    def get_recommendations(self) -> list:
        """
        基于当前环境数据获取调节建议
        """
        recommendations = []
        
        for sensor_type, sensor in self.sensors.items():
            value = sensor.last_value
            status = self._get_sensor_status(sensor_type, value)
            
            if status != 'normal':
                if sensor_type == 'temperature':
                    if value < ENVIRONMENT_CONFIG['temperature']['optimal_min']:
                        recommendations.append({
                            'type': 'temperature_low',
                            'message': f'当前温度偏低 ({value:.1f}°C)，建议开启暖气或增加衣物',
                            'severity': status
                        })
                    else:
                        recommendations.append({
                            'type': 'temperature_high',
                            'message': f'当前温度偏高 ({value:.1f}°C)，建议开启空调或开窗通风',
                            'severity': status
                        })
                
                elif sensor_type == 'humidity':
                    if value < ENVIRONMENT_CONFIG['humidity']['optimal_min']:
                        recommendations.append({
                            'type': 'humidity_low',
                            'message': f'当前湿度偏低 ({value:.1f}%)，建议使用加湿器或多喝水',
                            'severity': status
                        })
                    else:
                        recommendations.append({
                            'type': 'humidity_high',
                            'message': f'当前湿度偏高 ({value:.1f}%)，建议开启除湿机或开窗通风',
                            'severity': status
                        })
                
                elif sensor_type == 'light':
                    if value < ENVIRONMENT_CONFIG['light']['optimal_min']:
                        recommendations.append({
                            'type': 'light_low',
                            'message': f'当前光照偏低 ({value:.0f} lux)，建议开启台灯或调整窗帘',
                            'severity': status
                        })
                    else:
                        recommendations.append({
                            'type': 'light_high',
                            'message': f'当前光照偏强 ({value:.0f} lux)，建议拉上窗帘或调整灯光',
                            'severity': status
                        })
                
                elif sensor_type == 'air_quality':
                    if value > ENVIRONMENT_CONFIG['air_quality']['optimal_max']:
                        recommendations.append({
                            'type': 'air_quality_poor',
                            'message': f'当前空气质量较差 (AQI: {value:.0f})，建议开启空气净化器或开窗通风',
                            'severity': status
                        })
        
        return recommendations


# 测试代码
if __name__ == "__main__":
    # 创建环境监测器（使用模拟数据）
    monitor = EnvironmentMonitor(use_simulation=True)
    
    print("环境传感器测试 - 读取10次数据")
    print("-" * 60)
    
    for i in range(10):
        data = monitor.read_all_sensors()
        current_data = monitor.get_current_data()
        score = monitor.get_environment_quality_score()
        recommendations = monitor.get_recommendations()
        
        print(f"\n第 {i+1} 次读取:")
        print(f"  温度: {data['temperature']:.2f}°C ({current_data['sensors']['temperature']['status']})")
        print(f"  湿度: {data['humidity']:.2f}% ({current_data['sensors']['humidity']['status']})")
        print(f"  光照: {data['light']:.2f} lux ({current_data['sensors']['light']['status']})")
        print(f"  空气质量: {data['air_quality']:.2f} AQI ({current_data['sensors']['air_quality']['status']})")
        print(f"  环境质量评分: {score}/100")
        
        if recommendations:
            print("  建议:")
            for rec in recommendations:
                print(f"    - [{rec['severity']}] {rec['message']}")
        
        time.sleep(0.5)
