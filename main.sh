#!/bin/bash
# Filename: main.sh
# CLI Monitoring System - RaspiNMS-ID

# Fungsi untuk menampilkan header
header() {
    clear
    echo "==========================================="
    echo " RaspiNMS-ID | Sistem Monitoring Raspberry Pi"
    echo "==========================================="
    echo "Tanggal: $(date)"
    echo
}

# Fungsi untuk monitoring trafik jaringan
monitor_trafik() {
    echo "[INFO] Memulai pemantauan trafik jaringan..."
    sudo iftop -i eth0
}

# Fungsi untuk menjalankan IDS dengan Suricata
jalankan_ids() {
    echo "[INFO] Menjalankan Suricata..."
    sudo suricata -c /etc/suricata/suricata.yaml -i eth0
}

# Fungsi untuk pemindaian jaringan
scan_jaringan() {
    echo "[INFO] Memindai jaringan..."
    if [[ -f config/nmap_targets.txt ]]; then
        sudo nmap -iL config/nmap_targets.txt -oN logs/scan_$(date +%F_%T).log
    else
        echo "[ERROR] File config/nmap_targets.txt tidak ditemukan."
    fi
    read -p "Tekan enter untuk kembali ke menu..."
}

# Fungsi untuk cek status layanan umum
cek_layanan() {
    echo "[INFO] Memeriksa status layanan..."
    for layanan in ssh apache2 suricata; do
        systemctl is-active --quiet $layanan && \
            echo "$layanan: Aktif" || echo "$layanan: Tidak aktif"
    done
    read -p "Tekan enter untuk kembali ke menu..."
}

# Fungsi untuk melihat log keamanan
lihat_log() {
    echo "[INFO] Menampilkan log keamanan..."
    tail -n 50 logs/event.log
    read -p "Tekan enter untuk kembali ke menu..."
}

# Fungsi untuk update signature IDS
update_signature() {
    echo "[INFO] Mengupdate signature Suricata..."
    sudo suricata-update
    echo "[INFO] Update selesai."
    read -p "Tekan enter untuk kembali ke menu..."
}

# Fungsi untuk kirim notifikasi via Telegram
kirim_notifikasi() {
    TOKEN="ISI_TOKEN_TELEGRAM"
    CHAT_ID="ISI_CHAT_ID"
    PESAN="$1"
    curl -s -X POST https://api.telegram.org/bot$TOKEN/sendMessage \
        -d chat_id=$CHAT_ID -d text="$PESAN"
}

# Fungsi notifikasi otomatis IDS
cek_ids_log() {
    echo "[INFO] Memeriksa log Suricata untuk alert baru..."
    if grep -q "ALERT" /var/log/suricata/fast.log; then
        kirim_notifikasi "[ALERT] Ditemukan aktivitas mencurigakan di jaringan!"
    fi
}

# Menu utama
while true; do
    header
    echo "[1] Monitor Realtime Trafik"
    echo "[2] Jalankan IDS (Suricata)"
    echo "[3] Scan Jaringan (Nmap)"
    echo "[4] Cek Status Layanan"
    echo "[5] Lihat Log Keamanan"
    echo "[6] Update Signature IDS"
    echo "[7] Cek Alert IDS & Notifikasi"
    echo "[8] Keluar"
    echo
    read -p "Pilih menu (1-8): " pilihan

    case $pilihan in
        1) monitor_trafik ;;
        2) jalankan_ids ;;
        3) scan_jaringan ;;
        4) cek_layanan ;;
        5) lihat_log ;;
        6) update_signature ;;
        7) cek_ids_log ;;
        8) echo "Keluar dari program..."; exit 0 ;;
        *) echo "Pilihan tidak valid."; sleep 1 ;;
    esac
done
