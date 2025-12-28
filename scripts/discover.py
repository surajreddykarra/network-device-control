"""
Unified Smart Home Discovery & Control

This script provides a single entry point for:
1. Discovering IoT devices on your network
2. Identifying device types based on open ports
3. Routing control commands to the appropriate protocol

Device Detection by Port:
========================
- Ports 8001/8002: Samsung TV (WebSocket API)
- Port 8888: Samsung AC (possible local API - not confirmed)  
- Port 8080/80: Web interface (many devices)
- Port 1883/8883: MQTT (IoT hubs, smart bulbs)
- Port 5683: CoAP (IoT devices)

Control Methods:
===============
- Samsung TV: Local WiFi (WebSocket + REST) - No cloud needed!
- Samsung AC: SmartThings Cloud API (requires PAT)
- Smart Bulbs: BLE, WiFi, or Zigbee (depends on model)

Usage:
    python discover.py              # Full discovery + port scan
    python discover.py --quick      # Quick ARP-only discovery
    python discover.py --control    # Skip discovery, go to control menu
"""

import asyncio
import socket
import subprocess
import re
import sys
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field
from enum import Enum

# Add scripts to path
sys.path.insert(0, str(Path(__file__).parent))

from _util import console, save_json, load_json, print_table


class DeviceType(Enum):
    """Types of smart home devices we can identify."""
    SAMSUNG_TV = "samsung_tv"
    SAMSUNG_AC = "samsung_ac"
    SMART_BULB = "smart_bulb"
    IOT_HUB = "iot_hub"
    UNKNOWN = "unknown"


@dataclass
class DiscoveredDevice:
    """A discovered device on the network."""
    ip: str
    mac: str = ""
    hostname: str = ""
    manufacturer: str = ""
    open_ports: list = field(default_factory=list)
    device_type: DeviceType = DeviceType.UNKNOWN
    capabilities: list = field(default_factory=list)
    
    def identify_type(self):
        """Identify device type based on open ports and manufacturer."""
        ports = self.open_ports
        
        # Samsung TV: WebSocket API ports
        if 8001 in ports or 8002 in ports:
            self.device_type = DeviceType.SAMSUNG_TV
            self.capabilities = ["local_ws", "remote_keys", "app_launch", "wake_on_lan"]
        
        # Samsung AC: Possible local API
        elif 8888 in ports and "samsung" in self.manufacturer.lower():
            self.device_type = DeviceType.SAMSUNG_AC
            self.capabilities = ["local_api_unknown", "smartthings_cloud"]
        
        # MQTT devices (usually hubs or bulbs)
        elif 1883 in ports or 8883 in ports:
            self.device_type = DeviceType.IOT_HUB
            self.capabilities = ["mqtt"]
        
        # Generic smart device with web interface
        elif 80 in ports or 8080 in ports:
            self.capabilities = ["web_interface"]


class NetworkScanner:
    """Network discovery and port scanning."""
    
    # Common IoT ports to scan
    IOT_PORTS = [
        80,     # HTTP
        443,    # HTTPS
        1883,   # MQTT
        5353,   # mDNS
        5683,   # CoAP
        8001,   # Samsung TV WS
        8002,   # Samsung TV WSS
        8080,   # HTTP Alt
        8443,   # HTTPS Alt
        8883,   # MQTT SSL
        8888,   # Various (Samsung AC?)
        9197,   # Samsung TV
        7678,   # Samsung TV
        554,    # RTSP (cameras)
        1900,   # UPnP/SSDP
    ]
    
    # MAC address prefixes for manufacturers
    MAC_PREFIXES = {
        "5c:c1:d7": "Samsung",
        "58:a2:b5": "Samsung",
        "00:1e:e1": "Samsung",
        "a0:7b:e6": "Samsung",
        "94:b9:7e": "Samsung",
        "b8:27:eb": "Raspberry Pi",
        "dc:a6:32": "Raspberry Pi",
        "18:fe:34": "Espressif (ESP)",
        "24:0a:c4": "Espressif (ESP)",
        "cc:50:e3": "Espressif (ESP)",
        "a4:cf:12": "Espressif (ESP)",
        "60:01:94": "Espressif (ESP)",
        "b4:e6:2d": "TP-Link",
        "50:c7:bf": "TP-Link",
        "14:91:82": "TP-Link",
    }
    
    @staticmethod
    def get_arp_table() -> list[DiscoveredDevice]:
        """Get devices from ARP table (fast, but only shows recently active devices)."""
        devices = []
        
        try:
            result = subprocess.run(["arp", "-a"], capture_output=True, text=True)
            
            # Windows ARP output format
            pattern = r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\s+([0-9a-fA-F-]+)"
            
            for match in re.finditer(pattern, result.stdout):
                ip = match.group(1)
                mac = match.group(2).replace("-", ":").lower()
                
                # Skip broadcast addresses
                if ip.endswith(".255") or mac == "ff:ff:ff:ff:ff:ff":
                    continue
                
                # Identify manufacturer
                manufacturer = ""
                mac_prefix = mac[:8]
                for prefix, mfr in NetworkScanner.MAC_PREFIXES.items():
                    if mac.startswith(prefix):
                        manufacturer = mfr
                        break
                
                devices.append(DiscoveredDevice(
                    ip=ip,
                    mac=mac,
                    manufacturer=manufacturer
                ))
        
        except Exception as e:
            console.print(f"[red]Error reading ARP table: {e}[/red]")
        
        return devices
    
    @staticmethod
    def scan_port(ip: str, port: int, timeout: float = 0.5) -> bool:
        """Check if a port is open on a device."""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            result = sock.connect_ex((ip, port))
            sock.close()
            return result == 0
        except:
            return False
    
    @staticmethod
    def scan_device_ports(ip: str, ports: list = None) -> list:
        """Scan multiple ports on a device."""
        if ports is None:
            ports = NetworkScanner.IOT_PORTS
        
        open_ports = []
        for port in ports:
            if NetworkScanner.scan_port(ip, port):
                open_ports.append(port)
        
        return open_ports
    
    @staticmethod
    async def scan_device_ports_async(ip: str, ports: list = None) -> list:
        """Async version of port scanning."""
        if ports is None:
            ports = NetworkScanner.IOT_PORTS
        
        loop = asyncio.get_event_loop()
        tasks = [
            loop.run_in_executor(None, NetworkScanner.scan_port, ip, port)
            for port in ports
        ]
        results = await asyncio.gather(*tasks)
        
        return [port for port, is_open in zip(ports, results) if is_open]


class SmartHomeController:
    """Unified controller for all smart home devices."""
    
    def __init__(self):
        self.devices: list[DiscoveredDevice] = []
        self._tv = None
        self._smartthings = None
    
    def load_saved_devices(self) -> bool:
        """Load previously discovered devices."""
        data = load_json("discovered_devices.json")
        if data:
            self.devices = [
                DiscoveredDevice(
                    ip=d["ip"],
                    mac=d.get("mac", ""),
                    hostname=d.get("hostname", ""),
                    manufacturer=d.get("manufacturer", ""),
                    open_ports=d.get("open_ports", []),
                    device_type=DeviceType(d.get("device_type", "unknown")),
                    capabilities=d.get("capabilities", [])
                )
                for d in data
            ]
            return True
        return False
    
    def save_devices(self):
        """Save discovered devices."""
        data = [
            {
                "ip": d.ip,
                "mac": d.mac,
                "hostname": d.hostname,
                "manufacturer": d.manufacturer,
                "open_ports": d.open_ports,
                "device_type": d.device_type.value,
                "capabilities": d.capabilities
            }
            for d in self.devices
        ]
        save_json("discovered_devices.json", data)
    
    def discover(self, scan_ports: bool = True) -> list[DiscoveredDevice]:
        """Discover devices on the network."""
        console.print("[cyan]🔍 Discovering devices on network...[/cyan]\n")
        
        # Get devices from ARP table
        self.devices = NetworkScanner.get_arp_table()
        console.print(f"[green]Found {len(self.devices)} devices via ARP[/green]")
        
        if scan_ports and self.devices:
            console.print("[cyan]Scanning ports...[/cyan]")
            
            for device in self.devices:
                console.print(f"  Scanning {device.ip}...", end="")
                device.open_ports = NetworkScanner.scan_device_ports(device.ip)
                device.identify_type()
                console.print(f" {len(device.open_ports)} open ports")
        
        self.save_devices()
        return self.devices
    
    def print_devices(self):
        """Print discovered devices in a table."""
        if not self.devices:
            console.print("[yellow]No devices discovered. Run discovery first.[/yellow]")
            return
        
        rows = []
        for d in self.devices:
            device_icon = {
                DeviceType.SAMSUNG_TV: "📺",
                DeviceType.SAMSUNG_AC: "❄️",
                DeviceType.SMART_BULB: "💡",
                DeviceType.IOT_HUB: "🏠",
                DeviceType.UNKNOWN: "❓"
            }.get(d.device_type, "❓")
            
            rows.append({
                "Type": f"{device_icon} {d.device_type.value}",
                "IP": d.ip,
                "MAC": d.mac,
                "Manufacturer": d.manufacturer or "Unknown",
                "Ports": ", ".join(map(str, d.open_ports[:5])) + ("..." if len(d.open_ports) > 5 else ""),
            })
        
        print_table(rows, "Discovered Devices")
    
    def get_tv(self):
        """Get Samsung TV controller."""
        if self._tv is None:
            tv_device = next(
                (d for d in self.devices if d.device_type == DeviceType.SAMSUNG_TV),
                None
            )
            if tv_device:
                from samsung_tv import SamsungTV
                self._tv = SamsungTV(tv_device.ip)
        return self._tv
    
    def get_smartthings(self):
        """Get SmartThings API client."""
        if self._smartthings is None:
            from smartthings import SmartThingsAPI
            self._smartthings = SmartThingsAPI()
        return self._smartthings
    
    def control_tv(self, command: str, *args):
        """
        Control Samsung TV.
        
        Commands:
            connect     - Connect to TV (required first time)
            key <name>  - Send remote key (vol_up, vol_down, home, etc.)
            app <name>  - Launch app (youtube, netflix, etc.)
            power       - Toggle power
            wol         - Wake on LAN
            info        - Get TV info
        """
        tv = self.get_tv()
        if not tv:
            console.print("[red]No Samsung TV found. Run discovery first.[/red]")
            return
        
        from samsung_tv import KEYS, APPS
        
        if command == "connect":
            return tv.connect()
        elif command == "wol":
            return tv.wake_on_lan()
        elif command == "info":
            return tv.get_device_info()
        elif command == "key" and args:
            key_name = args[0].lower()
            if key_name in KEYS:
                return tv.send_key(KEYS[key_name])
            else:
                # Try as raw key code
                return tv.send_key(args[0].upper())
        elif command == "app" and args:
            app_name = args[0].lower()
            if app_name in APPS:
                return tv.launch_app(APPS[app_name])
            else:
                return tv.launch_app(args[0])
        elif command == "power":
            return tv.send_key("KEY_POWER")
        else:
            console.print(f"[yellow]Unknown TV command: {command}[/yellow]")
    
    def control_ac(self, command: str, *args):
        """
        Control Samsung AC via SmartThings.
        
        Commands:
            on/off              - Power control
            temp <degrees>      - Set temperature (16-30)
            mode <mode>         - Set mode (auto, cool, dry, wind)
            fan <speed>         - Set fan (auto, low, medium, high, turbo)
            windfree            - Enable WindFree mode
            status              - Get current status
        """
        st = self.get_smartthings()
        if not st or not st.token:
            console.print("[red]SmartThings not configured. Set SMARTTHINGS_TOKEN.[/red]")
            return
        
        # Get AC device ID
        from config import Config
        ac_id = Config.get_ac_device_id()
        if not ac_id:
            console.print("[yellow]No AC found. Run 'python smartthings.py' to discover devices.[/yellow]")
            return
        
        if command == "on":
            return st.ac_power_on(ac_id)
        elif command == "off":
            return st.ac_power_off(ac_id)
        elif command == "temp" and args:
            return st.ac_set_temperature(ac_id, int(args[0]))
        elif command == "mode" and args:
            return st.ac_set_mode(ac_id, args[0])
        elif command == "fan" and args:
            return st.ac_set_fan_mode(ac_id, args[0])
        elif command == "windfree":
            return st.execute_command(
                ac_id, 
                "custom.airConditionerOptionalMode",
                "setAcOptionalMode", 
                ["windFree"]
            )
        elif command == "status":
            status = st.get_device_status(ac_id)
            if status:
                main = status.get("components", {}).get("main", {})
                console.print(f"  Power: {main.get('switch', {}).get('switch', {}).get('value', '?')}")
                console.print(f"  Temp: {main.get('thermostatCoolingSetpoint', {}).get('coolingSetpoint', {}).get('value', '?')}°C")
                console.print(f"  Mode: {main.get('airConditionerMode', {}).get('airConditionerMode', {}).get('value', '?')}")
                console.print(f"  Fan: {main.get('airConditionerFanMode', {}).get('fanMode', {}).get('value', '?')}")
            return status
        else:
            console.print(f"[yellow]Unknown AC command: {command}[/yellow]")


def interactive_menu(controller: SmartHomeController):
    """Interactive control menu."""
    console.print("\n[bold]🏠 Smart Home Control[/bold]")
    console.print("=" * 40)
    console.print("Commands:")
    console.print("  [cyan]discover[/cyan]      - Scan network for devices")
    console.print("  [cyan]devices[/cyan]       - Show discovered devices")
    console.print("  [cyan]tv <cmd>[/cyan]      - Control TV (connect, key, app, wol)")
    console.print("  [cyan]ac <cmd>[/cyan]      - Control AC (on, off, temp, mode, windfree)")
    console.print("  [cyan]config[/cyan]        - Show configuration status")
    console.print("  [cyan]quit[/cyan]          - Exit")
    console.print("")
    console.print("Examples:")
    console.print("  tv connect       - Connect to Samsung TV")
    console.print("  tv key vol_up    - Volume up")
    console.print("  tv app youtube   - Launch YouTube")
    console.print("  ac windfree      - Enable WindFree mode")
    console.print("  ac temp 24       - Set AC to 24°C")
    console.print("")
    
    while True:
        try:
            cmd = input("\n> ").strip()
            if not cmd:
                continue
            
            parts = cmd.split()
            main_cmd = parts[0].lower()
            args = parts[1:] if len(parts) > 1 else []
            
            if main_cmd == "quit":
                break
            elif main_cmd == "discover":
                controller.discover()
                controller.print_devices()
            elif main_cmd == "devices":
                controller.print_devices()
            elif main_cmd == "tv":
                if args:
                    controller.control_tv(args[0], *args[1:])
                else:
                    console.print("[yellow]Usage: tv <connect|key|app|wol|power|info>[/yellow]")
            elif main_cmd == "ac":
                if args:
                    controller.control_ac(args[0], *args[1:])
                else:
                    console.print("[yellow]Usage: ac <on|off|temp|mode|fan|windfree|status>[/yellow]")
            elif main_cmd == "config":
                from config import Config
                Config.print_status()
            else:
                console.print(f"[yellow]Unknown command: {main_cmd}[/yellow]")
        
        except KeyboardInterrupt:
            break
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")
    
    console.print("\n[cyan]Goodbye! 👋[/cyan]")


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Smart Home Discovery & Control")
    parser.add_argument("--quick", action="store_true", help="Quick discovery (no port scan)")
    parser.add_argument("--control", action="store_true", help="Skip discovery, go to control")
    args = parser.parse_args()
    
    console.print("[bold blue]🏠 Smart Home Discovery & Control[/bold blue]\n")
    
    controller = SmartHomeController()
    
    # Try to load saved devices
    if controller.load_saved_devices():
        console.print(f"[green]Loaded {len(controller.devices)} saved devices[/green]")
    
    if not args.control:
        if not controller.devices:
            controller.discover(scan_ports=not args.quick)
        controller.print_devices()
    
    interactive_menu(controller)


if __name__ == "__main__":
    main()
