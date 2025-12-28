"""
IoT Device Discovery Script
Finds devices on your local network using ARP scanning and mDNS.
"""

import socket
import subprocess
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from _util import console, get_local_ip, get_network_prefix, save_json, print_table


def arp_scan(network_prefix: str) -> list[dict]:
    """
    Scan network using ARP requests.
    Works by pinging all IPs and then checking ARP table.
    """
    console.print(f"[cyan]Scanning network {network_prefix}.0/24...[/cyan]")
    
    devices = []
    ips_to_scan = [f"{network_prefix}.{i}" for i in range(1, 255)]
    
    def ping_ip(ip: str) -> str | None:
        try:
            # Windows ping with timeout
            result = subprocess.run(
                ["ping", "-n", "1", "-w", "500", ip],
                capture_output=True,
                text=True,
                timeout=2
            )
            if result.returncode == 0:
                return ip
        except:
            pass
        return None
    
    # Parallel ping
    console.print("[yellow]Pinging all IPs (this takes ~30 seconds)...[/yellow]")
    live_ips = []
    with ThreadPoolExecutor(max_workers=50) as executor:
        futures = {executor.submit(ping_ip, ip): ip for ip in ips_to_scan}
        for future in as_completed(futures):
            result = future.result()
            if result:
                live_ips.append(result)
                console.print(f"  [green]Found: {result}[/green]")
    
    # Get ARP table
    console.print("[cyan]Reading ARP table...[/cyan]")
    arp_result = subprocess.run(["arp", "-a"], capture_output=True, text=True)
    
    # Parse ARP output (Windows format)
    # Example: "  192.168.1.1          aa-bb-cc-dd-ee-ff     dynamic"
    arp_pattern = r"(\d+\.\d+\.\d+\.\d+)\s+([\w-]+)\s+(\w+)"
    
    for line in arp_result.stdout.split("\n"):
        match = re.search(arp_pattern, line)
        if match:
            ip, mac, arp_type = match.groups()
            if ip.startswith(network_prefix):
                # Try to get hostname
                hostname = ""
                try:
                    hostname = socket.gethostbyaddr(ip)[0]
                except:
                    pass
                
                devices.append({
                    "ip": ip,
                    "mac": mac.replace("-", ":").upper(),
                    "hostname": hostname,
                    "type": arp_type
                })
    
    return devices


def identify_device_type(mac: str, hostname: str) -> str:
    """Guess device type from MAC OUI or hostname."""
    mac_upper = mac.upper()
    hostname_lower = hostname.lower()
    
    # Samsung OUIs (Organizational Unique Identifiers)
    samsung_ouis = [
        "00:07:AB", "00:12:47", "00:12:FB", "00:13:77", "00:15:99",
        "00:16:32", "00:16:6B", "00:16:6C", "00:17:C9", "00:17:D5",
        "00:18:AF", "00:1A:8A", "00:1B:98", "00:1C:43", "00:1D:25",
        "00:1D:F6", "00:1E:7D", "00:1F:CC", "00:1F:CD", "00:21:19",
        "00:21:4C", "00:21:D1", "00:21:D2", "00:23:39", "00:23:99",
        "00:23:D6", "00:23:D7", "00:24:54", "00:24:90", "00:24:91",
        "00:25:66", "00:25:67", "00:26:37", "4C:C9:5E",  # Your TV!
        "5C:C1:D7",  # Your TV wireless!
        "34:23:BA", "38:01:97", "40:16:7E", "44:4E:1A",
        "50:01:BB", "50:85:69", "54:40:AD", "58:C3:8B",
        "64:B3:10", "68:27:37", "78:BD:BC", "84:25:DB",
        "8C:71:F8", "94:35:0A", "98:0C:82", "9C:02:98",
        "A0:82:1F", "A8:06:00", "AC:5A:14", "B4:3A:28",
        "B8:57:D8", "BC:14:EF", "BC:20:A4", "BC:44:86",
        "C4:73:1E", "C8:19:F7", "CC:07:AB", "D0:59:E4",
        "D4:88:90", "E4:7C:F9", "E8:E5:D6", "EC:1F:72",
        "F0:25:B7", "F4:7B:5E", "F8:04:2E",
    ]
    
    # Check MAC prefix
    mac_prefix = mac_upper[:8]
    if mac_prefix in samsung_ouis or mac_upper.startswith("4C:C9:5E") or mac_upper.startswith("5C:C1:D7"):
        if "tv" in hostname_lower or "tizen" in hostname_lower:
            return "📺 Samsung TV"
        elif "ac" in hostname_lower or "air" in hostname_lower:
            return "❄️ Samsung AC"
        return "📱 Samsung Device"
    
    # Check hostname patterns
    if any(x in hostname_lower for x in ["tv", "tizen", "samsung"]):
        return "📺 Samsung TV"
    if any(x in hostname_lower for x in ["bulb", "light", "yeelight", "hue"]):
        return "💡 Smart Bulb"
    if any(x in hostname_lower for x in ["echo", "alexa", "amazon"]):
        return "🔊 Amazon Echo"
    if any(x in hostname_lower for x in ["google", "nest", "home"]):
        return "🔊 Google Home"
    if any(x in hostname_lower for x in ["iphone", "ipad", "mac"]):
        return "🍎 Apple Device"
    if any(x in hostname_lower for x in ["android", "pixel", "galaxy"]):
        return "📱 Android Device"
    if any(x in hostname_lower for x in ["router", "gateway"]):
        return "🌐 Router"
    
    return "❓ Unknown"


def discover_mdns_services():
    """Discover devices via mDNS/Bonjour (requires zeroconf)."""
    try:
        from zeroconf import ServiceBrowser, Zeroconf, ServiceListener
        import time
        
        console.print("[cyan]Scanning for mDNS services...[/cyan]")
        
        services_found = []
        
        class MyListener(ServiceListener):
            def add_service(self, zc, type_, name):
                info = zc.get_service_info(type_, name)
                if info:
                    services_found.append({
                        "name": name,
                        "type": type_,
                        "server": info.server,
                        "port": info.port,
                        "addresses": [socket.inet_ntoa(addr) for addr in info.addresses]
                    })
                    console.print(f"  [green]Found service: {name}[/green]")
            
            def remove_service(self, zc, type_, name):
                pass
            
            def update_service(self, zc, type_, name):
                pass
        
        zeroconf = Zeroconf()
        listener = MyListener()
        
        # Common IoT service types
        service_types = [
            "_samsung._tcp.local.",
            "_samsungtv._tcp.local.",
            "_smartthings._tcp.local.",
            "_hue._tcp.local.",
            "_hap._tcp.local.",  # HomeKit
            "_airplay._tcp.local.",
            "_raop._tcp.local.",
            "_googlecast._tcp.local.",
            "_http._tcp.local.",
            "_https._tcp.local.",
        ]
        
        browsers = []
        for stype in service_types:
            try:
                browser = ServiceBrowser(zeroconf, stype, listener)
                browsers.append(browser)
            except:
                pass
        
        # Wait for discovery
        time.sleep(5)
        zeroconf.close()
        
        return services_found
    except ImportError:
        console.print("[yellow]zeroconf not installed, skipping mDNS scan[/yellow]")
        return []


def main():
    console.print("[bold blue]🔍 IoT Device Discovery[/bold blue]\n")
    
    local_ip = get_local_ip()
    network_prefix = get_network_prefix()
    
    console.print(f"[cyan]Your IP: {local_ip}[/cyan]")
    console.print(f"[cyan]Network: {network_prefix}.0/24[/cyan]\n")
    
    # ARP Scan
    devices = arp_scan(network_prefix)
    
    # Identify device types
    for device in devices:
        device["device_type"] = identify_device_type(device["mac"], device["hostname"])
    
    # mDNS scan
    mdns_services = discover_mdns_services()
    
    # Print results
    console.print("\n")
    print_table(
        "📡 Discovered Devices",
        ["IP", "MAC", "Hostname", "Type"],
        [[d["ip"], d["mac"], d["hostname"] or "-", d["device_type"]] for d in devices]
    )
    
    if mdns_services:
        console.print("\n")
        print_table(
            "🌐 mDNS Services",
            ["Name", "Type", "Port", "Addresses"],
            [[s["name"][:40], s["type"], s["port"], ", ".join(s["addresses"])] for s in mdns_services]
        )
    
    # Save results
    results = {
        "local_ip": local_ip,
        "network": f"{network_prefix}.0/24",
        "devices": devices,
        "mdns_services": mdns_services
    }
    save_json("discovered_devices.json", results)
    
    # Highlight Samsung devices
    samsung_devices = [d for d in devices if "Samsung" in d["device_type"]]
    if samsung_devices:
        console.print("\n[bold green]🎯 Samsung Devices Found:[/bold green]")
        for d in samsung_devices:
            console.print(f"  {d['device_type']}: {d['ip']} ({d['mac']})")
    
    return devices


if __name__ == "__main__":
    main()
