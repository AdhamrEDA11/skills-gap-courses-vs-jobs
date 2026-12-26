#!/usr/bin/env python3
"""Render poster/poster.html from poster/poster.template.html, then poster.png and poster.pdf.

  python pipeline/docs/build_poster.py

The poster carries no figures on purpose. Every number in this project is rebuilt by the daily run, and the poster is a
one-page explanation of what the project is and how it works, so a poster full of counts would go stale between runs and
would read as a wall of text. That makes the template the whole source and this builder only a renderer.

Two sizes are deliberate. The page is 1800 x 1500 CSS px and the PNG is captured at device scale 2, so the image comes
out 3600 x 3000 and stays sharp where it is enlarged or printed. The PDF is written from the same page at the same size
with its text left as vector, so it stays sharp at any zoom.
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
POSTER = ROOT / 'poster'
SCALE = 2

html = (POSTER / 'poster.template.html').read_text(encoding='utf-8')
out = POSTER / 'poster.html'
out.write_text(html, encoding='utf-8')

chrome = 'google-chrome'
base = [chrome, '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars']
subprocess.run(base + [f'--force-device-scale-factor={SCALE}', '--window-size=1800,1500',
                       f'--screenshot={POSTER / "poster.png"}', out.as_uri()], check=True, capture_output=True)
subprocess.run(base + ['--no-pdf-header-footer', f'--print-to-pdf={POSTER / "poster.pdf"}', out.as_uri()],
               check=True, capture_output=True)
print(f'poster built: poster.html, poster.png at {1800 * SCALE}x{1500 * SCALE} and poster.pdf')
