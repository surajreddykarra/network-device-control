"""Scan for Samsung AC on the network."""
import socket
import requests
import sys

if len(sys.argv) < 2:
    print("Usage: python scan_ac.py <ip1> <ip2> <ip3> ...")
    print("Example: python scan_ac.py 192.168.1.2 192.168.1.3")
    print("\nOr run discover.py first to find devices, then use IPs from there")
    sys.exit(1)

# Get IPs from command line arguments
unknown_ips = sys.argv[1:]

# Samsung AC typically uses ports: 8888, 2878, 8001
ac_ports = [80, 443, 2878, 8888, 8001, 8080, 8443, 1812, 20002]

print('Scanning for Samsung AC...')
print('=' * 50)

for ip in unknown_ips:
    open_ports = []
    for port in ac_ports:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(0.5)
        result = sock.connect_ex((ip, port))
        if result == 0:
            open_ports.append(port)
        sock.close()
    
    if open_ports:
        print(f'{ip}: ports {open_ports}')
        
        # Try to get info from HTTP ports
        for port in [80, 8080, 8888]:
            if port in open_ports:
                try:
                    r = requests.get(f'http://{ip}:{port}/', timeout=2)
                    server = r.headers.get('Server', '')
                    print(f'  HTTP {port}: {r.status_code} - {server}')
                except:
                    pass
    else:
        print(f'{ip}: no AC ports open')
