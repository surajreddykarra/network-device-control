# Smart Things Codex 🏠

A Python toolkit for discovering and controlling IoT devices on your local network. Built to explore Samsung Smart TVs, Samsung WindFree AC, and other smart home devices.

Inspired by [Andrej Karpathy's home automation adventure](https://x.com/karpathy/status/2005067301511630926).

## 🎯 What This Does

1. **Network Discovery** - Find IoT devices on your network via ARP
2. **Port Scanning** - Identify device types by their open ports
3. **Samsung TV Control** - Direct local WiFi control (no cloud!)
4. **Samsung AC Control** - Cloud control via SmartThings API
5. **Unified Controller** - Single interface for all devices

## 📱 Supported Devices

| Device | Control Method | Cloud Required |
|--------|---------------|----------------|
| Samsung Smart TV (Tizen) | Local WiFi WebSocket/REST | ❌ No |
| Samsung WindFree AC | SmartThings Cloud API | ✅ Yes |

## 🚀 Quick Start

### 1. Setup Environment

```powershell
cd smart-things-codex
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure Your Devices

Copy the example configuration:

```powershell
cp .env.example .env
```

Edit `.env` with your device information:

```env
# Find your TV's IP and MAC in: TV Settings → General → Network → Network Status
TV_IP=192.168.1.xxx
TV_MAC=XX:XX:XX:XX:XX:XX

# Generate token at: https://account.smartthings.com/tokens
SMARTTHINGS_TOKEN=your-token-here

# Your network subnet for device discovery
NETWORK_SUBNET=192.168.1.0/24
```

**📖 Need help?** See [SETUP.md](SETUP.md) for detailed configuration instructions.

### 3. Discover & Control

```powershell
cd scripts
python discover.py          # Unified discovery + control
python tv_remote.py         # TV-specific remote
python smartthings.py       # SmartThings devices
```

**First-time TV users**: You'll see a popup on your TV asking to allow the connection. Accept it!

---

## 📺 Samsung TV Control

**Control Method: Local WiFi** (no cloud required!)

### How It Works

1. **WebSocket API** (ports 8001/8002): Remote control keys
2. **REST API** (port 8001): App launching/closing
3. **Wake-on-LAN**: Wake TV from standby

First connection requires accepting a popup on the TV. Token is auto-saved.

### Setup

1. Find your TV's IP address: TV Settings → General → Network → Network Status
2. Find your TV's MAC address (for Wake-on-LAN): Same location as IP
3. Add to `.env` file:
   ```env
   TV_IP=192.168.1.xxx
   TV_MAC=XX:XX:XX:XX:XX:XX
   ```

### Quick Commands

```powershell
python scripts/tv_remote.py             # Interactive remote
python scripts/tv_remote.py youtube     # Open YouTube
python scripts/tv_remote.py wake        # Wake TV from standby
```

### Python API

```python
from samsung_tv import SamsungTV
from config import Config

tv = SamsungTV(Config.TV_IP)
tv.connect()  # Accept popup on TV first time!
tv.send_key("KEY_VOLUP")
tv.launch_app("111299001912")  # YouTube
tv.wake_on_lan()  # Wake from standby
```

### Available TV Controls

| Category | Commands |
|----------|----------|
| **Power** | `wake`, `power`, `off` |
| **Volume** | `vol_up`, `vol_down`, `mute` |
| **Navigation** | `up`, `down`, `left`, `right`, `enter`, `back`, `home` |
| **Apps** | `youtube`, `netflix`, `prime`, `spotify`, `browser` |
| **Playback** | `play`, `pause`, `stop`, `ff`, `rewind` |

---

## ❄️ Samsung AC Control (SmartThings)

**Control Method: SmartThings Cloud API**

### ⚠️ Token Expiration Warning

SmartThings Personal Access Tokens (PATs) now expire after **24 hours** (changed Dec 30, 2024).

**Setup:**
1. Go to https://account.smartthings.com/tokens
2. Generate a new token with Device scopes (Read, Write, Execute)
3. Add to `.env` file: `SMARTTHINGS_TOKEN=your-token-here`
4. Run `python scripts/smartthings.py` to discover your devices
5. **Regenerate token daily** or implement OAuth flow for long-term access

### Quick Commands

```powershell
python scripts/discover.py --control

# In the menu:
> ac on            # Turn on
> ac temp 24       # Set to 24°C
> ac mode cool     # Cooling mode
> ac windfree      # Enable WindFree
> ac status        # Show current state
```

### Python API

```python
from smartthings import SmartThingsAPI
from config import Config

api = SmartThingsAPI()
device_id = Config.get_ac_device_id()  # Auto-discovered

api.ac_power_on(device_id)
api.ac_set_temperature(device_id, 24)
api.ac_set_mode(device_id, "cool")
api.ac_set_optional_mode(device_id, "windFree")
```

### Available AC Modes

| Category | Options |
|----------|---------|
| **AC Modes** | `auto`, `cool`, `dry`, `wind` |
| **Fan Speeds** | `auto`, `low`, `medium`, `high`, `turbo` |
| **Special Modes** | `off`, `sleep`, `quiet`, `speed`, `windFree`, `windFreeSleep` |
| **Oscillation** | `fixed`, `vertical`, `horizontal`, `all` |

---

## 🔧 All Scripts

| Script | Purpose |
|--------|---------|
| `discover.py` | **Main entry** - Unified discovery + control menu |
| `tv_remote.py` | CLI remote control for TV |
| `samsung_tv.py` | Samsung TV WebSocket/REST API module |
| `smartthings.py` | SmartThings Cloud API client |
| `config.py` | Configuration manager |
| `iot_discover.py` | Network device discovery |
| `port_scan.py` | Port scanner for IoT devices |

---

## 📁 Project Structure

```
smart-things-codex/
├── scripts/
│   ├── discover.py       # Main entry point
│   ├── tv_remote.py      # TV remote CLI
│   ├── samsung_tv.py     # TV API module
│   ├── smartthings.py    # Cloud API client
│   ├── config.py         # Configuration
│   └── _util.py          # Utilities
├── secrets/              # Gitignored credentials
│   ├── samsung_tv_token.json
│   ├── smartthings_token.json
│   └── smartthings_devices.json
├── .env                  # Environment variables
├── .env.example          # Template
└── requirements.txt
```

---

## ⚙️ Configuration

### Required Variables

| Device | Variable | Description |
|--------|----------|-------------|
| TV | `TV_IP` | IP address (find in TV network settings) |
| TV | `TV_MAC` | MAC for WoL (find in TV network settings) |
| AC | `SMARTTHINGS_TOKEN` | PAT from SmartThings (24hr expiry!) |
| Network | `NETWORK_SUBNET` | Your network range (e.g., `192.168.1.0/24`) |

### Where to Set

1. **Environment variables** in `.env` file
2. **Auto-discovered** and saved to `secrets/` folder
3. **Hardcoded defaults** in `config.py`

---

## 💡 Troubleshooting

### TV Connection Issues
- Ensure TV is **ON** (not just standby)
- TV and computer must be on **same network**
- Check TV Settings → General → External Device Manager → Device Connect Manager
- Look for permission popup on TV

### Wake-on-LAN Not Working
1. Enable "Network Standby Mode" in TV settings
2. TV should be in standby (red LED), not fully off

### SmartThings Token Expired
```
Authentication failed. Token may be expired (24hr limit).
```
→ Generate new token at https://account.smartthings.com/tokens

---

## 🔒 Security Notes

- **secrets/** folder is gitignored - never commit tokens
- **TV Token** - Auto-generated, stored locally
- **SmartThings PAT** - Expires in 24 hours
- **Local network only** - TV control works only on same WiFi

---

## 📚 References

- [Samsung SmartThings API](https://developer.smartthings.com/docs/api/public)
- [SmartThings OAuth](https://developer.smartthings.com/docs/connected-services/oauth-integrations)
