#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ "$(uname -m)" != aarch64 || ! -e /etc/rpi-issue || $EUID == 0 ]]; then
    echo "Raspberry Pi OS 64-bit Desktop에서 일반 사용자로 실행하세요."
    exit 1
fi
sha256sum --check SHA256SUMS
sudo apt-get update
sudo apt-get install -y python3-picamera2 python3-numpy python3-pil python3-venv \
    python3-dev python3-setuptools python3-wheel python3-pygame python3-gpiozero \
    python3-lgpio python3-spidev build-essential bluez
python3 -m venv --system-site-packages .pi-env
.pi-env/bin/python -m pip install --index-url https://pypi.org/simple --no-deps --only-binary=:all: --require-hashes -r pi-cv.lock
.pi-env/bin/python -c 'from reading import Detector; Detector(); import picamera2, pygame, spidev, gpiozero'
if systemctl is-active --quiet sdm-neopixel.service; then
    chmod +x run-pi.sh
    echo "SDM 네오픽셀 서비스 재사용. 기존 스캐너 종료 후 ./run-pi.sh 로 실행하세요."
    exit 0
fi
mkdir -p .pi-env/pixel-wheels
.pi-env/bin/python -m pip wheel --index-url https://pypi.org/simple --no-build-isolation \
    --no-deps --require-hashes -r pixels.lock -w .pi-env/pixel-wheels
sudo install -d -m 755 /opt/gwansang-pixels
sudo /usr/bin/python3 -m venv /opt/gwansang-pixels/env
sudo /opt/gwansang-pixels/env/bin/python -I -m pip install --no-deps --no-index .pi-env/pixel-wheels/rpi_ws281x-5.0.0-*.whl
sudo install -m 644 pixels.py /opt/gwansang-pixels/pixels.py
sudo install -m 644 gwansang-pixels.service /etc/systemd/system/gwansang-pixels.service
sudo raspi-config nonint do_spi 0
boot=/boot/firmware/config.txt
if [[ ! -e "$boot" ]]; then boot=/boot/config.txt; fi
if ! grep -q '^# Gwansang Post PWM18$' "$boot"; then
    sudo cp -n "$boot" "$boot.before-gwansang"
    printf '\n[all]\n# Gwansang Post PWM18\ndtparam=audio=off\n' | sudo tee -a "$boot" >/dev/null
fi
sudo systemctl daemon-reload
sudo systemctl enable gwansang-pixels.service
chmod +x run-pi.sh
echo "설치 완료. 재부팅 후 블루투스에서 PPS1_048F를 페어링하고 ./run-pi.sh 를 실행하세요."
