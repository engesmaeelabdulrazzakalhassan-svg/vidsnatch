# VidSnatch 🎬

## طريقة الرفع على الإنترنت (مجاناً)

---

### الطريقة الأولى — Railway.app (الأسهل)

1. افتح **https://railway.app** وسجّل دخول بحساب GitHub
2. اضغط **New Project** ← **Deploy from GitHub repo**
3. ارفع هذا المجلد على GitHub أولاً، ثم اربطه
4. أو اضغط **Deploy from local** وارفع الملفات مباشرة
5. انتظر دقيقتين — سيعطيك رابطاً مثل `https://vidsnatch.up.railway.app`

---

### الطريقة الثانية — Render.com

1. افتح **https://render.com** وسجّل دخول
2. اضغط **New** ← **Web Service**
3. اختر **Deploy from existing code** أو ارفع على GitHub
4. الإعدادات تلقائية من ملف `render.yaml`
5. انتظر — سيعطيك رابطاً مجانياً

---

## الملفات في هذا المجلد

| الملف | الوظيفة |
|-------|---------|
| `main.py` | القلب — كل منطق الموقع |
| `index.html` | الواجهة التي تراها |
| `requirements.txt` | المكتبات المطلوبة |
| `Procfile` | يخبر السيرفر كيف يشغّل الموقع |
| `nixpacks.toml` | يثبّت ffmpeg تلقائياً على Railway |
| `render.yaml` | إعدادات Render.com |

**لا تحذف أي ملف.**
