"""
Samsung SmartThings Cloud API Integration
==========================================

Control Samsung devices (TV, AC, etc.) via SmartThings cloud API.

AUTHENTICATION
==============

Personal Access Token (PAT):
- Create at: https://account.smartthings.com/tokens
- Select scopes: Devices (r,w,x), Locations (r)
- ⚠️ PATs expire after 24 hours (changed Dec 30, 2024)

For longer-term access, you need OAuth integration:
- SmartApp: Create a SmartApp with OAuth flow for refresh tokens
- Schema App: For third-party cloud-to-cloud integrations
- See: https://developer.smartthings.com/docs/connected-services/oauth-integrations

API OVERVIEW
============

Base URL: https://api.smartthings.com/v1

Key Endpoints:
- GET  /locations              - List your locations (homes)
- GET  /devices                - List all devices
- GET  /devices/{id}           - Get device details
- GET  /devices/{id}/status    - Get device current state
- POST /devices/{id}/commands  - Execute commands

Device Capabilities:
- Each device has "capabilities" that define what it can do
- Commands are sent to specific capabilities
- Common capabilities: switch, audioVolume, airConditionerMode, etc.

SAMSUNG AC CAPABILITIES (WindFree)
==================================

Power & Basics:
- switch: on/off control
- powerConsumptionReport: energy usage tracking

Temperature:
- thermostatCoolingSetpoint: setCoolingSetpoint(temp) [16-30°C]
- temperatureMeasurement: read current room temp

Modes:
- airConditionerMode: setAirConditionerMode(mode)
  Modes: auto, cool, dry, wind
  
- custom.airConditionerOptionalMode: setAcOptionalMode(mode)
  Modes: off, sleep, quiet, speed, windFree, windFreeSleep

Fan:
- airConditionerFanMode: setFanMode(mode)
  Modes: auto, low, medium, high, turbo
  
- fanOscillationMode: setFanOscillationMode(mode)
  Modes: fixed, vertical, horizontal, all

RATE LIMITS
===========

SmartThings API has rate limits:
- 250 requests per 5 minutes per user
- 429 Too Many Requests returned when exceeded
"""

import os
import requests
from pathlib import Path
from dotenv import load_dotenv
from _util import console, save_json, load_json, SECRETS_DIR


# Load environment variables
load_dotenv(SECRETS_DIR.parent / ".env")

SMARTTHINGS_API_BASE = "https://api.smartthings.com/v1"


class SmartThingsAPI:
    """
    Samsung SmartThings Cloud API client.
    
    Provides methods to:
    - List and manage devices
    - Get device status
    - Execute commands on devices
    - Specific helpers for TV and AC control
    
    Attributes:
        token: SmartThings Personal Access Token
        headers: HTTP headers with authorization
    """
    
    def __init__(self, token: str = None):
        """
        Initialize SmartThings API client.
        
        Args:
            token: Optional PAT. If not provided, reads from:
                   1. SMARTTHINGS_TOKEN environment variable
                   2. secrets/smartthings_token.json file
        """
        self.token = token or os.getenv("SMARTTHINGS_TOKEN")
        
        if not self.token:
            # Try to load from secrets
            data = load_json("smartthings_token.json")
            if data:
                self.token = data.get("token")
        
        if not self.token:
            console.print("[yellow]No SmartThings token found.[/yellow]")
            console.print("Get one from: https://account.smartthings.com/tokens")
            console.print("Then save it in secrets/smartthings_token.json or .env file")
            console.print("[yellow]⚠️  Note: PATs expire after 24 hours![/yellow]")
        
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }
    
    def _request(self, method: str, endpoint: str, data: dict = None) -> dict:
        """
        Make authenticated API request.
        
        Args:
            method: HTTP method (GET, POST, PUT, DELETE)
            endpoint: API endpoint (e.g., /devices)
            data: Optional JSON body data
        
        Returns:
            Response JSON as dict, or empty dict on error
        """
        url = f"{SMARTTHINGS_API_BASE}{endpoint}"
        
        try:
            response = requests.request(
                method, url,
                headers=self.headers,
                json=data,
                timeout=10
            )
            
            if response.status_code == 401:
                console.print("[red]Authentication failed. Token may be expired (24hr limit).[/red]")
                console.print("[yellow]Get a new token: https://account.smartthings.com/tokens[/yellow]")
                return {}
            
            if response.status_code == 429:
                console.print("[red]Rate limit exceeded. Wait a few minutes.[/red]")
                # Raise so caller knows
                response.raise_for_status()
            
            response.raise_for_status()
            return response.json() if response.text else {}
        except requests.exceptions.RequestException as e:
            console.print(f"[red]API Error: {e}[/red]")
            raise e
    
    def get_locations(self) -> list:
        """Get all locations (homes) in your account."""
        result = self._request("GET", "/locations")
        return result.get("items", [])
    
    def get_rooms(self, location_id: str) -> list:
        """Get rooms in a location."""
        result = self._request("GET", f"/locations/{location_id}/rooms")
        return result.get("items", [])
    
    def get_devices(self) -> list:
        """Get all devices."""
        result = self._request("GET", "/devices")
        return result.get("items", [])
    
    def get_device(self, device_id: str) -> dict:
        """Get device details."""
        return self._request("GET", f"/devices/{device_id}")
    
    def get_device_status(self, device_id: str) -> dict:
        """Get current status of a device."""
        return self._request("GET", f"/devices/{device_id}/status")
    
    def get_device_health(self, device_id: str) -> dict:
        """Get device health/connectivity status."""
        return self._request("GET", f"/devices/{device_id}/health")
    
    def execute_command(self, device_id: str, capability: str, command: str, args: list = None) -> dict:
        """Execute a command on a device."""
        data = {
            "commands": [{
                "component": "main",
                "capability": capability,
                "command": command,
                "arguments": args or []
            }]
        }
        return self._request("POST", f"/devices/{device_id}/commands", data)
    
    # TV-specific commands
    def tv_power_on(self, device_id: str):
        """Turn TV on."""
        return self.execute_command(device_id, "switch", "on")
    
    def tv_power_off(self, device_id: str):
        """Turn TV off."""
        return self.execute_command(device_id, "switch", "off")
    
    def tv_set_volume(self, device_id: str, volume: int):
        """Set TV volume (0-100)."""
        return self.execute_command(device_id, "audioVolume", "setVolume", [volume])
    
    def tv_mute(self, device_id: str):
        """Mute TV."""
        return self.execute_command(device_id, "audioMute", "mute")
    
    def tv_unmute(self, device_id: str):
        """Unmute TV."""
        return self.execute_command(device_id, "audioMute", "unmute")
    
    def tv_set_channel(self, device_id: str, channel: int):
        """Set TV channel."""
        return self.execute_command(device_id, "tvChannel", "setTvChannel", [channel])
    
    def tv_set_input(self, device_id: str, input_source: str):
        """Set TV input source (HDMI1, HDMI2, etc.)."""
        return self.execute_command(device_id, "mediaInputSource", "setInputSource", [input_source])
    
    def tv_play(self, device_id: str):
        """Play media."""
        return self.execute_command(device_id, "mediaPlayback", "play")

    def tv_pause(self, device_id: str):
        """Pause media."""
        return self.execute_command(device_id, "mediaPlayback", "pause")

    def tv_stop(self, device_id: str):
        """Stop media."""
        return self.execute_command(device_id, "mediaPlayback", "stop")
    
    def tv_channel_up(self, device_id: str):
        """Channel Up."""
        return self.execute_command(device_id, "tvChannel", "channelUp")

    def tv_channel_down(self, device_id: str):
        """Channel Down."""
        return self.execute_command(device_id, "tvChannel", "channelDown")
    
    # AC-specific commands
    def ac_power_on(self, device_id: str):
        """Turn AC on."""
        return self.execute_command(device_id, "switch", "on")
    
    def ac_power_off(self, device_id: str):
        """Turn AC off."""
        return self.execute_command(device_id, "switch", "off")
    
    def ac_set_temperature(self, device_id: str, temp: int):
        """Set AC temperature."""
        return self.execute_command(device_id, "thermostatCoolingSetpoint", "setCoolingSetpoint", [temp])
    
    def ac_set_mode(self, device_id: str, mode: str):
        """Set AC mode (auto, cool, heat, dry, wind)."""
        return self.execute_command(device_id, "airConditionerMode", "setAirConditionerMode", [mode])
    
    def ac_set_fan_mode(self, device_id: str, mode: str):
        """Set AC fan mode (auto, low, medium, high, turbo)."""
        return self.execute_command(device_id, "airConditionerFanMode", "setFanMode", [mode])
    
    def ac_set_optional_mode(self, device_id: str, mode: str):
        """
        Set AC optional/special mode (WindFree, etc).
        
        Args:
            mode: One of "off", "sleep", "quiet", "speed", 
                  "windFree", "windFreeSleep"
        """
        return self.execute_command(
            device_id,
            "custom.airConditionerOptionalMode",
            "setAcOptionalMode",
            [mode]
        )
    
    def ac_set_fan_oscillation(self, device_id: str, mode: str):
        """Set AC fan oscillation/swing (fixed, vertical, horizontal, all)."""
        return self.execute_command(
            device_id,
            "fanOscillationMode",
            "setFanOscillationMode",
            [mode]
        )

    def ac_set_lighting(self, device_id: str, mode: str):
        """Set AC lighting (on/off)."""
        return self.execute_command(device_id, "samsungce.airConditionerLighting", "setLighting", [mode])

    def ac_set_beep(self, device_id: str, mode: str):
        """Set AC beep (on/off)."""
        return self.execute_command(device_id, "samsungce.airConditionerBeep", "setBeep", [mode])

    def ac_set_auto_clean(self, device_id: str, mode: str):
        """Set AC auto clean (on/off)."""
        return self.execute_command(device_id, "custom.autoCleaningMode", "setAutoCleaningMode", [mode])

    def ac_set_spi_mode(self, device_id: str, mode: str):
        """Set AC SPI mode (on/off)."""
        return self.execute_command(device_id, "custom.spiMode", "setSpiMode", [mode])



def setup_token():
    """Interactive setup for SmartThings token."""
    console.print("[bold]SmartThings Token Setup[/bold]\n")
    console.print("1. Go to: https://account.smartthings.com/tokens")
    console.print("2. Log in with your Samsung account")
    console.print("3. Click 'Generate new token'")
    console.print("4. Select scopes: Devices (all), Locations (all)")
    console.print("5. Copy the generated token\n")
    
    token = input("Paste your token here: ").strip()
    
    if token:
        save_json("smartthings_token.json", {"token": token})
        console.print("[green]Token saved![/green]")
        return token
    return None


def main():
    """Main function to explore SmartThings devices."""
    console.print("[bold blue]🏠 SmartThings Cloud API[/bold blue]\n")
    
    # Check for token
    api = SmartThingsAPI()
    
    if not api.token:
        console.print("[yellow]No token found. Let's set one up.[/yellow]\n")
        token = setup_token()
        if not token:
            return
        api = SmartThingsAPI(token)
    
    # Get locations
    console.print("[cyan]Fetching locations...[/cyan]")
    locations = api.get_locations()
    
    if locations:
        console.print(f"\n[bold]📍 Locations ({len(locations)}):[/bold]")
        for loc in locations:
            console.print(f"  • {loc['name']} (ID: {loc['locationId']})")
    
    # Get devices
    console.print("\n[cyan]Fetching devices...[/cyan]")
    devices = api.get_devices()
    
    if not devices:
        console.print("[yellow]No devices found. Make sure devices are added to SmartThings app.[/yellow]")
        return
    
    console.print(f"\n[bold]📱 Devices ({len(devices)}):[/bold]")
    
    tvs = []
    acs = []
    other = []
    
    for device in devices:
        device_type = device.get("type", "")
        name = device.get("label", device.get("name", "Unknown"))
        device_id = device["deviceId"]
        
        # Get capabilities
        capabilities = []
        for comp in device.get("components", []):
            for cap in comp.get("capabilities", []):
                capabilities.append(cap["id"])
        
        device_info = {
            "id": device_id,
            "name": name,
            "type": device_type,
            "capabilities": capabilities
        }
        
        # Categorize
        if "samsungvd.mediaInputSource" in capabilities or "tvChannel" in capabilities:
            tvs.append(device_info)
            console.print(f"  📺 {name}")
        elif "airConditionerMode" in capabilities:
            acs.append(device_info)
            console.print(f"  ❄️ {name}")
        else:
            other.append(device_info)
            console.print(f"  📱 {name}")
        
        console.print(f"      ID: {device_id}")
        console.print(f"      Capabilities: {', '.join(capabilities[:5])}{'...' if len(capabilities) > 5 else ''}")
    
    # Save device info
    save_json("smartthings_devices.json", {
        "tvs": tvs,
        "acs": acs,
        "other": other,
        "all": devices
    })
    
    # Show status of Samsung devices
    if tvs:
        console.print("\n[bold green]📺 Samsung TV Status:[/bold green]")
        for tv in tvs:
            status = api.get_device_status(tv["id"])
            if status:
                main_comp = status.get("components", {}).get("main", {})
                switch = main_comp.get("switch", {}).get("switch", {}).get("value", "unknown")
                volume = main_comp.get("audioVolume", {}).get("volume", {}).get("value", "?")
                console.print(f"  {tv['name']}: {switch}, Volume: {volume}")
    
    if acs:
        console.print("\n[bold blue]❄️ Samsung AC Status:[/bold blue]")
        for ac in acs:
            status = api.get_device_status(ac["id"])
            if status:
                main_comp = status.get("components", {}).get("main", {})
                switch = main_comp.get("switch", {}).get("switch", {}).get("value", "unknown")
                temp = main_comp.get("thermostatCoolingSetpoint", {}).get("coolingSetpoint", {}).get("value", "?")
                mode = main_comp.get("airConditionerMode", {}).get("airConditionerMode", {}).get("value", "?")
                console.print(f"  {ac['name']}: {switch}, Temp: {temp}°C, Mode: {mode}")
    
    # Interactive control
    console.print("\n[bold]🎮 Control Panel[/bold]")
    console.print("Commands:")
    console.print("  tv on/off          - TV power")
    console.print("  tv vol <0-100>     - Set volume")
    console.print("  tv mute/unmute     - Mute control")
    console.print("  ac on/off          - AC power")
    console.print("  ac temp <degrees>  - Set temperature")
    console.print("  ac mode <mode>     - Set mode (cool/heat/auto/dry)")
    console.print("  status             - Refresh device status")
    console.print("  quit               - Exit")
    
    while True:
        try:
            cmd = input("\nCommand: ").strip().lower()
            
            if cmd == "quit":
                break
            elif cmd == "status":
                for tv in tvs:
                    status = api.get_device_status(tv["id"])
                    console.print(f"📺 {tv['name']}: {status}")
            elif cmd.startswith("tv "):
                if not tvs:
                    console.print("[yellow]No TV found[/yellow]")
                    continue
                tv_id = tvs[0]["id"]
                subcmd = cmd[3:].strip()
                
                if subcmd == "on":
                    api.tv_power_on(tv_id)
                    console.print("[green]TV turning on...[/green]")
                elif subcmd == "off":
                    api.tv_power_off(tv_id)
                    console.print("[green]TV turning off...[/green]")
                elif subcmd == "mute":
                    api.tv_mute(tv_id)
                elif subcmd == "unmute":
                    api.tv_unmute(tv_id)
                elif subcmd.startswith("vol "):
                    vol = int(subcmd[4:])
                    api.tv_set_volume(tv_id, vol)
                    console.print(f"[green]Volume set to {vol}[/green]")
            
            elif cmd.startswith("ac "):
                if not acs:
                    console.print("[yellow]No AC found[/yellow]")
                    continue
                ac_id = acs[0]["id"]
                subcmd = cmd[3:].strip()
                
                if subcmd == "on":
                    api.ac_power_on(ac_id)
                    console.print("[green]AC turning on...[/green]")
                elif subcmd == "off":
                    api.ac_power_off(ac_id)
                    console.print("[green]AC turning off...[/green]")
                elif subcmd.startswith("temp "):
                    temp = int(subcmd[5:])
                    api.ac_set_temperature(ac_id, temp)
                    console.print(f"[green]Temperature set to {temp}°C[/green]")
                elif subcmd.startswith("mode "):
                    mode = subcmd[5:]
                    api.ac_set_mode(ac_id, mode)
                    console.print(f"[green]Mode set to {mode}[/green]")
        
        except KeyboardInterrupt:
            break
        except ValueError as e:
            console.print(f"[red]Invalid value: {e}[/red]")
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")


if __name__ == "__main__":
    main()
