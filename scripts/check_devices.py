"""Check discovered devices for AC."""
import json
from config import SECRETS_DIR

try:
    with open(SECRETS_DIR / 'discovered_devices.json') as f:
        data = json.load(f)
except FileNotFoundError:
    print("Error: Run discover.py first to scan your network")
    exit(1)
print('Devices on your network:')
print('=' * 70)
for d in data['devices']:
    ip = d['ip']
    mac = d['mac']
    hostname = d.get('hostname', '-') or '-'
    dtype = d['device_type']
    print(f"{ip:15} {mac:20} {hostname:25} {dtype}")
