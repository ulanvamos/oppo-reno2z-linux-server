#!/bin/sh
# Copies the service files into a new Alpine root and enables them.  Usage: sh install-files.sh /yeni ssh_key.pub
# Hizmet dosyalarini yeni Alpine kokune yerlestirir ve acilisa ekler. Bolumlere dokunmaz.
set -e
Y=$(cd "${1:?root directory}" && pwd); KEY=${2:?ssh public key file}; case $KEY in /*) ;; *) KEY=$PWD/$KEY;; esac
cd "$(dirname "$0")/files"
[ -x "$Y/bin/busybox" ] || { echo "STOP: $Y is not an Alpine root"; exit 1; }
grep -qE '^(ssh-ed25519|ssh-rsa|ecdsa-|sk-)' "$KEY" 2>/dev/null || { echo "STOP: $KEY is not an SSH PUBLIC key"; exit 1; }
mkdir -p "$Y/usr/local/sbin" "$Y/usr/local/bin" "$Y/etc/init.d" "$Y/etc/conf.d" "$Y/etc/ssh" "$Y/etc/wpa_supplicant" "$Y/root/.ssh"
put() { cp "$1" "$Y$2"; chmod "$3" "$Y$2"; }
for f in reno-wifi reno-usb-izle reno-guc reno-pil reno-isi seri-kabuk; do put $f /usr/local/sbin/$f 755; done
for f in wifi-ekle pil; do put $f /usr/local/bin/$f 755; done
for s in ag usb wifi pil isi; do put init.reno-$s /etc/init.d/reno-$s 755; done
put conf.reno-pil /etc/conf.d/reno-pil 644; put inittab /etc/inittab 644; put sshd_config /etc/ssh/sshd_config 644
for f in reboot poweroff halt; do ln -sf /usr/local/sbin/reno-guc "$Y/sbin/$f"; done
echo reno2z > "$Y/etc/hostname"
printf '127.0.0.1\tlocalhost reno2z\n::1\tlocalhost\n' > "$Y/etc/hosts"
printf 'LABEL=reno-kok\t/\text4\trw,noatime\t0 0\ntmpfs\t/tmp\ttmpfs\tnosuid,nodev,size=1g\t0 0\n' > "$Y/etc/fstab"
echo 'wpa_supplicant_args="-iwlan0 -Dnl80211"' > "$Y/etc/conf.d/wpa_supplicant"
[ -e "$Y/etc/wpa_supplicant/wpa_supplicant.conf" ] && ! grep -q '^#' "$Y/etc/wpa_supplicant/wpa_supplicant.conf" || printf 'ctrl_interface=/run/wpa_supplicant\nupdate_config=0\n' > "$Y/etc/wpa_supplicant/wpa_supplicant.conf"
chmod 600 "$Y/etc/wpa_supplicant/wpa_supplicant.conf"
chmod 700 "$Y/root" "$Y/root/.ssh"; cp "$KEY" "$Y/root/.ssh/authorized_keys"; chmod 600 "$Y/root/.ssh/authorized_keys"
on() { r=$1; shift; mkdir -p "$Y/etc/runlevels/$r"; for s in "$@"; do [ -e "$Y/etc/init.d/$s" ] && ln -sf /etc/init.d/$s "$Y/etc/runlevels/$r/$s" || echo "WARNING: service $s is not installed"; done; }
on sysinit devfs dmesg
on boot bootmisc hostname syslog sysctl swclock seedrng loopback reno-usb
on default reno-wifi wpa_supplicant wpa_cli reno-ag sshd chronyd reno-pil
on shutdown killprocs mount-ro savecache
echo "done: files are in place"
