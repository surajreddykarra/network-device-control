"""
Port Scanner for IoT Devices
Scans common IoT ports on discovered devices.
"""

import socket
from concurrent.futures import ThreadPoolExecutor, as_completed
from _util import console, load_json, save_json, print_table


# Common IoT ports to scan
IOT_PORTS = {
    # Web interfaces
    80: "HTTP",
    443: "HTTPS",
    8080: "HTTP Alt",
    8443: "HTTPS Alt",
    8001: "Samsung TV WebSocket (insecure)",
    8002: "Samsung TV WebSocket (secure)",
    
    # Samsung specific
    7676: "Samsung TV Legacy",
    7678: "Samsung TV Pairing",
    8000: "Samsung TV HTTP",
    9197: "Samsung TV WoL",
    9110: "Samsung TV",
    9119: "Samsung TV",
    55000: "Samsung TV Remote",
    
    # SmartThings / IoT
    9443: "SmartThings",
    39500: "SmartThings Hub",
    
    # UPnP / DLNA
    1900: "UPnP/SSDP",
    5000: "UPnP/DLNA",
    
    # Other smart home
    1883: "MQTT",
    8883: "MQTT TLS",
    5353: "mDNS",
    56700: "LIFX",
    
    # Common services
    22: "SSH",
    23: "Telnet",
    53: "DNS",
    554: "RTSP (Camera)",
    5555: "ADB (Android Debug)",
}


def scan_port(ip: str, port: int, timeout: float = 1.0) -> tuple[int, bool, str]:
    """Scan a single port on an IP address."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        result = sock.connect_ex((ip, port))
        is_open = result == 0
        
        # Try to grab banner if open
        banner = ""
        if is_open:
            try:
                sock.send(b"GET / HTTP/1.1\r\nHost: localhost\r\n\r\n")
                sock.settimeout(0.5)
                banner = sock.recv(200).decode(errors='ignore').strip()[:50]
            except:
                pass
        
        return port, is_open, banner
    except:
        return port, False, ""
    finally:
        sock.close()


def scan_device(ip: str, ports: list[int] = None) -> dict:
    """Scan all IoT ports on a device."""
    if ports is None:
        ports = list(IOT_PORTS.keys())
    
    console.print(f"[cyan]Scanning {ip}...[/cyan]")
    
    open_ports = []
    with ThreadPoolExecutor(max_workers=20) as executor:
        futures = {executor.submit(scan_port, ip, port): port for port in ports}
        for future in as_completed(futures):
            port, is_open, banner = future.result()
            if is_open:
                service = IOT_PORTS.get(port, "Unknown")
                open_ports.append({
                    "port": port,
                    "service": service,
                    "banner": banner
                })
                console.print(f"  [green]✓ Port {port} ({service}) - OPEN[/green]")
    
    return {
        "ip": ip,
        "open_ports": sorted(open_ports, key=lambda x: x["port"])
    }


def scan_all_devices(devices: list[dict] = None) -> list[dict]:
    """Scan all discovered devices."""
    if devices is None:
        # Load from discovery results
        data = load_json("discovered_devices.json")
        if not data:
            console.print("[red]No discovered devices. Run iot_discover.py first.[/red]")
            return []
        devices = data["devices"]
    
    results = []
    for device in devices:
        ip = device["ip"]
        scan_result = scan_device(ip)
        scan_result["mac"] = device.get("mac", "")
        scan_result["hostname"] = device.get("hostname", "")
        scan_result["device_type"] = device.get("device_type", "")
        results.append(scan_result)
    
    return results


def main():
    console.print("[bold blue]🔓 IoT Port Scanner[/bold blue]\n")
    
    # Load discovered devices
    data = load_json("discovered_devices.json")
    if not data:
        console.print("[red]No discovered devices. Run iot_discover.py first.[/red]")
        return
    
    devices = data["devices"]
    console.print(f"[cyan]Found {len(devices)} devices to scan[/cyan]\n")
    
    # Scan all devices
    results = []
    for device in devices:
        scan_result = scan_device(device["ip"])
        scan_result["mac"] = device.get("mac", "")
        scan_result["hostname"] = device.get("hostname", "")
        scan_result["device_type"] = device.get("device_type", "")
        results.append(scan_result)
        console.print("")
    
    # Print summary
    console.print("\n[bold]📊 Scan Results Summary[/bold]\n")
    
    for result in results:
        if result["open_ports"]:
            console.print(f"[bold]{result['ip']}[/bold] ({result['device_type']})")
            for port_info in result["open_ports"]:
                banner_str = f" - {port_info['banner']}" if port_info['banner'] else ""
                console.print(f"  • Port {port_info['port']}: {port_info['service']}{banner_str}")
            console.print("")
    
    # Find Samsung TVs (they have port 8001/8002 open)
    samsung_tvs = []
    for result in results:
        ports = [p["port"] for p in result["open_ports"]]
        if 8001 in ports or 8002 in ports:
            samsung_tvs.append(result)
    
    if samsung_tvs:
        console.print("[bold green]🎯 Samsung TVs Found (WebSocket API available):[/bold green]")
        for tv in samsung_tvs:
            console.print(f"  📺 {tv['ip']} - Ready for connection!")
            console.print(f"     Use samsung_tv.py to connect and control")
    
    # Save results
    save_json("port_scan_results.json", results)


if __name__ == "__main__":
    main()
