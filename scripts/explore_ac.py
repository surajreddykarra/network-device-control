"""Explore AC capabilities and control WindFree mode."""
import json
import requests
import os
from config import SECRETS_DIR, Config

API_BASE = Config.SMARTTHINGS_API_BASE

# Load token
token = Config.get_smartthings_token()
if not token:
    print("Error: No SmartThings token found. Set SMARTTHINGS_TOKEN in .env or secrets/smartthings_token.json")
    exit(1)

headers = {
    "Authorization": f"Bearer {token}",
    "Content-Type": "application/json"
}

def get_devices():
    r = requests.get(f"{API_BASE}/devices", headers=headers)
    return r.json().get('items', [])

def get_device_status(device_id):
    r = requests.get(f"{API_BASE}/devices/{device_id}/status", headers=headers)
    return r.json()

def get_device_full(device_id):
    r = requests.get(f"{API_BASE}/devices/{device_id}", headers=headers)
    return r.json()

def execute_command(device_id, capability, command, args=None):
    data = {
        "commands": [{
            "component": "main",
            "capability": capability,
            "command": command,
            "arguments": args or []
        }]
    }
    r = requests.post(f"{API_BASE}/devices/{device_id}/commands", headers=headers, json=data)
    return r.status_code, r.json() if r.text else {}

# Find devices
print("=== Finding Devices ===")
devices = get_devices()

acs = []
for d in devices:
    caps = []
    for comp in d.get('components', []):
        for cap in comp.get('capabilities', []):
            caps.append(cap['id'])
    
    if 'airConditionerMode' in caps:
        acs.append({'id': d['deviceId'], 'name': d.get('label', d.get('name')), 'caps': caps})
        print(f"Found AC: {d.get('label', d.get('name'))}")

if not acs:
    print("No AC found!")
    exit()

# Get AC details
ac = acs[0]
print(f"\n=== AC: {ac['name']} ===")
print(f"Device ID: {ac['id']}")

# Get full device info to see all capabilities
full_info = get_device_full(ac['id'])
print(f"\n=== All Capabilities ===")
for comp in full_info.get('components', []):
    comp_id = comp.get('id', 'main')
    print(f"\nComponent: {comp_id}")
    for cap in comp.get('capabilities', []):
        print(f"  - {cap['id']}")

# Check for windFree capability
all_caps = ac['caps']
print(f"\n=== WindFree Check ===")
windfree_caps = [c for c in all_caps if 'wind' in c.lower() or 'free' in c.lower()]
print(f"WindFree related capabilities: {windfree_caps}")

# Get current status
print(f"\n=== Current Status ===")
status = get_device_status(ac['id'])
main_status = status.get('components', {}).get('main', {})

for cap_name, cap_data in main_status.items():
    if cap_data:  # Only show non-empty
        print(f"{cap_name}:")
        for attr, attr_data in cap_data.items():
            value = attr_data.get('value', 'N/A')
            print(f"  {attr}: {value}")

# Save full status for analysis
with open(SECRETS_DIR / 'ac_full_status.json', 'w') as f:
    json.dump({'device': full_info, 'status': status}, f, indent=2)
print(f"\nFull status saved to secrets/ac_full_status.json")
