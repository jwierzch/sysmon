#!/bin/bash
# System Monitor Installation and Setup Script for Ubuntu 24.04
# This script installs dependencies and sets up the monitoring system

set -e

echo "=== System Monitor Setup for Ubuntu 24.04 ==="

# Check if running as root
if [[ $EUID -eq 0 ]]; then
    echo "Warning: Running as root. This is recommended for full sensor access."
else
    echo "Running as regular user. Some metrics may not be available without sudo."
fi

# Update package list
echo "Updating package list..."
sudo apt update

# Install required packages
echo "Installing required packages..."
sudo apt install -y python3 python3-pip lm-sensors

# Install Python dependencies
echo "Installing Python dependencies..."
pip3 install psutil

# Try to install nvidia-smi if NVIDIA GPU is present
if lspci | grep -i nvidia > /dev/null; then
    echo "NVIDIA GPU detected, installing nvidia-utils..."
    sudo apt install -y nvidia-utils-* || echo "Warning: Could not install nvidia-utils"
fi

# Detect and configure sensors
echo "Detecting and configuring sensors..."
sudo sensors-detect --auto

# Create log directory
echo "Creating log directory..."
sudo mkdir -p /var/log/system_monitor
sudo chown $USER:$USER /var/log/system_monitor

# Make the Python script executable
chmod +x system_monitor.py

# Create systemd service file
echo "Creating systemd service..."
sudo tee /etc/systemd/system/system-monitor.service > /dev/null << 'EOF'
[Unit]
Description=System Monitor for Random Reboot Troubleshooting
After=network.target
StartLimitBurst=3
StartLimitIntervalSec=60

[Service]
Type=simple
User=root
ExecStart=/usr/bin/python3 SCRIPT_PATH/system_monitor.py -i 5
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

# Replace SCRIPT_PATH with actual path
SCRIPT_PATH=$(dirname "$(realpath "$0")")
sudo sed -i "s|SCRIPT_PATH|$SCRIPT_PATH|g" /etc/systemd/system/system-monitor.service

# Create logrotate configuration
echo "Setting up log rotation..."
sudo tee /etc/logrotate.d/system-monitor > /dev/null << 'EOF'
/var/log/system_monitor/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    copytruncate
}

/var/log/system_monitor/*.csv {
    daily
    missingok
    rotate 7
    compress
    delaycompress
    notifempty
    copytruncate
}
EOF

# Reload systemd and enable service
sudo systemctl daemon-reload
sudo systemctl enable system-monitor.service

echo ""
echo "=== Setup Complete ==="
echo ""
echo "To start monitoring:"
echo "  sudo systemctl start system-monitor"
echo ""
echo "To check status:"
echo "  sudo systemctl status system-monitor"
echo ""
echo "To view logs:"
echo "  sudo journalctl -u system-monitor -f"
echo ""
echo "To run manually (recommended for testing):"
echo "  sudo python3 system_monitor.py"
echo ""
echo "Log files will be created in /var/log/system_monitor/"
echo "CSV data: /var/log/system_monitor/system_metrics_*.csv"
echo "Text logs: /var/log/system_monitor/system_monitor.log"
echo "Alerts: /var/log/system_monitor/critical_alerts.log"
echo ""
echo "Monitoring interval: 5 seconds (configurable with -i parameter)"