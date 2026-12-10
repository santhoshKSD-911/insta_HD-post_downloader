import logging
import os
import re
import secrets
import shutil
import tempfile
import zipfile
from urllib.parse import parse_qs, urlparse

import instaloader
import requests
import yt_dlp
from flask import (
    Flask, flash, redirect, render_template, request, send_file, url_for
)

app = Flask(__name__)
# Set SECRET_KEY in Render's Environment for stable, secure sessions.
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024  # The form only accepts a URL.

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))

INSTAGRAM_URL = re.compile(
    r"^https?://(?:www\.)?instagram\.com/(p|reel|tv)/"
    r"([A-Za-z0-9_-]+)/?(?:\?[^#]*)?$",
    re.IGNORECASE,
)


def cleanup(path):
    """Remove a temporary download directory after the response is sent."""
    shutil.rmtree(path, ignore_errors=True)


def download_media(media_url, destination, extension):
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
        ),
        "Referer": "https://www.instagram.com/",
    }
    response = requests.get(
        media_url, headers=headers, stream=True, timeout=(15, 90)
    )
    response.raise_for_status()

    output_path = destination + "." + extension
    try:
        with open(output_path, "wb") as output:
            for chunk in response.iter_content(chunk_size=128 * 1024):
                if chunk:
                    output.write(chunk)
    finally:
        response.close()

    if not os.path.isfile(output_path) or os.path.getsize(output_path) == 0:
        raise RuntimeError("Instagram returned an empty media file.")
    return output_path


def download_instagram_photos(shortcode, temp_dir, mode, url):
    loader = instaloader.Instaloader(
        quiet=True,
        download_pictures=False,
        download_videos=False,
        download_video_thumbnails=False,
        save_metadata=False,
    )
    post = instaloader.Post.from_shortcode(loader.context, shortcode)
    nodes = list(post.get_sidecar_nodes()) if post.typename == "GraphSidecar" else [post]
    if not nodes:
        raise RuntimeError("No media items were found.")

    if mode == "all":
        chosen = nodes
    else:
        params = parse_qs(urlparse(url).query)
        try:
            # Instagram's img_index is one-based.
            index = int(params.get("img_index", ["1"])[0])
        except (ValueError, TypeError):
            index = 1
        index = max(1, min(index, len(nodes)))
        chosen = [nodes[index - 1]]

    downloaded = []
    for number, node in enumerate(chosen, start=1):
        media_url = node.video_url if node.is_video else node.display_url
        if not media_url:
            continue
        extension = "mp4" if node.is_video else "jpg"
        destination = os.path.join(temp_dir, f"instagram_media_{number}")
        downloaded.append(download_media(media_url, destination, extension))

    if not downloaded:
        raise RuntimeError("No accessible media files could be downloaded.")
    return downloaded


def download_instagram_video(url, temp_dir):
    options = {
        "outtmpl": os.path.join(temp_dir, "instagram-%(id)s.%(ext)s"),
        "format": "best[ext=mp4]/best",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": False,
        "restrictfilenames": True,
        "socket_timeout": 30,
        "retries": 2,
    }
    with yt_dlp.YoutubeDL(options) as downloader:
        downloader.download([url])

    files = [
        os.path.join(temp_dir, name)
        for name in os.listdir(temp_dir)
        if os.path.isfile(os.path.join(temp_dir, name))
        and not name.endswith((".part", ".ytdl"))
    ]
    if not files:
        raise RuntimeError("No accessible video file was returned.")
    return sorted(files)


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        url = request.form.get("url", "").strip()
        mode = request.form.get("mode", "selected")
        match = INSTAGRAM_URL.fullmatch(url)

        if not match:
            flash("Please enter a valid Instagram post or Reel URL.", "error")
            return redirect(url_for("index"))
        if mode not in {"selected", "all"}:
            mode = "selected"

        post_type, shortcode = match.group(1).lower(), match.group(2)
        temp_dir = tempfile.mkdtemp(prefix="ipd_")
        try:
            if post_type == "p":
                downloaded = download_instagram_photos(
                    shortcode, temp_dir, mode, url
                )
            else:
                downloaded = download_instagram_video(url, temp_dir)

            if mode == "all" and len(downloaded) > 1:
                archive = os.path.join(temp_dir, "instagram-download.zip")
                with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
                    for path in downloaded:
                        bundle.write(path, os.path.basename(path))
                response = send_file(
                    archive, as_attachment=True,
                    download_name="instagram-download.zip",
                    mimetype="application/zip",
                )
            else:
                path = downloaded[0]
                response = send_file(
                    path, as_attachment=True,
                    download_name=os.path.basename(path),
                )

            response.call_on_close(lambda: cleanup(temp_dir))
            return response
        except Exception:
            app.logger.exception("Instagram download failed")
            cleanup(temp_dir)
            flash(
                "Download failed. Instagram may require login, limit automated "
                "requests, or the post may be unavailable. Try a public post "
                "you own or have permission to download.",
                "error",
            )
            return redirect(url_for("index"))

    return render_template("index.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/copyright")
def copyright_page():
    return render_template("copyright.html")


@app.route("/contact")
def contact():
    return render_template("contact.html")


@app.route("/guides")
def guides():
    return render_template("guides.html")


@app.route("/guides/download-instagram-photos")
def guide_photos():
    return render_template("guide_photos.html")


@app.route("/guides/download-instagram-reels")
def guide_reels():
    return render_template("guide_reels.html")


@app.route("/ads.txt")
def ads_txt():
    # The original AdSense record is kept byte-for-byte in ads.txt.
    return send_file(
        os.path.join(app.root_path, "ads.txt"),
        mimetype="text/plain",
        max_age=3600,
    )


@app.route("/sitemap.xml")
def sitemap():
    pages = [
        "", "about", "contact", "privacy", "terms", "copyright", "guides",
        "guides/download-instagram-photos",
        "guides/download-instagram-reels",
    ]
    root = request.url_root.rstrip("/")
    urls = "".join(
        f"<url><loc>{root}/{page}</loc></url>" for page in pages
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"{urls}</urlset>"
    )
    return xml, 200, {"Content-Type": "application/xml; charset=utf-8"}


@app.errorhandler(413)
def request_too_large(_error):
    flash("The submitted form is too large. Please paste only the Instagram URL.", "error")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False,
    )
