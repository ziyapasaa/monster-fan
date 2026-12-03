# MonsterFan
[English](README_en.md)

<img width="653" height="757" alt="image" src="https://github.com/user-attachments/assets/a217ffa0-1507-4551-a791-d753e853be63" />
<img width="648" height="768" alt="image" src="https://github.com/user-attachments/assets/3dffc75b-686a-400e-ad8f-f6b56aa9e755" />



CachyOS / Arch Linux üzerinde **Monster Abra A5 V13.4** ve aynı **TongFang (Uniwill)** kasayı kullanan laptoplar için yazdığım hafif PyQt6 fan kontrol uygulaması.

Monster'ın kontrol merkezi Linux'ta olmadığı için Tuxedo sürücülerini kurduğumda iki sorunla karşılaştım: arka planda çalışan `tccd` servisi fan ayarını sürekli eziyordu, doğrudan hız yazdığımda ise eski nesil TongFang EC fanı direkt `%100` boost moduna kilitliyordu. Sürücünün kaynak koduna bakıp `/dev/tuxedo_io` içindeki `W_UW_MODE` (`0x0751`) kaydı üzerinden kademeli kontrolü bulunca kendi işimi görecek sade bir arayüz yazdım.

## Hangi Cihazlarda Çalışır?

Bu araç **her Monster laptopta çalışmaz**. Monster bazı serilerde Clevo, bazılarında TongFang (Uniwill) anakart kullanıyor. Bu uygulama yalnızca **TongFang / Uniwill** tabanlı cihazlar (ör. Abra A5 V13.x serisi veya aynı kasayı kullanan TUXEDO / XMG / Schenker modelleri) içindir.

Kendi cihazının uyumlu olup olmadığını terminalde şu iki komutla kontrol edebilirsin:


```bash
ls /dev/tuxedo_io
lsmod | grep uniwill_wmi
```


İkisi de çıktı veriyorsa çalışacaktır. Clevo tabanlı bir modelin (`clevo_wmi`) varsa farklı bir kontrol komutu gerekir, bu repo doğrudan o cihazları desteklemez.

## Özellikler

- **Gerçek kademeli kontrol:** BIOS Otomatik, Tam Sessiz (`%0` kapalı), `K1–K7` manuel kademeler ve `MAX %100`.
- **Isı koruması:** Tam Sessiz (`%0`) moddayken sıcaklık `68 °C`'ye çıkarsa fanı otomatik `K2`'ye açar (`58 °C`'de tekrar kapatır). `92 °C` ve üstünde ise profil ne olursa olsun fanı `%100`'e çeker.
- **Özel fan eğrisi:** CPU (`coretemp`) ve GPU (`nvidia-smi`) sıcaklığına göre kendi kademe eğrini ayarlayabilirsin.
- **Şifresiz çalışma & sistem tepsisi:** Kurulumda eklenen `udev` kuralıyla `sudo` istemeden çalışır, pencereyi kapattığında sağ alt tepside kalır.

## Kurulum (Arch / CachyOS)

Öncelikle sistemde `tuxedo-drivers-dkms` (veya `clevo-drivers-dkms-git`) kurulu olmalı. Eğer arka planda Tuxedo Control Center servisi (`tccd`) açıksa fan hızını geri sıfırlamaması için kapatman gerekir:


```bash
sudo systemctl disable --now tccd.service
```


Ardından repoyu indirip kurulumu çalıştır:


```bash
git clone https://github.com/ziyapasaa/monster-fan.git
cd monster-fan
chmod +x install.sh && ./install.sh
```


Kurulumdan sonra uygulama menüsünden **MonsterFan**'ı açabilir veya terminalden `monster-fan` yazarak başlatabilirsin.

## Not

Donanım ve Embedded Controller (EC) ile doğrudan haberleşen bir araçtır; kullanım sorumluluğu kullanıcıya aittir. Çıkışta "BIOS Otomatik moda dön" kutucuğunu işaretli bırakmanız önerilir.
