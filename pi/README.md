# 관상우체국 · Raspberry Pi 4

![라즈베리파이 감정서 예시](../docs/pi.png)
[프로젝트 홈](../README.md) · [웹 버전](../web/)

메인 화면은 DSI, 왼쪽 상태창은 ST7789입니다. 손잡이의 버튼 두 개로 촬영과 발급을 진행합니다.

## 배선과 화면 설정

| 부품 | BCM 번호 및 연결 |
|---|---|
| 메인 LCD / 카메라 | DSI / CSI |
| 왼쪽 ST7789 | SPI0 CE0. MOSI 10, SCLK 11, CS 8, DC 24, RESET 25. 240×135 가로 UI, 180도 회전, 오프셋 40·53, 2 MHz |
| 트리거 / 노란 OK | 17 / 23, 내부 풀업, 각 버튼 반대편 GND |
| 빨강 / 초록 LED | 27 / 22 |
| WS2812B 8구 | 18, DMA 10, 약 15% 밝기. 로컬 소켓으로 RGB 24바이트만 전달 |

## Raspberry Pi 4 Model B에 설치하기

Raspberry Pi OS 64-bit Desktop, DSI 800×480 가로 화면, 정상 작동하는 CSI 카메라, GPIO·SPI·video 그룹에 접근 가능한 기본 데스크톱 계정을 기준으로 합니다. 기존 스캐너 프로그램이 카메라와 GPIO를 사용 중이면 먼저 종료하세요.

1. 저장소의 `pi` 폴더에서 터미널을 엽니다. 첫 설치에는 인터넷과 sudo 권한이 필요합니다.
2. 아래 명령을 일반 계정에서 실행합니다. 설치기는 파일 해시를 검사하고, OS 패키지와 격리된 Python 환경을 준비합니다. SPI를 켜고 GPIO18 PWM과 충돌하는 내장 아날로그 오디오를 끕니다. 부팅 설정 원본은 같은 위치의 `config.txt.before-gwansang`에 보관합니다. NeoPixel용 서비스만 부팅 시 시작합니다. 기존 `sdm-neopixel.service`가 실행 중이면 이를 재사용하고 SPI·오디오 설정은 변경하지 않습니다.

```bash
bash install-pi.sh
sudo reboot
```

3. 재부팅 후 파이의 Bluetooth 메뉴에서 사용 중인 S1 프린터(기본 이름 **PPS1_048F**)와 페어링하세요. 프린터가 맥에 연결되어 있으면 맥과의 연결을 끊으세요. 실제 프린터 없이도 촬영과 결과 확인까지 가능합니다.
4. 파이의 데스크톱 터미널에서 실행합니다.

```bash
cd ~/gwansang/pi  # 홈에 복제한 경우
./run-pi.sh
```

카메라와 프린터를 빼고 두 화면, LED, 버튼부터 확인하려면 `./run-pi.sh --demo`를 실행하세요. 보드와 패널에 따라 아래 설정을 조정하세요. Pi 영상은 좌우 반전 없이 표시하며 POST_FLIP은 180도 회전합니다.

| 현상 | 실행 예 |
|---|---|
| 왼쪽 ST7789가 거꾸로 보임 | `POST_ROTATE=0 ./run-pi.sh` |
| 화면이 한 칸 밀림 | `POST_X=40 POST_Y=52 ./run-pi.sh` |
| 빨강·파랑이 바뀜 | `POST_MADCTL=0x78 ./run-pi.sh` |
| 색이 반전됨 | `POST_INVERT=0 ./run-pi.sh` |
| CSI 영상이 거꾸로 보임 | `POST_FLIP=1 ./run-pi.sh` |
| 다른 S1 사용 | `POST_PRINTER=PPS1_XXXX POST_CHANNEL=1 ./run-pi.sh` |
| 네오픽셀 점검 | `systemctl status gwansang-pixels.service` |

맥은 `/dev/cu.PPS1_048F`, 파이는 Bluetooth Classic RFCOMM 채널 1을 기본값으로 사용합니다. 맥에서 다른 포트를 쓰면 `POST_PORT=/dev/cu.PPS1_XXXX bash Mac.command`로 지정합니다. 출력 전 용지·덮개·과열·배터리 상태를 조회하고, 전송 후 완료 응답과 대기 상태를 확인합니다. 전송 중 연결이 끊기면 자동 재인쇄하지 않습니다.

## 버튼과 상태 표시

| 단계 | 트리거 | 노란 OK 버튼 |
|---|---|---|
| 첫 화면 | 카메라 시작 | 오늘의 운 → 인연운 → 일과 공부 |
| 얼굴 정렬 | READY일 때 3초 촬영 | 주제 변경 |
| 카운트다운 | 중복 입력 무시 | 취소 |
| 사진 확인 | 다시 찍기 | 눈·코·입 풀이 시작 |
| 요금제 농담 | 동작 없음 | 무료로 결과 보기 (결제 없음) |
| 풀이 결과 | 총평 → 눈·코·입 감정서 → 오늘의 처방 → 처음으로 | 실제 모드에서 1장 인쇄, 견본에서 미리보기 |
| 인쇄 전 연결 실패 | 처음으로 | 다시 연결해 인쇄 |
| 출력 여부 불명 | 처음으로 | 결과로 돌아가기. 이미 인쇄됐는지 먼저 확인 |
| 미리보기 | 처음으로 | 다음 부분 보기 |

실시간 카메라에서 한 사람의 얼굴이 정면에 들어오면 초록 LED와 READY가 켜집니다. 얼굴이 사라지면 촬영이 취소됩니다. 상단 8구는 촬영, 감정, 출력 상태에 따라 변합니다. 사용자 사진은 메모리에서만 처리합니다. 첫 화면으로 돌아가거나 앱을 닫으면 사진과 결과를 지웁니다. 사진 확인 대기 40초, 풀이 결과 75초, 출력 완료 10초가 지나면 초기화됩니다. 인쇄할 때 사진과 문구를 포함하는 384도트 흑백 비트맵이 페어링한 프린터로 전송됩니다.

## 맥에서 체험하기

이 폴더의 **Mac.command**를 더블클릭하세요. Apple Silicon 맥에서 `python3.12`를 실행할 수 있어야 합니다. 처음 실행하면 인터넷을 통해 전용 환경을 설치합니다. 터미널에서는 `bash Mac.command`로 실행할 수 있습니다.

- **Space**는 트리거, **Enter**는 노란 OK 버튼입니다. 화면의 버튼도 클릭할 수 있습니다.
- 첫 화면은 견본 모드입니다. **D**로 실제 카메라 모드로 바꾸고 Space를 누르세요. 처음에는 macOS 카메라 접근 허용이 필요할 수 있습니다. D를 다시 누르면 현재 사진을 지우고 견본으로 전환합니다.
- 결과에서 **P**를 누르면 용지 전체를 여러 화면으로 볼 수 있습니다. **Esc**로 종료합니다. 출력 중에는 전송이 끝날 때까지 기다려 주세요.

## 얼굴 풀이와 출처

[OpenCV YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)의 2023년 3월 모델을 포함합니다. 시작 시 공식 Git LFS의 SHA-256과 대조합니다. 양눈·코끝·양쪽 입꼬리에서 눈 사이 거리, 코끝의 상대 위치, 입 너비를 구합니다. 눈 간격과 얼굴 폭, 코끝의 상대 위치, 입 너비와 눈 간격, 눈에서 입까지의 거리와 눈 간격을 비교합니다. 선택한 주제에 맞는 36개 이야기 중 한 편을 고릅니다. 최근 아홉 건의 제목만 실행 중 기억하고 같은 제목이 연달아 나오는 것을 피합니다. 수치는 사진에서 측정한 비율이며 운세는 오락용 창작입니다. 촬영 각도와 표정에 따라 결과가 달라지는 놀이입니다. API 키 없이 오프라인으로 작동합니다.

- [조선궁서체](https://event.chosun.com/100/100font.html)의 저작권은 ㈜조선일보사에 있습니다. 무료 배포 원본을 그대로 포함했습니다. 복사·배포 대가를 요구하거나 수정 판매할 수 없습니다.
- [나눔고딕](https://github.com/google/fonts/tree/main/ofl/nanumgothic), [IBM Plex Mono](https://github.com/google/fonts/tree/main/ofl/ibmplexmono), YuNet 라이선스는 assets 폴더에 있습니다.
- 견본은 [NASA 공개 사진을 제공하는 scikit-image](https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.astronaut)의 우주인 사진입니다. 오리 도사와 눈·코·입 그래픽은 이 앱을 위해 생성했습니다.
- 프린터는 기존 S1 프로젝트와 [S1Print 프로토콜](https://github.com/MarvinQuevedo/s1print/blob/main/docs/PROTOCOL.md)을 참고했습니다. 네오픽셀은 [rpi_ws281x](https://github.com/jgarff/rpi_ws281x)를 사용합니다.
