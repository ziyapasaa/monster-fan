#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "==> 1/4: PyQt6 bağımlılığı kontrol ediliyor..."
if ! python3 -c "import PyQt6" 2>/dev/null; then
    sudo pacman -S --needed --noconfirm python-pyqt6
fi

echo "==> 2/4: monster-fan /usr/local/bin altına kuruluyor..."
sudo install -Dm755 "${SCRIPT_DIR}/monster_fan.py" /usr/local/bin/monster-fan

echo "==> 3/4: /dev/tuxedo_io için şifresiz erişim (udev kuralı) ekleniyor..."
cat << 'EOF' | sudo tee /etc/udev/rules.d/99-tuxedo-io.rules >/dev/null
KERNEL=="tuxedo_io", SUBSYSTEM=="misc", MODE="0660", GROUP="wheel"
EOF

sudo udevadm control --reload-rules
sudo udevadm trigger --name-match=tuxedo_io || true
# Anında geçerli olması için mevcut cihaz düğümüne de uygula
if [ -e /dev/tuxedo_io ]; then
    sudo chgrp wheel /dev/tuxedo_io
    sudo chmod 660 /dev/tuxedo_io
fi

echo "==> 4/4: Masaüstü uygulama kısayolu oluşturuluyor..."
cat << 'EOF' | sudo tee /usr/share/applications/monster-fan.desktop >/dev/null
[Desktop Entry]
Name=MonsterFan
Comment=Monster Abra A5 V13.4 Özel Fan Kontrol Uygulaması
Exec=/usr/local/bin/monster-fan
Icon=sensors-fan-symbolic
Terminal=false
Type=Application
Categories=System;Utility;HardwareSettings;
EOF

echo ""
echo "Kurulum tamamlandı!"
if systemctl is-active --quiet tccd.service 2>/dev/null; then
    echo "UYARI: 'tccd.service' (Tuxedo Control Center daemon) şu an aktif."
    echo "Fan hızlarınızın çakışmaması için durdurmanız önerilir:"
    echo "  sudo systemctl disable --now tccd.service"
fi
echo ""
echo "Çalıştırmak için terminalden 'monster-fan' yazabilir veya uygulama menüsünden MonsterFan'ı açabilirsiniz."