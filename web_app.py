"""
Smart Home Web Control Interface
Simple Flask web app for discovering and controlling IoT devices.
"""

import sys
from pathlib import Path

# Add scripts to path
sys.path.insert(0, str(Path(__file__).parent / "scripts"))

from flask import Flask, render_template, jsonify, request
from scripts.config import Config, SECRETS_DIR
from scripts.samsung_tv import SamsungTV, KEYS
from scripts.smartthings import SmartThingsAPI
from scripts._util import load_json
from wakeonlan import send_magic_packet
import json

app = Flask(__name__)

# Global instances
tv = None
smartthings_api = None


def get_tv():
    """Get or create TV instance."""
    global tv
    if tv is None:
        # If IP not in config, try to find in scan results
        if not Config.TV_IP:
            scan_results = load_json("port_scan_results.json")
            if scan_results:
                for device in scan_results:
                    # Check for Samsung TV ports (8001/8002)
                    for port in device.get("open_ports", []):
                        if port.get("port") in [8001, 8002]:
                            Config.TV_IP = device["ip"]
                            break
                    if Config.TV_IP: break
        
        if Config.TV_IP:
            tv = SamsungTV(Config.TV_IP)
    return tv


def get_smartthings():
    """Get or create SmartThings API instance."""
    global smartthings_api
    if smartthings_api is None:
        token = Config.get_smartthings_token()
        if token:
            smartthings_api = SmartThingsAPI(token)
    return smartthings_api


@app.route('/')
def index():
    """Serve the main web interface."""
    return render_template('index.html')


@app.route('/api/devices')
def get_devices():
    """Get list of all discovered devices."""
    devices = []
    tv_ips = set()
    
    # Load discovered devices from network scan
    discovered_file = SECRETS_DIR / "discovered_devices.json"
    if discovered_file.exists():
        discovered_data = load_json("discovered_devices.json")
        if discovered_data and "devices" in discovered_data:
            for device in discovered_data["devices"]:
                # Mark Samsung TVs as controllable
                if device.get("device_type") == "Samsung TV" or device.get("type") == "samsung_tv":
                    device["type"] = "samsung_tv"
                    device["controllable"] = True
                    tv_ips.add(device.get("ip"))
                devices.append(device)
    
    # Ensure we have the TV IP (trigger auto-discovery if needed)
    get_tv()
    
    # Add configured TV only if not already in discovered devices
    if Config.TV_IP and Config.TV_IP not in tv_ips:
        tv_device = {
            "name": "Samsung TV (Local)",
            "type": "samsung_tv",
            "id": "local_tv",
            "ip": Config.TV_IP,
            "mac": Config.TV_MAC,
            "controllable": True,
            "status": "configured"
        }
        devices.append(tv_device)
    
    # Add SmartThings devices
    api = get_smartthings()
    if api:
        try:
            st_devices = api.get_devices()
            for device in st_devices:
                device_info = {
                    "name": device.get("label", device.get("name", "Unknown")),
                    "type": "smartthings",
                    "id": device.get("deviceId"),
                    "controllable": True,
                    "capabilities": [cap["id"] for comp in device.get("components", []) 
                                   for cap in comp.get("capabilities", [])],
                    "status": "online"
                }
                devices.append(device_info)
        except:
            pass
    
    return jsonify({"devices": devices})


@app.route('/api/tv/<device_id>/power', methods=['POST'])
def tv_power_control(device_id):
    """Toggle TV power (SmartThings or Local)."""
    # Check if it's a SmartThings device (UUID format)
    if len(device_id) > 20:
        api = get_smartthings()
        if not api: return jsonify({"error": "SmartThings not configured"}), 400
        try:
            # We don't know current state easily, so we might need explicit on/off or toggle
            # For now, let's assume toggle or just send 'on' if we want to wake?
            # Actually, let's check the request body for 'state'
            data = request.json
            state = data.get('state')
            if state == 'on':
                api.tv_power_on(device_id)
            elif state == 'off':
                api.tv_power_off(device_id)
            else:
                # Default to toggle logic if possible, or just warn
                return jsonify({"error": "State (on/off) required for SmartThings"}), 400
            return jsonify({"success": True, "message": f"TV power {state}"})
        except Exception as e:
            # Fallback to local control
            tv_instance = get_tv()
            if tv_instance:
                try:
                    if tv_instance.connect():
                        tv_instance.send_key("KEY_POWER")
                        tv_instance.disconnect()
                        return jsonify({"success": True, "message": "Power command sent via Local Fallback"})
                except:
                    pass
            return jsonify({"error": str(e)}), 500
    
    # Fallback to local TV control (legacy)
    tv_instance = get_tv()
    if not tv_instance:
        return jsonify({"error": "TV not configured"}), 400
    
    try:
        if tv_instance.connect():
            tv_instance.send_key("KEY_POWER")
            tv_instance.disconnect()
            return jsonify({"success": True, "message": "Power command sent"})
        return jsonify({"error": "Failed to connect to TV"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/tv/wake', methods=['POST'])
def tv_wake():
    """Wake TV using Wake-on-LAN."""
    if not Config.TV_MAC:
        return jsonify({"error": "TV MAC address not configured"}), 400
    
    try:
        send_magic_packet(Config.TV_MAC)
        return jsonify({"success": True, "message": "Wake-on-LAN packet sent"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/tv/<device_id>/key', methods=['POST'])
def tv_key_control(device_id):
    """Send key press to TV."""
    data = request.json
    key = data.get('key')
    
    if not key:
        return jsonify({"error": "Key required"}), 400
    
    # SmartThings Control
    if len(device_id) > 20:
        # SmartThings doesn't have a generic "send key" capability easily exposed 
        # without specific capabilities like mediaPlayback or channel.
        # Try fallback to local control if available
        tv_instance = get_tv()
        if tv_instance:
            try:
                if tv_instance.connect():
                    tv_instance.send_key(key)
                    tv_instance.disconnect()
                    return jsonify({"success": True, "message": f"Key {key} sent via Local Fallback"})
            except Exception as e:
                print(f"Local fallback failed: {e}")
        
        return jsonify({"error": "Key commands not fully supported via SmartThings API yet, and local fallback failed"}), 501

    # Local Control
    tv_instance = get_tv()
    if not tv_instance:
        return jsonify({"error": "TV not configured"}), 400
    
    try:
        if tv_instance.connect():
            tv_instance.send_key(key)
            tv_instance.disconnect()
            return jsonify({"success": True, "message": f"Key {key} sent"})
        return jsonify({"error": "Failed to connect to TV"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/tv/<device_id>/volume', methods=['POST'])
def tv_volume_control(device_id):
    """Adjust TV volume."""
    data = request.json
    action = data.get('action')  # 'up', 'down', 'mute'
    
    # SmartThings Control
    if len(device_id) > 20:
        api = get_smartthings()
        if not api: return jsonify({"error": "SmartThings not configured"}), 400
        try:# Try fallback to local control on error (e.g. 409 Conflict)
            tv_instance = get_tv()
            if tv_instance:
                try:
                    key_map = {'up': 'KEY_VOLUP', 'down': 'KEY_VOLDOWN', 'mute': 'KEY_MUTE'}
                    key = key_map.get(action)
                    if key and tv_instance.connect():
                        tv_instance.send_key(key)
                        tv_instance.disconnect()
                        return jsonify({"success": True, "message": f"Volume {action} (Local Fallback)"})
                except:
                    pass
            
            
            if action == 'mute':
                api.tv_mute(device_id)
            elif action == 'unmute': # Handle unmute if passed
                api.tv_unmute(device_id)
            elif action == 'up':
                api.execute_command(device_id, 'audioVolume', 'volumeUp')
            elif action == 'down':
                api.execute_command(device_id, 'audioVolume', 'volumeDown')
            else:
                return jsonify({"error": "Invalid action"}), 400
            return jsonify({"success": True, "message": f"Volume {action}"})
        except Exception as e:
            if "409" in str(e):
                return jsonify({"error": "Device is offline or busy (409 Conflict). Try turning it on first."}), 409
            return jsonify({"error": str(e)}), 500

    # Local Control
    key_map = {
        'up': 'KEY_VOLUP',
        'down': 'KEY_VOLDOWN',
        'mute': 'KEY_MUTE'
    }
    
    key = key_map.get(action)
    if not key:
        return jsonify({"error": "Invalid action"}), 400
    
    tv_instance = get_tv()
    if not tv_instance:
        return jsonify({"error": "TV not configured"}), 400
    
    try:
        if tv_instance.connect():
            tv_instance.send_key(key)
            tv_instance.disconnect()
            return jsonify({"success": True, "message": f"Volume {action}"})
        return jsonify({"error": "Failed to connect to TV"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500



@app.route('/api/tv/app', methods=['POST'])
def tv_launch_app():
    """Launch app on TV."""
    data = request.json
    app_id = data.get('app_id')
    
    if not app_id:
        return jsonify({"error": "App ID required"}), 400
    
    tv_instance = get_tv()
    if not tv_instance:
        return jsonify({"error": "TV not configured"}), 400
    
    try:
        if tv_instance.launch_app(app_id):
            return jsonify({"success": True, "message": f"App launched"})
        return jsonify({"error": "Failed to launch app"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/smartthings/<device_id>/status')
def smartthings_status(device_id):
    """Get SmartThings device status."""
    api = get_smartthings()
    if not api:
        return jsonify({"error": "SmartThings not configured"}), 400
    
    try:
        status = api.get_device_status(device_id)
        return jsonify(status)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/smartthings/<device_id>/command', methods=['POST'])
def smartthings_command(device_id):
    """Send command to SmartThings device."""
    data = request.json
    capability = data.get('capability')
    command = data.get('command')
    args = data.get('arguments', [])
    
    api = get_smartthings()
    if not api:
        return jsonify({"error": "SmartThings not configured"}), 400
    
    try:
        result = api.execute_command(device_id, capability, command, args)
        return jsonify({"success": True, "result": result})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/ac/<device_id>/power', methods=['POST'])
def ac_power(device_id):
    """Toggle AC power."""
    data = request.json
    state = data.get('state', 'on')  # 'on' or 'off'
    
    api = get_smartthings()
    if not api:
        return jsonify({"error": "SmartThings not configured"}), 400
    
    try:
        if state == 'on':
            api.ac_power_on(device_id)
        else:
            api.ac_power_off(device_id)
        return jsonify({"success": True, "message": f"AC turned {state}"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/ac/<device_id>/temperature', methods=['POST'])
def ac_temperature(device_id):
    """Set AC temperature."""
    data = request.json
    temp = data.get('temperature')
    
    if not temp:
        return jsonify({"error": "Temperature required"}), 400
    
    api = get_smartthings()
    if not api:
        return jsonify({"error": "SmartThings not configured"}), 400
    
    try:
        api.ac_set_temperature(device_id, int(temp))
        return jsonify({"success": True, "message": f"Temperature set to {temp}°C"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/ac/<device_id>/mode', methods=['POST'])
def ac_mode(device_id):
    """Set AC mode."""
    data = request.json
    mode = data.get('mode')
    
    if not mode:
        return jsonify({"error": "Mode required"}), 400
    
    api = get_smartthings()
    if not api:
        return jsonify({"error": "SmartThings not configured"}), 400
    
    try:
        api.ac_set_mode(device_id, mode)
        return jsonify({"success": True, "message": f"Mode set to {mode}"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/ac/<device_id>/fan', methods=['POST'])
def ac_fan(device_id):
    """Set AC fan mode."""
    data = request.json
    mode = data.get('mode')
    
    api = get_smartthings()
    if not api: return jsonify({"error": "SmartThings not configured"}), 400
    
    try:
        api.ac_set_fan_mode(device_id, mode)
        return jsonify({"success": True, "message": f"Fan mode set to {mode}"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/ac/<device_id>/swing', methods=['POST'])
def ac_swing(device_id):
    """Set AC swing mode."""
    data = request.json
    mode = data.get('mode')
    
    api = get_smartthings()
    if not api: return jsonify({"error": "SmartThings not configured"}), 400
    
    try:
        api.ac_set_fan_oscillation(device_id, mode)
        return jsonify({"success": True, "message": f"Swing mode set to {mode}"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/ac/<device_id>/feature', methods=['POST'])
def ac_feature(device_id):
    """Set AC feature (lighting, beep, etc)."""
    data = request.json
    feature = data.get('feature')
    value = data.get('value') # 'on' or 'off'
    
    api = get_smartthings()
    if not api: return jsonify({"error": "SmartThings not configured"}), 400
    
    try:
        if feature == 'lighting':
            api.ac_set_lighting(device_id, value)
        elif feature == 'beep':
            api.ac_set_beep(device_id, value)
        elif feature == 'autoclean':
            api.ac_set_auto_clean(device_id, value)
        elif feature == 'spi':
            api.ac_set_spi_mode(device_id, value)
        else:
            return jsonify({"error": "Unknown feature"}), 400
            
        return jsonify({"success": True, "message": f"{feature} set to {value}"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/tv/<device_id>/media', methods=['POST'])
def tv_media(device_id):
    """Control TV media playback."""
    data = request.json
    action = data.get('action')
    
    api = get_smartthings()
    if not api: return jsonify({"error": "SmartThings not configured"}), 400
    
    try:
        if action == 'play':
            api.tv_play(device_id)
        elif action == 'pause':
            api.tv_pause(device_id)
        elif action == 'stop':
            api.tv_stop(device_id)
        else:
            return jsonify({"error": "Unknown action"}), 400
        return jsonify({"success": True, "message": f"Media {action}"})
    except Exception as e:
        # Fallback to local control
        tv_instance = get_tv()
        if tv_instance:
            try:
                key_map = {'play': 'KEY_PLAY', 'pause': 'KEY_PAUSE', 'stop': 'KEY_STOP'}
                key = key_map.get(action)
                if key and tv_instance.connect():
                    tv_instance.send_key(key)
                    tv_instance.disconnect()
                    return jsonify({"success": True, "message": f"Media {action} (Local Fallback)"})
            except:
                pass

        if "409" in str(e):
            return jsonify({"error": "Device is offline or busy (409 Conflict). Try turning it on first."}), 409
        return jsonify({"error": str(e)}), 500


@app.route('/api/tv/<device_id>/channel', methods=['POST'])
def tv_channel(device_id):
    """Control TV channel."""
    data = request.json
    action = data.get('action')
    
    api = get_smartthings()
    if not api: return jsonify({"error": "SmartThings not configured"}), 400
    
    try:
        if action == 'up':
            api.tv_channel_up(device_id)
        elif action == 'down':
            api.tv_channel_down(device_id)
        else:
            return jsonify({"error": "Unknown action"}), 400
        return jsonify({"success": True, "message": f"Channel {action}"})
    except Exception as e:
        # Fallback to local control
        tv_instance = get_tv()
        if tv_instance:
            try:
                key_map = {'up': 'KEY_CHUP', 'down': 'KEY_CHDOWN'}
                key = key_map.get(action)
                if key and tv_instance.connect():
                    tv_instance.send_key(key)
                    tv_instance.disconnect()
                    return jsonify({"success": True, "message": f"Channel {action} (Local Fallback)"})
            except:
                pass

        if "409" in str(e):
            return jsonify({"error": "Device is offline or busy (409 Conflict). Try turning it on first."}), 409
        return jsonify({"error": str(e)}), 500


if __name__ == '__main__':
    print("\n" + "="*60)
    print("🏠 Smart Home Web Control Interface")
    print("="*60)
    print(f"Server starting at: http://localhost:5000")
    print("Press Ctrl+C to stop")
    print("="*60 + "\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)
