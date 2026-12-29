"""Fit the supplied restaurant and football archives to a landscape viewport."""

import argparse
import base64
import gzip
import json
import re
from pathlib import Path
from urllib.parse import urlsplit


ARCHIVE = re.compile(r'(<script id="archive-data"[^>]*>)(.*?)(</script>)', re.DOTALL)
ARCHIVE_ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!#$%&()*+-;:=>?@^_,{|}~'
STANDARD_ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!#$%&()*+-;<=>?@^_`{|}~'
PAYLOAD_ALPHABET = str.maketrans(ARCHIVE_ALPHABET, STANDARD_ALPHABET)

RESTAURANT_SCALE = (
    'const scale=Math.min(width/this.width,height/this.height);\n'
    '  if(!Number.isFinite(scale)||scale<=0)return;\n'
    '  this.windowWidth=width;this.windowHeight=height;\n'
    '  this.canvasWidth=Math.floor(this.width*scale);\n'
    '  this.canvasHeight=Math.floor(this.height*scale);'
)
RESTAURANT_FILL = (
    'if(width<1||height<1)return;\n'
    '  this.windowWidth=width;this.windowHeight=height;\n'
    '  this.canvasWidth=width;\n'
    '  this.canvasHeight=height;'
)
FOOTBALL_SCALE = (
    't.setUserScale(Math.min(i/a.Constants.CALCULATED_WIDTH,s/a.Constants.CALCULATED_HEIGHT),'
    'Math.min(i/a.Constants.CALCULATED_WIDTH,s/a.Constants.CALCULATED_HEIGHT))'
)
# Phaser truncates the scaled dimensions. Compensate for division round-off.
FOOTBALL_FILL = 't.setUserScale((i+0.001)/a.Constants.CALCULATED_WIDTH,(s+0.001)/a.Constants.CALCULATED_HEIGHT)'


def open_archive(source):
    match = ARCHIVE.search(source)
    if match is None:
        raise ValueError('Missing HTML archive')
    package = json.loads(match[2])
    if package.get('format') == 'gzip-b64':
        package = json.loads(gzip.decompress(base64.b64decode(package['data'])))
    return match, package


def change_scale(package, filename, original, replacement):
    asset = next(asset for asset in package['assets'] if urlsplit(asset['url']).path.endswith('/' + filename))
    key = asset['payload']
    encoded = package['payloads'][key]
    if encoded.startswith('/'):
        payload = base64.b64decode(encoded[1:])
    else:
        payload = base64.b85decode(encoded.translate(PAYLOAD_ALPHABET))
    script = payload.decode('utf-8').replace('\r\n', '\n')
    if replacement in script:
        return
    if script.count(original) != 1:
        raise ValueError(f'Cannot locate the scale calculation in {filename}')
    script = script.replace(original, replacement, 1)
    package['payloads'][key] = '/' + base64.b64encode(script.encode('utf-8')).decode('ascii')


def prepare(source, destination, host=None, lifecycle=None):
    text = source.read_text(encoding='utf-8-sig')
    match, package = open_archive(text)
    if source.stem == 'resturan':
        change_scale(package, 'app.min.js', RESTAURANT_SCALE, RESTAURANT_FILL)
        surface = 'body'
    elif source.stem == 'football':
        change_scale(package, 'football_legends.min.js', FOOTBALL_SCALE, FOOTBALL_FILL)
        surface = '#content'
    else:
        raise ValueError(f'Unsupported archive: {source.name}')

    document = package['html']
    if 'id="kodak-landscape-fill"' not in document:
        style = f'<style id="kodak-landscape-fill">@media(orientation:landscape){{{surface}{{inset:0;margin:0}}}}</style>'
        document = document.replace('</head>', style + '\n</head>', 1)
    if 'window.KodakArchiveLifecycle' not in document:
        if host is None or lifecycle is None:
            raise ValueError('New archives require the app host and lifecycle scripts')
        document = re.sub(r'<base\b[^>]*>', '', document, count=1, flags=re.IGNORECASE)
        document = document.replace('<head>', f'<head><script>\n{host}\n{lifecycle}\n</script>', 1)
    package['html'] = document
    payload = json.dumps(package, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    destination.write_text(text[:match.start(2)] + payload + text[match.end(2):], encoding='utf-8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--host', type=Path)
    parser.add_argument('--lifecycle', type=Path)
    args = parser.parse_args()
    prepare(
        args.source,
        args.destination,
        args.host.read_text(encoding='utf-8') if args.host else None,
        args.lifecycle.read_text(encoding='utf-8') if args.lifecycle else None,
    )
