# QORONG'U SHAHAR — 1-qism

Manga + 3D Roblox uslubidagi 48 soniyalik o'zbekcha animatsion video loyihasi.

## Video xususiyatlari
- 1280x720 (HD), 24 fps, H.264 + AAC
- 5 sahna: Tungi maydon, Ta'qib, Niqob ochilishi (VS), Boss arenasidagi jang, Tong otishi
- Musiqa va effektlar: qorong'u synth-pad, 128 BPM beat, PING chime, portlashlar va "OOF"

## O'z kompyuteringizda render qilish

Talablar: Python 3.10+, ffmpeg, Noto shriftlari (`fonts-noto-core`), `pillow`, `numpy`.

```bash
pip install pillow numpy
python3 render_video.py qorongu-shahar-1-qism.mp4
```

To'liq senariy uchun `scenario.md` faylini ko'ring.

## GitHub Actions orqali video qurish

`.github/workflows/render-video.yml` faylini repo root'iga qo'shing (GitHub web interfeysi orqali yuklash tavsiya etiladi). Har push'da MP4 avtomatik render qilinib, Releases bo'limiga chiqariladi.
