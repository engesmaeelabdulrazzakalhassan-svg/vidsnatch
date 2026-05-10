#!/usr/bin/env python3
"""
VidSnatch — كل شيء في ملف واحد
ارفع هذا المجلد مباشرة على Railway أو Render
"""

import json, os, re, subprocess, tempfile, threading, time, uuid
from pathlib import Path
from flask import Flask, Response, jsonify, request, send_file, send_from_directory
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

HERE = Path(__file__).parent
DOWNLOAD_DIR = Path(tempfile.gettempdir()) / "vidsnatch"
DOWNLOAD_DIR.mkdir(exist_ok=True)

jobs: dict = {}

# ══════════════════════════════════════════
#  FRONTEND
# ══════════════════════════════════════════

@app.route("/")
def index():
    return send_from_directory(HERE, "index.html")

@app.route("/<path:filename>")
def static_files(filename):
    return send_from_directory(HERE, filename)

# ══════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════

def run_ytdlp(args, timeout=60):
    try:
        r = subprocess.run(
            ["yt-dlp", "--no-warnings"] + args,
            capture_output=True, text=True, timeout=timeout
        )
        return r.stdout, r.stderr, r.returncode
    except subprocess.TimeoutExpired:
        return "", "Timeout", 1
    except Exception as e:
        return "", str(e), 1

def clean_old_files():
    cutoff = time.time() - 1800
    for f in DOWNLOAD_DIR.iterdir():
        try:
            if f.stat().st_mtime < cutoff:
                f.unlink()
        except:
            pass

# ══════════════════════════════════════════
#  API: معلومات الفيديو
# ══════════════════════════════════════════

@app.route("/api/info", methods=["POST"])
def get_info():
    data = request.get_json(silent=True) or {}
    url  = (data.get("url") or "").strip()

    if not url or not url.startswith("http"):
        return jsonify({"error": "رابط غير صحيح"}), 400

    stdout, stderr, code = run_ytdlp([
        "--dump-json", "--flat-playlist", "--no-download",
        "--socket-timeout", "20", url
    ], timeout=45)

    if code != 0 or not stdout.strip():
        stdout, stderr, code = run_ytdlp([
            "--dump-json", "--no-download",
            "--socket-timeout", "20", url
        ], timeout=45)

    if code != 0 or not stdout.strip():
        msg = "تعذّر جلب معلومات الفيديو."
        if "Private"   in stderr: msg = "هذا الفيديو خاص."
        elif "age"     in stderr.lower(): msg = "المحتوى مقيّد بالعمر."
        elif "available" in stderr.lower(): msg = "الفيديو غير متاح أو تم حذفه."
        return jsonify({"error": msg}), 400

    lines = [l for l in stdout.strip().split("\n") if l.strip().startswith("{")]
    if not lines:
        return jsonify({"error": "لم يُعثر على فيديوهات"}), 400

    entries = []
    is_playlist = len(lines) > 1

    for line in lines[:50]:
        try:
            info = json.loads(line)
        except:
            continue

        fmts = []
        if not is_playlist:
            seen = set()
            for f in reversed(info.get("formats", [])):
                ext    = f.get("ext","?")
                h      = f.get("height")
                abr    = f.get("abr")
                vcodec = f.get("vcodec","none")
                acodec = f.get("acodec","none")
                fid    = f.get("format_id","")
                fsize  = f.get("filesize") or f.get("filesize_approx")

                if ext in ("mhtml","vtt"): continue

                if vcodec != "none" and h:
                    key = (h, ext)
                    if key not in seen:
                        seen.add(key)
                        fmts.append({"id":fid,"label":f"{h}p","ext":ext,"type":"video","height":h,
                                     "size_mb":round(fsize/1048576,1) if fsize else None})
                elif vcodec=="none" and acodec!="none" and abr:
                    key = (round(abr), ext)
                    if key not in seen:
                        seen.add(key)
                        fmts.append({"id":fid,"label":f"{round(abr)}kbps","ext":ext,"type":"audio",
                                     "abr":round(abr),"size_mb":round(fsize/1048576,1) if fsize else None})

            video_fmts = sorted([f for f in fmts if f["type"]=="video"], key=lambda x:-x["height"])
            audio_fmts = sorted([f for f in fmts if f["type"]=="audio"], key=lambda x:-x.get("abr",0))
            fmts = [{"id":"bestvideo+bestaudio/best","label":"أعلى جودة (تلقائي)","ext":"mp4",
                     "type":"video","height":9999,"size_mb":None}] + video_fmts + audio_fmts

        entries.append({
            "id":          info.get("id",""),
            "title":       info.get("title","بدون عنوان"),
            "duration":    info.get("duration"),
            "thumbnail":   info.get("thumbnail"),
            "uploader":    info.get("uploader") or info.get("channel",""),
            "view_count":  info.get("view_count"),
            "webpage_url": info.get("webpage_url") or info.get("url",""),
            "extractor":   info.get("extractor_key","").lower(),
            "formats":     fmts,
        })

    return jsonify({"is_playlist": is_playlist, "count": len(entries), "entries": entries})

# ══════════════════════════════════════════
#  API: بدء التحميل
# ══════════════════════════════════════════

@app.route("/api/download", methods=["POST"])
def start_download():
    clean_old_files()
    data      = request.get_json(silent=True) or {}
    url       = (data.get("url") or "").strip()
    fmt_id    = (data.get("format_id") or "bestvideo+bestaudio/best").strip()
    is_audio  = data.get("audio_only", False)

    if not url or not url.startswith("http"):
        return jsonify({"error": "رابط غير صحيح"}), 400

    job_id   = str(uuid.uuid4())[:8]
    out_path = DOWNLOAD_DIR / f"{job_id}.%(ext)s"

    cmd_args = ["--no-warnings","--socket-timeout","30","-o",str(out_path)]

    if is_audio:
        cmd_args += ["-x","--audio-format","mp3","--audio-quality","0"]
    else:
        if fmt_id and fmt_id != "bestvideo+bestaudio/best":
            cmd_args += ["-f", fmt_id]
        else:
            cmd_args += ["-f","bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best[ext=mp4]/best"]
        cmd_args += ["--merge-output-format","mp4"]

    cmd_args.append(url)

    jobs[job_id] = {"status":"running","progress":0,"speed":"","eta":"","filename":"","error":""}

    def run():
        proc = subprocess.Popen(
            ["yt-dlp"] + cmd_args,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
        )
        for line in proc.stdout:
            m = re.search(r'\[download\]\s+([\d.]+)%.*?(?:at\s+([\d.]+\s*\S+))?\s*(?:ETA\s+(\S+))?', line)
            if m:
                jobs[job_id]["progress"] = float(m.group(1))
                jobs[job_id]["speed"]    = m.group(2) or ""
                jobs[job_id]["eta"]      = m.group(3) or ""
        proc.wait()
        if proc.returncode == 0:
            matches = list(DOWNLOAD_DIR.glob(f"{job_id}.*"))
            if matches:
                jobs[job_id].update({"filename":matches[0].name,"status":"done","progress":100})
            else:
                jobs[job_id].update({"status":"error","error":"لم يُعثر على الملف"})
        else:
            jobs[job_id].update({"status":"error","error":"فشل التحميل"})

    threading.Thread(target=run, daemon=True).start()
    return jsonify({"job_id": job_id})

# ══════════════════════════════════════════
#  API: حالة التحميل
# ══════════════════════════════════════════

@app.route("/api/status/<job_id>")
def job_status(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "not found"}), 404
    return jsonify(job)

# ══════════════════════════════════════════
#  API: تسليم الملف
# ══════════════════════════════════════════

@app.route("/api/file/<job_id>")
def serve_file(job_id):
    job = jobs.get(job_id)
    if not job or job["status"] != "done":
        return jsonify({"error": "not ready"}), 404
    file_path = DOWNLOAD_DIR / job["filename"]
    if not file_path.exists():
        return jsonify({"error": "file not found"}), 404
    return send_file(file_path, as_attachment=True, download_name=job["filename"])

# ══════════════════════════════════════════
#  API: فحص الصحة
# ══════════════════════════════════════════

@app.route("/api/health")
def health():
    out, _, code = run_ytdlp(["--version"])
    return jsonify({"status":"ok","yt_dlp":out.strip() if code==0 else "not found"})

# ══════════════════════════════════════════
#  التشغيل
# ══════════════════════════════════════════

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\n🚀 VidSnatch يعمل على http://localhost:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
