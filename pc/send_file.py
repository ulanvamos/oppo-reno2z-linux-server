"""Sends a file to `nc -l -p PORT` on the phone over the USB network (Windows).
Dosyayi USB agi uzerinden telefonda dinleyen `nc -l -p PORT` komutuna gonderir.

  python send_file.py paket.tar 9000
"""
import hashlib, socket, subprocess, sys

# bind to the USB adapter, otherwise a VPN may swallow the 169.254.x.x route
ps = "(Get-NetAdapter | ? { $_.InterfaceDescription -match 'NDIS' -and $_.Status -eq 'Up' } | Get-NetIPAddress -AddressFamily IPv4).IPAddress"
ip = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.split()
if not ip:
    sys.exit("USB network adapter (NDIS) not found")
b = open(sys.argv[1], "rb").read()
s = socket.create_connection(("169.254.77.1", int(sys.argv[2])), timeout=20, source_address=(ip[0], 0))
s.sendall(b)
s.shutdown(socket.SHUT_WR)
try:
    s.recv(1)
except OSError:
    pass
s.close()
print(len(b), "bytes, sha256", hashlib.sha256(b).hexdigest())
