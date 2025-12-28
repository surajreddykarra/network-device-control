"""
Smart Home Configuration Manager

Centralized configuration for all smart home devices and credentials.
Loads from environment variables and secrets files.

Required Variables by Device Type:
==================================

Samsung TV (Local WiFi Control):
- TV_IP: IP address on local network
- TV_MAC: MAC address for Wake-on-LAN
- TV token: Auto-saved to secrets/samsung_tv_token.json on first connect

SmartThings Cloud API (for AC, Lights, etc.):
- SMARTTHINGS_TOKEN: Personal Access Token (valid 24 hours)
- Device IDs: Auto-discovered and saved to secrets/smartthings_devices.json

Note on SmartThings PAT Expiration:
===================================
As of December 30, 2024, Personal Access Tokens (PATs) are only valid for 24 hours.
For longer-term access, you need to:
1. Create a SmartApp integration with OAuth flow, OR
2. Use a Schema App with stClientId/stClientSecret, OR  
3. Regenerate the PAT daily

See: https://developer.smartthings.com/docs/connected-services/oauth-integrations
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from typing import Optional
import json

# Project paths
PROJECT_ROOT = Path(__file__).parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
SECRETS_DIR = PROJECT_ROOT / "secrets"

# Ensure directories exist
SECRETS_DIR.mkdir(exist_ok=True)

# Load .env file
load_dotenv(PROJECT_ROOT / ".env")


class Config:
    """Configuration manager for smart home devices."""
    
    # ===== Network Settings =====
    NETWORK_SUBNET: str = os.getenv("NETWORK_SUBNET", "192.168.1.0/24")
    
    # ===== Samsung TV (Local WiFi) =====
    TV_IP: str = os.getenv("TV_IP", "")
    TV_MAC: str = os.getenv("TV_MAC", "")
    TV_PORT: int = int(os.getenv("TV_PORT", "8002"))  # 8001=ws, 8002=wss
    
    # ===== SmartThings Cloud API =====
    SMARTTHINGS_API_BASE: str = "https://api.smartthings.com/v1"
    
    @classmethod
    def get_smartthings_token(cls) -> Optional[str]:
        """Get SmartThings token from env or secrets file."""
        # First try environment
        token = os.getenv("SMARTTHINGS_TOKEN")
        if token:
            return token
        
        # Then try secrets file
        token_file = SECRETS_DIR / "smartthings_token.json"
        if token_file.exists():
            try:
                with open(token_file) as f:
                    data = json.load(f)
                    return data.get("token")
            except:
                pass
        
        return None
    
    @classmethod
    def get_tv_token(cls) -> Optional[str]:
        """Get saved TV WebSocket token."""
        token_file = SECRETS_DIR / "samsung_tv_token.json"
        if token_file.exists():
            try:
                with open(token_file) as f:
                    data = json.load(f)
                    if data.get("ip") == cls.TV_IP:
                        return data.get("token")
            except:
                pass
        return None
    
    @classmethod
    def get_device_ids(cls) -> dict:
        """Get saved SmartThings device IDs by category."""
        devices_file = SECRETS_DIR / "smartthings_devices.json"
        if devices_file.exists():
            try:
                with open(devices_file) as f:
                    return json.load(f)
            except:
                pass
        return {"tvs": [], "acs": [], "other": []}
    
    @classmethod
    def get_ac_device_id(cls) -> Optional[str]:
        """Get the first AC device ID."""
        devices = cls.get_device_ids()
        acs = devices.get("acs", [])
        if acs:
            return acs[0].get("id")
        return None
    
    @classmethod
    def save_token(cls, token_type: str, data: dict):
        """Save a token to secrets folder."""
        token_file = SECRETS_DIR / f"{token_type}_token.json"
        with open(token_file, "w") as f:
            json.dump(data, f, indent=2)
    
    @classmethod
    def print_status(cls):
        """Print current configuration status."""
        from _util import console
        
        console.print("[bold]Configuration Status[/bold]\n")
        
        # TV
        console.print("[cyan]Samsung TV (Local WiFi):[/cyan]")
        console.print(f"  IP: {cls.TV_IP}")
        console.print(f"  MAC: {cls.TV_MAC}")
        console.print(f"  Token: {'✓ Saved' if cls.get_tv_token() else '✗ Not saved (will prompt on first connect)'}")
        
        # SmartThings
        console.print("\n[cyan]SmartThings Cloud API:[/cyan]")
        token = cls.get_smartthings_token()
        console.print(f"  Token: {'✓ Set' if token else '✗ Not set'}")
        if not token:
            console.print("  [yellow]Get token from: https://account.smartthings.com/tokens[/yellow]")
            console.print("  [yellow]Note: PATs expire after 24 hours![/yellow]")
        
        devices = cls.get_device_ids()
        console.print(f"  TVs: {len(devices.get('tvs', []))}")
        console.print(f"  ACs: {len(devices.get('acs', []))}")
        console.print(f"  Other: {len(devices.get('other', []))}")


# Convenience exports
def get_config() -> Config:
    """Get the configuration instance."""
    return Config


if __name__ == "__main__":
    Config.print_status()
