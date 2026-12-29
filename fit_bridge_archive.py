"""Expand the bridge game's artwork and keep pointer coordinates aligned."""

import base64
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

from prepare_landscape import PAYLOAD_ALPHABET, open_archive


def fit_bridge(path):
    text = path.read_text(encoding='utf-8-sig')
    match, package = open_archive(text)
    asset = next(item for item in package['assets'] if urlsplit(item['url']).path.endswith('c2runtime.js'))
    index = asset['payload']
    payload = package['payloads'][index]
    data = base64.b64decode(payload[1:]) if payload.startswith('/') else base64.b85decode(payload.translate(PAYLOAD_ALPHABET))
    script = data.decode('utf-8')
    initial_mode = 'this.fullscreen_mode = pm[12] === 4 ? 3 : pm[12];'
    if initial_mode not in script:
        return

    script = script.replace(initial_mode, 'this.fullscreen_mode = pm[12];', 1)
    script = script.replace('var offx = 0, offy = 0;', 'var viewportW = w, viewportH = h; var offx = 0, offy = 0;', 1)
    script = script.replace('jQuery(this.canvasdiv).css({"width": Math.round(w) + "px",', '''this.canvasdiv.kodakScaleX = viewportW / this.cssWidth;
			this.canvasdiv.kodakScaleY = viewportH / this.cssHeight;
			this.canvasdiv.style.transformOrigin = "0 0";
			this.canvasdiv.style.transform = "scale(" + this.canvasdiv.kodakScaleX + "," + this.canvasdiv.kodakScaleY + ")";
			offx = offy = 0;
			jQuery(this.canvasdiv).css({"width": Math.round(w) + "px",''', 1)
    for axis, edge in (('X', 'left'), ('Y', 'top')):
        script = re.sub(rf'\b(info|t)\.page{axis} - offset\.{edge}', lambda point: f'({point[0]}) / (this.runtime.canvasdiv?.kodakScale{axis} || 1)', script)

    package['payloads'][index] = '/' + base64.b64encode(script.encode('utf-8')).decode('ascii')
    package['html'] = package['html'].replace(
        '</head>',
        '<style>#c2canvasdiv { position: fixed !important; top: 0 !important; '
        'left: 0 !important; margin: 0 !important; }</style>\n</head>',
        1,
    )
    archived = json.dumps(package, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    path.write_text(text[:match.start(2)] + archived + text[match.end(2):], encoding='utf-8', newline='\n')


if __name__ == '__main__':
    fit_bridge(Path(sys.argv[1]))
