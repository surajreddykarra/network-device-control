"""
Samsung Smart TV Controller
Connect to Samsung TV via WebSocket API (for 2016+ models with Tizen OS).

This module supports Samsung TVs with Tizen OS (2016+):
- Uses WebSocket API on ports 8001 (ws) and 8002 (wss)
- Supports remote control commands and app launching
- Requires one-time pairing (accept prompt on TV screen)

Based on Samsung Tizen TV API documentation
"""

import base64
import json
import ssl
import time
from pathlib import Path
from wakeonlan import send_magic_packet
import websocket

from _util import console, save_json, load_json, SECRETS_DIR


class SamsungTV:
    """Controller for Samsung Smart TVs (2016+ Tizen models)."""
    
    def __init__(self, ip: str, port: int = 8002, name: str = "PythonRemote"):
        self.ip = ip
        self.port = port
        self.name = name
        self.name_b64 = base64.b64encode(name.encode()).decode()
        self.token = None
        self.ws = None
        
        # Load saved token
        self._load_token()
    
    def _get_ws_url(self) -> str:
        """Get WebSocket URL for TV connection."""
        token_param = f"&token={self.token}" if self.token else ""
        
        if self.port == 8002:
            # Secure WebSocket
            return f"wss://{self.ip}:{self.port}/api/v2/channels/samsung.remote.control?name={self.name_b64}{token_param}"
        else:
            # Insecure WebSocket
            return f"ws://{self.ip}:{self.port}/api/v2/channels/samsung.remote.control?name={self.name_b64}"
    
    def _load_token(self):
        """Load saved auth token."""
        data = load_json("samsung_tv_token.json")
        if data and data.get("ip") == self.ip:
            self.token = data.get("token")
            console.print(f"[green]Loaded saved token for {self.ip}[/green]")
    
    def _save_token(self, token: str):
        """Save auth token for future use."""
        self.token = token
        save_json("samsung_tv_token.json", {
            "ip": self.ip,
            "token": token,
            "name": self.name
        })
    
    def get_device_info(self) -> dict:
        """Get TV device information via REST API."""
        import requests
        
        try:
            # Try secure first, then insecure
            for port in [8002, 8001]:
                try:
                    protocol = "https" if port == 8002 else "http"
                    url = f"{protocol}://{self.ip}:{port}/api/v2/"
                    response = requests.get(url, timeout=5, verify=False)
                    if response.ok:
                        return response.json()
                except:
                    continue
        except Exception as e:
            console.print(f"[red]Error getting device info: {e}[/red]")
        return {}
    
    def connect(self) -> bool:
        """
        Connect to the TV via WebSocket.
        
        IMPORTANT: When connecting for the first time, you'll see a popup
        on the TV asking to allow the connection. You must ACCEPT it!
        """
        console.print(f"[cyan]Connecting to Samsung TV at {self.ip}:{self.port}...[/cyan]")
        console.print("[yellow]⚠️  Check your TV! If prompted, ALLOW the connection![/yellow]")
        
        url = self._get_ws_url()
        console.print(f"[dim]URL: {url}[/dim]")
        
        try:
            # SSL context for self-signed cert
            ssl_opt = None
            if self.port == 8002:
                ssl_opt = {"cert_reqs": ssl.CERT_NONE}
            
            self.ws = websocket.create_connection(
                url,
                timeout=15,
                sslopt=ssl_opt
            )
            
            # Wait for response (may contain token)
            response = self.ws.recv()
            data = json.loads(response)
            
            console.print(f"[green]Connected! Response: {data.get('event')}[/green]")
            
            # Extract and save token if provided
            if data.get("data", {}).get("token"):
                self._save_token(data["data"]["token"])
                console.print("[green]✓ Token received and saved![/green]")
            
            return True
            
        except websocket.WebSocketTimeoutException:
            console.print("[red]Connection timed out. Is the TV on?[/red]")
            return False
        except Exception as e:
            console.print(f"[red]Connection failed: {e}[/red]")
            return False
    
    def disconnect(self):
        """Close WebSocket connection."""
        if self.ws:
            self.ws.close()
            self.ws = None
            console.print("[cyan]Disconnected from TV[/cyan]")
    
    def send_key(self, key: str):
        """
        Send a remote control key command.
        
        Common keys:
        - KEY_POWER, KEY_POWEROFF
        - KEY_VOLUP, KEY_VOLDOWN, KEY_MUTE
        - KEY_CHUP, KEY_CHDOWN
        - KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT, KEY_ENTER
        - KEY_RETURN, KEY_EXIT, KEY_HOME
        - KEY_MENU, KEY_INFO, KEY_GUIDE
        - KEY_SOURCE, KEY_HDMI
        - KEY_0 through KEY_9
        - KEY_PLAY, KEY_PAUSE, KEY_STOP, KEY_FF, KEY_REWIND
        """
        if not self.ws:
            console.print("[red]Not connected. Call connect() first.[/red]")
            return False
        
        payload = {
            "method": "ms.remote.control",
            "params": {
                "Cmd": "Click",
                "DataOfCmd": key,
                "Option": "false",
                "TypeOfRemote": "SendRemoteKey"
            }
        }
        
        try:
            self.ws.send(json.dumps(payload))
            console.print(f"[green]Sent: {key}[/green]")
            return True
        except Exception as e:
            console.print(f"[red]Error sending key: {e}[/red]")
            return False
    
    def get_installed_apps(self, timeout: float = 3.0) -> list:
        """Get list of installed apps on the TV."""
        if not self.ws:
            console.print("[red]Not connected. Call connect() first.[/red]")
            return []
        
        payload = {
            "method": "ms.channel.emit",
            "params": {
                "event": "ed.installedApp.get",
                "to": "host"
            }
        }
        
        try:
            self.ws.settimeout(timeout)
            self.ws.send(json.dumps(payload))
            response = self.ws.recv()
            data = json.loads(response)
            
            apps = data.get("data", {}).get("data", {}).get("data", [])
            return apps
        except TimeoutError:
            console.print("[yellow]Timeout getting apps (this is normal on some TVs)[/yellow]")
            return []
        except Exception as e:
            console.print(f"[yellow]Could not get apps: {e}[/yellow]")
            return []
    
    def launch_app(self, app_id: str):
        """Launch an app by its ID using REST API (more reliable)."""
        import requests
        
        # REST API method - more reliable than WebSocket for app launching
        url = f"http://{self.ip}:8001/api/v2/applications/{app_id}"
        try:
            response = requests.post(url, timeout=5)
            if response.status_code == 200:
                console.print(f"[green]Launched app: {app_id}[/green]")
                return True
            else:
                console.print(f"[yellow]App launch returned status {response.status_code}[/yellow]")
                return False
        except Exception as e:
            console.print(f"[red]Error launching app: {e}[/red]")
            return False
    
    def close_app(self, app_id: str):
        """Close a running app by its ID."""
        import requests
        
        url = f"http://{self.ip}:8001/api/v2/applications/{app_id}"
        try:
            response = requests.delete(url, timeout=5)
            if response.status_code == 200:
                console.print(f"[green]Closed app: {app_id}[/green]")
                return True
            else:
                console.print(f"[yellow]App close returned status {response.status_code}[/yellow]")
                return False
        except Exception as e:
            console.print(f"[red]Error closing app: {e}[/red]")
            return False
    
    def get_app_status(self, app_id: str) -> dict:
        """Get status of an app (running, visible, etc)."""
        import requests
        
        url = f"http://{self.ip}:8001/api/v2/applications/{app_id}"
        try:
            response = requests.get(url, timeout=5)
            if response.ok:
                return response.json()
        except:
            pass
        return {}
    
    def wake_on_lan(self, mac: str = None):
        """Wake the TV using Wake-on-LAN."""
        if mac is None:
            mac = self.mac if hasattr(self, 'mac') else None
            if not mac:
                raise ValueError("MAC address required for Wake-on-LAN. Set TV_MAC in .env or pass as argument.")
        
        console.print(f"[cyan]Sending Wake-on-LAN to {mac}...[/cyan]")
        send_magic_packet(mac)
        console.print("[green]WoL packet sent![/green]")


# Common Samsung TV keys
KEYS = {
    # Power
    "power": "KEY_POWER",
    "off": "KEY_POWEROFF",
    
    # Volume
    "vol_up": "KEY_VOLUP",
    "vol_down": "KEY_VOLDOWN",
    "mute": "KEY_MUTE",
    
    # Channels
    "ch_up": "KEY_CHUP",
    "ch_down": "KEY_CHDOWN",
    
    # Navigation
    "up": "KEY_UP",
    "down": "KEY_DOWN",
    "left": "KEY_LEFT",
    "right": "KEY_RIGHT",
    "enter": "KEY_ENTER",
    "back": "KEY_RETURN",
    "exit": "KEY_EXIT",
    "home": "KEY_HOME",
    
    # Menu
    "menu": "KEY_MENU",
    "info": "KEY_INFO",
    "guide": "KEY_GUIDE",
    "source": "KEY_SOURCE",
    
    # Playback
    "play": "KEY_PLAY",
    "pause": "KEY_PAUSE",
    "stop": "KEY_STOP",
    "ff": "KEY_FF",
    "rewind": "KEY_REWIND",
}


# Common app IDs
APPS = {
    "youtube": "111299001912",
    "netflix": "3201907018807",
    "prime_video": "3201910019365",
    "disney_plus": "3201901017640",
    "apple_tv": "3201807016597",
    "spotify": "3201606009684",
    "browser": "org.tizen.browser",
}


def main():
    """Main function to test TV connection."""
    console.print("[bold blue]📺 Samsung TV Controller[/bold blue]\n")
    
    # Try to find TV IP from port scan
    scan_results = load_json("port_scan_results.json")
    tv_ip = None
    
    if scan_results:
        for device in scan_results:
            ports = [p["port"] for p in device.get("open_ports", [])]
            if 8001 in ports or 8002 in ports:
                tv_ip = device["ip"]
                console.print(f"[green]Found TV at {tv_ip}[/green]")
                break
    
    if not tv_ip:
        console.print("[yellow]TV not found in scan results.[/yellow]")
        tv_ip = input("Enter TV IP address: ").strip()
    
    # Create controller
    tv = SamsungTV(tv_ip)
    
    # Get device info first
    console.print("\n[cyan]Getting device info...[/cyan]")
    info = tv.get_device_info()
    if info:
        device = info.get("device", {})
        console.print(f"  Model: {device.get('modelName', 'Unknown')}")
        console.print(f"  Name: {device.get('name', 'Unknown')}")
        console.print(f"  OS: {device.get('OS', 'Unknown')}")
        console.print(f"  ID: {device.get('id', 'Unknown')}")
        save_json("samsung_tv_info.json", info)
    
    # Connect
    console.print("\n[bold]Connecting to TV...[/bold]")
    console.print("[yellow]👀 Watch your TV for a permission popup![/yellow]\n")
    
    if tv.connect():
        console.print("\n[bold green]✓ Successfully connected to TV![/bold green]")
        
        # Demo: List installed apps
        console.print("\n[cyan]Getting installed apps...[/cyan]")
        apps = tv.get_installed_apps()
        if apps:
            console.print(f"Found {len(apps)} apps:")
            for app in apps[:10]:  # Show first 10
                console.print(f"  • {app.get('name', 'Unknown')} (ID: {app.get('appId', 'Unknown')})")
            save_json("samsung_tv_apps.json", apps)
        
        # Interactive mode
        console.print("\n[bold]📱 Remote Control Mode[/bold]")
        console.print("Commands: vol_up, vol_down, mute, home, back, enter, up, down, left, right")
        console.print("Type 'quit' to exit\n")
        
        while True:
            try:
                cmd = input("Command: ").strip().lower()
                if cmd == "quit":
                    break
                elif cmd in KEYS:
                    tv.send_key(KEYS[cmd])
                elif cmd.startswith("app "):
                    app_name = cmd[4:]
                    if app_name in APPS:
                        tv.launch_app(APPS[app_name])
                    else:
                        console.print(f"[yellow]Unknown app. Available: {', '.join(APPS.keys())}[/yellow]")
                elif cmd == "apps":
                    console.print(f"Available apps: {', '.join(APPS.keys())}")
                elif cmd.startswith("key "):
                    tv.send_key(cmd[4:].upper())
                else:
                    console.print(f"[yellow]Unknown command. Try: {', '.join(list(KEYS.keys())[:5])}...[/yellow]")
            except KeyboardInterrupt:
                break
        
        tv.disconnect()
    else:
        console.print("\n[yellow]Connection tips:[/yellow]")
        console.print("  1. Make sure the TV is ON (not just standby)")
        console.print("  2. TV and computer must be on same network")
        console.print("  3. Check if TV allows 'Remote Access' in settings")
        console.print("  4. Try: Settings > General > External Device Manager > Device Connect Manager")


if __name__ == "__main__":
    # Suppress SSL warnings
    import urllib3
    urllib3.disable_warnings()
    
    main()
