"""Get installed apps from Samsung TV."""
import json, time
from samsung_tv import SamsungTV
from config import Config

tv = SamsungTV(Config.TV_IP)
if tv.connect():
    print('Requesting installed apps list from TV...')
    
    payload = {
        'method': 'ms.channel.emit',
        'params': {
            'event': 'ed.installedApp.get',
            'to': 'host'
        }
    }
    
    tv.ws.settimeout(5)
    tv.ws.send(json.dumps(payload))
    
    # Try to receive multiple messages
    for i in range(5):
        try:
            response = tv.ws.recv()
            data = json.loads(response)
            event = data.get('event', 'unknown')
            print(f'Response {i+1}: {event}')
            
            if 'data' in data:
                inner = data.get('data', {})
                if isinstance(inner, dict):
                    apps = inner.get('data', [])
                    if apps:
                        print(f'\nFound {len(apps)} apps:\n')
                        for app in apps:
                            name = app.get('name', 'Unknown')
                            app_id = app.get('appId', 'Unknown')
                            print(f'  {name}: {app_id}')
                        
                        # Save to file
                        from config import SECRETS_DIR
                        with open(SECRETS_DIR / 'tv_apps.json', 'w') as f:
                            json.dump(apps, f, indent=2)
                        print('\nSaved to secrets/tv_apps.json')
                        break
        except TimeoutError:
            print('  (timeout)')
            break
        except Exception as e:
            print(f'  (error: {e})')
            break
    
    tv.disconnect()
