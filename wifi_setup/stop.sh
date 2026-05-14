#!/bin/bash
echo "=== IoT WiFi 설정 종료 및 복구 ==="

INTERFACE="wlan0"

echo "[1/6] Flask 서버 종료..."
sudo pkill -f "python3.*app.py" 2>/dev/null || true

echo "[2/6] hostapd / dnsmasq 종료..."
sudo pkill -f hostapd 2>/dev/null || true
sudo systemctl stop dnsmasq 2>/dev/null || true

echo "[3/6] wpa_supplicant 종료..."
sudo pkill -f wpa_supplicant 2>/dev/null || true
sudo rm -f /tmp/wpa_supplicant.pid /tmp/wpa_connect.conf
sleep 1

echo "[4/6] wlan0 인터페이스 초기화..."
sudo ip addr flush dev "$INTERFACE"
sudo ip link set "$INTERFACE" down
sleep 0.5
sudo ip link set "$INTERFACE" up
sleep 1

echo "[5/6] systemd-resolved 복구..."
sudo systemctl start systemd-resolved
sudo systemctl enable systemd-resolved
sudo ln -sf /run/systemd/resolve/stub-resolv.conf /etc/resolv.conf

echo "[6/6] NetworkManager 재시작 (wpa_supplicant + wlan0 완전 복구)..."
sudo nmcli device set "$INTERFACE" managed yes 2>/dev/null || true
sudo systemctl restart NetworkManager
sleep 4   # NM이 wpa_supplicant 재시작하고 스캔 완료할 때까지 대기

echo ""
echo "✅ 복구 완료!"
echo "   wlan0 상태:"
nmcli device status | grep "$INTERFACE" || echo "   (nmcli 확인 불가)"