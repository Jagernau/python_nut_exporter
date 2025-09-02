#!/usr/bin/env python3
import http.server
import socketserver
import subprocess
import prometheus_client
from prometheus_client import Gauge

PORT = 9115
UPS_NAME = "apc"
UPS_HOST = "localhost"
UPS_PORT = 3493

# Создаём метрики Prometheus
voltage = Gauge('ups_input_voltage_volts', 'Input voltage of UPS')
load = Gauge('ups_load_percent', 'UPS load in percent')
battery = Gauge('ups_battery_percent', 'Battery charge in percent')
status = Gauge('ups_status', 'UPS status', ['state'])

def update_metrics():
    """Обновляет метрики, вызывая upsc"""
    try:
        output = subprocess.check_output(
            ["upsc", f"{UPS_NAME}@{UPS_HOST}"],
            universal_newlines=True
        )
        data = {}
        for line in output.splitlines():
            if ':' in line:
                key, value = line.split(':', 1)
                data[key.strip()] = value.strip()
        
        # Присваиваем значения метрикам
        if 'input.voltage' in data:
            voltage.set(float(data['input.voltage']))
        if 'ups.load' in data:
            load.set(float(data['ups.load']))
        if 'battery.charge' in data:
            battery.set(float(data['battery.charge']))
        if 'ups.status' in data:
            # Возможные состояния: OL (онлайн), OB (на батарее), LB (низкий заряд)
            status.labels(state=data['ups.status']).set(1)

    except subprocess.CalledProcessError as e:
        print("Ошибка при вызове upsc:", e)
    except Exception as e:
        print("Общая ошибка:", e)

class MetricsHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/metrics':
            update_metrics()
            self.send_response(200)
            self.send_header('Content-type', prometheus_client.CONTENT_TYPE_LATEST)
            self.end_headers()
            self.wfile.write(prometheus_client.generate_latest(prometheus_client.REGISTRY))
        else:
            self.send_response(404)
            self.end_headers()

if __name__ == "__main__":
    with socketserver.TCPServer(("", PORT), MetricsHandler) as httpd:
        print(f"Serving at port {PORT}")
        httpd.serve_forever()

