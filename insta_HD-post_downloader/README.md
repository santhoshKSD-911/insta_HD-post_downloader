# Insta Post Downloader HD – AdSense preparation starter

## Run locally
1. Install Python 3.10 or newer.
2. Run `pip install -r requirements.txt`.
3. Run `python app.py`.
4. Open `http://127.0.0.1:5000`.

## Deploy on Render
- Create a new Web Service and connect this repository.
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app --bind 0.0.0.0:$PORT`

## Before publishing
- Replace `YOUR-CONTACT-EMAIL@example.com` on the Contact page.
- Review and customize Privacy Policy, Terms, and Copyright page to match your real business, hosting, analytics, cookies, and advertising practices.
- Set a strong `SECRET_KEY` environment variable.
- Add your own domain if available and enable HTTPS.
- Add original, genuinely useful content and ensure all pages work.
- The AdSense script placeholder is in `templates/base.html`. After Google approves your site/account and provides the official code, insert it there. Do not paste fake publisher IDs or click your own ads.
- Keep ad placements clearly separate from download controls. Do not encourage clicks or use misleading buttons.

## Important limitations
The downloader uses yt-dlp as a best-effort public URL fetcher. Instagram may block, rate-limit, or change access at any time; not every public link will work. This project does not use login cookies, access private accounts, solve CAPTCHAs, or bypass access restrictions. Only download media you own or have permission to use. Respect copyright and Instagram/Meta terms.

## AdSense note
This starter improves site structure but does not guarantee AdSense approval. Google independently reviews the live website, content quality, policy compliance, and account eligibility. A thin tool-only site may be rejected; publish substantial original help content and make the site genuinely useful before applying.


## Carousel update
- If the submitted Instagram URL contains `img_index=4`, selected-item mode attempts to download carousel item 4 (one-based index).
- Choose “Download all accessible carousel items (ZIP)” to request all entries exposed by yt-dlp.
- Carousel extraction depends on Instagram's current public-page access and yt-dlp support. Some posts may return only one item or fail; no access restrictions are bypassed.

## Animated cinematic background
The site uses CSS-only animated purple/pink ambient light, drifting particles, floating blurred light orbs, and subtle light streaks. It respects the visitor's reduced-motion accessibility preference and requires no external image or animation library.
