from flask import Flask, request, jsonify, send_file, render_template_string
import yt_dlp
import os
import re
import uuid
import subprocess
import glob
import shutil

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_FOLDER = os.path.join(BASE_DIR, "downloads")
STATIC_FOLDER = os.path.join(BASE_DIR, "static")
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)
os.makedirs(STATIC_FOLDER, exist_ok=True)

app = Flask(__name__, static_folder=STATIC_FOLDER, static_url_path="/static")

ANSI_ESCAPE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")


def clean_ansi(text: str) -> str:
    return ANSI_ESCAPE.sub("", text or "").strip()


def find_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    patterns = [
        os.path.expanduser(r"~\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg*\ffmpeg-*\bin\ffmpeg.exe"),
        os.path.expanduser(r"~\.spotdl\ffmpeg.exe"),
    ]
    for pat in patterns:
        matches = glob.glob(pat)
        if matches:
            return matches[0]
    return None


def find_wallpaper_path():
    candidates = [
        os.path.join(STATIC_FOLDER, "hinhnen.png"),
        os.path.join(BASE_DIR, "hinhnen.png"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def transcode_tiktok_to_h264(mp4_path: str) -> str:
    if not os.path.exists(mp4_path):
        return mp4_path
    ffmpeg_bin = FFMPEG_PATH or "ffmpeg"
    out_path = os.path.splitext(mp4_path)[0] + "_h264.mp4"
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        mp4_path,
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "20",
        "-preset",
        "veryfast",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        out_path,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 0:
        try:
            os.remove(mp4_path)
        except OSError:
            pass
        return out_path
    if os.path.exists(out_path):
        try:
            os.remove(out_path)
        except OSError:
            pass
    return mp4_path


FFMPEG_PATH = find_ffmpeg()


HTML_PAGE = """<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Devx Code Pro - YT • TikTok • SoundCloud • Spotify</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.0/css/all.min.css">
    <style>
        body {
            background-color: #0d0f14;
            background-image: url('/hinhnen.png');
            background-size: cover;
            background-position: center;
            background-repeat: no-repeat;
            background-attachment: fixed;
            color: #f3f4f6;
            font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
        }
        .bg-backdrop {
            position: fixed;
            inset: 0;
            background: radial-gradient(circle at top, rgba(15, 23, 42, 0.35), rgba(8, 10, 15, 0.68));
            z-index: -1;
            pointer-events: none;
        }

        /* Hiệu ứng Liquid Glass */
        .liquid-glass {
            background: linear-gradient(135deg, rgba(255, 255, 255, 0.14) 0%, rgba(255, 255, 255, 0.05) 50%, rgba(255, 255, 255, 0.10) 100%);
            backdrop-filter: blur(22px) saturate(180%);
            -webkit-backdrop-filter: blur(22px) saturate(180%);
            border: 1px solid rgba(255, 255, 255, 0.24);
            box-shadow:
                0 20px 50px rgba(0, 0, 0, 0.45),
                inset 0 1px 1px rgba(255, 255, 255, 0.45),
                inset 0 -1px 2px rgba(255, 255, 255, 0.12);
        }
        .liquid-pill {
            background: linear-gradient(135deg, rgba(255, 255, 255, 0.12), rgba(255, 255, 255, 0.04));
            backdrop-filter: blur(18px) saturate(170%);
            -webkit-backdrop-filter: blur(18px) saturate(170%);
            border: 1px solid rgba(255, 255, 255, 0.22);
            box-shadow:
                0 10px 30px rgba(0, 0, 0, 0.35),
                inset 0 1px 0 rgba(255, 255, 255, 0.38);
        }
        .liquid-input {
            background: rgba(15, 18, 26, 0.45);
            backdrop-filter: blur(14px);
            -webkit-backdrop-filter: blur(14px);
            border: 1px solid rgba(255, 255, 255, 0.18);
            box-shadow: inset 0 2px 6px rgba(0, 0, 0, 0.35);
            transition: all 0.25s ease;
        }
        .liquid-input:focus-within {
            border-color: rgba(255, 255, 255, 0.48);
            background: rgba(15, 18, 26, 0.62);
            box-shadow:
                inset 0 2px 6px rgba(0, 0, 0, 0.35),
                0 0 20px rgba(255, 255, 255, 0.12);
        }
        .liquid-card {
            background: linear-gradient(135deg, rgba(255, 255, 255, 0.11), rgba(255, 255, 255, 0.04));
            border: 1px solid rgba(255, 255, 255, 0.18);
            box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.28);
            transition: all 0.2s ease;
        }
        .liquid-card:hover {
            background: linear-gradient(135deg, rgba(255, 255, 255, 0.18), rgba(255, 255, 255, 0.07));
            border-color: rgba(255, 255, 255, 0.35);
            transform: translateY(-1px);
        }

        .tab-active-yt {
            background: linear-gradient(135deg, rgba(239, 68, 68, 0.85), rgba(185, 28, 28, 0.85));
            border: 1px solid rgba(255, 255, 255, 0.35);
            box-shadow: 0 4px 15px rgba(220, 38, 38, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.45);
            color: #fff;
        }
        .tab-active-tt {
            background: linear-gradient(135deg, rgba(236, 72, 153, 0.85), rgba(6, 182, 212, 0.85));
            border: 1px solid rgba(255, 255, 255, 0.38);
            box-shadow: 0 4px 15px rgba(236, 72, 153, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.5);
            color: #fff;
        }
        .tab-active-sc {
            background: linear-gradient(135deg, rgba(249, 115, 22, 0.85), rgba(194, 65, 12, 0.85));
            border: 1px solid rgba(255, 255, 255, 0.35);
            box-shadow: 0 4px 15px rgba(234, 88, 12, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.45);
            color: #fff;
        }
        .tab-active-sp {
            background: linear-gradient(135deg, rgba(34, 197, 94, 0.85), rgba(21, 128, 61, 0.85));
            border: 1px solid rgba(255, 255, 255, 0.35);
            box-shadow: 0 4px 15px rgba(22, 163, 74, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.45);
            color: #fff;
        }
    </style>
</head>
<body class="min-h-screen flex flex-col items-center py-10 px-4">
    <div class="bg-backdrop"></div>

    <div class="text-center mb-8 px-6 py-3 rounded-2xl liquid-pill">
        <h1 class="text-3xl md:text-4xl font-bold mb-1 tracking-tight drop-shadow">
            <span class="text-red-400">Devx Code</span><span class="text-white"> Pro</span>
        </h1>
        <p class="text-gray-200/90 text-xs md:text-sm">Tải Video MP4 2K/1080p, TikTok Không Logo & Nhạc MP3 320kbps</p>
    </div>

    <div class="flex flex-wrap justify-center gap-2 liquid-pill p-1.5 rounded-2xl mb-6">
        <button onclick="setPlatform('youtube')" id="tab-youtube" class="tab-active-yt px-4 md:px-5 py-2 rounded-xl font-medium text-sm flex items-center gap-2 transition">
            <i class="fa-brands fa-youtube"></i> YouTube
        </button>
        <button onclick="setPlatform('tiktok')" id="tab-tiktok" class="text-gray-200/80 hover:text-white px-4 md:px-5 py-2 rounded-xl font-medium text-sm flex items-center gap-2 transition">
            <i class="fa-brands fa-tiktok"></i> TikTok
        </button>
        <button onclick="setPlatform('soundcloud')" id="tab-soundcloud" class="text-gray-200/80 hover:text-white px-4 md:px-5 py-2 rounded-xl font-medium text-sm flex items-center gap-2 transition">
            <i class="fa-brands fa-soundcloud"></i> SoundCloud
        </button>
        <button onclick="setPlatform('spotify')" id="tab-spotify" class="text-gray-200/80 hover:text-white px-4 md:px-5 py-2 rounded-xl font-medium text-sm flex items-center gap-2 transition">
            <i class="fa-brands fa-spotify"></i> Spotify
        </button>
    </div>

    <div class="w-full max-w-3xl liquid-glass p-5 rounded-3xl">
        <div class="flex flex-col sm:flex-row gap-3">
            <div class="relative flex-1 flex items-center liquid-input rounded-2xl px-4 py-3">
                <i id="input-icon" class="fa-brands fa-youtube text-red-400 text-lg mr-3"></i>
                <input type="text" id="url-input" placeholder="Dán liên kết YouTube, Shorts hoặc YouTube Music..."
                       class="bg-transparent w-full text-white placeholder-gray-300/70 focus:outline-none text-sm">
                <button onclick="pasteClipboard()" class="ml-2 bg-white/15 hover:bg-white/25 border border-white/20 text-white text-xs px-3 py-1.5 rounded-xl flex items-center gap-1.5 transition">
                    <i class="fa-regular fa-clipboard"></i> Dán
                </button>
            </div>
            <button onclick="fetchInfo()" id="fetch-btn" class="tab-active-yt hover:brightness-110 text-white font-semibold px-7 py-3 rounded-2xl flex items-center justify-center gap-2 transition">
                <i class="fa-solid fa-download"></i> Lấy Link
            </button>
        </div>

        <div id="loading" class="hidden text-center py-8">
            <i class="fa-solid fa-circle-notch fa-spin text-3xl text-white mb-2"></i>
            <p class="text-gray-200/85 text-sm">Đang phân tích dữ liệu từ máy chủ...</p>
        </div>

        <div id="error-box" class="hidden mt-4 bg-red-950/60 backdrop-blur-md border border-red-400/40 text-red-200 px-4 py-3 rounded-2xl text-sm"></div>

        <div id="result-box" class="hidden mt-6 pt-6 border-t border-white/20">
            <div class="flex flex-col md:flex-row gap-5 mb-6">
                <img id="res-thumb" src="" alt="Thumbnail" class="w-full md:w-56 h-36 object-cover rounded-2xl border border-white/25 shadow-lg">
                <div class="flex-1">
                    <span id="res-uploader" class="text-xs text-white/90 bg-white/15 border border-white/20 px-2.5 py-1 rounded-lg"></span>
                    <h2 id="res-title" class="text-lg font-bold text-white mt-2 line-clamp-2 drop-shadow-sm"></h2>
                    <div class="flex items-center gap-4 mt-3 text-xs text-gray-200/85">
                        <span><i class="fa-regular fa-clock mr-1"></i> <span id="res-duration"></span></span>
                        <a id="thumb-download-btn" href="#" target="_blank" class="text-emerald-300 hover:underline">
                            <i class="fa-regular fa-image mr-1"></i> Tải ảnh Thumbnail
                        </a>
                    </div>
                </div>
            </div>

            <div class="grid grid-cols-2 bg-black/25 border border-white/15 p-1 rounded-2xl mb-4 text-sm font-medium">
                <button onclick="filterFormats('video')" id="subtab-video" class="bg-white/20 border border-white/25 text-white py-2 rounded-xl transition shadow-sm">
                    <i class="fa-solid fa-video mr-1.5"></i> Video (MP4)
                </button>
                <button onclick="filterFormats('audio')" id="subtab-audio" class="text-gray-300 hover:text-white py-2 rounded-xl transition">
                    <i class="fa-solid fa-music mr-1.5"></i> Âm thanh (MP3/M4A)
                </button>
            </div>

            <div id="formats-container" class="space-y-2.5"></div>
        </div>
    </div>

    <script>
        let currentData = null;

        function setPlatform(platform) {
            const input = document.getElementById('url-input');
            const icon = document.getElementById('input-icon');
            const btn = document.getElementById('fetch-btn');

            ['youtube', 'tiktok', 'soundcloud', 'spotify'].forEach(p => {
                document.getElementById(`tab-${p}`).className = 'text-gray-200/80 hover:text-white px-4 md:px-5 py-2 rounded-xl font-medium text-sm flex items-center gap-2 transition';
            });

            if (platform === 'youtube') {
                document.getElementById('tab-youtube').className = 'tab-active-yt px-4 md:px-5 py-2 rounded-xl font-medium text-sm flex items-center gap-2 transition';
                input.placeholder = 'Dán liên kết YouTube, Shorts hoặc YouTube Music...';
                icon.className = 'fa-brands fa-youtube text-red-400 text-lg mr-3';
                btn.className = 'tab-active-yt hover:brightness-110 text-white font-semibold px-7 py-3 rounded-2xl flex items-center justify-center gap-2 transition';
            } else if (platform === 'tiktok') {
                document.getElementById('tab-tiktok').className = 'tab-active-tt px-4 md:px-5 py-2 rounded-xl font-medium text-sm flex items-center gap-2 transition';
                input.placeholder = 'Dán liên kết video hoặc nhạc TikTok (vt.tiktok.com, tiktok.com)...';
                icon.className = 'fa-brands fa-tiktok text-pink-400 text-lg mr-3';
                btn.className = 'tab-active-tt hover:brightness-110 text-white font-semibold px-7 py-3 rounded-2xl flex items-center justify-center gap-2 transition';
            } else if (platform === 'soundcloud') {
                document.getElementById('tab-soundcloud').className = 'tab-active-sc px-4 md:px-5 py-2 rounded-xl font-medium text-sm flex items-center gap-2 transition';
                input.placeholder = 'Nhập liên kết bài hát hoặc playlist SoundCloud...';
                icon.className = 'fa-brands fa-soundcloud text-orange-400 text-lg mr-3';
                btn.className = 'tab-active-sc hover:brightness-110 text-white font-semibold px-7 py-3 rounded-2xl flex items-center justify-center gap-2 transition';
            } else if (platform === 'spotify') {
                document.getElementById('tab-spotify').className = 'tab-active-sp px-4 md:px-5 py-2 rounded-xl font-medium text-sm flex items-center gap-2 transition';
                input.placeholder = 'https://open.spotify.com/track/...';
                icon.className = 'fa-brands fa-spotify text-green-400 text-lg mr-3';
                btn.className = 'tab-active-sp hover:brightness-110 text-white font-semibold px-7 py-3 rounded-2xl flex items-center justify-center gap-2 transition';
            }
        }

        async function pasteClipboard() {
            try {
                const text = await navigator.clipboard.readText();
                document.getElementById('url-input').value = text;
                autoDetectPlatform(text);
            } catch (err) {
                alert('Trình duyệt chặn quyền đọc Clipboard, hãy nhấn Ctrl+V để dán.');
            }
        }

        function autoDetectPlatform(url) {
            if (url.includes('tiktok.com')) setPlatform('tiktok');
            else if (url.includes('soundcloud.com')) setPlatform('soundcloud');
            else if (url.includes('spotify.com')) setPlatform('spotify');
            else if (url.includes('youtube.com') || url.includes('youtu.be')) setPlatform('youtube');
        }

        document.getElementById('url-input').addEventListener('input', (e) => autoDetectPlatform(e.target.value));

        async function fetchInfo() {
            const url = document.getElementById('url-input').value.trim();
            if (!url) return;

            const controller = new AbortController();
            const timer = setTimeout(() => controller.abort(), 25000);

            document.getElementById('loading').classList.remove('hidden');
            document.getElementById('result-box').classList.add('hidden');
            document.getElementById('error-box').classList.add('hidden');

            try {
                const res = await fetch('/api/info', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ url }),
                    signal: controller.signal
                });
                const data = await res.json();
                if (!res.ok) throw new Error(data.error || 'Có lỗi xảy ra');

                currentData = data;
                document.getElementById('res-thumb').src = data.thumbnail;
                document.getElementById('thumb-download-btn').href = data.thumbnail;
                document.getElementById('res-title').innerText = data.title;
                document.getElementById('res-uploader').innerText = data.uploader || data.platform.toUpperCase();
                document.getElementById('res-duration').innerText = data.duration || 'N/A';

                if (data.platform === 'soundcloud' || data.platform === 'spotify') {
                    filterFormats('audio');
                } else {
                    filterFormats('video');
                }

                document.getElementById('result-box').classList.remove('hidden');
            } catch (err) {
                const errBox = document.getElementById('error-box');
                errBox.innerText = err.name === 'AbortError'
                    ? 'Hết thời gian chờ (25s) khi lấy thông tin link. Kiểm tra kết nối hoặc cập nhật yt-dlp.'
                    : err.message;
                errBox.classList.remove('hidden');
            } finally {
                clearTimeout(timer);
                document.getElementById('loading').classList.add('hidden');
            }
        }

        function filterFormats(type) {
            document.getElementById('subtab-video').className = type === 'video'
                ? 'bg-white/20 border border-white/25 text-white py-2 rounded-xl transition shadow-sm'
                : 'text-gray-300 hover:text-white py-2 rounded-xl transition';
            document.getElementById('subtab-audio').className = type === 'audio'
                ? 'bg-white/20 border border-white/25 text-white py-2 rounded-xl transition shadow-sm'
                : 'text-gray-300 hover:text-white py-2 rounded-xl transition';

            const container = document.getElementById('formats-container');
            container.innerHTML = '';
            if (!currentData) return;

            const filtered = currentData.formats.filter(f => f.type === type);
            if (filtered.length === 0) {
                container.innerHTML = `<p class="text-center text-gray-300/75 text-sm py-4">Nền tảng này không hỗ trợ định dạng ${type.toUpperCase()}.</p>`;
                return;
            }

            filtered.forEach(item => {
                const downloadUrl = `/api/download?url=${encodeURIComponent(currentData.url)}&format=${encodeURIComponent(item.id)}`;
                const btnStyle = currentData.platform === 'tiktok'
                    ? 'tab-active-tt'
                    : (currentData.platform === 'soundcloud'
                        ? 'tab-active-sc'
                        : (currentData.platform === 'spotify' ? 'tab-active-sp' : 'tab-active-yt'));
                container.innerHTML += `
                    <div class="flex items-center justify-between liquid-card px-4 py-3 rounded-2xl">
                        <div>
                            <div class="font-semibold text-sm text-white">${item.label}</div>
                            <div class="text-xs text-gray-200/75">${item.desc || 'Tự động ghép chất lượng cao nhất'}</div>
                        </div>
                        <a href="${downloadUrl}" class="${btnStyle} hover:brightness-110 text-white text-xs font-semibold px-4 py-2 rounded-xl flex items-center gap-1.5 transition">
                            <i class="fa-solid fa-download"></i> Tải về
                        </a>
                    </div>
                `;
            });
        }
    </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML_PAGE)


@app.route("/hinhnen.png")
def serve_wallpaper():
    wallpaper = find_wallpaper_path()
    if wallpaper:
        return send_file(wallpaper, mimetype="image/png")
    return "", 404


@app.route("/api/info", methods=["POST"])
def get_info():
    payload = request.get_json(silent=True) or {}
    url = str(payload.get("url", "")).strip()
    if not url:
        return jsonify({"error": "Vui lòng nhập liên kết!"}), 400

    try:
        if "open.spotify.com" in url:
            return jsonify({
                "platform": "spotify",
                "title": "Bài hát từ Spotify (Hỗ trợ tải qua SpotDL)",
                "thumbnail": "https://upload.wikimedia.org/wikipedia/commons/1/19/Spotify_logo_without_text.svg",
                "duration": "Auto",
                "url": url,
                "formats": [
                    {"id": "spotify_mp3", "label": "MP3 · 320kbps (Spotify)", "type": "audio"}
                ]
            })

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "socket_timeout": 15,
        }
        if FFMPEG_PATH:
            ydl_opts["ffmpeg_location"] = os.path.dirname(FFMPEG_PATH)

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

        if "tiktok.com" in url:
            platform = "tiktok"
            formats_list = [
                {
                    "id": "tiktok_nologo",
                    "label": "Tải MP4 (Không Logo)",
                    "desc": "Tự chuẩn hóa H.264/AAC mở mượt mọi trình phát, không watermark",
                    "type": "video"
                },
                {
                    "id": "tiktok_logo",
                    "label": "Tải MP4 (Có Logo)",
                    "desc": "Tự chuẩn hóa H.264/AAC mở mượt mọi trình phát, kèm watermark",
                    "type": "video"
                },
                {
                    "id": "mp3_320",
                    "label": "Download MP3 · 320kbps",
                    "desc": "Tách nhạc nền TikTok chất lượng cao",
                    "type": "audio"
                },
            ]
        elif "soundcloud.com" in url:
            platform = "soundcloud"
            formats_list = [
                {"id": "bestaudio", "label": "Tải xuống MP3 (Chất lượng gốc)", "type": "audio"},
                {"id": "mp3_320", "label": "Tải xuống 320kbps", "type": "audio"},
            ]
        else:
            platform = "youtube"
            formats_list = [
                {"id": "bestvideo[height<=1440]+bestaudio/best", "label": "1440p · MP4 - 2K", "type": "video"},
                {"id": "bestvideo[height<=1080]+bestaudio/best", "label": "1080p · MP4 - FHD", "type": "video"},
                {"id": "bestvideo[height<=720]+bestaudio/best", "label": "720p · MP4 - HD", "type": "video"},
                {"id": "bestvideo[height<=480]+bestaudio/best", "label": "480p · MP4 - SD", "type": "video"},
                {"id": "m4a_128", "label": "M4A · 128 kbps (Âm thanh gốc)", "type": "audio"},
                {"id": "mp3_vbr", "label": "MP3 · 320 kbps", "type": "audio"},
            ]

        return jsonify({
            "platform": platform,
            "title": info.get("title", "Không rõ tiêu đề"),
            "uploader": info.get("uploader", ""),
            "thumbnail": info.get("thumbnail", ""),
            "duration": info.get("duration_string", ""),
            "url": url,
            "formats": formats_list
        })
    except Exception as e:
        return jsonify({"error": f"Lỗi phân tích link: {clean_ansi(str(e))}"}), 500


@app.route("/api/download", methods=["GET"])
def download_media():
    url = (request.args.get("url") or "").strip()
    fmt = (request.args.get("format") or "").strip()
    if not url:
        return "Thiếu liên kết tải!", 400

    file_id = str(uuid.uuid4())[:8]
    output_template = os.path.join(DOWNLOAD_FOLDER, f"%(title)s_{file_id}.%(ext)s")
    ydl_opts = {
        "outtmpl": output_template,
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 20,
    }
    if FFMPEG_PATH:
        ydl_opts["ffmpeg_location"] = os.path.dirname(FFMPEG_PATH)

    if fmt in ["mp3_320", "mp3_vbr", "bestaudio"]:
        ydl_opts.update({
            "format": "bestaudio/best",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "320",
            }],
        })
    elif fmt == "m4a_128":
        ydl_opts.update({"format": "bestaudio[ext=m4a]/bestaudio"})
    elif fmt == "tiktok_nologo":
        ydl_opts.update({
            "format": "best[format_id!*=watermark]/best[ext=mp4]/best",
            "merge_output_format": "mp4",
        })
    elif fmt == "tiktok_logo":
        ydl_opts.update({
            "format": "best[format_id*=watermark]/best[ext=mp4]/best",
            "merge_output_format": "mp4",
        })
    else:
        ydl_opts.update({
            "format": fmt or "bestvideo+bestaudio/best",
            "merge_output_format": "mp4",
        })

    try:
        if fmt == "spotify_mp3":
            sub_dir = os.path.join(DOWNLOAD_FOLDER, file_id)
            os.makedirs(sub_dir, exist_ok=True)
            cmd = ["spotdl", url, "--output", sub_dir]
            if FFMPEG_PATH:
                cmd.extend(["--ffmpeg", FFMPEG_PATH])
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                return f"Lỗi spotdl: {clean_ansi(proc.stderr or proc.stdout)}", 500
            files = glob.glob(os.path.join(sub_dir, "*"))
            if not files:
                return "Không tìm thấy file tải về từ Spotify.", 500
            latest_file = max(files, key=os.path.getmtime)
            return send_file(latest_file, as_attachment=True)

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            base_path = os.path.splitext(ydl.prepare_filename(info))[0]
            if fmt in ["mp3_320", "mp3_vbr", "bestaudio"]:
                candidates = [base_path + ".mp3", ydl.prepare_filename(info)]
            elif "bestvideo" in fmt or fmt in ["", "tiktok_nologo", "tiktok_logo"]:
                candidates = [base_path + ".mp4", ydl.prepare_filename(info)]
            else:
                candidates = [ydl.prepare_filename(info), base_path + ".mp3", base_path + ".mp4"]

            target_file = next((p for p in candidates if os.path.exists(p)), None)
            if not target_file:
                matches = glob.glob(f"{base_path}.*")
                if matches:
                    target_file = matches[0]

        if not target_file or not os.path.exists(target_file):
            return "Không tìm thấy file sau khi xử lý.", 500

        if fmt in ["tiktok_nologo", "tiktok_logo"]:
            target_file = transcode_tiktok_to_h264(target_file)

        return send_file(target_file, as_attachment=True)
    except Exception as e:
        return f"Lỗi tải file: {clean_ansi(str(e))}", 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=False, threaded=True)