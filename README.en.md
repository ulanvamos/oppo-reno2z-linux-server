# Turning a screenless Oppo Reno 2Z into a Linux server

[Türkçe](README.md)

This Oppo Reno 2Z (CPH1945/CPH1951, MediaTek MT6779) has no screen at all, not even the flex cable, and no UART access. It now runs without Android: it boots straight into Alpine Linux, joins Wi-Fi and waits for SSH. This repo has the steps, the scripts and the problems we ran into.

> **⚠️ Read this first**
> - **The `userdata` partition gets erased.** Apps, photos and accounts are gone for good.
> - **You can break your phone.** You do this at your own risk.
> - **This model only.** Do not flash these files on another phone. The method may help you, the files will not.
> - **Tested on one single phone.** Its bootloader was already unlocked and its `system` and `vendor` partitions were Android 11.
> - Unlocking the bootloader is not covered here. On a locked bootloader this image will not boot.

## Result

| | |
|---|---|
| System | Alpine Linux 3.25, OpenRC, OPPO's unmodified 4.19.127+ kernel |
| Working | Wi-Fi, SSH, USB serial console, USB network, charge limit, thermal guard |
| Hardware | 8 cores, 8 GB RAM, 107 GB disk on `userdata` |
| Memory used when idle | about 200 MB |
| Restart | back on Wi-Fi about 45 seconds after power-off (using the power button) |
| Not tested | screen, touch, camera, audio, cellular, Bluetooth |
| Broken | `reboot` (see below) |

## The idea

The phone first had a freshly built 6.12 kernel on it and never booted. Details are below, but the short way turned out to be: **keep the kernel, replace everything around it.**

1. OPPO's own kernel and device tree (DTB) are already on the phone, in the `recovery` partition.
2. A small Alpine ramdisk takes the place of Android's.
3. That ramdisk opens a console over USB, then switches to the Alpine on `userdata`.
4. Wi-Fi uses the modules and helper programs from the phone's own `vendor` partition. Android does not run; its partitions are mounted read-only.

## What is in this repo, and what is not

```
pc/build_boot.py      builds a boot image from YOUR recovery and boot dumps
pc/check_boot.py      checks the image before you flash it
pc/fetch_apks.py      downloads the packages needed before the phone is online
pc/send_file.py       sends a file to the phone over the USB network (Windows)
pc/usb-run.ps1        runs commands on the USB console (Windows)
pc/make_props.py      generates the small Android property file used by the Wi-Fi script
phone/boot/init       the ramdisk's init script
phone/files/          services and commands that live on the phone
phone/install-files.sh  puts them into the new system
```

**There is no ready-made image and there will not be one.** The kernel, Wi-Fi firmware and `vendor` files belong to OPPO and MediaTek. You take them from your own phone.

Comments in the scripts are in Turkish, with an English summary at the top of the non-trivial ones. A few names you will meet: `pil` = battery, `wifi-ekle` = add Wi-Fi, `reno-guc` = power, `reno-isi` = heat, `kurtarma` = rescue, `yeni` = new.

## What you need

- A Windows PC and a USB cable that carries data
- Python 3.12 and [mtkclient](https://github.com/bkerler/mtkclient) (tested with 2.1.4)
- UsbDk. **Restart the PC after installing it**, or it sees no devices at all.
- PuTTY or another serial terminal
- `alpine-minirootfs-3.25.1-aarch64.tar.gz` ([alpinelinux.org](https://alpinelinux.org/downloads/))
- An SSH key: `ssh-keygen -t ed25519 -f reno2z`

## 1. Connect and back up

This part only reads.

BROM mode: with the phone off, hold **both volume keys**, plug the cable in without letting go, and wait 10 seconds. Without a screen you cannot see whether it is off, so first hold power for 15 seconds with the cable unplugged. If Linux is already running that is not enough: hold all three keys for 15 seconds and release power first.

```powershell
python mtk.py printgpt
python mtk.py r recovery recovery.img
python mtk.py r boot boot.img
python mtk.py r dtbo dtbo.img
python mtk.py r vbmeta vbmeta.img
```

Do the same for the identity and calibration partitions: `nvram`, `nvdata`, `nvcfg`, `persist`, `proinfo`, `protect1`, `protect2`, `seccfg`, `md1img`.

- They contain your **IMEI and device identity. Never share them.** Losing them is very hard to undo.
- Reading `preloader` hung the connection for us. Never write to it, that can kill the phone permanently.
- `boot.img` must be a full partition dump (32 MB). The script uses the signature block at its end.

## 2. Build and check the boot image

```powershell
python pc/build_boot.py --recovery recovery.img --boot boot.img --rootfs alpine-minirootfs-3.25.1-aarch64.tar.gz --init phone/boot/init --out boot_linux.img
python pc/check_boot.py --image boot_linux.img --recovery recovery.img --boot boot.img --dtbo dtbo.img
```

Do not flash unless it says `RESULT: all passed`.

For debugging, `init` writes its own log into an unused part of the `boot` partition (24-28 MB). It checks the partition's name and size before writing. With no screen and no UART, that log is how you find out what went wrong.

## 3. Write the `boot` partition, nothing else

```powershell
python mtk.py w boot boot_linux.img
python mtk.py r boot readback.img
fc.exe /b boot_linux.img readback.img
```

If `fc` finds a difference, do not start the phone; write it again. If they match, unplug the cable, hold power for 15 seconds, wait 30 seconds, then plug the cable in **without touching the volume keys**.

Windows should show a serial (COM) port and a USB network adapter. Open the serial port in PuTTY at 115200 and you get a root shell. There is no Alpine on `userdata` yet, so the phone waits in the rescue shell.

> We did this stage with a separate test image that never looked at `userdata`. The `init` here is its successor and runs on our phone every day, but a very first boot with it while Android's data is still there is **untested**.

## 4. Temporary Alpine in RAM, and Wi-Fi

On the PC:

```powershell
python pc/fetch_apks.py alpine-minirootfs-3.25.1-aarch64.tar.gz paket.tar
tar cf telefon.tar -C phone .
```

On the phone, bring the USB network up and listen:

```sh
ip link set rndis0 down; sleep 1; ip link set rndis0 up; ip addr replace 169.254.77.1/16 dev rndis0
cd /run; nc -l -p 9000 > paket.tar; nc -l -p 9000 > telefon.tar; nc -l -p 9000 > anahtar.pub
```

From the PC run `python pc/send_file.py paket.tar 9000`, then `telefon.tar`, then `reno2z.pub`, in that order. Compare the hashes it prints with `sha256sum` on the phone.

```sh
mkdir -p /alpine /run/telefon; tar xf paket.tar; tar xf telefon.tar -C /run/telefon
tar xzf kok.tar.gz -C /alpine; mkdir -p /alpine/pkgs; cp apk/*.apk /alpine/pkgs/
for m in dev proc sys; do mount --bind /$m /alpine/$m; done
al() { PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root /usr/sbin/chroot /alpine "$@"; }
al apk add --force-non-repository --no-network --no-cache --repositories-file /dev/null $(cd /alpine; ls pkgs/*.apk | sed 's|^|/|')
al iw --version                        # apk may end with "1 error"; if this answers, you are fine

sh /run/telefon/files/reno-wifi        # should print "wlan0 hazir" (ready)
```

Join your network. `wpa_passphrase` waits for the password on the keyboard:

```sh
printf 'ctrl_interface=/run/wpa_supplicant\ncountry=TR\n' > /alpine/etc/wpa_supplicant/wifi.conf   # use your country code
al wpa_passphrase "NETWORK NAME" | grep -v '#psk' >> /alpine/etc/wpa_supplicant/wifi.conf
al wpa_supplicant -B -i wlan0 -D nl80211 -c /etc/wpa_supplicant/wifi.conf
al /sbin/udhcpc -i wlan0
date                                   # if wrong: date -s "2026-12-25 12:00", or HTTPS will fail
```

## 5. Permanent install

**From here on `userdata` is erased and cannot be recovered.** Look at the target first; there must be exactly one name, of roughly 100 GB:

```sh
u=$(grep -lx PARTNAME=userdata /sys/class/block/sd*/uevent | cut -d/ -f5)
echo "[$u] $(( $(cat /sys/class/block/$u/size) / 2097152 )) GB"; grep "/dev/$u " /proc/mounts
```

Stop if you see more than one name or a mount line. If it looks right:

```sh
al apk update; al apk add --force-non-repository e2fsprogs
# new ext4 features that the 4.19 kernel does not know are switched off
al mkfs.ext4 -L reno-kok -m 1 -O '^orphan_file,^metadata_csum_seed' /dev/$u
mkdir -p /yeni; mount -t ext4 -o noatime /dev/$u /yeni
tar xzf /run/kok.tar.gz -C /yeni; cp /alpine/etc/resolv.conf /yeni/etc/
for m in dev proc sys; do mount --bind /$m /yeni/$m; done
ye() { PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root /usr/sbin/chroot /yeni "$@"; }
ye apk update
ye apk add alpine-base openrc busybox-openrc openssh wpa_supplicant wpa_supplicant-openrc iw wireless-regdb e2fsprogs chrony tzdata ca-certificates

sh /run/telefon/install-files.sh /yeni /run/anahtar.pub
cp /alpine/etc/wpa_supplicant/wifi.conf /yeni/etc/wpa_supplicant/wpa_supplicant.conf
chmod 600 /yeni/etc/wpa_supplicant/wpa_supplicant.conf
ye ssh-keygen -A; ye /usr/sbin/sshd -t && echo "sshd ok"
for m in dev proc sys; do umount /yeni/$m; done; umount /yeni && sync
```

You do not need to flash again: `init` now finds the Alpine on disk. Power the phone off **with the cable unplugged**:

```sh
(sleep 20; sync; poweroff -f) &        # unplug the cable right away
```

A minute later hold power for 5 seconds. The phone should join Wi-Fi by itself. Find its address in your router:

```powershell
ssh -i reno2z root@PHONE_ADDRESS
```

Only then plug the cable back in, without touching the keys. If it does not show up, plug the cable in; the serial console still opens. To get the rescue shell instead of the installed system, create an empty file named `/etc/kurtarma`.

## 6. Everyday use

| Command | What it does |
|---|---|
| `pil` | battery level, temperature, whether charging is allowed |
| `wifi-ekle` | adds a Wi-Fi network, password is not shown |
| `poweroff` | shuts down; refuses while the cable is plugged in |
| `reboot` | blocked on purpose |

- Charging stops at 80% and starts again at 60% (`/etc/conf.d/reno-pil`). While stopped, the phone runs from the cable and the battery rests.
- The USB serial console has **no password**. Whoever holds the phone is root. To close it, delete the `ttyGS0` line in `/etc/inittab`, but then a broken network leaves you with no way in.
- Before running anything heavy, enable the thermal guard: `rc-update add reno-isi default; rc-service reno-isi start`

## Problems we hit

### Why the new kernel never started
The bootloader merges OPPO's `dtbo` overlay into the kernel's DTB. That needs a `__symbols__` node in the DTB, and ours had none, so the bootloader stopped before ever reaching the kernel. We suspected signature checking, but with the bootloader unlocked that was not it. `check_boot.py` catches this.

**Diagnosing without a screen:** the `expdb` partition holds the bootloader's log. We read it with `mtk.py r expdb expdb.img` and searched it for text; the reason was right there.

### Why USB was not recognised
We had copied a USB setting from OPPO's recovery: `cmode` 2. According to the kernel source, 2 means "force host". What you want is **3**, "force device".

### Wi-Fi
The kernel accepts signed modules only (`CONFIG_MODULE_SIG_FORCE`), so modules you build yourself will not load. With the phone's own modules, this order worked:

1. `wmt_drv.ko`, then `wmt_loader`. `/dev/__properties__` must **not exist** at this point.
2. A small `/dev/__properties__` file with six properties, then `wmt_launcher`.
3. `wmt_chrdev_wifi.ko`, `wlan_drv_gen4m.ko`, `wlan_assistant`.
4. `echo 1 > /dev/wmtWifi`. It may refuse the first time; try again.

In the wrong order the driver never learns where its firmware is and `wlan0` does not appear. The Android programs run in a chroot with `system` and `vendor` mounted read-only. To regenerate the property file:

```sh
python pc/make_props.py ro.property_service.version=2 persist.vendor.connsys.chipid=0x6779 vendor.connsys.adie.chipid=0x6631 vendor.connsys.driver.ready=yes vendor.mtk.nvram.ready=1 ro.vendor.wlan.gen=gen4m
```

### The `reboot` loop (not solved)
If the phone is reset **without powering off completely**, it falls into a loop and vibrates every few seconds. `reboot`, `poweroff` with the cable plugged in, a kernel crash, or the hardware reset at 117 °C can cause it. The Linux on disk never starts during the loop, so the fault seems to be in the bootloader. We blocked `reboot` instead of fixing it.

To get out: unplug the cable, hold **only the power key for 30 seconds**, wait 10 seconds, switch on with power. If that fails, hold all three keys for 30 seconds.

Keep this in mind before you put the phone somewhere remote: after a kernel crash, someone has to go and press a button.

### The USB network keeps a core busy (not solved)
While `rndis0` is up and the cable is in a PC, `eth_work` runs 50,000-90,000 times a second and the charging current drops to about half. If you do not need the network, run `ip link set rndis0 down`. The serial console is not affected.

### Small traps
- A **negative** `current_now` means the battery is charging. We read it the wrong way round at first.
- The load average is above 20 even when idle. Sleeping driver threads are counted.
- CPU speed is limited by `/proc/ppm/policy/hard_userlimit_max_cpu_freq`, not by `scaling_max_freq`.

## Extra: a local AI model on the phone

Alpine's `llama-server` works. What we measured:

| Model | File type | Threads | Writing (tokens/s) | Reading (tokens/s) |
|---|---|---|---|---|
| Gemma 4 E2B | Q4_0 | 4 | 7.8 | 59 |
| Gemma 4 E4B | Q4_K_M | 6 | 2.3 | 8 |
| Gemma 4 E4B | Q4_0 | 6 | 3.0 | 16 |
| Qwen3.5 9B | Q4_K_M | 6 | 1.4 | 3 |

- **Pick Q4_0 files.** The same model is clearly faster on this CPU than as Q4_K_M.
- Using all 8 cores makes it slower.
- Speed drops a little in long answers. With the thermal guard on, 77 °C was the highest we saw.
- The web page of the `llama-server` package in Alpine 3.25 opened blank for us; the API works.

## Going back

Write your backed-up `boot.img` with mtkclient. Because `userdata` was formatted, Android would also need a factory reset. We have not tried this. To be safe, find the stock firmware for your model before you start.

## Credits and license

Made together with Claude Code. It would not have been possible without [mtkclient](https://github.com/bkerler/mtkclient) and [Alpine Linux](https://alpinelinux.org).

The scripts in this repo are under the [MIT](LICENSE) license, with no warranty.
