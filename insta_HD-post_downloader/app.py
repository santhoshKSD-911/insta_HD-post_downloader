import os
import re
import tempfile
import shutil
import zipfile
import logging
from urllib.parse import urlparse
from flask import (
    Flask, render_template, request, send_file,
    flash, redirect, url_for
)
import yt_dlp
import instaloader
import requests

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-before-production")

logging.basicConfig(level=logging.INFO)

INSTAGRAM_URL = re.compile(
    r"^https?://(www\.)?instagram\.com/(p|reel|tv)/"
    r"([A-Za-z0-9_-]+)/?(\?.*)?$"
)


def cleanup(path):
    try:
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
        elif os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


def download_media(media_url, destination, extension):
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Referer": "https://www.instagram.com/"
    }

    response = requests.get(
        media_url,
        headers=headers,
        stream=True,
        timeout=(15, 60)
    )
    response.raise_for_status()

    with open(destination + "." + extension, "wb") as file:
        for chunk in response.iter_content(chunk_size=1024 * 128):
            if chunk:
                file.write(chunk)

    return destination + "." + extension


def download_instagram_photos(shortcode, temp_dir, mode, url):
    loader = instaloader.Instaloader(
        quiet=True,
        download_pictures=False,
        download_videos=False,
        download_video_thumbnails=False,
        save_metadata=False
    )

    post = instaloader.Post.from_shortcode(
        loader.context, shortcode
    )

    if post.typename == "GraphSidecar":
        nodes = list(post.get_sidecar_nodes())
    else:
        nodes = [post]

    if not nodes:
        raise RuntimeError("No media items found.")

    if mode == "all":
        chosen = nodes
    else:
        query = urlparse(url).query
        from urllib.parse import parse_qs
        params = parse_qs(query)

        try:
            index = int(params.get("img_index", ["1"])[0])
        except (ValueError, TypeError):
            index = 1

        index = max(1, min(index, len(nodes)))
        chosen = [nodes[index - 1]]

    downloaded = []

    for number, node in enumerate(chosen, start=1):
        if node.is_video:
            media_url = node.video_url
            extension = "mp4"
        else:
            media_url = node.display_url
            extension = "jpg"

        if not media_url:
            continue

        filename = os.path.join(
            temp_dir, f"instagram_media_{number}"
        )

        path = download_media(
            media_url, filename, extension
        )
        downloaded.append(path)

    if not downloaded:
        raise RuntimeError("No media files could be downloaded.")

    return downloaded


def download_instagram_video(url, temp_dir):
    options = {
        "outtmpl": os.path.join(
            temp_dir, "%(title).60s-%(id)s.%(ext)s"
        ),
        "format": "best[ext=mp4]/best",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": False,
        "restrictfilenames": True,
    }

    with yt_dlp.YoutubeDL(options) as downloader:
        downloader.download([url])

    return [
        os.path.join(temp_dir, name)
        for name in os.listdir(temp_dir)
        if os.path.isfile(os.path.join(temp_dir, name))
        and not name.endswith((".part", ".ytdl"))
    ]


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        url = request.form.get("url", "").strip()
        mode = request.form.get("mode", "selected")

        match = INSTAGRAM_URL.match(url)

        if not match:
            flash("Please enter a valid Instagram post or Reel URL.", "error")
            return redirect(url_for("index"))

        post_type = match.group(2)
        shortcode = match.group(3)

        temp_dir = tempfile.mkdtemp(prefix="ipd_")

        try:
            # Photo posts and carousels
            if post_type == "p":
                downloaded = download_instagram_photos(
                    shortcode, temp_dir, mode, url
                )

            # Reels and IGTV videos
            else:
                downloaded = download_instagram_video(
                    url, temp_dir
                )

            if not downloaded:
                raise RuntimeError("No media files were downloaded.")

            if mode == "all" and len(downloaded) > 1:
                archive = os.path.join(
                    temp_dir, "instagram-download.zip"
                )

                with zipfile.ZipFile(
                    archive, "w", zipfile.ZIP_DEFLATED
                ) as zip_file:
                    for path in downloaded:
                        zip_file.write(
                            path, os.path.basename(path)
                        )

                response = send_file(
                    archive,
                    as_attachment=True,
                    download_name="instagram-download.zip"
                )
            else:
                response = send_file(
                    downloaded[0],
                    as_attachment=True,
                    download_name=os.path.basename(downloaded[0])
                )

            response.call_on_close(
                lambda: cleanup(temp_dir)
            )
            return response

        except Exception:
            app.logger.exception("Instagram download failed")
            cleanup(temp_dir)

            flash(
                "Download failed. Instagram may require login, "
                "restrict automated access, or the post may be unavailable. "
                "Please try a public post you own or have permission to download.",
                "error"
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
    return send_file(
        os.path.join(app.root_path, "ads.txt"),
        mimetype="text/plain"
    )
    
@app.route("/sitemap.xml")
def sitemap():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc>https://insta-hd-post-downloader.onrender.com/</loc></url>
<url><loc>https://insta-hd-post-downloader.onrender.com/about</loc></url>
<url><loc>https://insta-hd-post-downloader.onrender.com/contact</loc></url>
<url><loc>https://insta-hd-post-downloader.onrender.com/privacy</loc></url>
<url><loc>https://insta-hd-post-downloader.onrender.com/terms</loc></url>
<url><loc>https://insta-hd-post-downloader.onrender.com/copyright</loc></url>
<url><loc>https://insta-hd-post-downloader.onrender.com/guides</loc></url>
</urlset>"""
    return xml, 200, {"Content-Type": "application/xml; charset=utf-8"}
    if __name__ == "__main__":
    app.run(    
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
