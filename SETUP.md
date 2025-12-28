# Setup Guide

This document lists all the external details and configuration required to run the Smart Things Codex scripts.

## Required Configuration

### 1. Network Information

You'll need to know your local network subnet for device discovery:

- **Network Subnet**: Your local network range (e.g., `192.168.1.0/24`, `10.0.0.0/24`, etc.)
  - Find it by running: `ipconfig` (Windows) or `ifconfig` (Mac/Linux)
  - Look for your IP address and subnet mask

### 2. Samsung Smart TV (for Local WiFi Control)

To control your Samsung TV locally without cloud services:

- **TV IP Address**: The local network IP address of your TV
  - Find it: TV Settings → General → Network → Network Status
  - Example: `192.168.1.8`

- **TV MAC Address**: Required for Wake-on-LAN feature (to turn TV on)
  - Find it: TV Settings → General → Network → Network Status
  - Use the **Wireless MAC Address** if using WiFi
  - Example: `5C:C1:D7:EA:FA:88`

**Note**: On first connection, you'll see a popup on your TV asking to allow the connection. You must accept it. The authentication token will be automatically saved to `secrets/samsung_tv_token.json`.

### 3. Samsung SmartThings Cloud API (for AC, and optionally TV)

To control SmartThings-connected devices (like Samsung AC):

- **SmartThings Personal Access Token (PAT)**
  - Create at: https://account.smartthings.com/tokens
  - Required scopes: `Devices (r, w, x)`, `Locations (r)`
  - ⚠️ **Important**: PATs expire after 24 hours (as of Dec 30, 2024)
  - For longer-term access, see OAuth integration options in the SmartThings docs

**Device IDs** are automatically discovered and saved to `secrets/smartthings_devices.json` when you run the SmartThings scripts.

## Setup Steps

### 1. Install Dependencies

```powershell
cd smart-things-codex
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure Environment Variables

Copy the example configuration file:

```powershell
cp .env.example .env
```

Edit `.env` and fill in your values:

```env
# Samsung TV
TV_IP=192.168.1.8                    # Your TV's IP address
TV_MAC=5C:C1:D7:EA:FA:88            # Your TV's MAC address

# SmartThings Cloud
SMARTTHINGS_TOKEN=your-token-here    # Your PAT from SmartThings

# Network
NETWORK_SUBNET=192.168.1.0/24       # Your network subnet
```

### 3. Discover Devices

Run the discovery script to find devices and scan their capabilities:

```powershell
cd scripts
python discover.py
```

This will:
- Scan your network for IoT devices
- Identify Samsung TVs and other smart devices
- Save discovered devices to `secrets/discovered_devices.json`

### 4. Test TV Control (Optional)

```powershell
python tv_remote.py
```

- First time: Accept the connection prompt on your TV
- Token will be automatically saved for future use

### 5. Test SmartThings Control (Optional)

```powershell
python smartthings.py
```

- Lists all your SmartThings devices
- Discovers device IDs and saves them to `secrets/smartthings_devices.json`

## Data Privacy & Security

All sensitive information is stored in:

- **Environment variables** (`.env` file - never committed to git)
- **Secrets folder** (`secrets/` - never committed to git)

The `.gitignore` file ensures these are never uploaded to GitHub.

### What Gets Stored in Secrets:

- `samsung_tv_token.json` - TV WebSocket authentication token
- `smartthings_token.json` - SmartThings API token (if you prefer file storage)
- `smartthings_devices.json` - Your discovered device IDs
- `discovered_devices.json` - Network scan results with device info
- `port_scan_results.json` - Port scanning results
- Various device status files

**Never share these files or commit them to version control!**

## Troubleshooting

### TV Connection Issues

1. Ensure TV and computer are on the same network
2. Check that TV's IP address hasn't changed (consider setting a static IP in router)
3. Make sure to accept the connection prompt on your TV screen
4. Try both ports 8001 (insecure) and 8002 (secure)

### SmartThings Token Expired

If you get authentication errors:
1. Generate a new PAT at https://account.smartthings.com/tokens
2. Update your `.env` file with the new token
3. Remember: PATs expire after 24 hours

### Network Discovery Not Finding Devices

1. Check your network subnet in `.env`
2. Ensure devices are powered on and connected to WiFi
3. Try running with administrator/sudo privileges
4. Some networks block ARP scanning - try connecting directly to your home router

## Advanced Configuration

See the SmartThings documentation for OAuth integration if you need longer-term API access:
https://developer.smartthings.com/docs/connected-services/oauth-integrations
