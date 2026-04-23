#!/usr/bin/env python3
"""
Log Analysis Script for System Monitor
Analyzes collected data to identify patterns before system reboots
"""

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import argparse
import glob
import os
from datetime import datetime, timedelta
import numpy as np

class LogAnalyzer:
    def __init__(self, log_dir="/var/log/system_monitor"):
        self.log_dir = log_dir
        self.df = None
        
    def load_data(self, days=7):
        """Load CSV data from the last N days"""
        csv_files = glob.glob(os.path.join(self.log_dir, "system_metrics_*.csv"))
        
        if not csv_files:
            print(f"No CSV files found in {self.log_dir}")
            return False
            
        print(f"Found {len(csv_files)} CSV files")
        
        # Load and combine all CSV files
        dfs = []
        for file in csv_files:
            try:
                df = pd.read_csv(file)
                dfs.append(df)
                print(f"Loaded {len(df)} records from {os.path.basename(file)}")
            except Exception as e:
                print(f"Error loading {file}: {e}")
        
        if not dfs:
            print("No valid data loaded")
            return False
            
        self.df = pd.concat(dfs, ignore_index=True)
        
        # Convert timestamp to datetime
        self.df['timestamp'] = pd.to_datetime(self.df['timestamp'])
        
        # Filter to last N days
        cutoff_date = datetime.now() - timedelta(days=days)
        self.df = self.df[self.df['timestamp'] >= cutoff_date]
        
        # Sort by timestamp
        self.df = self.df.sort_values('timestamp').reset_index(drop=True)
        
        print(f"Total records loaded: {len(self.df)}")
        print(f"Date range: {self.df['timestamp'].min()} to {self.df['timestamp'].max()}")
        
        return True
    
    def detect_system_events(self):
        """Detect potential system events from uptime resets"""
        if self.df is None or len(self.df) < 2:
            return []
            
        events = []
        
        # Look for significant drops in uptime (indicating reboots)
        uptime_diff = self.df['system_uptime_hours'].diff()
        reboot_mask = uptime_diff < -1  # Uptime decreased by more than 1 hour
        
        reboot_indices = self.df[reboot_mask].index.tolist()
        
        for idx in reboot_indices:
            if idx > 0:
                event_time = self.df.loc[idx, 'timestamp']
                prev_uptime = self.df.loc[idx-1, 'system_uptime_hours']
                events.append({
                    'type': 'reboot',
                    'timestamp': event_time,
                    'previous_uptime_hours': prev_uptime
                })
        
        print(f"Detected {len(events)} potential reboot events")
        return events
    
    def analyze_pre_event_conditions(self, events, lookback_minutes=30):
        """Analyze conditions before each detected event"""
        if not events:
            return
            
        print(f"\n=== Analysis of Conditions Before Events (last {lookback_minutes} minutes) ===")
        
        for i, event in enumerate(events):
            print(f"\nEvent {i+1}: {event['type']} at {event['timestamp']}")
            
            # Get data from lookback period before event
            start_time = event['timestamp'] - timedelta(minutes=lookback_minutes)
            end_time = event['timestamp']
            
            pre_event_data = self.df[
                (self.df['timestamp'] >= start_time) & 
                (self.df['timestamp'] <= end_time)
            ]
            
            if len(pre_event_data) == 0:
                print("  No data available for pre-event analysis")
                continue
                
            print(f"  Data points in analysis window: {len(pre_event_data)}")
            
            # Analyze key metrics
            metrics = {
                'cpu_temp_c': 'CPU Temperature (°C)',
                'cpu_usage_percent': 'CPU Usage (%)',
                'memory_usage_percent': 'Memory Usage (%)',
                'gpu_temp_c': 'GPU Temperature (°C)',
                'load_avg_5min': '5-min Load Average'
            }
            
            for metric, label in metrics.items():
                if metric in pre_event_data.columns:
                    values = pre_event_data[metric].dropna()
                    if len(values) > 0:
                        print(f"  {label}:")
                        print(f"    Max: {values.max():.2f}")
                        print(f"    Mean: {values.mean():.2f}")
                        print(f"    Final: {values.iloc[-1]:.2f}")
                        
                        # Check for spikes
                        if len(values) > 1:
                            spike = values.max() - values.mean()
                            if spike > values.std() * 2:
                                print(f"    *** SPIKE DETECTED: {spike:.2f} above mean ***")
    
    def create_plots(self, output_dir="./plots"):
        """Create visualization plots"""
        if self.df is None:
            print("No data loaded")
            return
            
        os.makedirs(output_dir, exist_ok=True)
        
        # Set style
        plt.style.use('seaborn-v0_8')
        
        # 1. Temperature trends
        fig, axes = plt.subplots(2, 1, figsize=(15, 10))
        
        # CPU Temperature
        axes[0].plot(self.df['timestamp'], self.df['cpu_temp_c'], 
                    label='CPU Temp', color='red', alpha=0.7)
        axes[0].axhline(y=85, color='red', linestyle='--', alpha=0.5, label='Critical (85°C)')
        axes[0].set_ylabel('Temperature (°C)')
        axes[0].set_title('CPU Temperature Over Time')
        axes[0].legend()
        axes[0].grid(True, alpha=0.3)
        
        # GPU Temperature
        if 'gpu_temp_c' in self.df.columns:
            gpu_temps = self.df['gpu_temp_c'].dropna()
            if len(gpu_temps) > 0:
                axes[1].plot(self.df['timestamp'], self.df['gpu_temp_c'], 
                           label='GPU Temp', color='blue', alpha=0.7)
                axes[1].axhline(y=90, color='blue', linestyle='--', alpha=0.5, label='Critical (90°C)')
        
        axes[1].set_ylabel('Temperature (°C)')
        axes[1].set_xlabel('Time')
        axes[1].set_title('GPU Temperature Over Time')
        axes[1].legend()
        axes[1].grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.savefig(os.path.join(output_dir, 'temperature_trends.png'), dpi=300, bbox_inches='tight')
        plt.close()
        
        # 2. System Load and Memory
        fig, axes = plt.subplots(3, 1, figsize=(15, 12))
        
        # CPU Usage
        axes[0].plot(self.df['timestamp'], self.df['cpu_usage_percent'], 
                    color='orange', alpha=0.7)
        axes[0].set_ylabel('CPU Usage (%)')
        axes[0].set_title('CPU Usage Over Time')
        axes[0].grid(True, alpha=0.3)
        
        # Memory Usage
        axes[1].plot(self.df['timestamp'], self.df['memory_usage_percent'], 
                    color='green', alpha=0.7)
        axes[1].axhline(y=95, color='red', linestyle='--', alpha=0.5, label='Critical (95%)')
        axes[1].set_ylabel('Memory Usage (%)')
        axes[1].set_title('Memory Usage Over Time')
        axes[1].legend()
        axes[1].grid(True, alpha=0.3)
        
        # Load Average
        axes[2].plot(self.df['timestamp'], self.df['load_avg_1min'], 
                    label='1 min', alpha=0.7)
        axes[2].plot(self.df['timestamp'], self.df['load_avg_5min'], 
                    label='5 min', alpha=0.7)
        axes[2].plot(self.df['timestamp'], self.df['load_avg_15min'], 
                    label='15 min', alpha=0.7)
        axes[2].set_ylabel('Load Average')
        axes[2].set_xlabel('Time')
        axes[2].set_title('System Load Average Over Time')
        axes[2].legend()
        axes[2].grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.savefig(os.path.join(output_dir, 'system_metrics.png'), dpi=300, bbox_inches='tight')
        plt.close()
        
        # 3. Correlation matrix
        numeric_columns = self.df.select_dtypes(include=[np.number]).columns
        correlation_cols = [col for col in numeric_columns if col in [
            'cpu_temp_c', 'cpu_usage_percent', 'memory_usage_percent',
            'gpu_temp_c', 'load_avg_5min', 'disk_usage_percent'
        ]]
        
        if len(correlation_cols) > 1:
            plt.figure(figsize=(10, 8))
            correlation_matrix = self.df[correlation_cols].corr()
            sns.heatmap(correlation_matrix, annot=True, cmap='coolwarm', center=0)
            plt.title('Metric Correlation Matrix')
            plt.tight_layout()
            plt.savefig(os.path.join(output_dir, 'correlation_matrix.png'), dpi=300, bbox_inches='tight')
            plt.close()
        
        print(f"Plots saved to {output_dir}/")
    
    def generate_summary_report(self):
        """Generate a summary report"""
        if self.df is None:
            return
            
        print("\n" + "="*60)
        print("SYSTEM MONITORING SUMMARY REPORT")
        print("="*60)
        
        # Basic stats
        print(f"Monitoring period: {self.df['timestamp'].min()} to {self.df['timestamp'].max()}")
        print(f"Total data points: {len(self.df)}")
        print(f"Monitoring duration: {(self.df['timestamp'].max() - self.df['timestamp'].min()).total_seconds() / 3600:.1f} hours")
        
        # Temperature statistics
        if 'cpu_temp_c' in self.df.columns:
            cpu_temps = self.df['cpu_temp_c'].dropna()
            if len(cpu_temps) > 0:
                print(f"\nCPU Temperature:")
                print(f"  Average: {cpu_temps.mean():.1f}°C")
                print(f"  Maximum: {cpu_temps.max():.1f}°C")
                print(f"  > 80°C: {(cpu_temps > 80).sum()} times ({(cpu_temps > 80).mean()*100:.1f}%)")
                print(f"  > 85°C: {(cpu_temps > 85).sum()} times ({(cpu_temps > 85).mean()*100:.1f}%)")
        
        if 'gpu_temp_c' in self.df.columns:
            gpu_temps = self.df['gpu_temp_c'].dropna()
            if len(gpu_temps) > 0:
                print(f"\nGPU Temperature:")
                print(f"  Average: {gpu_temps.mean():.1f}°C")
                print(f"  Maximum: {gpu_temps.max():.1f}°C")
                print(f"  > 85°C: {(gpu_temps > 85).sum()} times ({(gpu_temps > 85).mean()*100:.1f}%)")
                print(f"  > 90°C: {(gpu_temps > 90).sum()} times ({(gpu_temps > 90).mean()*100:.1f}%)")
        
        # Memory statistics
        if 'memory_usage_percent' in self.df.columns:
            mem_usage = self.df['memory_usage_percent'].dropna()
            print(f"\nMemory Usage:")
            print(f"  Average: {mem_usage.mean():.1f}%")
            print(f"  Maximum: {mem_usage.max():.1f}%")
            print(f"  > 90%: {(mem_usage > 90).sum()} times ({(mem_usage > 90).mean()*100:.1f}%)")
            print(f"  > 95%: {(mem_usage > 95).sum()} times ({(mem_usage > 95).mean()*100:.1f}%)")
        
        # System load
        if 'load_avg_5min' in self.df.columns:
            load_avg = self.df['load_avg_5min'].dropna()
            print(f"\nSystem Load (5-min average):")
            print(f"  Average: {load_avg.mean():.2f}")
            print(f"  Maximum: {load_avg.max():.2f}")

def main():
    parser = argparse.ArgumentParser(description="Analyze system monitoring logs")
    parser.add_argument('-d', '--log-dir', default='/var/log/system_monitor',
                       help='Directory containing log files')
    parser.add_argument('-o', '--output-dir', default='./plots',
                       help='Directory to save plots')
    parser.add_argument('--days', type=int, default=7,
                       help='Number of days of data to analyze')
    parser.add_argument('--no-plots', action='store_true',
                       help='Skip generating plots')
    
    args = parser.parse_args()
    
    analyzer = LogAnalyzer(args.log_dir)
    
    if not analyzer.load_data(days=args.days):
        return
    
    # Detect events and analyze
    events = analyzer.detect_system_events()
    analyzer.analyze_pre_event_conditions(events)
    
    # Generate summary
    analyzer.generate_summary_report()
    
    # Create plots
    if not args.no_plots:
        analyzer.create_plots(args.output_dir)

if __name__ == "__main__":
    main()