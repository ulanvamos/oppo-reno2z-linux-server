# Ekransız Oppo Reno 2Z'yi Linux sunucuya çevirmek

[English](README.en.md)

Ekranı flex kablosundan itibaren sökük, UART bağlantısı olmayan bir Oppo Reno 2Z (CPH1945/CPH1951, MediaTek MT6779) artık Android'siz çalışıyor. Açılınca Alpine Linux'a giriyor, Wi-Fi'a bağlanıyor ve SSH bekliyor. Bu depo nasıl yapıldığını, kullanılan betikleri ve takıldığımız yerleri anlatıyor.

> **⚠️ Önce oku**
> - **`userdata` bölümü silinir.** Telefondaki bütün uygulamalar, fotoğraflar ve hesaplar gider, geri gelmez.
> - **Telefon bozulabilir.** Sorumluluk sana ait.
> - **Yalnızca bu model için.** Başka telefonda bu dosyaları yazma. Yöntem fikir verebilir, dosyalar vermez.
> - **Tek bir telefonda denendi.** Bootloader kilidi zaten açıktı, `system` ve `vendor` bölümlerinde Android 11 vardı.
> - Bootloader kilidinin nasıl açıldığı burada yok. Kilitliyse hazırladığımız imaj açılmaz.

## Sonuç

| | |
|---|---|
| Sistem | Alpine Linux 3.25, OpenRC, OPPO'nun değiştirilmemiş 4.19.127+ çekirdeği |
| Çalışanlar | Wi-Fi, SSH, USB seri konsol, USB ağ, pil sınırı, işlemci ısı koruması |
| Donanım | 8 çekirdek, 8 GB RAM, `userdata` üzerinde 107 GB disk |
| Boştaki bellek kullanımı | yaklaşık 200 MB |
| Açılış | kapandıktan yaklaşık 45 saniye sonra yeniden Wi-Fi'da (güç tuşuyla) |
| Denenmeyenler | ekran, dokunmatik, kamera, ses, hücresel, Bluetooth |
| Çalışmayan | `reboot` (aşağıda) |

## Fikir

Önce telefona yeni derlenmiş bir 6.12 çekirdeği yüklenmişti, telefon hiç açılmıyordu. Ayrıntısı aşağıda, ama kısa yol şu çıktı: **çekirdeği değiştirme, yalnızca çevresini değiştir.**

1. OPPO'nun kendi çekirdeği ve donanım tanım dosyası (DTB) `recovery` bölümünde zaten duruyor.
2. Android'in ramdisk'i yerine küçük bir Alpine ramdisk'i konur.
3. Bu ramdisk USB'den konsol açar, sonra `userdata` bölümündeki Alpine'e geçer.
4. Wi-Fi için telefonun kendi `vendor` bölümündeki modüller ve yardımcı programlar kullanılır. Android çalışmaz, bölümleri salt okunur bağlanır.

## Depoda ne var, ne yok

```
pc/build_boot.py      senin recovery ve boot yedeğinden açılış imajı üretir
pc/check_boot.py      imajı yazmadan önce denetler
pc/fetch_apks.py      internet yokken gereken paketleri indirir
pc/send_file.py       USB ağından telefona dosya gönderir (Windows)
pc/usb-run.ps1        USB konsolunda komut çalıştırır (Windows)
pc/make_props.py      Wi-Fi betiğindeki küçük Android ayar dosyasını üretir
phone/boot/init       ramdisk'in açılış betiği
phone/files/          telefondaki servisler ve komutlar
phone/install-files.sh  bunları yeni sisteme yerleştirir
```

**Hazır imaj yok ve eklenmeyecek.** Çekirdek, Wi-Fi yazılımı ve `vendor` dosyaları OPPO ile MediaTek'e ait. Hepsini kendi telefonundan çıkarırsın.

Betiklerin açıklamaları Türkçe, başlarında İngilizce özet var.

## Gerekenler

- Windows bilgisayar, veri taşıyan bir USB kablosu
- Python 3.12 ve [mtkclient](https://github.com/bkerler/mtkclient) (2.1.4 ile denendi)
- UsbDk. Kurduktan sonra **bilgisayarı yeniden başlat**, yoksa hiçbir aygıtı görmüyor.
- PuTTY ya da başka bir seri terminal
- `alpine-minirootfs-3.25.1-aarch64.tar.gz` ([alpinelinux.org](https://alpinelinux.org/downloads/))
- Bir SSH anahtarı: `ssh-keygen -t ed25519 -f reno2z`

## 1. Telefona bağlan ve yedek al

Bu bölüm yalnızca okur.

BROM modu: telefon kapalıyken **iki ses tuşuna birlikte** basılı tut, bırakmadan kabloyu tak, 10 saniye bekle. Ekran olmadığı için kapandığını göremezsin; önce kablosuz 15 saniye güç tuşuna bas. Linux çalışıyorsa bu yetmez, üç tuşa birlikte 15 saniye bas ve önce güç tuşunu bırak.

```powershell
python mtk.py printgpt
python mtk.py r recovery recovery.img
python mtk.py r boot boot.img
python mtk.py r dtbo dtbo.img
python mtk.py r vbmeta vbmeta.img
```

Aynı şekilde kimlik ve kalibrasyon bölümlerini de al: `nvram`, `nvdata`, `nvcfg`, `persist`, `proinfo`, `protect1`, `protect2`, `seccfg`, `md1img`.

- Bunlarda **IMEI ve cihaz kimliği var, kimseyle paylaşma.** Kaybolurlarsa geri getirmesi çok zor.
- `preloader` okumayı denediğimizde bağlantı takıldı. Oraya hiç yazma, telefonu kalıcı öldürebilir.
- `boot.img` tam bölüm yedeği olmalı (32 MB). Betik sonundaki imza bloğunu kullanıyor.

## 2. Açılış imajını üret ve denetle

```powershell
python pc/build_boot.py --recovery recovery.img --boot boot.img --rootfs alpine-minirootfs-3.25.1-aarch64.tar.gz --init phone/boot/init --out boot_linux.img
python pc/check_boot.py --image boot_linux.img --recovery recovery.img --boot boot.img --dtbo dtbo.img
```

`RESULT: all passed` görmüyorsan yazma.

`init`, hata ayıklayabilmek için kendi kaydını `boot` bölümünün boş kalan 24-28 MB arasına yazar. Yazmadan önce bölümün adını ve boyutunu denetler. Ekran ve UART yokken neyin ters gittiğini bu kayıttan öğrenebilirsin.

## 3. Yalnızca `boot` bölümüne yaz

```powershell
python mtk.py w boot boot_linux.img
python mtk.py r boot geri.img
fc.exe /b boot_linux.img geri.img
```

`fc` fark bulursa telefonu açma, yeniden yaz. Aynıysa kabloyu çıkar, güç tuşuna 15 saniye bas, 30 saniye bekle, **ses tuşlarına basmadan** kabloyu tak.

Windows'ta bir seri port (COM) ve bir USB ağ aygıtı görünmeli. PuTTY ile 115200 hızında seri porta bağlanınca root kabuğu gelir. `userdata` içinde Alpine olmadığı için telefon kurtarma kabuğunda bekler.

> Biz bu aşamayı, `userdata`'ya hiç bakmayan ayrı bir deneme imajıyla yaptık. Buradaki `init` onun devamı ve telefonda her gün çalışıyor, ama Android verisi dururken doğrudan bununla ilk açılış **denenmedi**.

## 4. Bellekte geçici Alpine ve Wi-Fi

Bilgisayarda:

```powershell
python pc/fetch_apks.py alpine-minirootfs-3.25.1-aarch64.tar.gz paket.tar
tar cf telefon.tar -C phone .
```

Telefonda ağı aç ve dinle:

```sh
ip link set rndis0 down; sleep 1; ip link set rndis0 up; ip addr replace 169.254.77.1/16 dev rndis0
cd /run; nc -l -p 9000 > paket.tar; nc -l -p 9000 > telefon.tar; nc -l -p 9000 > anahtar.pub
```

Bilgisayardan sırayla `python pc/send_file.py paket.tar 9000`, sonra `telefon.tar`, sonra `reno2z.pub`. Telefonda `sha256sum` ile ekrandaki özetleri karşılaştır.

```sh
mkdir -p /alpine /run/telefon; tar xf paket.tar; tar xf telefon.tar -C /run/telefon
tar xzf kok.tar.gz -C /alpine; mkdir -p /alpine/pkgs; cp apk/*.apk /alpine/pkgs/
for m in dev proc sys; do mount --bind /$m /alpine/$m; done
al() { PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root /usr/sbin/chroot /alpine "$@"; }
al apk add --force-non-repository --no-network --no-cache --repositories-file /dev/null $(cd /alpine; ls pkgs/*.apk | sed 's|^|/|')
al iw --version                        # apk sonda "1 error" yazabilir; bu cevap veriyorsa sorun yok

sh /run/telefon/files/reno-wifi        # "wlan0 hazir" demeli
```

Ağa bağlan. `wpa_passphrase` şifreyi klavyeden bekler:

```sh
printf 'ctrl_interface=/run/wpa_supplicant\ncountry=TR\n' > /alpine/etc/wpa_supplicant/wifi.conf
al wpa_passphrase "AG ADI" | grep -v '#psk' >> /alpine/etc/wpa_supplicant/wifi.conf
al wpa_supplicant -B -i wlan0 -D nl80211 -c /etc/wpa_supplicant/wifi.conf
al /sbin/udhcpc -i wlan0
date                                   # yanlışsa: date -s "2026-12-25 12:00", yoksa HTTPS çalışmaz
```

## 5. Kalıcı kurulum

**Buradan sonrası `userdata` bölümünü geri dönüşsüz siler.** Önce hedefi gör; tek satır çıkmalı ve boyut 100 GB civarı olmalı:

```sh
u=$(grep -lx PARTNAME=userdata /sys/class/block/sd*/uevent | cut -d/ -f5)
echo "[$u] $(( $(cat /sys/class/block/$u/size) / 2097152 )) GB"; grep "/dev/$u " /proc/mounts
```

Birden fazla ad ya da bir bağlama satırı çıkarsa dur. Doğruysa:

```sh
al apk update; al apk add --force-non-repository e2fsprogs
# 4.19 çekirdeğinin tanımadığı yeni ext4 özellikleri kapalı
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
ye ssh-keygen -A; ye /usr/sbin/sshd -t && echo "sshd tamam"
for m in dev proc sys; do umount /yeni/$m; done; umount /yeni && sync
```

Açılış imajını yeniden yazman gerekmez, `init` artık diskteki Alpine'i bulur. Telefonu **kablosuz** kapat:

```sh
(sleep 20; sync; poweroff -f) &        # hemen kabloyu çıkar
```

Bir dakika sonra güç tuşuna 5 saniye bas. Telefon Wi-Fi'a kendi bağlanmalı. Adresini modeminden bul:

```powershell
ssh -i reno2z root@TELEFONUN_ADRESI
```

Kabloyu bundan sonra, tuşlara basmadan tak. Gelmezse kabloyu tak, seri konsol yine açılır. Diskteki sisteme geçmeden kurtarma kabuğu istersen `/etc/kurtarma` adında boş bir dosya oluştur.

## 6. Günlük kullanım

| Komut | Ne yapar |
|---|---|
| `pil` | pil yüzdesi, sıcaklık, şarj izni |
| `wifi-ekle` | yeni Wi-Fi ağı ekler, şifre ekranda görünmez |
| `poweroff` | kapatır, kablo takılıysa reddeder |
| `reboot` | bilerek engelli |

- Şarj %80'de durur, %60'ta başlar (`/etc/conf.d/reno-pil`). Durunca telefon kablodan beslenir, pil boşta kalır.
- USB seri konsolu **şifresizdir**. Telefonu eline alan biri root olur. İstemiyorsan `/etc/inittab` içindeki `ttyGS0` satırını sil; ama ağ bozulursa başka girişin kalmaz.
- Yoğun iş çalıştıracaksan önce ısı korumasını aç: `rc-update add reno-isi default; rc-service reno-isi start`

## Takıldığımız yerler

### Yeni çekirdek neden hiç başlamadı?
Bootloader, çekirdeğin DTB'sine OPPO'nun `dtbo` ek dosyasını birleştiriyor. Bunun için DTB'de `__symbols__` bölümü gerekiyor, bizim derlediğimizde yoktu. Bootloader çekirdeğe hiç geçmeden duruyordu. İmza kontrolünden şüphelenmiştik; kilit açık olduğu için sorun o değildi. `check_boot.py` bu hatayı yakalar.

**Ekransız teşhis:** `expdb` bölümü bootloader'ın kaydını tutuyor. `mtk.py r expdb expdb.img` ile okuyup içinde metin aradık, sebep orada yazıyordu.

### USB neden tanınmadı?
OPPO'nun recovery'sindeki USB ayarını kopyalamıştık: `cmode` değeri 2. Çekirdek kaynağına göre 2, "zorla bilgisayar ol" demek. Doğrusu **3**, "zorla aygıt ol".

### Wi-Fi
Çekirdek yalnızca imzalı modül kabul ediyor (`CONFIG_MODULE_SIG_FORCE`), kendi derlediğin modül yüklenmez. Telefondaki hazır modüllerle şu sıra çalıştı:

1. `wmt_drv.ko`, ardından `wmt_loader`. Bu sırada `/dev/__properties__` **olmamalı**.
2. Altı ayarlık küçük bir `/dev/__properties__` dosyası, ardından `wmt_launcher`.
3. `wmt_chrdev_wifi.ko`, `wlan_drv_gen4m.ko`, `wlan_assistant`.
4. `echo 1 > /dev/wmtWifi`. İlk seferde reddedebilir, yeniden dene.

Sıra bozulursa sürücü yazılımın yerini öğrenemiyor ve `wlan0` gelmiyor. Android programları, `system` ve `vendor` bölümlerinin salt okunur bağlandığı bir chroot içinde çalışıyor. Ayar dosyasını yeniden üretmek için:

```sh
python pc/make_props.py ro.property_service.version=2 persist.vendor.connsys.chipid=0x6779 vendor.connsys.adie.chipid=0x6631 vendor.connsys.driver.ready=yes vendor.mtk.nvram.ready=1 ro.vendor.wlan.gen=gen4m
```

### `reboot` döngüsü (çözülmedi)
Telefon **tam kapanmadan** sıfırlanırsa birkaç saniyede bir titreyerek döngüye giriyor. `reboot`, kablo takılıyken `poweroff`, çekirdek çökmesi ve 117 °C'deki donanım sıfırlaması buna yol açabilir. Diskteki Linux bu sırada hiç başlamıyor, yani sorun önyükleyicide görünüyor. Düzeltmek yerine `reboot`'u engelledik.

Çıkmak için: kabloyu çıkar, **yalnızca güç tuşuna 30 saniye** bas, 10 saniye bekle, güç tuşuyla aç. Olmazsa üç tuşa birlikte 30 saniye bas.

Uzak bir yere koyacaksan bunu hesaba kat: çekirdek çökerse birinin gidip tuşa basması gerekir.

### USB ağı bir çekirdeği boşa çalıştırıyor (çözülmedi)
`rndis0` açık ve kablo bilgisayara takılıyken `eth_work` saniyede 50-90 bin kez çalışıyor, şarj akımı yaklaşık yarıya iniyor. Ağı kullanmıyorsan `ip link set rndis0 down`. Seri konsol etkilenmez.

### Küçük tuzaklar
- `current_now` **eksi** ise pil şarj oluyor. Biz önce ters okuduk.
- Yük ortalaması boşta bile 20'nin üstünde. Sürücülerin uyuyan görevleri sayılıyor.
- İşlemci hızını `scaling_max_freq` değil, `/proc/ppm/policy/hard_userlimit_max_cpu_freq` sınırlıyor.

## Ek: telefonda yerel yapay zekâ

Alpine'deki `llama-server` çalışıyor. Ölçtüklerimiz:

| Model | Dosya türü | Çekirdek | Yazma (parça/sn) | Okuma (parça/sn) |
|---|---|---|---|---|
| Gemma 4 E2B | Q4_0 | 4 | 7,8 | 59 |
| Gemma 4 E4B | Q4_K_M | 6 | 2,3 | 8 |
| Gemma 4 E4B | Q4_0 | 6 | 3,0 | 16 |
| Qwen3.5 9B | Q4_K_M | 6 | 1,4 | 3 |

- **Q4_0 dosya seç.** Aynı model bu işlemcide Q4_K_M'den belirgin hızlı.
- 8 çekirdeğin hepsini kullanmak yavaşlatıyor.
- Uzun cevaplarda hız biraz düşüyor. Isı koruması açıkken en çok 77 °C gördük.
- Alpine 3.25'teki `llama-server` paketinin web sayfası bizde boş açıldı, API çalışıyor.

## Orijinale dönmek

Yedeklediğin `boot.img` dosyasını mtkclient ile geri yazarsın. `userdata` biçimlendirildiği için Android'in fabrika ayarlarıyla baştan kurulması gerekir. Bunu denemedik. Emin olmak istersen başlamadan önce modelinin stok yazılımını bul.

## Emek ve lisans

Bu çalışma Claude Code ile birlikte yapıldı. [mtkclient](https://github.com/bkerler/mtkclient) ve [Alpine Linux](https://alpinelinux.org) olmasa mümkün değildi.

Depodaki betikler [MIT](LICENSE) lisanslı, garanti yok.
