#!/usr/bin/env python3
"""
System Monitor for Ubuntu 24.04 - Random Reboot Troubleshooting
Monitors CPU temp/voltage/utilization, GPU metrics, and system health
"""

import os
import time
import psutil
import subprocess
import json
import logging
import signal
import sys
from datetime import datetime
from pathlib import Path

# Configure logging
log_dir = Path("/var/log/system_monitor")
log_dir.mkdir(exist_ok=True, parents=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_dir / "system_monitor.log"),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

class SystemMonitor:
    def __init__(self, interval=5):
        self.interval = interval
        self.running = True
        self.csv_file = log_dir / f"system_metrics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        self.init_csv()
        
    def init_csv(self):
        """Initialize CSV file with headers"""
        headers = [
            "timestamp",
            "cpu_temp_c", "cpu_usage_percent", "cpu_freq_mhz",
            "cpu_voltage", "cpu_power_watts",
            "memory_usage_percent", "memory_available_gb",
            "gpu_temp_c", "gpu_usage_percent", "gpu_memory_usage_percent",
            "gpu_power_watts", "gpu_voltage",
            "system_uptime_hours", "load_avg_1min", "load_avg_5min", "load_avg_15min",
            "disk_usage_percent", "network_bytes_sent", "network_bytes_recv",
            "thermal_zone_temps", "fan_speeds", "power_supply_status"
        ]
        
        with open(self.csv_file, 'w') as f:
            f.write(",".join(headers) + "\n")
        
        logger.info(f"CSV logging initialized: {self.csv_file}")

    def get_cpu_temperature(self):
        """Get CPU temperature from sensors"""
        try:
            # Try lm-sensors first
            result = subprocess.run(['sensors', '-A'], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                lines = result.stdout.split('\n')
                for line in lines:
                    if 'Core' in line and '°C' in line:
                        # Extract temperature value
                        temp_str = line.split(':')[1].strip().split('°C')[0]
                        temp_str = temp_str.split('+')[1] if '+' in temp_str else temp_str
                        return float(temp_str)
            
            # Fallback to thermal zone
            thermal_files = list(Path('/sys/class/thermal').glob('thermal_zone*/temp'))
            if thermal_files:
                with open(thermal_files[0]) as f:
                    return int(f.read().strip()) / 1000
                    
        except Exception as e:
            logger.warning(f"Failed to get CPU temperature: {e}")
            
        return None

    def get_cpu_voltage(self):
        """Get CPU voltage information"""
        try:
            # Try to get voltage from sensors
            result = subprocess.run(['sensors', '-A'], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                lines = result.stdout.split('\n')
                for line in lines:
                    if 'Vcore' in line or 'CPU' in line and 'V' in line:
                        # Extract voltage value
                        parts = line.split(':')[1].strip().split()
                        for part in parts:
                            if 'V' in part and not '°' in part:
                                return float(part.replace('V', ''))
        except Exception as e:
            logger.warning(f"Failed to get CPU voltage: {e}")
            
        return None

    def get_cpu_power(self):
        """Get CPU power consumption"""
        try:
            # Check for RAPL (Running Average Power Limit) interface
            rapl_paths = list(Path('/sys/class/powercap').glob('intel-rapl*/*/energy_uj'))
            if rapl_paths:
                with open(rapl_paths[0]) as f:
                    energy_uj = int(f.read().strip())
                    return energy_uj / 1000000  # Convert to watts (approximate)
        except Exception as e:
            logger.warning(f"Failed to get CPU power: {e}")
            
        return None

    def get_gpu_info(self):
        """Get GPU information using nvidia-smi"""
        try:
            # Try NVIDIA first
            result = subprocess.run([
                'nvidia-smi', '--query-gpu=temperature.gpu,utilization.gpu,utilization.memory,power.draw,voltage.graphics',
                '--format=csv,noheader,nounits'
            ], capture_output=True, text=True, timeout=10)
            
            if result.returncode == 0:
                values = result.stdout.strip().split(', ')
                return {
                    'temp': float(values[0]) if values[0] != '[Not Supported]' else None,
                    'usage': float(values[1]) if values[1] != '[Not Supported]' else None,
                    'memory_usage': float(values[2]) if values[2] != '[Not Supported]' else None,
                    'power': float(values[3]) if values[3] != '[Not Supported]' else None,
                    'voltage': float(values[4]) if values[4] != '[Not Supported]' else None
                }
        except Exception as e:
            logger.debug(f"NVIDIA GPU not found or error: {e}")
        
        # Try AMD GPU
        try:
            amd_temp_path = Path('/sys/class/drm/card0/device/hwmon/hwmon0/temp1_input')
            if amd_temp_path.exists():
                with open(amd_temp_path) as f:
                    temp = int(f.read().strip()) / 1000
                return {'temp': temp, 'usage': None, 'memory_usage': None, 'power': None, 'voltage': None}
        except Exception as e:
            logger.debug(f"AMD GPU not found or error: {e}")
            
        return {'temp': None, 'usage': None, 'memory_usage': None, 'power': None, 'voltage': None}

    def get_thermal_zones(self):
        """Get all thermal zone temperatures"""
        temps = []
        try:
            thermal_zones = list(Path('/sys/class/thermal').glob('thermal_zone*'))
            for zone in thermal_zones:
                temp_file = zone / 'temp'
                if temp_file.exists():
                    with open(temp_file) as f:
                        temp = int(f.read().strip()) / 1000
                        temps.append(temp)
        except Exception as e:
            logger.warning(f"Failed to get thermal zones: {e}")
        
        return temps

    def get_fan_speeds(self):
        """Get fan speeds"""
        speeds = []
        try:
            # Try sensors command
            result = subprocess.run(['sensors'], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                lines = result.stdout.split('\n')
                for line in lines:
                    if 'fan' in line.lower() and 'RPM' in line:
                        parts = line.split(':')[1].strip().split()
                        for part in parts:
                            if 'RPM' in part:
                                speed = part.replace('RPM', '').replace(',', '')
                                try:
                                    speeds.append(int(speed))
                                except ValueError:
                                    pass
        except Exception as e:
            logger.warning(f"Failed to get fan speeds: {e}")
        
        return speeds

    def get_power_supply_status(self):
        """Get power supply status"""
        try:
            ps_path = Path('/sys/class/power_supply')
            if ps_path.exists():
                supplies = []
                for supply in ps_path.iterdir():
                    status_file = supply / 'status'
                    if status_file.exists():
                        with open(status_file) as f:
                            status = f.read().strip()
                            supplies.append(f"{supply.name}:{status}")
                return ";".join(supplies)
        except Exception as e:
            logger.warning(f"Failed to get power supply status: {e}")
        
        return "unknown"

    def collect_metrics(self):
        """Collect all system metrics"""
        timestamp = datetime.now().isoformat()
        
        # CPU metrics
        cpu_temp = self.get_cpu_temperature()
        cpu_usage = psutil.cpu_percent(interval=1)
        cpu_freq = psutil.cpu_freq()
        cpu_voltage = self.get_cpu_voltage()
        cpu_power = self.get_cpu_power()
        
        # Memory metrics
        memory = psutil.virtual_memory()
        
        # GPU metrics
        gpu_info = self.get_gpu_info()
        
        # System metrics
        uptime = time.time() - psutil.boot_time()
        load_avg = os.getloadavg()
        
        # Disk usage
        disk = psutil.disk_usage('/')
        
        # Network
        net_io = psutil.net_io_counters()
        
        # Thermal and cooling
        thermal_temps = self.get_thermal_zones()
        fan_speeds = self.get_fan_speeds()
        power_status = self.get_power_supply_status()
        
        metrics = {
            "timestamp": timestamp,
            "cpu_temp_c": cpu_temp,
            "cpu_usage_percent": cpu_usage,
            "cpu_freq_mhz": cpu_freq.current if cpu_freq else None,
            "cpu_voltage": cpu_voltage,
            "cpu_power_watts": cpu_power,
            "memory_usage_percent": memory.percent,
            "memory_available_gb": memory.available / (1024**3),
            "gpu_temp_c": gpu_info['temp'],
            "gpu_usage_percent": gpu_info['usage'],
            "gpu_memory_usage_percent": gpu_info['memory_usage'],
            "gpu_power_watts": gpu_info['power'],
            "gpu_voltage": gpu_info['voltage'],
            "system_uptime_hours": uptime / 3600,
            "load_avg_1min": load_avg[0],
            "load_avg_5min": load_avg[1],
            "load_avg_15min": load_avg[2],
            "disk_usage_percent": disk.percent,
            "network_bytes_sent": net_io.bytes_sent,
            "network_bytes_recv": net_io.bytes_recv,
            "thermal_zone_temps": ";".join(map(str, thermal_temps)),
            "fan_speeds": ";".join(map(str, fan_speeds)),
            "power_supply_status": power_status
        }
        
        return metrics

    def log_metrics(self, metrics):
        """Log metrics to CSV file"""
        values = []
        for key in [
            "timestamp", "cpu_temp_c", "cpu_usage_percent", "cpu_freq_mhz",
            "cpu_voltage", "cpu_power_watts", "memory_usage_percent", 
            "memory_available_gb", "gpu_temp_c", "gpu_usage_percent",
            "gpu_memory_usage_percent", "gpu_power_watts", "gpu_voltage",
            "system_uptime_hours", "load_avg_1min", "load_avg_5min", 
            "load_avg_15min", "disk_usage_percent", "network_bytes_sent",
            "network_bytes_recv", "thermal_zone_temps", "fan_speeds", 
            "power_supply_status"
        ]:
            value = metrics.get(key, "")
            if value is None:
                value = ""
            values.append(str(value))
        
        with open(self.csv_file, 'a') as f:
            f.write(",".join(values) + "\n")

    def check_critical_conditions(self, metrics):
        """Check for critical conditions that might cause reboots"""
        alerts = []
        
        # Temperature checks
        if metrics.get('cpu_temp_c') and metrics['cpu_temp_c'] > 85:
            alerts.append(f"HIGH CPU TEMP: {metrics['cpu_temp_c']:.1f}°C")
        
        if metrics.get('gpu_temp_c') and metrics['gpu_temp_c'] > 90:
            alerts.append(f"HIGH GPU TEMP: {metrics['gpu_temp_c']:.1f}°C")
        
        # Memory check
        if metrics.get('memory_usage_percent', 0) > 95:
            alerts.append(f"HIGH MEMORY USAGE: {metrics['memory_usage_percent']:.1f}%")
        
        # Load average check
        cpu_count = psutil.cpu_count()
        if metrics.get('load_avg_5min', 0) > cpu_count * 2:
            alerts.append(f"HIGH LOAD: {metrics['load_avg_5min']:.2f} (CPUs: {cpu_count})")
        
        # Disk space check
        if metrics.get('disk_usage_percent', 0) > 95:
            alerts.append(f"HIGH DISK USAGE: {metrics['disk_usage_percent']:.1f}%")
        
        if alerts:
            alert_msg = f"CRITICAL CONDITIONS DETECTED: {', '.join(alerts)}"
            logger.warning(alert_msg)
            
            # Log to separate alert file
            alert_file = log_dir / "critical_alerts.log"
            with open(alert_file, 'a') as f:
                f.write(f"{metrics['timestamp']} - {alert_msg}\n")

    def signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        logger.info(f"Received signal {signum}, shutting down...")
        self.running = False

    def run(self):
        """Main monitoring loop"""
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
        
        logger.info(f"Starting system monitoring (interval: {self.interval}s)")
        logger.info(f"Logging to: {self.csv_file}")
        
        try:
            while self.running:
                try:
                    metrics = self.collect_metrics()
                    self.log_metrics(metrics)
                    self.check_critical_conditions(metrics)
                    
                    # Log summary every 60 iterations (5 minutes if interval=5)
                    if hasattr(self, 'iteration_count'):
                        self.iteration_count += 1
                    else:
                        self.iteration_count = 1
                    
                    if self.iteration_count % 60 == 0:
                        logger.info(f"Monitoring active - CPU: {metrics.get('cpu_temp_c', 'N/A'):.1f}°C, "
                                  f"GPU: {metrics.get('gpu_temp_c', 'N/A')}°C, "
                                  f"Memory: {metrics.get('memory_usage_percent', 0):.1f}%")
                    
                    time.sleep(self.interval)
                    
                except Exception as e:
                    logger.error(f"Error collecting metrics: {e}")
                    time.sleep(self.interval)
                    
        except KeyboardInterrupt:
            logger.info("Interrupted by user")
        finally:
            logger.info("System monitoring stopped")

def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="System Monitor for Random Reboot Troubleshooting")
    parser.add_argument('-i', '--interval', type=int, default=5, 
                       help='Monitoring interval in seconds (default: 5)')
    
    args = parser.parse_args()
    
    # Check if running as root for better sensor access
    if os.geteuid() != 0:
        logger.warning("Not running as root - some metrics may not be available")
    
    monitor = SystemMonitor(interval=args.interval)
    monitor.run()

if __name__ == "__main__":
    main()