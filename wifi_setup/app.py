from flask import Flask, render_template, jsonify, request, redirect
from wifi_manager import WiFiManager
import threading

app = Flask(__name__)
# Captive Portal — OS별 감지 URL 처리
@app.after_request
def add_headers(response):
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    return response

@app.route('/generate_204')
@app.route('/gen_204')
@app.route('/hotspot-detect.html')
@app.route('/library/test/success.html')
@app.route('/ncsi.txt')
@app.route('/connecttest.txt')
@app.route('/canonical.html')    
@app.route('/success.txt') 
def captive_portal():
    return redirect('/', 302)

@app.route('/favicon.ico')
def favicon():
    return '', 204
wifi = WiFiManager(interface="wlan0")

# 연결 진행 상태
connection_status = {"state": "idle", "result": None}

@app.route("/")
def index():
    if wifi.ap_mode:
        return render_template("index.html")
    else:
        return render_template("connected.html")

@app.route("/scan")
def scan():
    global connection_status
    if connection_status["state"] == "done":
        connection_status = {"state": "idle", "result": None}
    networks = wifi.scan()
    for n in networks:
        n["bars"]      = wifi.signal_to_bars(n["signal"])
        n["freq_band"] = "5GHz" if n["freq"] >= 5000 else "2.4GHz"
    return jsonify(networks)

@app.route("/connect", methods=["POST"])
def connect():
    global connection_status
    data     = request.json
    ssid     = data.get("ssid", "").strip()
    auth     = data.get("auth", "wpa2")
    password = data.get("password", "").strip()
    identity = data.get("identity", "").strip()

    if not ssid:
        return jsonify({"error": "SSID가 없습니다."}), 400
    if auth in ("wpa2", "wpa") and len(password) < 8:
        return jsonify({"error": "비밀번호는 8자 이상이어야 합니다."}), 400
    if auth == "enterprise" and (not identity or not password):
        return jsonify({"error": "아이디와 비밀번호를 입력하세요."}), 400
    if connection_status["state"] == "connecting":
        return jsonify({"error": "이미 연결 시도 중입니다."}), 400

    connection_status = {"state": "connecting", "result": None}

    def do_connect():
        global connection_status
        if auth == "enterprise":
            result = wifi.connect_enterprise(ssid, identity, password)
        elif auth == "open":
            result = wifi.connect_open(ssid)
        else:  # wpa2 / wpa
            result = wifi.connect_psk(ssid, password)

        connection_status = {
            "state": "done",
            "result": {**result, "ssid": ssid}
        }

    threading.Thread(target=do_connect, daemon=True).start()
    return jsonify({"state": "connecting"})

@app.route("/connect/status")
def connect_status():
    return jsonify(connection_status)

@app.route("/reset", methods=["POST"])
def reset():
    global connection_status
    connection_status = {"state": "idle", "result": None}
    threading.Thread(target=wifi.start_ap_mode, daemon=True).start()
    return jsonify({"state": "resetting"})

@app.route("/status")
def status():
    return jsonify(wifi.get_status())

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=80, debug=False)