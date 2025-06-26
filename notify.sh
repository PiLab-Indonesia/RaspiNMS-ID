#!/bin/bash
# File: notify.sh
# Kirim notifikasi ke Telegram

TOKEN="ISI_TOKEN_TELEGRAM"
CHAT_ID="ISI_CHAT_ID"
PESAN="$1"

if [[ -z "$PESAN" ]]; then
    echo "Gunakan: ./notify.sh \"Pesan Anda\""
    exit 1
fi

curl -s -X POST https://api.telegram.org/bot$TOKEN/sendMessage \
    -d chat_id=$CHAT_ID -d text="$PESAN"
