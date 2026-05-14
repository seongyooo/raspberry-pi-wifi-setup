# 📡 IoT WiFi Setup — 라즈베리파이 WiFi 설정 웹서비스

라즈베리파이를 **AP(Access Point) 모드**로 동작시켜, 스마트폰 브라우저에서 주변 WiFi를 검색하고 연결할 수 있는 웹 기반 WiFi 설정 시스템입니다.

---

## 🖥️ 데모

### WiFi 스캔 화면

| 2.4GHz 목록 | 5GHz 목록 |
|:---:|:---:|
| ![2.4GHz 스캔](wifi_setup/assets/images/scan_2.png) | ![5GHz 스캔](wifi_setup/assets/images/scan_5ghz.png) |

### 연결 과정

| 비밀번호 입력 | 연결 중 | 연결 완료 |
|:---:|:---:|:---:|
| ![비밀번호 입력](wifi_setup/assets/images/input.png) | ![연결 중](wifi_setup/assets/images/connect.png) | ![연결 완료](wifi_setup/assets/images/connected.png) |

---

## ⚙️ 동작 방식

```
스마트폰
  │  SeongyoKim AP 접속
  ▼
192.168.100.1 (Flask 웹서버)
  │  WiFi 스캔 결과 표시
  │  AP 선택 + 비밀번호 입력
  ▼
라즈베리파이
  │  AP 모드 종료
  │  wpa_supplicant로 선택한 WiFi에 연결
  ▼
인터넷 연결 완료 → connected.html 표시
```

---

## 🛠️ 기술 스택

| 구분 | 기술 |
|---|---|
| 백엔드 | Python 3, Flask |
| WiFi 제어 | wpa_supplicant, hostapd, dnsmasq, dhcpcd |
| 네트워크 도구 | iw, ip, nmcli, wpa_cli |
| 프론트엔드 | HTML5, CSS3, Vanilla JS |
| 하드웨어 | Raspberry Pi (wlan0) |

---

## 📁 파일 구조

```
wifi_setup/
├── assets/
│   └── images/
│       ├── scan_2.png          # 2.4GHz WiFi 스캔 화면
│       ├── scan_5ghz.png       # 5GHz WiFi 스캔 화면
│       ├── input.png           # 비밀번호 입력 모달
│       ├── connect.png         # 연결 중 화면
│       └── connected.png       # 연결 완료 화면
├── templates/
│   ├── index.html              # AP 모드 - WiFi 선택 UI
│   └── connected.html          # 연결 완료 UI
├── app.py                      # Flask 웹서버 (REST API)
├── wifi_manager.py             # WiFi 제어 핵심 로직
├── start.sh                    # AP 모드 환경 설정 및 서버 시작
├── stop.sh                     # 서버 종료 및 네트워크 복구
├── .gitignore
└── README.md
```

---

## 📋 사전 요구사항

### 패키지 설치

```bash
sudo apt update
sudo apt install -y hostapd dnsmasq dhcpcd5 wpasupplicant python3-flask
```

### hostapd 설정

`/etc/hostapd/hostapd.conf` 생성:

```ini
interface=wlan0
ssid=SeongyoKim          # AP 이름 (원하는 이름으로 변경)
hw_mode=a                # 5GHz (2.4GHz는 hw_mode=g, channel=6)
channel=36
ieee80211n=1
ieee80211ac=1
wmm_enabled=1
auth_algs=1
wpa=2
wpa_passphrase=your_ap_password   # AP 비밀번호 설정
wpa_key_mgmt=WPA-PSK
rsn_pairwise=CCMP
```

### dnsmasq 설정

`/etc/dnsmasq.conf` 수정:

```ini
interface=wlan0
dhcp-range=192.168.100.10,192.168.100.100,255.255.255.0,24h
dhcp-option=3,192.168.100.1
dhcp-option=6,192.168.100.1
address=/#/192.168.100.1
```

### wpa_supplicant 기본 설정

`/etc/wpa_supplicant/wpa_supplicant.conf` 확인:

```ini
ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev
update_config=1
country=KR
```

---

## 🚀 실행 방법

### 1. 서버 시작

```bash
sudo ./start.sh
```

```
=== IoT WiFi 설정 웹서버 시작 ===
[1/6] systemd-resolved 중지...
[2/6] 저장된 WiFi 프로필 삭제...
[3/6] NetworkManager wlan0 관리 해제...
[4/6] wlan0 IP 설정 (192.168.100.1)...
[5/6] hostapd 실행...
[6/6] dnsmasq 실행...

✅ 준비 완료!
   스마트폰으로 AP에 접속 후 192.168.100.1 접속
```

### 2. 사용 방법

1. 스마트폰 WiFi 설정에서 **SeongyoKim** AP에 접속
2. 브라우저에서 `192.168.100.1` 접속 (Captive Portal로 자동 팝업될 수 있음)
3. 목록에서 연결할 WiFi AP 선택
4. 비밀번호 입력 후 **연결** 버튼 클릭
5. 연결 성공 시 라즈베리파이가 해당 WiFi로 인터넷 접속

### 3. 연결 후 WiFi 변경

연결 완료 후 동일 WiFi로 스마트폰을 연결하면, 라즈베리파이 IP로 `connected.html`에 접근할 수 있습니다.

```
브라우저 → http://192.168.0.65  (라즈베리파이 IP)
→ 현재 연결 정보 확인
→ "다른 WiFi로 변경" 버튼 → AP 모드로 복귀
```

### 4. 서버 종료 및 복구

```bash
sudo ./stop.sh
```

---

## 🌐 API 엔드포인트

| 메서드 | 엔드포인트 | 설명 |
|---|---|---|
| GET | `/` | AP 모드 여부에 따라 index / connected 반환 |
| GET | `/scan` | 주변 WiFi 스캔 결과 (JSON) |
| POST | `/connect` | WiFi 연결 요청 |
| GET | `/connect/status` | 연결 진행 상태 폴링 |
| POST | `/reset` | AP 모드 복귀 |
| GET | `/status` | 현재 WiFi 연결 상태 |

---

## 🔐 지원 인증 방식

| 방식 | 설명 |
|---|---|
| WPA2-PSK | 일반 가정용 WiFi (비밀번호 8자 이상) |
| WPA2-Enterprise | 학교/기업 WiFi (아이디 + 비밀번호, EAP-TTLS/MSCHAPV2) |
| Open | 비밀번호 없는 개방형 네트워크 |

---

## 🐛 트러블슈팅

### AP 모드 전환 후 wpa_supplicant 시작 실패

**원인:** 시스템 wpa_supplicant와 소켓 충돌  
**해결:** `stop_ap_mode()` 내에서 `systemctl stop wpa_supplicant` 및 소켓 파일 삭제

```bash
sudo systemctl stop wpa_supplicant
sudo rm -f /var/run/wpa_supplicant/wlan0
```

### wlan0이 AP 모드에서 managed 모드로 전환 안 됨

**원인:** hostapd 종료 후 드라이버에 AP 모드가 잔류  
**해결:** 명시적으로 managed 모드 전환

```bash
sudo ip link set wlan0 down
sudo iw dev wlan0 set type managed
sudo ip link set wlan0 up
```

### 첫 접속 시 30초 이상 지연

**원인:** 스마트폰의 Captive Portal 감지 URL 타임아웃  
**해결:** dnsmasq에 `address=/#/192.168.100.1` 추가 및 Flask에 OS별 감지 URL 리다이렉트 처리

### 비밀번호가 빈값으로 전달됨

**원인:** `closeModal()`이 입력 필드를 초기화한 후 값을 읽음  
**해결:** `doConnect()`에서 값 읽기를 `closeModal()` 호출 이전으로 이동

---

## 📌 설계 결정 사항

### NetworkManager 우회

NetworkManager를 통한 WiFi 연결은 저장된 프로필이 우선 선택되는 문제가 있어, `wpa_supplicant`를 직접 제어하는 방식을 채택했습니다.

```
일반적인 방식:  NetworkManager → wpa_supplicant (프로필 우선 선택 문제)
본 프로젝트:    직접 wpa_conf 작성 → wpa_supplicant 직접 실행
```

### 비동기 연결 처리

WiFi 연결은 최대 40초가 소요되므로, Flask 스레드에서 비동기로 처리하고 프론트엔드가 `/connect/status`를 폴링하는 방식으로 UI 블로킹을 방지했습니다.

---

## 📄 라이선스

MIT License