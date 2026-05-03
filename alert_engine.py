# 智能工作环境调节与健康助手 - 智能提醒引擎
# 检测久坐、用眼过度、环境不适并生成提醒

import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from collections import defaultdict

from config import HEALTH_CONFIG, ENVIRONMENT_CONFIG
from database import DatabaseManager


class AlertCooldown:
    """提醒冷却管理器 - 避免频繁提醒"""
    
    def __init__(self, default_cooldown_minutes: int = 15):
        self.default_cooldown = default_cooldown_minutes
        self._last_alerts: Dict[str, datetime] = {}
        self._custom_cooldowns: Dict[str, int] = {}
        self._lock = threading.Lock()
    
    def set_cooldown(self, alert_type: str, cooldown_minutes: int):
        """设置特定类型提醒的冷却时间"""
        with self._lock:
            self._custom_cooldowns[alert_type] = cooldown_minutes
    
    def can_alert(self, alert_type: str) -> bool:
        """检查是否可以发送提醒"""
        with self._lock:
            if alert_type not in self._last_alerts:
                return True
            
            last_time = self._last_alerts[alert_type]
            cooldown = self._custom_cooldowns.get(alert_type, self.default_cooldown)
            elapsed = (datetime.now() - last_time).total_seconds() / 60
            
            return elapsed >= cooldown
    
    def record_alert(self, alert_type: str):
        """记录提醒发送时间"""
        with self._lock:
            self._last_alerts[alert_type] = datetime.now()
    
    def reset(self, alert_type: Optional[str] = None):
        """重置冷却时间"""
        with self._lock:
            if alert_type:
                if alert_type in self._last_alerts:
                    del self._last_alerts[alert_type]
            else:
                self._last_alerts.clear()


class AlertEngine:
    """智能提醒引擎"""
    
    def __init__(self, db: Optional[DatabaseManager] = None):
        self.db = db or DatabaseManager()
        
        # 冷却管理器
        self.cooldown = AlertCooldown(default_cooldown_minutes=15)
        
        # 为不同类型的提醒设置不同的冷却时间
        self.cooldown.set_cooldown('sedentary', 30)        # 久坐提醒：30分钟
        self.cooldown.set_cooldown('eye_strain', 20)       # 用眼过度：20分钟
        self.cooldown.set_cooldown('hydration', 60)        # 喝水提醒：60分钟
        self.cooldown.set_cooldown('environment', 10)      # 环境提醒：10分钟
        
        # 回调函数
        self.on_alert: List[Callable] = []
        self.on_dismiss: List[Callable] = []
        
        # 状态追踪
        self._last_hydration_reminder: datetime = datetime.now() - timedelta(hours=2)
        self._session_start: datetime = datetime.now()
        
        # 提醒历史
        self._alert_history: List[Dict] = []
    
    def register_callback(self, callback_type: str, callback: Callable):
        """注册回调函数"""
        if callback_type == 'alert':
            if callback not in self.on_alert:
                self.on_alert.append(callback)
        elif callback_type == 'dismiss':
            if callback not in self.on_dismiss:
                self.on_dismiss.append(callback)
    
    def check_sedentary(self, activity_summary: Dict) -> Optional[Dict]:
        """检查久坐情况"""
        continuous_minutes = activity_summary.get('continuous_work_minutes', 0)
        sedentary_threshold = HEALTH_CONFIG['sedentary_warning_minutes']
        
        if continuous_minutes >= sedentary_threshold:
            severity = 'warning'
            if continuous_minutes >= sedentary_threshold + 30:
                severity = 'danger'
            
            return {
                'type': 'sedentary',
                'severity': severity,
                'title': '久坐提醒',
                'message': f'您已连续工作 {continuous_minutes:.0f} 分钟，建议起身活动一下！',
                'suggestions': [
                    '站起来伸展身体',
                    '走动几分钟',
                    '做几个简单的拉伸动作',
                    '看看远处，让眼睛休息一下'
                ],
                'data': {
                    'continuous_minutes': continuous_minutes,
                    'threshold': sedentary_threshold
                }
            }
        
        return None
    
    def check_eye_strain(self, activity_summary: Dict) -> Optional[Dict]:
        """检查用眼过度情况"""
        continuous_minutes = activity_summary.get('continuous_work_minutes', 0)
        eye_strain_threshold = HEALTH_CONFIG['eye_strain_warning_minutes']
        
        if continuous_minutes >= eye_strain_threshold:
            return {
                'type': 'eye_strain',
                'severity': 'warning',
                'title': '用眼提醒',
                'message': f'您已连续用眼 {continuous_minutes:.0f} 分钟，记得让眼睛休息一下！',
                'suggestions': [
                    '遵循20-20-20法则：每20分钟看20英尺（约6米）外的物体20秒',
                    '闭上眼睛休息30秒',
                    '做几次眼保健操',
                    '调整屏幕亮度和对比度'
                ],
                'data': {
                    'continuous_minutes': continuous_minutes,
                    'threshold': eye_strain_threshold
                }
            }
        
        return None
    
    def check_hydration(self) -> Optional[Dict]:
        """检查喝水提醒"""
        now = datetime.now()
        interval_minutes = HEALTH_CONFIG['hydration_reminder_minutes']
        elapsed_minutes = (now - self._last_hydration_reminder).total_seconds() / 60
        
        if elapsed_minutes >= interval_minutes:
            return {
                'type': 'hydration',
                'severity': 'info',
                'title': '喝水提醒',
                'message': '记得定时喝水，保持身体水分！',
                'suggestions': [
                    '喝一杯温水',
                    '起身去接水时顺便活动一下',
                    '每天建议饮水8杯（约2升）'
                ],
                'data': {
                    'elapsed_minutes': elapsed_minutes,
                    'interval': interval_minutes
                }
            }
        
        return None
    
    def check_environment(self, environment_data: Dict) -> List[Dict]:
        """检查环境情况"""
        alerts = []
        sensors = environment_data.get('sensors', {})
        
        # 检查温度
        temp_data = sensors.get('temperature', {})
        temp_value = temp_data.get('value', 0)
        temp_status = temp_data.get('status', 'normal')
        
        if temp_status != 'normal':
            temp_config = ENVIRONMENT_CONFIG['temperature']
            if temp_value < temp_config['optimal_min']:
                alerts.append({
                    'type': 'temperature_low',
                    'severity': temp_status,
                    'title': '温度提醒',
                    'message': f'当前温度偏低 ({temp_value:.1f}°C)，可能会影响工作效率。',
                    'suggestions': [
                        '开启暖气或空调制热',
                        '增加衣物保暖',
                        '关闭窗户减少热量流失'
                    ],
                    'data': {
                        'value': temp_value,
                        'unit': '°C',
                        'optimal_range': f"{temp_config['optimal_min']}-{temp_config['optimal_max']}"
                    }
                })
            else:
                alerts.append({
                    'type': 'temperature_high',
                    'severity': temp_status,
                    'title': '温度提醒',
                    'message': f'当前温度偏高 ({temp_value:.1f}°C)，可能会导致疲劳。',
                    'suggestions': [
                        '开启空调制冷',
                        '开窗通风',
                        '使用风扇',
                        '减少衣物'
                    ],
                    'data': {
                        'value': temp_value,
                        'unit': '°C',
                        'optimal_range': f"{temp_config['optimal_min']}-{temp_config['optimal_max']}"
                    }
                })
        
        # 检查湿度
        humidity_data = sensors.get('humidity', {})
        humidity_value = humidity_data.get('value', 0)
        humidity_status = humidity_data.get('status', 'normal')
        
        if humidity_status != 'normal':
            humidity_config = ENVIRONMENT_CONFIG['humidity']
            if humidity_value < humidity_config['optimal_min']:
                alerts.append({
                    'type': 'humidity_low',
                    'severity': humidity_status,
                    'title': '湿度提醒',
                    'message': f'当前湿度偏低 ({humidity_value:.1f}%)，空气干燥可能引起不适。',
                    'suggestions': [
                        '使用加湿器',
                        '在室内放置水盆',
                        '多喝水补充水分',
                        '种植一些绿植'
                    ],
                    'data': {
                        'value': humidity_value,
                        'unit': '%',
                        'optimal_range': f"{humidity_config['optimal_min']}-{humidity_config['optimal_max']}"
                    }
                })
            else:
                alerts.append({
                    'type': 'humidity_high',
                    'severity': humidity_status,
                    'title': '湿度提醒',
                    'message': f'当前湿度偏高 ({humidity_value:.1f}%)，潮湿环境可能影响舒适度。',
                    'suggestions': [
                        '开启除湿机',
                        '使用空调除湿功能',
                        '开窗通风（如果室外湿度低）',
                        '避免在室内晾晒衣物'
                    ],
                    'data': {
                        'value': humidity_value,
                        'unit': '%',
                        'optimal_range': f"{humidity_config['optimal_min']}-{humidity_config['optimal_max']}"
                    }
                })
        
        # 检查光照
        light_data = sensors.get('light', {})
        light_value = light_data.get('value', 0)
        light_status = light_data.get('status', 'normal')
        
        if light_status != 'normal':
            light_config = ENVIRONMENT_CONFIG['light']
            if light_value < light_config['optimal_min']:
                alerts.append({
                    'type': 'light_low',
                    'severity': light_status,
                    'title': '光照提醒',
                    'message': f'当前光照偏暗 ({light_value:.0f} lux)，光线不足可能导致眼睛疲劳。',
                    'suggestions': [
                        '开启台灯或顶灯',
                        '拉开窗帘让自然光进入',
                        '调整屏幕亮度以适应环境',
                        '考虑使用护眼灯'
                    ],
                    'data': {
                        'value': light_value,
                        'unit': 'lux',
                        'optimal_range': f"{light_config['optimal_min']}-{light_config['optimal_max']}"
                    }
                })
            else:
                alerts.append({
                    'type': 'light_high',
                    'severity': light_status,
                    'title': '光照提醒',
                    'message': f'当前光照偏强 ({light_value:.0f} lux)，强光可能造成眩光。',
                    'suggestions': [
                        '拉上窗帘减少强光',
                        '调整屏幕角度避免反光',
                        '使用防眩光屏幕保护膜',
                        '佩戴防眩光眼镜'
                    ],
                    'data': {
                        'value': light_value,
                        'unit': 'lux',
                        'optimal_range': f"{light_config['optimal_min']}-{light_config['optimal_max']}"
                    }
                })
        
        # 检查空气质量
        air_data = sensors.get('air_quality', {})
        air_value = air_data.get('value', 0)
        air_status = air_data.get('status', 'normal')
        
        if air_status != 'normal':
            air_config = ENVIRONMENT_CONFIG['air_quality']
            alerts.append({
                'type': 'air_quality_poor',
                'severity': air_status,
                'title': '空气质量提醒',
                'message': f'当前空气质量较差 (AQI: {air_value:.0f})，请注意通风。',
                'suggestions': [
                    '开启空气净化器',
                    '如果室外空气质量好，开窗通风',
                    '避免在室内吸烟',
                    '减少使用产生异味的产品'
                ],
                'data': {
                    'value': air_value,
                    'unit': 'AQI',
                    'optimal_max': air_config['optimal_max']
                }
            })
        
        return alerts
    
    def check_all(self, activity_summary: Dict, environment_data: Dict) -> List[Dict]:
        """检查所有可能的提醒"""
        all_alerts = []
        
        # 检查久坐
        sedentary_alert = self.check_sedentary(activity_summary)
        if sedentary_alert:
            all_alerts.append(sedentary_alert)
        
        # 检查用眼过度
        eye_alert = self.check_eye_strain(activity_summary)
        if eye_alert:
            all_alerts.append(eye_alert)
        
        # 检查喝水提醒
        hydration_alert = self.check_hydration()
        if hydration_alert:
            all_alerts.append(hydration_alert)
        
        # 检查环境
        env_alerts = self.check_environment(environment_data)
        all_alerts.extend(env_alerts)
        
        return all_alerts
    
    def should_alert(self, alert: Dict) -> bool:
        """判断是否应该发送提醒（考虑冷却时间）"""
        alert_type = alert['type']
        
        # 环境类提醒共享冷却时间
        if alert_type.startswith('temperature_') or \
           alert_type.startswith('humidity_') or \
           alert_type.startswith('light_') or \
           alert_type == 'air_quality_poor':
            return self.cooldown.can_alert('environment')
        
        return self.cooldown.can_alert(alert_type)
    
    def process_alerts(self, activity_summary: Dict, environment_data: Dict) -> List[Dict]:
        """处理提醒：检查、过滤、发送"""
        # 检查所有可能的提醒
        all_alerts = self.check_all(activity_summary, environment_data)
        
        # 过滤掉需要冷却的提醒
        alerts_to_send = [alert for alert in all_alerts if self.should_alert(alert)]
        
        # 发送提醒
        for alert in alerts_to_send:
            self._send_alert(alert)
        
        return alerts_to_send
    
    def _send_alert(self, alert: Dict):
        """发送提醒"""
        alert_type = alert['type']
        
        # 记录冷却时间
        if alert_type.startswith('temperature_') or \
           alert_type.startswith('humidity_') or \
           alert_type.startswith('light_') or \
           alert_type == 'air_quality_poor':
            self.cooldown.record_alert('environment')
        else:
            self.cooldown.record_alert(alert_type)
        
        # 特殊处理喝水提醒
        if alert_type == 'hydration':
            self._last_hydration_reminder = datetime.now()
        
        # 记录到数据库
        if self.db:
            try:
                self.db.insert_reminder({
                    'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'reminder_type': alert['type'],
                    'message': alert['message'],
                    'severity': alert['severity']
                })
            except Exception as e:
                print(f"记录提醒到数据库失败: {e}")
        
        # 添加到历史
        self._alert_history.append({
            'timestamp': datetime.now(),
            **alert
        })
        
        # 调用回调函数
        for callback in self.on_alert:
            try:
                callback(alert)
            except Exception as e:
                print(f"提醒回调执行错误: {e}")
    
    def dismiss_alert(self, alert_type: str, reason: str = "用户手动关闭"):
        """关闭提醒"""
        # 记录关闭时间
        self.cooldown.reset(alert_type)
        
        # 调用回调
        for callback in self.on_dismiss:
            try:
                callback(alert_type, reason)
            except Exception as e:
                print(f"关闭提醒回调错误: {e}")
    
    def get_health_risk_level(self, activity_summary: Dict, environment_data: Dict) -> Dict:
        """
        计算健康风险等级
        返回: {'level': 'low'|'medium'|'high', 'score': 0-100, 'factors': [...]}
        """
        risk_score = 0
        risk_factors = []
        
        # 1. 连续工作时间风险
        continuous_minutes = activity_summary.get('continuous_work_minutes', 0)
        if continuous_minutes >= HEALTH_CONFIG['sedentary_warning_minutes'] + 30:
            risk_score += 30
            risk_factors.append({
                'factor': '长时间久坐',
                'contribution': 30,
                'details': f'已连续工作 {continuous_minutes:.0f} 分钟'
            })
        elif continuous_minutes >= HEALTH_CONFIG['sedentary_warning_minutes']:
            risk_score += 15
            risk_factors.append({
                'factor': '久坐',
                'contribution': 15,
                'details': f'已连续工作 {continuous_minutes:.0f} 分钟'
            })
        
        # 2. 环境质量风险
        sensors = environment_data.get('sensors', {})
        for sensor_name, sensor_data in sensors.items():
            status = sensor_data.get('status', 'normal')
            value = sensor_data.get('value', 0)
            
            if status == 'danger':
                risk_score += 20
                risk_factors.append({
                    'factor': f'{sensor_name} 异常',
                    'contribution': 20,
                    'details': f'当前值: {value}，状态: 危险'
                })
            elif status == 'warning':
                risk_score += 10
                risk_factors.append({
                    'factor': f'{sensor_name} 偏离最佳',
                    'contribution': 10,
                    'details': f'当前值: {value}，状态: 警告'
                })
        
        # 3. 低活动风险
        is_active = activity_summary.get('is_active', True)
        if not is_active:
            inactivity_seconds = activity_summary.get('inactivity_seconds', 0)
            if inactivity_seconds > HEALTH_CONFIG['inactivity_threshold_seconds'] * 2:
                risk_score += 10
                risk_factors.append({
                    'factor': '长时间不活动',
                    'contribution': 10,
                    'details': f'已 {inactivity_seconds/60:.1f} 分钟无活动'
                })
        
        # 确定风险等级
        if risk_score >= 50:
            level = 'high'
        elif risk_score >= 25:
            level = 'medium'
        else:
            level = 'low'
        
        return {
            'level': level,
            'score': min(risk_score, 100),
            'factors': risk_factors,
            'assessment': self._get_risk_assessment(level, risk_score)
        }
    
    def _get_risk_assessment(self, level: str, score: int) -> str:
        """获取风险评估描述"""
        if level == 'low':
            if score < 10:
                return "当前状态良好，请继续保持！"
            else:
                return "状态基本正常，但有一些小问题需要注意。"
        elif level == 'medium':
            return "存在一些健康风险因素，建议及时调整。"
        else:
            return "健康风险较高，请立即采取措施改善！"
    
    def get_recommendations(self, activity_summary: Dict, environment_data: Dict) -> List[Dict]:
        """获取个性化建议"""
        recommendations = []
        
        # 基于活动的建议
        continuous_minutes = activity_summary.get('continuous_work_minutes', 0)
        focus_score = activity_summary.get('focus_score', 50)
        
        if continuous_minutes >= HEALTH_CONFIG['sedentary_warning_minutes']:
            recommendations.append({
                'category': '健康',
                'priority': 'high',
                'title': '建议休息',
                'message': f'您已连续工作 {continuous_minutes:.0f} 分钟，建议休息 5-10 分钟。',
                'action': '起身活动'
            })
        
        if focus_score < 40:
            recommendations.append({
                'category': '效率',
                'priority': 'medium',
                'title': '专注度偏低',
                'message': '当前专注度较低，可能需要调整状态或环境。',
                'action': '尝试使用番茄钟专注模式'
            })
        
        # 基于环境的建议
        sensors = environment_data.get('sensors', {})
        
        for sensor_name, sensor_data in sensors.items():
            status = sensor_data.get('status', 'normal')
            value = sensor_data.get('value', 0)
            
            if status != 'normal':
                if sensor_name == 'temperature':
                    if value < ENVIRONMENT_CONFIG['temperature']['optimal_min']:
                        recommendations.append({
                            'category': '环境',
                            'priority': status,
                            'title': '调节温度',
                            'message': f'当前温度 {value:.1f}°C 偏低，建议调高空调温度或增加衣物。',
                            'action': '调整空调温度'
                        })
                    else:
                        recommendations.append({
                            'category': '环境',
                            'priority': status,
                            'title': '调节温度',
                            'message': f'当前温度 {value:.1f}°C 偏高，建议调低空调温度或开窗通风。',
                            'action': '调整空调温度'
                        })
                
                elif sensor_name == 'humidity':
                    if value < ENVIRONMENT_CONFIG['humidity']['optimal_min']:
                        recommendations.append({
                            'category': '环境',
                            'priority': status,
                            'title': '增加湿度',
                            'message': f'当前湿度 {value:.1f}% 偏低，建议使用加湿器。',
                            'action': '开启加湿器'
                        })
                    else:
                        recommendations.append({
                            'category': '环境',
                            'priority': status,
                            'title': '降低湿度',
                            'message': f'当前湿度 {value:.1f}% 偏高，建议开启除湿功能。',
                            'action': '开启除湿机'
                        })
                
                elif sensor_name == 'light':
                    if value < ENVIRONMENT_CONFIG['light']['optimal_min']:
                        recommendations.append({
                            'category': '环境',
                            'priority': status,
                            'title': '增加光照',
                            'message': f'当前光照 {value:.0f} lux 偏暗，建议开启台灯。',
                            'action': '开启台灯'
                        })
                    else:
                        recommendations.append({
                            'category': '环境',
                            'priority': status,
                            'title': '减少光照',
                            'message': f'当前光照 {value:.0f} lux 偏强，建议拉上窗帘。',
                            'action': '调整窗帘'
                        })
                
                elif sensor_name == 'air_quality':
                    if value > ENVIRONMENT_CONFIG['air_quality']['optimal_max']:
                        recommendations.append({
                            'category': '环境',
                            'priority': status,
                            'title': '改善空气质量',
                            'message': f'当前空气质量 AQI:{value:.0f} 较差，建议开启净化器。',
                            'action': '开启空气净化器'
                        })
        
        # 按优先级排序
        priority_order = {'high': 0, 'danger': 0, 'warning': 1, 'medium': 1, 'info': 2}
        recommendations.sort(key=lambda x: priority_order.get(x['priority'], 2))
        
        return recommendations
    
    def reset_session(self):
        """重置会话"""
        self._session_start = datetime.now()
        self._last_hydration_reminder = datetime.now()
        self.cooldown.reset()


# 测试代码
if __name__ == "__main__":
    print("智能提醒引擎测试")
    print("-" * 60)
    
    # 创建提醒引擎
    engine = AlertEngine()
    
    # 模拟数据
    activity_summary = {
        'continuous_work_minutes': 75.0,
        'total_work_minutes': 180.0,
        'focus_score': 65,
        'is_active': True,
        'inactivity_seconds': 10
    }
    
    environment_data = {
        'sensors': {
            'temperature': {'value': 28.5, 'status': 'warning'},
            'humidity': {'value': 45.0, 'status': 'normal'},
            'light': {'value': 100.0, 'status': 'warning'},
            'air_quality': {'value': 60.0, 'status': 'warning'}
        }
    }
    
    # 注册回调
    def on_alert(alert):
        print(f"\n[提醒] [{alert['severity']}] {alert['title']}")
        print(f"  消息: {alert['message']}")
        print(f"  建议: {', '.join(alert['suggestions'][:2])}")
    
    engine.register_callback('alert', on_alert)
    
    # 检查提醒
    print("\n1. 测试提醒检测...")
    alerts = engine.check_all(activity_summary, environment_data)
    print(f"   检测到 {len(alerts)} 个潜在提醒")
    
    # 处理提醒
    print("\n2. 测试提醒发送...")
    sent_alerts = engine.process_alerts(activity_summary, environment_data)
    print(f"   发送了 {len(sent_alerts)} 个提醒")
    
    # 测试冷却机制
    print("\n3. 测试冷却机制...")
    alerts2 = engine.check_all(activity_summary, environment_data)
    print(f"   再次检测到 {len(alerts2)} 个潜在提醒")
    print(f"   由于冷却机制，应该不会发送重复提醒")
    
    # 测试健康风险等级
    print("\n4. 测试健康风险评估...")
    risk = engine.get_health_risk_level(activity_summary, environment_data)
    print(f"   风险等级: {risk['level']}")
    print(f"   风险分数: {risk['score']}/100")
    print(f"   评估: {risk['assessment']}")
    if risk['factors']:
        print("   风险因素:")
        for factor in risk['factors']:
            print(f"     - {factor['factor']}: +{factor['contribution']}分")
    
    # 测试个性化建议
    print("\n5. 测试个性化建议...")
    recommendations = engine.get_recommendations(activity_summary, environment_data)
    print(f"   共 {len(recommendations)} 条建议:")
    for rec in recommendations:
        print(f"     [{rec['category']}] {rec['title']}: {rec['message']}")
    
    print("\n测试完成!")
