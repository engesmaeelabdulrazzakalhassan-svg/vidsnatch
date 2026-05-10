#!/usr/bin/env bash
# تثبيت المكتبات
pip install -r requirements.txt

# تثبيت ffmpeg لدمج الفيديو والصوت
apt-get install -y ffmpeg 2>/dev/null || true
