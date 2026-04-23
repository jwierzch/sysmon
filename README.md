# System Monitor for Ubuntu 24.04 - Random Reboot Troubleshooting

This monitoring system helps diagnose random reboot issues by tracking critical system metrics including CPU/GPU temperature, voltage, utilization, memory usage, and other system health indicators.

## Features

- **Comprehensive Monitoring**: CPU temperature, voltage, usage, GPU metrics, memory, disk, network
- **Critical Condition Detection**: Automatic alerts for dangerous temperature/memory/load conditions
- **Data Logging**: CSV format for analysis + human-readable logs
- **Reboot Detection**: Automatically detects system reboots from uptime changes
- **Analysis Tools**: Scripts to analyze patterns before reboot events
- **Service Integration**: Runs as systemd service for continuous monitoring

## Quick Start

1. **Transfer files to your Ubuntu system**:
   ```bash
   # Copy the files to your Ubuntu system
   scp system_monitor.py setup.sh analyze_logs.py user@your-ubuntu-server:~/
   ```

2. **Run the setup script**:
   ```bash
   chmod +x setup.sh
   sudo ./setup.sh
   ```

3. **Start monitoring**:
   ```bash
   # Start as service (recommended for continuous monitoring)
   sudo systemctl start system-monitor
   
   # OR run manually for testing
   sudo python3 system_monitor.py
   ```

## Files Description

### `system_monitor.py`
Main monitoring script that collects and logs system metrics every 5 seconds (configurable).

**Monitored Metrics**:
- **CPU**: Temperature, usage %, frequency, voltage, power consumption
- **GPU**: Temperature, usage %, memory usage %, power, voltage (NVIDIA/AMD)
- **Memory**: Usage %, available GB
- **System**: Uptime, load averages, disk usage
- **Thermal**: All thermal zones, fan speeds
- **Power**: Power supply status
- **Network**: Bytes sent/received

**Critical Thresholds**:
- CPU temp > 85°C
- GPU temp > 90°C  
- Memory usage > 95%
- Load average > 2× CPU count
- Disk usage > 95%

### `setup.sh`
Installation script that:
- Installs required packages (python3, psutil, lm-sensors, nvidia-utils)
- Configures hardware sensors
- Creates systemd service
- Sets up log rotation
- Creates necessary directories with proper permissions

### `analyze_logs.py`
Analysis script that:
- Loads monitoring data from CSV files
- Detects reboot events automatically
- Analyzes conditions 30 minutes before each reboot
- Generates statistical summaries
- Creates visualization plots

## Usage Examples

### Basic Monitoring
```bash
# Start monitoring with default 5-second interval
sudo python3 system_monitor.py

# Custom interval (10 seconds)
sudo python3 system_monitor.py -i 10
```

### Service Management
```bash
# Start the service
sudo systemctl start system-monitor

# Check status
sudo systemctl status system-monitor

# View live logs
sudo journalctl -u system-monitor -f

# Stop the service
sudo systemctl stop system-monitor
```

### Log Analysis
```bash
# Analyze last 7 days of data
python3 analyze_logs.py

# Analyze last 3 days with custom output directory
python3 analyze_logs.py --days 3 -o /tmp/analysis

# Quick analysis without plots
python3 analyze_logs.py --no-plots
```

## Output Files

All logs are stored in `/var/log/system_monitor/`:

- `system_metrics_YYYYMMDD_HHMMSS.csv` - Raw metric data
- `system_monitor.log` - Application logs and summaries
- `critical_alerts.log` - Critical condition alerts

## Troubleshooting

### Common Issues

1. **"Permission denied" errors**:
   ```bash
   # Ensure proper permissions
   sudo chown $USER:$USER /var/log/system_monitor
   # Or run with sudo
   sudo python3 system_monitor.py
   ```

2. **Missing sensor data**:
   ```bash
   # Reconfigure sensors
   sudo sensors-detect --auto
   # Check available sensors
   sensors
   ```

3. **NVIDIA GPU not detected**:
   ```bash
   # Install NVIDIA drivers and utils
   sudo apt install nvidia-driver-* nvidia-utils-*
   # Verify nvidia-smi works
   nvidia-smi
   ```

4. **Service won't start**:
   ```bash
   # Check service logs
   sudo journalctl -u system-monitor
   # Verify script path in service file
   sudo systemctl cat system-monitor
   ```

### Manual Sensor Check
```bash
# Check CPU temperature
cat /sys/class/thermal/thermal_zone*/temp

# Check all sensors
sensors

# Check GPU (NVIDIA)
nvidia-smi

# Check system info
lscpu
free -h
df -h
```

## Analysis Workflow

1. **Let it run**: Monitor for at least a few days or until a reboot occurs
2. **Check alerts**: Review `/var/log/system_monitor/critical_alerts.log`
3. **Analyze patterns**: Run `analyze_logs.py` to identify trends
4. **Review plots**: Check generated graphs for temperature/load spikes
5. **Correlate events**: Look for patterns 30 minutes before reboots

## Sample Output

### Real-time Monitoring
```
2026-04-23 10:15:32,123 - INFO - Starting system monitoring (interval: 5s)
2026-04-23 10:15:32,124 - INFO - CSV logging initialized: /var/log/system_monitor/system_metrics_20260423_101532.csv
2026-04-23 10:20:35,456 - WARNING - CRITICAL CONDITIONS DETECTED: HIGH CPU TEMP: 87.2°C
2026-04-23 10:25:32,789 - INFO - Monitoring active - CPU: 72.1°C, GPU: 68°C, Memory: 45.2%
```

### Analysis Output
```
=== Analysis of Conditions Before Events (last 30 minutes) ===

Event 1: reboot at 2026-04-23 10:22:15
  Data points in analysis window: 360
  CPU Temperature (°C):
    Max: 89.50
    Mean: 78.20
    Final: 89.20
    *** SPIKE DETECTED: 11.30 above mean ***
  Memory Usage (%):
    Max: 97.80
    Mean: 85.40
    Final: 96.50
```

## What to Look For

Common patterns indicating hardware issues:

1. **Temperature Spikes**: Sudden temperature increases before reboots
2. **Memory Exhaustion**: Gradual or sudden memory usage approaching 100%
3. **Power Issues**: Voltage fluctuations or power supply status changes
4. **Thermal Throttling**: High temperatures correlating with CPU frequency drops
5. **Load Spikes**: Sudden system load increases
6. **Hardware Errors**: Check system logs (`dmesg`, `/var/log/syslog`) for hardware errors

This monitoring system will help you identify whether reboots are caused by:
- Overheating (CPU/GPU)
- Power supply issues
- Memory problems
- System load/resource exhaustion
- Hardware failures

Let the system run and collect data, then use the analysis tools to identify patterns!