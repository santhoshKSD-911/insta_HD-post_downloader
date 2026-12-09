import os, re, tempfile, shutil, zipfile
from urllib.parse import urlparse, parse_qs
from flask import Flask, render_template, request, send_file, flash, redirect, url_for
import yt_dlp

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-before-production")
INSTAGRAM_URL = re.compile(r"^https?://(www\.)?instagram\.com/(p|reel|tv)/[A-Za-z0-9_-]+/?(\?.*)?$")

def cleanup(path):
    try:
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
        elif os.path.exists(path):
            os.remove(path)
    except Exception:
        pass

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        url = request.form.get("url", "").strip()
        mode = request.form.get("mode", "selected")
        if not INSTAGRAM_URL.match(url):
            flash("Please enter a valid Instagram post or Reel URL.", "error")
            return redirect(url_for("index"))

        temp_dir = tempfile.mkdtemp(prefix="ipd_")
        try:
            opts = {
                "outtmpl": os.path.join(temp_dir, "%(playlist_index)s-%(title).60s-%(id)s.%(ext)s"),
                "format": "best",
                "noplaylist": False,
                "quiet": True,
                "no_warnings": True,
                "restrictfilenames": True,
                "ignoreerrors": False,
            }
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)

                entries = info.get("entries") if isinstance(info, dict) else None
                entries = [e for e in entries if e] if entries else None

                if entries:
                    if mode == "all":
                        chosen = entries
                    else:
                        query = parse_qs(urlparse(url).query)
                        # Instagram's img_index is one-based; default to the first item.
                        try:
                            requested_index = int(query.get("img_index", ["1"])[0])
                        except (TypeError, ValueError):
                            requested_index = 1
                        requested_index = max(1, min(requested_index, len(entries)))
                        chosen = [entries[requested_index - 1]]
                    for entry in chosen:
                        ydl.process_ie_result(entry, download=True)
                else:
                    # Single photo or video post.
                    ydl.process_ie_result(info, download=True)

            downloaded = [
                os.path.join(temp_dir, name)
                for name in os.listdir(temp_dir)
                if os.path.isfile(os.path.join(temp_dir, name))
                and not name.endswith((".part", ".ytdl"))
            ]
            if not downloaded:
                raise RuntimeError("No media files were returned.")

            if mode == "all" and len(downloaded) > 1:
                archive = os.path.join(temp_dir, "instagram-carousel-download.zip")
                with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
                    for file_path in downloaded:
                        zf.write(file_path, os.path.basename(file_path))
                response = send_file(archive, as_attachment=True, download_name="instagram-carousel-download.zip")
            else:
                response = send_file(downloaded[0], as_attachment=True, download_name=os.path.basename(downloaded[0]))
            # Flask sends the response after this function returns; leave temp files for the response lifecycle.
            response.call_on_close(lambda: cleanup(temp_dir))
            return response

        except Exception:
            cleanup(temp_dir)
            flash("We couldn't retrieve this media. Instagram may require login, restrict automated access, or the post may be unavailable. Try a public link you own or have permission to use.", "error")
            return redirect(url_for("index"))
    return render_template("index.html")

@app.route("/about")
def about(): return render_template("about.html")
@app.route("/privacy")
def privacy(): return render_template("privacy.html")
@app.route("/terms")
def terms(): return render_template("terms.html")
@app.route("/copyright")
def copyright_page(): return render_template("copyright.html")
@app.route("/contact")
def contact(): return render_template("contact.html")
@app.route("/guides")
def guides(): return render_template("guides.html")
@app.route("/guides/download-instagram-photos")
def guide_photos(): return render_template("guide_photos.html")
@app.route("/guides/download-instagram-reels")
def guide_reels(): return render_template("guide_reels.html")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
