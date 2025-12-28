"""
Samsung TV Remote Control CLI
Simple command-line interface to control your Samsung Smart TV.

Usage:
    python tv_remote.py [command] [args]

Examples:
    python tv_remote.py                  # Interactive mode
    python tv_remote.py youtube          # Open YouTube
    python tv_remote.py vol 25           # Set volume to 25
    python tv_remote.py mute             # Toggle mute
    python tv_remote.py wake             # Wake TV via WoL
"""

import sys
import time
import argparse
import requests
import urllib3
urllib3.disable_warnings()

from _util import console, load_json, save_json
from samsung_tv import SamsungTV, KEYS
from wakeonlan import send_magic_packet
from config import Config


# TV Configuration from environment/config
TV_IP = Config.TV_IP
TV_MAC = Config.TV_MAC

# Updated KEYS with working power key
KEYS_OVERRIDE = {
    "power": "KEY_POWER",  # This works for power toggle
    "off": "KEY_POWER",    # Same key for off
}

# App IDs (discovered for your TV)
APPS = {
    "youtube": "111299001912",
    "netflix": "3201907018807",
    "prime": "3201910019365",
    "hotstar": "3201909019981",  # JioHotstar/Disney+ Hotstar
    "spotify": "3201606009684",
    "browser": "org.tizen.browser",
    "settings": "com.samsung.tv.settings",
    "smartthings": "3201710015037",
}


def wake_tv():
    """Wake TV using Wake-on-LAN."""
    console.print(f"[cyan]Sending Wake-on-LAN to {TV_MAC}...[/cyan]")
    send_magic_packet(TV_MAC)
    console.print("[green]✓ WoL packet sent! TV should wake up in a few seconds.[/green]")


def launch_app(app_name: str):
    """Launch an app on the TV."""
    app_id = APPS.get(app_name.lower())
    if not app_id:
        # Try using the input as direct app ID
        app_id = app_name
    
    console.print(f"[cyan]Launching {app_name}...[/cyan]")
    url = f"http://{TV_IP}:8001/api/v2/applications/{app_id}"
    try:
        r = requests.post(url, timeout=5)
        if r.status_code == 200:
            console.print(f"[green]✓ {app_name} launched![/green]")
            return True
        else:
            console.print(f"[red]✗ Failed (status {r.status_code})[/red]")
            return False
    except Exception as e:
        console.print(f"[red]✗ Error: {e}[/red]")
        return False


def close_app(app_name: str):
    """Close an app on the TV."""
    app_id = APPS.get(app_name.lower(), app_name)
    
    console.print(f"[cyan]Closing {app_name}...[/cyan]")
    url = f"http://{TV_IP}:8001/api/v2/applications/{app_id}"
    try:
        r = requests.delete(url, timeout=5)
        if r.status_code == 200:
            console.print(f"[green]✓ {app_name} closed![/green]")
            return True
        else:
            console.print(f"[yellow]Status {r.status_code}[/yellow]")
            return False
    except Exception as e:
        console.print(f"[red]✗ Error: {e}[/red]")
        return False


def send_key(key: str, tv: SamsungTV = None):
    """Send a remote key command."""
    should_disconnect = False
    if tv is None:
        tv = SamsungTV(TV_IP)
        if not tv.connect():
            return False
        should_disconnect = True
    
    # Resolve key name
    key_code = KEYS.get(key.lower(), key.upper())
    if not key_code.startswith("KEY_"):
        key_code = f"KEY_{key_code}"
    
    result = tv.send_key(key_code)
    
    if should_disconnect:
        tv.disconnect()
    
    return result


def send_keys(keys: list, delay: float = 0.3):
    """Send multiple keys with delay between them."""
    tv = SamsungTV(TV_IP)
    if not tv.connect():
        return False
    
    for key in keys:
        send_key(key, tv)
        time.sleep(delay)
    
    tv.disconnect()
    return True


def get_tv_info():
    """Get TV information."""
    try:
        r = requests.get(f"http://{TV_IP}:8001/api/v2/", timeout=5)
        if r.ok:
            return r.json()
    except:
        pass
    return None


def print_help():
    """Print help information."""
    console.print("""
[bold blue]📺 Samsung TV Remote Control[/bold blue]

[bold]Remote Keys:[/bold]
  power, off          Power on/off
  vol_up, vol_down    Volume control
  mute                Toggle mute
  ch_up, ch_down      Channel up/down
  up, down, left, right   Navigation
  enter, back, exit   Selection/Back
  home, menu, info    Menu buttons
  play, pause, stop   Playback
  ff, rewind          Fast forward/rewind
  0-9                 Number keys

[bold]Apps:[/bold]
  youtube, netflix, prime, hotstar, spotify, browser

[bold]Commands:[/bold]
  wake                Wake TV via Wake-on-LAN
  info                Show TV information
  open <app>          Launch an app
  close <app>         Close an app
  key <KEY_NAME>      Send raw key (e.g., KEY_VOLUP)
  
[bold]Examples:[/bold]
  vol_up              Turn volume up
  open youtube        Open YouTube
  close youtube       Close YouTube
  home                Go to home screen
  wake                Wake up TV
""")


def interactive_mode():
    """Run interactive remote control mode."""
    console.print("[bold blue]📺 Samsung TV Remote Control[/bold blue]")
    console.print(f"[dim]TV: {TV_IP} | MAC: {TV_MAC}[/dim]\n")
    
    # Check if TV is on
    info = get_tv_info()
    if info:
        device = info.get("device", {})
        console.print(f"[green]✓ TV Online: {device.get('name', 'Samsung TV')}[/green]")
        console.print(f"[dim]  Model: {device.get('modelName', 'Unknown')} | Power: {device.get('PowerState', 'Unknown')}[/dim]\n")
    else:
        console.print("[yellow]⚠ TV might be off or unreachable. Try 'wake' command.[/yellow]\n")
    
    print_help()
    
    tv = None
    
    while True:
        try:
            cmd = input("\n[Remote] ▶ ").strip().lower()
            
            if not cmd:
                continue
            
            if cmd in ["quit", "exit", "q"]:
                break
            
            elif cmd == "help":
                print_help()
            
            elif cmd == "wake":
                wake_tv()
            
            elif cmd == "info":
                info = get_tv_info()
                if info:
                    import json
                    console.print(json.dumps(info, indent=2))
                else:
                    console.print("[red]Could not get TV info[/red]")
            
            elif cmd.startswith("open "):
                app = cmd[5:].strip()
                launch_app(app)
            
            elif cmd.startswith("close "):
                app = cmd[6:].strip()
                close_app(app)
            
            elif cmd in APPS:
                # Direct app name
                launch_app(cmd)
            
            elif cmd in KEYS or cmd.upper().startswith("KEY_"):
                # Remote key
                if tv is None:
                    tv = SamsungTV(TV_IP)
                    tv.connect()
                send_key(cmd, tv)
            
            elif cmd.startswith("key "):
                # Raw key
                key = cmd[4:].strip()
                if tv is None:
                    tv = SamsungTV(TV_IP)
                    tv.connect()
                send_key(key, tv)
            
            # Volume shortcuts
            elif cmd in ["v+", "v-"]:
                if tv is None:
                    tv = SamsungTV(TV_IP)
                    tv.connect()
                send_key("vol_up" if cmd == "v+" else "vol_down", tv)
            
            # Number keys
            elif cmd.isdigit():
                if tv is None:
                    tv = SamsungTV(TV_IP)
                    tv.connect()
                for digit in cmd:
                    send_key(f"KEY_{digit}", tv)
                    time.sleep(0.2)
            
            else:
                # Try as a key
                if tv is None:
                    tv = SamsungTV(TV_IP)
                    if not tv.connect():
                        console.print("[red]Could not connect to TV[/red]")
                        tv = None
                        continue
                send_key(cmd, tv)
        
        except KeyboardInterrupt:
            console.print("\n[dim]Use 'quit' to exit[/dim]")
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")
    
    if tv:
        tv.disconnect()
    
    console.print("[dim]Goodbye![/dim]")


def main():
    parser = argparse.ArgumentParser(description="Samsung TV Remote Control")
    parser.add_argument("command", nargs="?", help="Command to execute")
    parser.add_argument("args", nargs="*", help="Command arguments")
    
    args = parser.parse_args()
    
    if args.command is None:
        # Interactive mode
        interactive_mode()
    
    elif args.command == "wake":
        wake_tv()
    
    elif args.command == "info":
        info = get_tv_info()
        if info:
            import json
            print(json.dumps(info, indent=2))
    
    elif args.command in ["open", "launch"]:
        if args.args:
            launch_app(args.args[0])
        else:
            console.print("[red]Usage: tv_remote.py open <app_name>[/red]")
    
    elif args.command == "close":
        if args.args:
            close_app(args.args[0])
        else:
            console.print("[red]Usage: tv_remote.py close <app_name>[/red]")
    
    elif args.command in APPS:
        launch_app(args.command)
    
    elif args.command in KEYS:
        send_key(args.command)
    
    elif args.command.upper().startswith("KEY_"):
        send_key(args.command)
    
    else:
        # Try as key
        send_key(args.command)


if __name__ == "__main__":
    main()
