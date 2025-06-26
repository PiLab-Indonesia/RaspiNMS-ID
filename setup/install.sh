#!/bin/bash
# Filename: setup/install.sh
# Instalasi semua dependensi dan struktur folder untuk RaspiNMS-ID

set -e

# Tampilkan banner
echo "==============================="
echo " Instalasi RaspiNMS-ID"
echo "==============================="

# Update sistem
sudo apt update && sudo apt upgrade -y

# Install dependensi utama
sudo apt install -y iftop nmap suricata curl dialog git cron

# Buat struktur folder
mkdir -p logs config setup

# Buat file log awal
touch logs/event.log

# Buat file config target Nmap
cat <<EOF > config/nmap_targets.txt
192.168.1.1
192.168.1.0/24
EOF

# Tambahkan suricata-update ke cron untuk auto update harian
(crontab -l 2>/dev/null; echo "0 3 * * * /usr/bin/suricata-update") | crontab -

# Berikan akses eksekusi ke semua skrip
chmod +x main.sh
chmod +x setup/install.sh

# Selesai
clear
echo "✅ Instalasi selesai! Jalankan script dengan:"
echo "./main.sh"
