"""Render the animated profile card from GitHub's public contribution calendar."""

import argparse
from datetime import date
from html.parser import HTMLParser
from math import hypot
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen


WIDTH, HEIGHT = 864, 248
GRID_X, GRID_Y = 31, 117
ROW_STEP, TILE = 12.5, 9.5
DURATION, WALK_PART = 20, 0.87
MONTHS = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()

THEMES = {
    'light': {
        'bg': '#f5f4e7', 'border': '#dce0ca', 'ink': '#20392a', 'muted': '#4c664f',
        'panel': '#fffef5', 'grass': '#d9e8bc', 'leaf': '#588046', 'flower': '#9b6035',
        'tiles': ('#ebeedf', '#b9d591', '#86b568', '#568a43', '#325c37'),
    },
    'dark': {
        'bg': '#172820', 'border': '#3b5040', 'ink': '#f5f0d7', 'muted': '#b3c5a6',
        'panel': '#1e3126', 'grass': '#344b34', 'leaf': '#97bc78', 'flower': '#f0b76c',
        'tiles': ('#293e31', '#416748', '#608e55', '#85b36b', '#b6d990'),
    },
}

CAPYBARA = (
    '.............oo......',
    '............oaa.o....',
    '..........ooaaaaooo..',
    '..ooooooooaabaaaabao.',
    '.oaaabbbbaaaaaaabbooo',
    'oaaabbbbbbaaaaabccaco',
    'oaaabbbbbbaaaabbcccco',
    'oaaabbbbaabbbaabbcbo.',
    '.oaabbaabbaaaabooo...',
    '..oooooooaooooo......',
    '...oao...oao.oo......',
    '...ooo...ooo.........',
)
FUR = {'o': '#422a20', 'a': '#c68b51', 'b': '#dfaa69', 'c': '#a96d44'}


class PublicCalendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attributes):
        if tag != 'td':
            return
        fields = dict(attributes)
        if 'data-date' in fields and 'data-level' in fields:
            day = date.fromisoformat(fields['data-date'])
            self.days[day] = int(fields['data-level'])


def load_calendar(profile, html_path):
    if html_path:
        markup = html_path.read_text(encoding='utf-8-sig')
    else:
        url = f'https://github.com/users/{quote(profile, safe="")}/contributions'
        request = Request(url, headers={'User-Agent': 'GitHub profile contribution trail'})
        with urlopen(request, timeout=30) as response:
            markup = response.read().decode('utf-8')

    calendar = PublicCalendar()
    calendar.feed(markup)
    days = sorted(calendar.days.items())
    if not 360 <= len(days) <= 370:
        raise ValueError(f'Expected a year of calendar cells, received {len(days)}')
    if (days[-1][0] - days[0][0]).days != len(days) - 1:
        raise ValueError('The public calendar is missing dates')
    if any(level not in range(5) for _, level in days):
        raise ValueError('The public calendar contains an unknown activity level')
    return days


def rect(x, y, width, height, fill, radius=0):
    corners = f' rx="{radius}"' if radius else ''
    return (f'<rect x="{x:g}" y="{y:g}" width="{width:g}" height="{height:g}"'
            f'{corners} fill="{fill}"/>')


def sprite():
    pixels = []
    for row, line in enumerate(CAPYBARA):
        for col, color in enumerate(line):
            if color in FUR:
                pixels.append(rect(col, row, 1, 1, FUR[color]))
    pixels.append(rect(16, 3, 1, 1, FUR['o']))  # eye
    pixels.append(rect(20, 5, 1, 1, FUR['o']))  # nose
    return ''.join(pixels)


def label(x, y, size, color, value, *, weight=400, spacing=0):
    return (f'<text x="{x:g}" y="{y:g}" font-size="{size}" font-weight="{weight}"'
            f' letter-spacing="{spacing:g}" fill="{color}">{value}</text>')


def render(days, theme):
    ink, muted = theme['ink'], theme['muted']
    first_day, last_day = days[0][0], days[-1][0]
    offset = first_day.isoweekday() % 7
    last_week = ((last_day - first_day).days + offset) // 7
    column_step = (WIDTH - 2 * GRID_X - TILE) / last_week
    tiles, month_labels, snacks = [], [], []
    last_label = -4

    for index, (day, level) in enumerate(days):
        column, row = divmod(index + offset, 7)
        x, y = round(GRID_X + column * column_step, 2), GRID_Y + row * ROW_STEP
        tiles.append(rect(x, y, TILE, TILE, theme['tiles'][level], 2))
        if (index == 0 or day.day == 1) and column - last_label >= 3:
            month_labels.append(label(x, 108, 10, muted, MONTHS[day.month - 1]))
            last_label = column
        if level:
            snacks.append((x + TILE / 2, y + TILE / 2))

    count = len(snacks)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="title description">',
        '<title id="title">Contribution Trail</title>',
        f'<desc id="description">A pixel capybara collects {count} active days '
        f'from {first_day.isoformat()} through {last_day.isoformat()}.</desc>',
        '<style>.copy{font-family:system-ui,-apple-system,Segoe UI,sans-serif}'
        '@media(prefers-reduced-motion:reduce){.walk{display:none}}</style>',
        f'<defs><g id="capybara" shape-rendering="crispEdges">{sprite()}</g></defs>',
        f'<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="17" '
        f'fill="{theme["bg"]}" stroke="{theme["border"]}"/>',
        rect(16, 87, WIDTH - 32, 145, theme['panel'], 12),
        '<g class="copy">',
        label(31, 47, 29, ink, 'Contribution Trail', weight=750, spacing=-0.65),
        label(32, 69, 13, muted, 'A capybara foraging through my GitHub activity.'),
        label(672, 46, 27, ink, str(count), weight=720),
        label(673, 65, 10, muted, 'ACTIVE DAYS', weight=650, spacing=1),
        *month_labels,
        label(31, 219, 10, muted, 'PAST YEAR', weight=650, spacing=1.1),
        label(717, 219, 10, muted, 'Less'),
        label(808, 219, 10, muted, 'More'),
        '</g>',
        rect(757, 70, 77, 5, theme['grass'], 2),
        rect(771, 75, 43, 3, theme['grass'], 1.5),
        f'<path d="M760 71v-8m0 4h-4m4-2h3M829 71V59m0 8h4m-4-3h-4" '
        f'stroke="{theme["leaf"]}" stroke-width="2" fill="none"/>',
        rect(827, 56, 4, 4, theme['flower'], 1),
        '<use href="#capybara" transform="translate(764 33) scale(3)"/>',
        *tiles,
        *(rect(744 + index * 12, 211, 8, 8, color, 1.7)
          for index, color in enumerate(theme['tiles'])),
    ]

    if snacks:
        route = [(GRID_X, 160), *snacks, (WIDTH - GRID_X + 3, 160)]
        distances = [0.0]
        for start, end in zip(route, route[1:]):
            distances.append(distances[-1] + hypot(end[0] - start[0], end[1] - start[1]))
        lines.append('<g class="walk" aria-hidden="true">')
        for (x, y), distance in zip(snacks, distances[1:]):
            eaten_at = distance / distances[-1] * WALK_PART
            lines.extend([
                '<g opacity="0">',
                rect(x - TILE / 2, y - TILE / 2, TILE, TILE, theme['tiles'][0], 2),
                rect(x - 1.5, y - 1.5, 3, 3, theme['flower'], 1),
                f'<animate attributeName="opacity" values="0;1;1" calcMode="discrete" '
                f'keyTimes="0;{eaten_at:.6f};1" dur="{DURATION}s" repeatCount="indefinite"/>',
                '</g>',
            ])

        path = 'M ' + ' L '.join(f'{x:g} {y:g}' for x, y in route)
        lines.extend([
            '<g>',
            f'<animateMotion path="{path}" calcMode="linear" keyPoints="0;1;1" '
            f'keyTimes="0;{WALK_PART};1" dur="{DURATION}s" repeatCount="indefinite"/>',
            '<g>',
            '<animateTransform attributeName="transform" type="translate" values="0 0;0 -1;0 0" '
            'calcMode="discrete" dur="0.4s" repeatCount="indefinite"/>',
            '<use href="#capybara" transform="translate(-25.5 -8) scale(1.25)"/>',
            '</g>',
            '</g>',
            '</g>',
        ])
    lines.append('</svg>')
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile', help='GitHub username')
    parser.add_argument('--html', type=Path, help='Use a saved public calendar HTML response')
    args = parser.parse_args()
    days = load_calendar(args.profile, args.html)
    assets = Path(__file__).resolve().parents[1] / 'assets'
    assets.mkdir(exist_ok=True)
    for name, theme in THEMES.items():
        (assets / f'capybara-{name}.svg').write_text(render(days, theme), encoding='utf-8', newline='\n')
    print(f'Rendered {len(days)} calendar days ({sum(level > 0 for _, level in days)} active).')


if __name__ == '__main__':
    main()
