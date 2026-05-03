# 智能工作环境调节与健康助手 - 报表生成模块
# 使用Matplotlib生成每日/每周环境与专注度报表

import os
import tempfile
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from collections import defaultdict

try:
    import matplotlib
    matplotlib.use('Agg')  # 使用非交互式后端
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False
    print("警告: matplotlib 库未安装，报表生成功能将不可用")
    print("请运行: pip install matplotlib")

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

from database import DatabaseManager
from config import UI_CONFIG


class ReportGenerator:
    """报表生成器"""
    
    def __init__(self, db: Optional[DatabaseManager] = None):
        self.db = db or DatabaseManager()
        
        # 颜色配置
        self.colors = {
            'temperature': '#FF6B6B',
            'humidity': '#4ECDC4',
            'light': '#FFE66D',
            'air_quality': '#95E1D3',
            'focus': '#6C5CE7',
            'activity': '#00B894',
            'work': '#E17055',
            'break': '#00B894',
            'normal': UI_CONFIG['colors']['normal'],
            'warning': UI_CONFIG['colors']['warning'],
            'danger': UI_CONFIG['colors']['danger']
        }
        
        # 字体配置（尝试使用中文字体）
        self._setup_font()
        
        # 临时目录
        self.temp_dir = tempfile.gettempdir()
    
    def _setup_font(self):
        """设置Matplotlib字体以支持中文"""
        if not MATPLOTLIB_AVAILABLE:
            return
        
        # 尝试设置中文字体
        plt.rcParams['axes.unicode_minus'] = False
        
        # 常见中文字体列表
        font_candidates = [
            'SimHei',           # 微软雅黑
            'Microsoft YaHei',  # 微软雅黑
            'SimSun',           # 宋体
            'KaiTi',            # 楷体
            'FangSong',         # 仿宋
            'Arial Unicode MS',
            'Noto Sans CJK SC',
            'WenQuanYi Micro Hei',
            'WenQuanYi Zen Hei',
        ]
        
        for font in font_candidates:
            try:
                plt.rcParams['font.sans-serif'] = [font] + plt.rcParams['font.sans-serif']
                # 测试字体是否可用
                fig = plt.figure(figsize=(1, 1))
                fig.text(0.5, 0.5, '测试', fontsize=12)
                plt.close(fig)
                break
            except Exception:
                continue
    
    def figure_to_image(self, fig: Figure) -> str:
        """将Matplotlib图表保存为临时图片文件"""
        if not MATPLOTLIB_AVAILABLE:
            return ""
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        filename = f"health_report_{timestamp}.png"
        filepath = os.path.join(self.temp_dir, filename)
        
        fig.savefig(filepath, dpi=150, bbox_inches='tight', 
                    facecolor='white', edgecolor='none')
        plt.close(fig)
        
        return filepath
    
    def generate_daily_environment_report(self, 
                                           date: Optional[datetime] = None,
                                           save_as_image: bool = True) -> Tuple[Optional[Figure], str]:
        """
        生成每日环境趋势报表
        返回: (Figure对象, 图片路径)
        """
        if not MATPLOTLIB_AVAILABLE:
            return None, ""
        
        if date is None:
            date = datetime.now()
        
        # 获取数据
        start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = date.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        env_data = self.db.get_environment_data(start_of_day, end_of_day, limit=10000)
        
        if not env_data:
            # 创建空图表
            fig, ax = plt.subplots(figsize=(12, 8))
            ax.text(0.5, 0.5, '暂无环境数据', 
                    horizontalalignment='center',
                    verticalalignment='center',
                    transform=ax.transAxes,
                    fontsize=14)
            ax.set_title(f'{date.strftime("%Y-%m-%d")} 环境趋势报告', fontsize=16, pad=20)
            if save_as_image:
                return fig, self.figure_to_image(fig)
            return fig, ""
        
        # 解析数据
        timestamps = []
        temperatures = []
        humidities = []
        lights = []
        air_qualities = []
        
        for record in env_data:
            try:
                ts = datetime.fromisoformat(record['timestamp'])
            except (ValueError, TypeError):
                try:
                    ts = datetime.strptime(str(record['timestamp']), '%Y-%m-%d %H:%M:%S')
                except (ValueError, TypeError):
                    continue
            
            timestamps.append(ts)
            temperatures.append(record['temperature'])
            humidities.append(record['humidity'])
            lights.append(record['light'])
            air_qualities.append(record['air_quality'])
        
        # 创建图表（4个子图）
        fig, axes = plt.subplots(4, 1, figsize=(14, 12), sharex=True)
        fig.suptitle(f'{date.strftime("%Y-%m-%d")} 环境趋势报告', fontsize=16, y=0.99)
        
        # 1. 温度图表
        ax1 = axes[0]
        ax1.plot(timestamps, temperatures, color=self.colors['temperature'], 
                 linewidth=2, label='温度 (°C)')
        ax1.axhline(y=20, color='gray', linestyle='--', alpha=0.5, label='最佳范围下限')
        ax1.axhline(y=26, color='gray', linestyle='--', alpha=0.5, label='最佳范围上限')
        ax1.fill_between(timestamps, 20, 26, alpha=0.1, color='green')
        ax1.set_ylabel('温度 (°C)', fontsize=11)
        ax1.legend(loc='upper right')
        ax1.grid(True, alpha=0.3)
        
        # 2. 湿度图表
        ax2 = axes[1]
        ax2.plot(timestamps, humidities, color=self.colors['humidity'], 
                 linewidth=2, label='湿度 (%)')
        ax2.axhline(y=40, color='gray', linestyle='--', alpha=0.5)
        ax2.axhline(y=60, color='gray', linestyle='--', alpha=0.5)
        ax2.fill_between(timestamps, 40, 60, alpha=0.1, color='green')
        ax2.set_ylabel('湿度 (%)', fontsize=11)
        ax2.legend(loc='upper right')
        ax2.grid(True, alpha=0.3)
        
        # 3. 光照图表
        ax3 = axes[2]
        ax3.plot(timestamps, lights, color=self.colors['light'], 
                 linewidth=2, label='光照 (lux)')
        ax3.axhline(y=300, color='gray', linestyle='--', alpha=0.5)
        ax3.axhline(y=500, color='gray', linestyle='--', alpha=0.5)
        ax3.fill_between(timestamps, 300, 500, alpha=0.1, color='green')
        ax3.set_ylabel('光照 (lux)', fontsize=11)
        ax3.legend(loc='upper right')
        ax3.grid(True, alpha=0.3)
        
        # 4. 空气质量图表
        ax4 = axes[3]
        ax4.plot(timestamps, air_qualities, color=self.colors['air_quality'], 
                 linewidth=2, label='空气质量 (AQI)')
        ax4.axhline(y=50, color='green', linestyle='--', alpha=0.5, label='优')
        ax4.axhline(y=100, color='orange', linestyle='--', alpha=0.5, label='良')
        ax4.axhline(y=150, color='red', linestyle='--', alpha=0.5, label='轻度污染')
        ax4.set_ylabel('空气质量 (AQI)', fontsize=11)
        ax4.set_xlabel('时间', fontsize=11)
        ax4.legend(loc='upper right')
        ax4.grid(True, alpha=0.3)
        
        # 格式化X轴时间
        for ax in axes:
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
            ax.xaxis.set_major_locator(mdates.HourLocator(interval=2))
        
        plt.tight_layout(rect=[0, 0, 1, 0.97])
        
        if save_as_image:
            return fig, self.figure_to_image(fig)
        
        return fig, ""
    
    def generate_daily_activity_report(self,
                                        date: Optional[datetime] = None,
                                        save_as_image: bool = True) -> Tuple[Optional[Figure], str]:
        """
        生成每日活动与专注度报表
        """
        if not MATPLOTLIB_AVAILABLE:
            return None, ""
        
        if date is None:
            date = datetime.now()
        
        start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = date.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        # 获取数据
        activity_data = self.db.get_activity_data(start_of_day, end_of_day, limit=10000)
        pomodoro_data = self.db.get_pomodoro_sessions(start_of_day, end_of_day)
        
        # 创建图表
        fig = plt.figure(figsize=(14, 12))
        fig.suptitle(f'{date.strftime("%Y-%m-%d")} 活动与专注度报告', fontsize=16, y=0.99)
        
        # 子图1: 专注度趋势
        ax1 = plt.subplot(3, 1, 1)
        
        if activity_data:
            timestamps = []
            focus_scores = []
            activity_intensities = []
            
            for record in activity_data:
                try:
                    ts = datetime.fromisoformat(record['timestamp'])
                except (ValueError, TypeError):
                    try:
                        ts = datetime.strptime(str(record['timestamp']), '%Y-%m-%d %H:%M:%S')
                    except (ValueError, TypeError):
                        continue
                
                timestamps.append(ts)
                focus_scores.append(record['focus_score'])
                activity_intensities.append(record['activity_intensity'] * 100)
            
            ax1.plot(timestamps, focus_scores, color=self.colors['focus'], 
                     linewidth=2, label='专注度分数')
            ax1.plot(timestamps, activity_intensities, color=self.colors['activity'], 
                     linewidth=1.5, alpha=0.7, label='活动强度')
            ax1.fill_between(timestamps, focus_scores, alpha=0.2, color=self.colors['focus'])
            ax1.set_ylabel('分数 (0-100)', fontsize=11)
            ax1.set_title('专注度与活动强度趋势', fontsize=12)
            ax1.legend(loc='upper right')
            ax1.grid(True, alpha=0.3)
            ax1.set_ylim(0, 105)
        else:
            ax1.text(0.5, 0.5, '暂无活动数据', ha='center', va='center', transform=ax1.transAxes)
        
        # 子图2: 番茄钟统计
        ax2 = plt.subplot(3, 1, 2)
        
        if pomodoro_data:
            # 统计各类型会话
            work_sessions = [s for s in pomodoro_data if s['session_type'] == 'work']
            short_break_sessions = [s for s in pomodoro_data if s['session_type'] == 'short_break']
            long_break_sessions = [s for s in pomodoro_data if s['session_type'] == 'long_break']
            
            completed_work = sum(1 for s in work_sessions if s['is_completed'])
            completed_short = sum(1 for s in short_break_sessions if s['is_completed'])
            completed_long = sum(1 for s in long_break_sessions if s['is_completed'])
            
            # 计算平均专注度
            focus_scores = [s['focus_score_avg'] for s in work_sessions 
                          if s['focus_score_avg'] is not None and s['is_completed']]
            avg_focus = sum(focus_scores) / len(focus_scores) if focus_scores else 0
            
            # 绘制饼图
            labels = ['完成工作', '完成短休息', '完成长休息', '中断']
            sizes = [completed_work, completed_short, completed_long, 
                    len(pomodoro_data) - completed_work - completed_short - completed_long]
            colors = [self.colors['work'], self.colors['break'], 
                     self.colors['light'], '#E74C3C']
            
            wedges, texts, autotexts = ax2.pie(sizes, labels=labels, colors=colors,
                                                autopct='%1.1f%%', startangle=90)
            ax2.set_title(f'番茄钟统计 (共完成 {completed_work} 个工作周期)\n平均专注度: {avg_focus:.0f} 分', fontsize=12)
            ax2.axis('equal')
        else:
            ax2.text(0.5, 0.5, '暂无番茄钟数据', ha='center', va='center', transform=ax2.transAxes)
            ax2.set_title('番茄钟统计', fontsize=12)
        
        # 子图3: 应用使用统计
        ax3 = plt.subplot(3, 1, 3)
        
        app_usage = self.db.get_app_usage_summary(start_of_day, end_of_day)
        
        if app_usage and len(app_usage) > 0:
            # 取前8个应用
            top_apps = app_usage[:8]
            app_names = [a['process_name'] for a in top_apps]
            durations = [a['total_duration_seconds'] / 60 for a in top_apps]  # 转换为分钟
            
            y_pos = range(len(app_names))
            bars = ax3.barh(y_pos, durations, color=plt.cm.Paired(range(len(app_names))))
            
            ax3.set_yticks(y_pos)
            ax3.set_yticklabels(app_names)
            ax3.invert_yaxis()
            ax3.set_xlabel('使用时长 (分钟)', fontsize=11)
            ax3.set_title('应用使用统计', fontsize=12)
            
            # 在条形上显示数值
            for bar in bars:
                width = bar.get_width()
                ax3.text(width + 1, bar.get_y() + bar.get_height()/2,
                        f'{width:.1f} 分钟', va='center')
        else:
            ax3.text(0.5, 0.5, '暂无应用使用数据', ha='center', va='center', transform=ax3.transAxes)
            ax3.set_title('应用使用统计', fontsize=12)
        
        plt.tight_layout(rect=[0, 0, 1, 0.97])
        
        if save_as_image:
            return fig, self.figure_to_image(fig)
        
        return fig, ""
    
    def generate_weekly_summary_report(self,
                                        end_date: Optional[datetime] = None,
                                        save_as_image: bool = True) -> Tuple[Optional[Figure], str]:
        """
        生成每周汇总报表
        """
        if not MATPLOTLIB_AVAILABLE:
            return None, ""
        
        if end_date is None:
            end_date = datetime.now()
        
        start_date = end_date - timedelta(days=6)
        
        # 创建图表
        fig = plt.figure(figsize=(16, 14))
        fig.suptitle(f'每周汇总报告 ({start_date.strftime("%m-%d")} - {end_date.strftime("%m-%d")})', 
                     fontsize=16, y=0.99)
        
        # 准备每日数据
        daily_data = []
        for i in range(7):
            date = start_date + timedelta(days=i)
            env_summary = self.db.get_daily_environment_summary(date)
            activity_summary = self.db.get_daily_activity_summary(date)
            pomodoro_summary = self.db.get_daily_pomodoro_summary(date)
            
            daily_data.append({
                'date': date,
                'date_str': date.strftime('%m-%d'),
                'weekday': ['一', '二', '三', '四', '五', '六', '日'][date.weekday()],
                'env': env_summary,
                'activity': activity_summary,
                'pomodoro': pomodoro_summary
            })
        
        # 子图1: 环境指标周趋势
        ax1 = plt.subplot(3, 2, 1)
        
        dates = [d['date'] for d in daily_data]
        date_labels = [f"{d['date_str']}\n周{d['weekday']}" for d in daily_data]
        
        avg_temps = [d['env'].get('avg_temperature', 0) for d in daily_data]
        avg_humidities = [d['env'].get('avg_humidity', 0) for d in daily_data]
        avg_light = [d['env'].get('avg_light', 0) for d in daily_data]
        avg_air = [d['env'].get('avg_air_quality', 0) for d in daily_data]
        
        x = range(len(dates))
        width = 0.2
        
        ax1.bar([xi - 1.5*width for xi in x], avg_temps, width, 
                label='平均温度(°C)', color=self.colors['temperature'])
        ax1.bar([xi - 0.5*width for xi in x], avg_humidities, width, 
                label='平均湿度(%)', color=self.colors['humidity'])
        ax1.bar([xi + 0.5*width for xi in x], [l/10 for l in avg_light], width, 
                label='平均光照/10(lux)', color=self.colors['light'])
        ax1.bar([xi + 1.5*width for xi in x], avg_air, width, 
                label='平均AQI', color=self.colors['air_quality'])
        
        ax1.set_xticks(x)
        ax1.set_xticklabels(date_labels)
        ax1.set_title('环境指标周趋势', fontsize=12)
        ax1.legend(loc='upper right', fontsize=8)
        ax1.grid(True, alpha=0.3, axis='y')
        
        # 子图2: 专注度周趋势
        ax2 = plt.subplot(3, 2, 2)
        
        avg_focus = [d['activity'].get('avg_focus_score', 0) for d in daily_data]
        total_key = [d['activity'].get('total_key_presses', 0) for d in daily_data]
        total_clicks = [d['activity'].get('total_mouse_clicks', 0) for d in daily_data]
        
        ax2.plot(x, avg_focus, 'o-', color=self.colors['focus'], 
                 linewidth=2, markersize=8, label='平均专注度')
        ax2.set_xticks(x)
        ax2.set_xticklabels(date_labels)
        ax2.set_ylabel('专注度分数', fontsize=10, color=self.colors['focus'])
        ax2.tick_params(axis='y', labelcolor=self.colors['focus'])
        ax2.set_ylim(0, 105)
        ax2.grid(True, alpha=0.3)
        
        # 双Y轴显示活动量
        ax2_twin = ax2.twinx()
        ax2_twin.bar(x, [k/100 for k in total_key], width=0.3, 
                     alpha=0.5, label='按键/100', color=self.colors['activity'])
        ax2_twin.set_ylabel('活动量', fontsize=10, color=self.colors['activity'])
        ax2_twin.tick_params(axis='y', labelcolor=self.colors['activity'])
        
        ax2.set_title('专注度与活动量周趋势', fontsize=12)
        lines1, labels1 = ax2.get_legend_handles_labels()
        lines2, labels2 = ax2_twin.get_legend_handles_labels()
        ax2.legend(lines1 + lines2, labels1 + labels2, loc='upper right', fontsize=8)
        
        # 子图3: 番茄钟周统计
        ax3 = plt.subplot(3, 2, 3)
        
        work_sessions = [d['pomodoro'].get('work_sessions', 0) for d in daily_data]
        completed = [d['pomodoro'].get('completed_sessions', 0) for d in daily_data]
        
        ax3.bar(x, work_sessions, width=0.6, label='总会话', color='lightgray')
        ax3.bar(x, completed, width=0.6, label='完成会话', color=self.colors['work'])
        
        ax3.set_xticks(x)
        ax3.set_xticklabels(date_labels)
        ax3.set_title('番茄钟会话统计', fontsize=12)
        ax3.legend(loc='upper right')
        ax3.grid(True, alpha=0.3, axis='y')
        
        # 子图4: 每日健康评分
        ax4 = plt.subplot(3, 2, 4)
        
        # 计算每日综合评分
        daily_scores = []
        for d in daily_data:
            env_score = d['env'].get('avg_quality_score', 50) or 50
            focus_score = d['activity'].get('avg_focus_score', 50) or 50
            pomodoro_score = min(d['pomodoro'].get('completed_sessions', 0) * 10, 40)
            
            # 综合评分
            total = (env_score * 0.3 + focus_score * 0.5 + pomodoro_score * 0.2)
            daily_scores.append(min(total, 100))
        
        colors = [self.colors['normal'] if s >= 70 else 
                  self.colors['warning'] if s >= 40 else self.colors['danger'] 
                  for s in daily_scores]
        
        bars = ax4.bar(x, daily_scores, color=colors, width=0.6)
        ax4.axhline(y=70, color='green', linestyle='--', alpha=0.5, label='良好')
        ax4.axhline(y=40, color='orange', linestyle='--', alpha=0.5, label='一般')
        
        ax4.set_xticks(x)
        ax4.set_xticklabels(date_labels)
        ax4.set_ylabel('健康评分 (0-100)', fontsize=10)
        ax4.set_ylim(0, 105)
        ax4.set_title('每日健康综合评分', fontsize=12)
        ax4.legend(loc='upper right')
        ax4.grid(True, alpha=0.3, axis='y')
        
        # 在柱子上显示分数
        for bar, score in zip(bars, daily_scores):
            ax4.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 2,
                    f'{score:.0f}', ha='center', fontsize=9)
        
        # 子图5: 每周总结文本
        ax5 = plt.subplot(3, 1, 3)
        ax5.axis('off')
        
        # 计算统计数据
        total_work_sessions = sum(d['pomodoro'].get('work_sessions', 0) for d in daily_data)
        total_completed = sum(d['pomodoro'].get('completed_sessions', 0) for d in daily_data)
        avg_focus_week = sum(d['activity'].get('avg_focus_score', 50) or 50 for d in daily_data) / 7
        avg_env_week = sum(d['env'].get('avg_quality_score', 50) or 50 for d in daily_data) / 7
        
        summary_text = f"""
        ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
                              本周工作总结
        ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        
        📊 核心指标:
           • 番茄钟完成: {total_completed} / {total_work_sessions} 个工作周期
           • 平均专注度: {avg_focus_week:.1f} 分
           • 平均环境质量: {avg_env_week:.1f} 分
           • 周健康评分: {sum(daily_scores)/7:.1f} 分
        
        💡 改善建议:
        """
        
        # 生成建议
        suggestions = []
        if avg_focus_week < 50:
            suggestions.append("• 专注度偏低，建议使用番茄钟保持专注，减少干扰")
        if avg_env_week < 60:
            suggestions.append("• 环境质量有待改善，注意调节温湿度和空气质量")
        if total_completed < 10:
            suggestions.append("• 建议增加番茄钟使用，建立规律的工作休息节奏")
        if not suggestions:
            suggestions.append("• 继续保持当前的良好工作习惯！")
        
        summary_text += "\n".join(suggestions)
        summary_text += f"""
        
        ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
                              报告生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}
        ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        """
        
        ax5.text(0.02, 0.98, summary_text, transform=ax5.transAxes,
                 fontsize=11, verticalalignment='top',
                 fontfamily='monospace',
                 bbox=dict(boxstyle='round', facecolor='#f8f9fa', edgecolor='#dee2e6'))
        
        plt.tight_layout(rect=[0, 0, 1, 0.97])
        
        if save_as_image:
            return fig, self.figure_to_image(fig)
        
        return fig, ""
    
    def generate_all_reports(self, date: Optional[datetime] = None) -> Dict:
        """
        生成所有报表
        返回: {'daily_environment': 路径, 'daily_activity': 路径, 'weekly_summary': 路径}
        """
        if not MATPLOTLIB_AVAILABLE:
            return {}
        
        reports = {}
        
        # 生成每日环境报表
        _, env_path = self.generate_daily_environment_report(date, save_as_image=True)
        if env_path:
            reports['daily_environment'] = env_path
        
        # 生成每日活动报表
        _, activity_path = self.generate_daily_activity_report(date, save_as_image=True)
        if activity_path:
            reports['daily_activity'] = activity_path
        
        # 生成每周汇总报表
        _, weekly_path = self.generate_weekly_summary_report(date, save_as_image=True)
        if weekly_path:
            reports['weekly_summary'] = weekly_path
        
        return reports


# 测试代码
if __name__ == "__main__":
    print("报表生成器测试")
    print("-" * 60)
    
    if not MATPLOTLIB_AVAILABLE:
        print("错误: matplotlib 未安装，无法测试报表生成")
        exit(1)
    
    # 创建报表生成器
    generator = ReportGenerator()
    
    print("\n1. 生成每日环境报表...")
    fig1, path1 = generator.generate_daily_environment_report()
    if path1:
        print(f"   报表已保存: {path1}")
    else:
        print("   生成失败或无数据")
    
    print("\n2. 生成每日活动报表...")
    fig2, path2 = generator.generate_daily_activity_report()
    if path2:
        print(f"   报表已保存: {path2}")
    else:
        print("   生成失败或无数据")
    
    print("\n3. 生成每周汇总报表...")
    fig3, path3 = generator.generate_weekly_summary_report()
    if path3:
        print(f"   报表已保存: {path3}")
    else:
        print("   生成失败或无数据")
    
    print("\n测试完成!")
