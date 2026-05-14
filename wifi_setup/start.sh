#!/bin/bash
echo "=== IoT WiFi 설정 웹서버 시작 ==="

echo "[1/6] systemd-resolved 중지..."
sudo systemctl stop systemd-resolved
sudo systemctl disable systemd-resolved

echo "[2/6] 저장된 WiFi 프로필 삭제..."
sudo nmcli connection show | awk '/wifi/{print $1}' | while read name; do
    sudo nmcli connection delete "$name" 2>/dev/null
    echo "  삭제: $name"
done

echo "[3/6] NetworkManager wlan0 관리 해제..."
sudo nmcli device set wlan0 managed no

echo "[4/6] wlan0 IP 설정 (192.168.100.1)..."
sudo ip addr flush dev wlan0
sudo ip addr add 192.168.100.1/24 dev wlan0
sudo ip link set wlan0 up

echo "[5/6] hostapd 실행..."
sudo hostapd -B /etc/hostapd/hostapd.conf
sleep 2

echo "[6/6] dnsmasq 실행..."
sudo systemctl restart dnsmasq
sleep 1

echo ""
echo "✅ 준비 완료!"
echo "   스마트폰으로 AP에 접속 후 192.168.100.1 접속"
echo ""
cd /home/seonline/Documents/Iot_class/lab06/task04/wifi_setup
sudo python3 app.py