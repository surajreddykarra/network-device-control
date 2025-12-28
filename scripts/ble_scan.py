"""
BLE (Bluetooth Low Energy) Device Scanner
Discovers smart bulbs and other BLE devices.

Common BLE smart bulb brands:
- Govee, Yeelight, Magic Home, Philips Hue, LIFX
"""

import asyncio
from bleak import BleakScanner, BleakClient
from _util import console, save_json


# Common BLE bulb service UUIDs
KNOWN_SERVICES = {
    # Generic
    "0000ff00-0000-1000-8000-00805f9b34fb": "Magic Home / Generic RGB",
    "0000ffd0-0000-1000-8000-00805f9b34fb": "Generic LED",
    "0000ffd5-0000-1000-8000-00805f9b34fb": "Generic LED Control",
    "0000fff0-0000-1000-8000-00805f9b34fb": "Generic Light",
    
    # Govee
    "00010203-0405-0607-0809-0a0b0c0d1910": "Govee LED",
    
    # Standard BLE services
    "00001800-0000-1000-8000-00805f9b34fb": "Generic Access",
    "00001801-0000-1000-8000-00805f9b34fb": "Generic Attribute",
    "0000180a-0000-1000-8000-00805f9b34fb": "Device Information",
    "0000180f-0000-1000-8000-00805f9b34fb": "Battery Service",
}

# Manufacturer IDs for smart bulb brands
MANUFACTURERS = {
    0x0001: "Ericsson",
    0x0006: "Microsoft", 
    0x004C: "Apple",
    0x0059: "Nordic Semiconductor",
    0x0075: "Samsung",
    0x00E0: "Google",
    0x0171: "Amazon",
    0x0499: "Ruuvi",
    0x0546: "Govee",
}


async def scan_ble_devices(timeout: float = 10.0) -> list:
    """Scan for BLE devices."""
    console.print(f"[cyan]Scanning for BLE devices ({timeout}s)...[/cyan]")
    console.print("[dim]Make sure Bluetooth is enabled on this computer[/dim]\n")
    
    devices = []
    
    def detection_callback(device, advertisement_data):
        # Extract manufacturer data
        manufacturer = "Unknown"
        if advertisement_data.manufacturer_data:
            for mfr_id in advertisement_data.manufacturer_data.keys():
                if mfr_id in MANUFACTURERS:
                    manufacturer = MANUFACTURERS[mfr_id]
                    break
                else:
                    manufacturer = f"ID: 0x{mfr_id:04X}"
        
        # Check for light-related service UUIDs
        is_likely_bulb = False
        services = advertisement_data.service_uuids or []
        for uuid in services:
            uuid_lower = uuid.lower()
            if uuid_lower in KNOWN_SERVICES:
                if "LED" in KNOWN_SERVICES[uuid_lower] or "Light" in KNOWN_SERVICES[uuid_lower]:
                    is_likely_bulb = True
                    break
        
        # Check name for bulb keywords
        name = device.name or advertisement_data.local_name or ""
        if any(kw in name.lower() for kw in ["bulb", "light", "led", "govee", "yeelight", "hue", "lifx", "lamp"]):
            is_likely_bulb = True
        
        device_info = {
            "address": device.address,
            "name": name or "Unknown",
            "rssi": advertisement_data.rssi,
            "manufacturer": manufacturer,
            "services": services,
            "is_likely_bulb": is_likely_bulb
        }
        
        # Print as we find them
        icon = "💡" if is_likely_bulb else "📱"
        rssi_bar = "█" * max(0, (100 + advertisement_data.rssi) // 10)
        console.print(f"  {icon} {name or 'Unknown':<30} {device.address} RSSI:{advertisement_data.rssi:>4}dBm {rssi_bar}")
        
        devices.append(device_info)
    
    scanner = BleakScanner(detection_callback=detection_callback)
    await scanner.start()
    await asyncio.sleep(timeout)
    await scanner.stop()
    
    return devices


async def get_device_details(address: str) -> dict:
    """Connect to a BLE device and get detailed information."""
    console.print(f"\n[cyan]Connecting to {address}...[/cyan]")
    
    details = {
        "address": address,
        "services": [],
        "characteristics": []
    }
    
    try:
        async with BleakClient(address, timeout=10.0) as client:
            if client.is_connected:
                console.print(f"[green]Connected![/green]")
                
                # Get all services
                for service in client.services:
                    service_name = KNOWN_SERVICES.get(service.uuid.lower(), service.description or "Unknown")
                    
                    service_info = {
                        "uuid": service.uuid,
                        "name": service_name,
                        "characteristics": []
                    }
                    
                    console.print(f"\n  Service: {service_name}")
                    console.print(f"    UUID: {service.uuid}")
                    
                    for char in service.characteristics:
                        char_info = {
                            "uuid": char.uuid,
                            "properties": char.properties,
                            "description": char.description
                        }
                        
                        # Try to read if readable
                        if "read" in char.properties:
                            try:
                                value = await client.read_gatt_char(char.uuid)
                                char_info["value"] = value.hex()
                                char_info["value_str"] = value.decode(errors='ignore')
                            except Exception as e:
                                char_info["read_error"] = str(e)
                        
                        service_info["characteristics"].append(char_info)
                        
                        props = ", ".join(char.properties)
                        console.print(f"      - {char.description or 'Characteristic'}: {props}")
                    
                    details["services"].append(service_info)
                
    except Exception as e:
        console.print(f"[red]Connection failed: {e}[/red]")
        details["error"] = str(e)
    
    return details


class BLEBulbController:
    """
    Generic BLE bulb controller.
    Works with many cheap LED bulbs that use common protocols.
    """
    
    def __init__(self, address: str):
        self.address = address
        self.client = None
        
        # Common characteristic UUIDs for LED control
        self.write_char = None
    
    async def connect(self):
        """Connect to the bulb."""
        self.client = BleakClient(self.address)
        await self.client.connect()
        
        if self.client.is_connected:
            console.print(f"[green]Connected to {self.address}[/green]")
            
            # Find writable characteristic
            for service in self.client.services:
                for char in service.characteristics:
                    if "write" in char.properties or "write-without-response" in char.properties:
                        self.write_char = char.uuid
                        console.print(f"[dim]Write characteristic: {char.uuid}[/dim]")
                        break
            
            return True
        return False
    
    async def disconnect(self):
        """Disconnect from the bulb."""
        if self.client and self.client.is_connected:
            await self.client.disconnect()
    
    async def send_command(self, data: bytes):
        """Send raw command to bulb."""
        if self.write_char and self.client:
            try:
                await self.client.write_gatt_char(self.write_char, data, response=False)
                return True
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")
        return False
    
    # Magic Home / Generic RGB protocol commands
    async def turn_on(self):
        """Turn the bulb on."""
        await self.send_command(bytes([0x71, 0x23, 0x0F]))
    
    async def turn_off(self):
        """Turn the bulb off."""
        await self.send_command(bytes([0x71, 0x24, 0x0F]))
    
    async def set_color(self, r: int, g: int, b: int):
        """Set RGB color (0-255 for each)."""
        # Magic Home protocol
        checksum = (0x31 + r + g + b) & 0xFF
        await self.send_command(bytes([0x31, r, g, b, 0x00, 0x00, 0x0F, checksum]))
    
    async def set_brightness(self, brightness: int):
        """Set brightness (0-100)."""
        level = int(brightness * 255 / 100)
        await self.set_color(level, level, level)


async def main():
    """Main function to scan and interact with BLE devices."""
    console.print("[bold blue]📡 BLE Device Scanner[/bold blue]\n")
    
    # Scan for devices
    devices = await scan_ble_devices(timeout=10.0)
    
    # Filter likely bulbs
    bulbs = [d for d in devices if d["is_likely_bulb"]]
    other_devices = [d for d in devices if not d["is_likely_bulb"]]
    
    console.print(f"\n[bold]Found {len(devices)} devices total[/bold]")
    console.print(f"  💡 Likely smart bulbs: {len(bulbs)}")
    console.print(f"  📱 Other devices: {len(other_devices)}")
    
    # Save results
    save_json("ble_devices.json", {
        "total": len(devices),
        "bulbs": bulbs,
        "other": other_devices,
        "all_devices": devices
    })
    
    # If bulbs found, offer to explore
    if bulbs:
        console.print("\n[bold green]💡 Smart Bulbs Found:[/bold green]")
        for i, bulb in enumerate(bulbs):
            console.print(f"  {i+1}. {bulb['name']} ({bulb['address']})")
        
        console.print("\n[cyan]To control a bulb, you can use BLEBulbController class.[/cyan]")
        console.print("Example:")
        console.print("  controller = BLEBulbController('XX:XX:XX:XX:XX:XX')")
        console.print("  await controller.connect()")
        console.print("  await controller.turn_on()")
        console.print("  await controller.set_color(255, 0, 0)  # Red")
    else:
        console.print("\n[yellow]No smart bulbs detected. They may need to be in pairing mode.[/yellow]")
        console.print("Tips:")
        console.print("  1. Turn bulb off/on quickly 3-5 times to enter pairing mode")
        console.print("  2. Check if bulb uses WiFi instead of BLE (e.g., Tuya/SmartLife)")
        console.print("  3. Some bulbs only advertise when not connected to their app")


if __name__ == "__main__":
    asyncio.run(main())
