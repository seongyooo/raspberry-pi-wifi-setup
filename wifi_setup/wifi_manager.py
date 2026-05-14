import subprocess
import re
import time
import threading
import os

def log(msg):
    print("[WiFiManager] " + msg, flush=True)

WPA_CONF   = "/tmp/wpa_connect.conf"
WPA_PID    = "/tmp/wpa_supplicant.pid"

class WiFiManager:
    def __init__(self, interface="wlan0"):
        self.interface = interface
        self.ap_mode = True

    # ───────────────────────────────────────────
    # WiFi scan
    # ───────────────────────────────────────────
    def scan(self):
        log("스캔 시작...")
        try:
            subprocess.run(["sudo", "iw", "dev", self.interface, "scan"],
                           capture_output=True, timeout=10)
        except Exception as e:
            log("스캔 트리거 실패: " + str(e))
        try:
            result = subprocess.run(
                ["sudo", "iw", "dev", self.interface, "scan", "dump"],
                capture_output=True, text=True, timeout=10)
        except Exception as e:
            log("스캔 덤프 실패: " + str(e))
            return []
        networks = self._parse_scan(result.stdout)
        log("스캔 완료: {}개 발견".format(len(networks)))
        return networks

    def _parse_scan(self, output):
        networks = []
        current  = {}
        for line in output.splitlines():
            line = line.strip()
            if line.startswith("BSS "):
                if current.get("ssid"):
                    networks.append(current)
                bssid   = line.split("BSS ")[1].split("(")[0].strip()
                current = {"bssid": bssid, "ssid": "", "signal": -100,
                           "channel": 0, "freq": 0, "auth": "open"}
            elif line.startswith("SSID:"):
                ssid = line.split("SSID:", 1)[1].strip()
                if ssid:
                    current["ssid"] = ssid
            elif line.startswith("signal:"):
                try:
                    current["signal"] = float(
                        line.split("signal:")[1].replace("dBm","").strip())
                except Exception:
                    pass
            elif line.startswith("DS Parameter set: channel"):
                try:
                    current["channel"] = int(line.split("channel")[1].strip())
                except Exception:
                    pass
            elif line.startswith("freq:"):
                try:
                    current["freq"] = float(line.split("freq:")[1].strip())
                except Exception:
                    pass
            elif "Authentication suites: IEEE 802.1X" in line:
                current["auth"] = "enterprise"
            elif line.startswith("WPA:") or line.startswith("RSN:"):
                if current.get("auth") != "enterprise":
                    current["auth"] = "wpa2"
        if current.get("ssid"):
            networks.append(current)

        seen = {}
        for n in networks:
            band = "5GHz" if n["freq"] >= 5000 else "2.4GHz"
            key  = n["ssid"] + "_" + band
            if key not in seen or n["signal"] > seen[key]["signal"]:
                seen[key] = n
        result = list(seen.values())
        result.sort(key=lambda x: x["signal"], reverse=True)
        return result

    def signal_to_bars(self, signal):
        if signal >= -50: return 4
        elif signal >= -60: return 3
        elif signal >= -70: return 2
        elif signal >= -80: return 1
        return 0

    # ───────────────────────────────────────────
    # AP mode
    # ───────────────────────────────────────────
    def stop_ap_mode(self):
        """AP 모드 종료. NM에게 넘기지 않고 managed=no 유지."""
        log("AP 모드 종료 중...")

        # 1. hostapd / dnsmasq 종료
        subprocess.run(["sudo", "pkill", "-f", "hostapd"], capture_output=True)
        subprocess.run(["sudo", "systemctl", "stop", "dnsmasq"], capture_output=True)
        time.sleep(1)

        # 2. wpa_supplicant 종료 (시스템 서비스 + 프로세스 모두)
        self._kill_wpa_supplicant()

        # 3. 인터페이스 down → managed 모드 전환 → up
        log("인터페이스 managed 모드 전환...")
        subprocess.run(["sudo", "ip", "link", "set", self.interface, "down"],
                    capture_output=True)
        subprocess.run(["sudo", "iw", "dev", self.interface, "set", "type", "managed"],
                    capture_output=True)
        subprocess.run(["sudo", "ip", "addr", "flush", "dev", self.interface],
                    capture_output=True)
        subprocess.run(["sudo", "ip", "link", "set", self.interface, "up"],
                    capture_output=True)
        time.sleep(1)

        # 4. systemd-resolved 복구
        log("systemd-resolved 복구...")
        subprocess.run(["sudo", "systemctl", "start", "systemd-resolved"],
                    capture_output=True)
        subprocess.run(["sudo", "ln", "-sf",
                        "/run/systemd/resolve/stub-resolv.conf", "/etc/resolv.conf"],
                    capture_output=True)
        time.sleep(1)

        self.ap_mode = False
        log("AP 모드 종료 완료")

    def start_ap_mode(self):
        log("AP 모드 시작 중...")
        self._kill_wpa_supplicant()

        subprocess.run(["sudo", "systemctl", "stop", "systemd-resolved"],
                    capture_output=True)
        time.sleep(1)
        subprocess.run(["sudo", "nmcli", "device", "set", self.interface, "managed", "no"],
                    capture_output=True)
        time.sleep(0.5)
        subprocess.run(["sudo", "ip", "addr", "flush", "dev", self.interface],
                    capture_output=True)
        subprocess.run(["sudo", "ip", "addr", "add", "192.168.100.1/24",
                        "dev", self.interface], capture_output=True)
        subprocess.run(["sudo", "ip", "link", "set", self.interface, "up"],
                    capture_output=True)
        time.sleep(1)
        subprocess.run(["sudo", "hostapd", "-B", "/etc/hostapd/hostapd.conf"],
                    capture_output=True)
        time.sleep(1)
        subprocess.run(["sudo", "systemctl", "start", "dnsmasq"], capture_output=True)

        # AP 복귀 시 시스템 wpa_supplicant 재시작
        subprocess.run(["sudo", "systemctl", "start", "wpa_supplicant"],
                    capture_output=True)

        self.ap_mode = True
        log("AP 모드 시작 완료")

    # ───────────────────────────────────────────
    # wpa_supplicant 직접 제어 (NM 우회)
    # ───────────────────────────────────────────
    def _kill_wpa_supplicant(self):
        """실행 중인 wpa_supplicant 종료"""
        subprocess.run(["sudo", "systemctl", "stop", "wpa_supplicant"],
                    capture_output=True)
        subprocess.run(["sudo", "pkill", "-f", "wpa_supplicant"],
                    capture_output=True)
        time.sleep(0.5)
        subprocess.run(["sudo", "rm", "-f",
                        f"/var/run/wpa_supplicant/{self.interface}"], capture_output=True)
        if os.path.exists(WPA_PID):
            os.remove(WPA_PID)
        time.sleep(0.5)

    def _start_wpa_supplicant(self):
        """WPA_CONF 파일로 wpa_supplicant 백그라운드 실행"""
        result = subprocess.run([
            "sudo", "wpa_supplicant",
            "-B",                      # 백그라운드
            "-i", self.interface,
            "-c", WPA_CONF,
            "-P", WPA_PID,
            "-f", "/tmp/wpa_supplicant.log",
        ], capture_output=True, text=True)
        log("wpa_supplicant 시작: " + (result.stdout + result.stderr).strip())
        if result.returncode != 0:
            log("wpa_supplicant 시작 실패 (returncode={})".format(result.returncode))
            return False
        time.sleep(2)
        return True

    def _write_conf_psk(self, ssid, password):
        # 비밀번호 검증 추가
        if not password or len(password) < 8:
            log(f"비밀번호 오류: '{password}' (길이: {len(password) if password else 0})")
            raise ValueError("비밀번호는 8자 이상이어야 합니다.")

        conf = (
            "ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev\n"
            "update_config=1\n"
            "country=KR\n\n"
            "network={\n"
            f'    ssid="{ssid}"\n'
            f'    psk="{password}"\n'
            "    key_mgmt=WPA-PSK\n"
            "}\n"
        )
        with open(WPA_CONF, "w") as f:
            f.write(conf)
        log("PSK 설정 파일 작성 완료")

    def _write_conf_enterprise(self, ssid, identity, password):
        conf = (
            "ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev\n"
            "update_config=1\n"
            "country=KR\n\n"
            "network={\n"
            f'    ssid="{ssid}"\n'
            "    key_mgmt=WPA-EAP\n"
            "    eap=TTLS\n"
            '    phase2="auth=MSCHAPV2"\n'
            '    anonymous_identity="anonymous"\n'
            f'    identity="{identity}"\n'
            f'    password="{password}"\n'
            "}\n"
        )
        with open(WPA_CONF, "w") as f:
            f.write(conf)
        log("Enterprise 설정 파일 작성 완료")

    def _write_conf_open(self, ssid):
        conf = (
            "ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev\n"
            "update_config=1\n"
            "country=KR\n\n"
            "network={\n"
            f'    ssid="{ssid}"\n'
            "    key_mgmt=NONE\n"
            "}\n"
        )
        with open(WPA_CONF, "w") as f:
            f.write(conf)
        log("Open 설정 파일 작성 완료")

    # ───────────────────────────────────────────
    # Connect PSK
    # ───────────────────────────────────────────
    def connect_psk(self, ssid, password):
        log("PSK 연결 시작: " + ssid)
        self.stop_ap_mode()
        try:
            self._write_conf_psk(ssid, password)
        except ValueError as e:
            log(str(e) + " → AP 모드 복귀")
            threading.Thread(target=self.start_ap_mode, daemon=True).start()
            return {"success": False, "ip": None}
        self._start_wpa_supplicant()
        return self._wait_for_connection(ssid)

    # ───────────────────────────────────────────
    # Connect Enterprise
    # ───────────────────────────────────────────
    def connect_enterprise(self, ssid, identity, password):
        log("Enterprise 연결 시작: " + ssid)
        self.stop_ap_mode()
        if not identity or not password:
            log("Enterprise 인증 정보 오류: identity 또는 password가 비어있음 → AP 모드 복귀")
            threading.Thread(target=self.start_ap_mode, daemon=True).start()
            return {"success": False, "ip": None}
        self._write_conf_enterprise(ssid, identity, password)
        self._start_wpa_supplicant()
        return self._wait_for_connection(ssid)

    # ───────────────────────────────────────────
    # Connect Open
    # ───────────────────────────────────────────
    def connect_open(self, ssid):
        log("Open 연결 시작: " + ssid)
        self.stop_ap_mode()
        self._write_conf_open(ssid)
        self._start_wpa_supplicant()
        return self._wait_for_connection(ssid)

    # ───────────────────────────────────────────
    # 연결 대기 + DHCP
    # ───────────────────────────────────────────
    def _wait_for_connection(self, ssid, timeout=40):
        log("연결 대기 중... (최대 {}초)".format(timeout))
        start = time.time()
        last_state = ""
        disconnected_count = 0  # 연속 DISCONNECTED 카운트

        while time.time() - start < timeout:
            result = subprocess.run(
                ["sudo", "wpa_cli", "-i", self.interface, "status"],
                capture_output=True, text=True
            )
            output = result.stdout

            state = ""
            for line in output.splitlines():
                if "wpa_state=" in line:
                    state = line.strip()
                    break

            if state != last_state:
                log("상태: " + state)
                last_state = state
                disconnected_count = 0  # 상태 바뀌면 카운트 초기화

            # 연결 성공
            if "wpa_state=COMPLETED" in output:
                log("인증 성공! DHCP 요청 중...")
                ip = self._get_dhcp()
                if ip:
                    log("연결 완료! IP: " + ip)
                    subprocess.run(["sudo", "rm", "-f", WPA_CONF], capture_output=True)
                    return {"success": True, "ip": ip}
                else:
                    log("IP 할당 실패 → AP 모드 복귀")
                    threading.Thread(target=self.start_ap_mode, daemon=True).start()
                    return {"success": False, "ip": None}

            # DISCONNECTED 연속 카운트 (초반 DISCONNECTED는 정상 과정)
            if "wpa_state=DISCONNECTED" in output:
                disconnected_count += 1
                log(f"DISCONNECTED 카운트: {disconnected_count}/5")
                # 5회 연속 DISCONNECTED → 인증 실패로 판단
                if disconnected_count >= 5:
                    log("인증 실패 (DISCONNECTED 지속) → AP 모드 복귀")
                    threading.Thread(target=self.start_ap_mode, daemon=True).start()
                    return {"success": False, "ip": None}
            else:
                disconnected_count = 0  # SCANNING, ASSOCIATING 등이면 초기화

            time.sleep(2)

        log("연결 타임아웃 → AP 모드 복귀")
        threading.Thread(target=self.start_ap_mode, daemon=True).start()
        return {"success": False, "ip": None}
    
    def _get_dhcp(self):
        """dhcpcd로 IP 취득"""
        subprocess.run(["sudo", "dhcpcd", "-k", self.interface], capture_output=True)
        time.sleep(2)
        subprocess.run(["sudo", "dhcpcd", self.interface], capture_output=True)
        time.sleep(4)
        ip = self._get_ip()
        log("DHCP 결과: " + str(ip))
        return ip

    # ───────────────────────────────────────────
    # IP / Status
    # ───────────────────────────────────────────
    def _get_ip(self):
        result = subprocess.run(
            ["ip", "addr", "show", self.interface],
            capture_output=True, text=True
        )
        match = re.search(r'inet (\d+\.\d+\.\d+\.\d+)', result.stdout)
        return match.group(1) if match else None

    def get_status(self):
        result = subprocess.run(
            ["sudo", "wpa_cli", "-i", self.interface, "status"],
            capture_output=True, text=True
        )
        status = {}
        for line in result.stdout.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                status[k.strip()] = v.strip()
        status["ip"] = self._get_ip()
        return status