# -*- coding: utf-8 -*-
u"""Статичные шрифты с хинтингом из переменных Montserrat и Cormorant.

Зачем (2026-12-05). Переменные файлы Google Fonts на Windows рисуются мягко,
«плывут»: у Cormorant нет инструкций хинтинга вовсе (таблиц fpgm и cvt нет),
а переменный Montserrat Chrome на Windows сглаживает сильнее обычного. Команда
сравнила на своём мониторе три варианта (как на сайте; те же шрифты статичными с
ttfautohint; системные) и выбрала второй: начертания те же, контур чётче.

Что делает. Из каждого переменного файла в `fonts/variable/` (четыре подмножества
письменности на семейство - те же, что у Google Fonts) режет экземпляр на каждую
нужную жирность, прогоняет ttfautohint и кладёт в `_v2/fonts/<Семейство>-<вес>-<подмножество>.woff2`.
Затем переписывает блок @font-face в `css/tokens.css` между метками
STATIC-FONTS-BEGIN / STATIC-FONTS-END. Диапазоны unicode-range берутся из
словаря SUBSETS ниже - те самые, что стояли у переменных файлов.

Жирности. Стили сайта используют 100-800; Montserrat режется на все восемь,
Cormorant - на 300-700 (шире у него оси нет, браузер возьмёт ближайшую).

Запуск: python _tools/make_static_fonts.py   (нужны fonttools, brotli, ttfautohint-py)
После запуска: python _tools/build_css.py и пересборка страниц - preload в
обвязке (chrome.PRELOAD) ссылается на имена отсюда.
"""
import io
import os
import re
import sys

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
import ttfautohint

TOOLS = os.path.dirname(os.path.abspath(__file__))
SITE = os.environ.get('EARTHLINGS_SITE') or os.path.join(
    os.path.dirname(os.path.dirname(TOOLS)), 'earth-lings-site')
SRC = os.path.join(TOOLS, 'fonts', 'variable')
OUT = os.path.join(SITE, '_v2', 'fonts')
TOKENS = os.path.join(TOOLS, 'css', 'tokens.css')
assert os.path.isdir(SRC), SRC
assert os.path.isdir(OUT), OUT

FAMILIES = {'Montserrat': [100, 200, 300, 400, 500, 600, 700, 800],
            'Cormorant': [300, 400, 500, 600, 700]}
SUBSETS = [
    ('latin', 'U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+2074,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD'),
    ('latin-ext', 'U+0100-02AF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF'),
    ('cyrillic', 'U+0301,U+0400-045F,U+0490-0491,U+04B0-04B1,U+2116'),
    ('cyrillic-ext', 'U+0460-052F,U+1C80-1C88,U+20B4,U+2DE0-2DFF,U+A640-A69F,U+FE2E-FE2F'),
]
BEGIN = u'/* STATIC-FONTS-BEGIN: генерирует _tools/make_static_fonts.py, руками не править */'
END = u'/* STATIC-FONTS-END */'


def make(fam, weight, subset):
    src = TTFont(os.path.join(SRC, '%s-%s.woff2' % (fam, subset)))
    assert 'fvar' in src, '%s-%s: не переменный' % (fam, subset)
    st = instancer.instantiateVariableFont(src, {'wght': weight})
    st.flavor = None
    buf = io.BytesIO()
    st.save(buf)
    opts = dict(in_buffer=buf.getvalue(), hinting_range_max=48,
                increase_x_height=14, windows_compatibility=True)
    try:
        hinted = ttfautohint.ttfautohint(**opts)
    except ttfautohint.TAError:
        # В расширенных подмножествах (latin-ext, cyrillic-ext) нет опорных
        # букв вроде «o», по которым ttfautohint меряет высоты. Режим symbol
        # берёт их по самим знакам подмножества.
        hinted = ttfautohint.ttfautohint(symbol=True, **opts)
    out = TTFont(io.BytesIO(hinted))
    assert 'fpgm' in out and 'fvar' not in out
    out.flavor = 'woff2'
    name = '%s-%d-%s.woff2' % (fam, weight, subset)
    out.save(os.path.join(OUT, name))
    return name


def main():
    css = []
    total = 0
    for fam, weights in FAMILIES.items():
        for w in weights:
            for subset, rng in SUBSETS:
                name = make(fam, w, subset)
                total += os.path.getsize(os.path.join(OUT, name))
                css.append(u"@font-face { font-family:'%s'; font-weight:%d; font-display:swap;\n"
                           u"  src:url('../fonts/%s') format('woff2');\n"
                           u"  unicode-range:%s }" % (fam, w, name, rng))
    t = io.open(TOKENS, encoding='utf-8', newline='').read()
    i, j = t.find(BEGIN), t.find(END)
    assert i >= 0 and j > i, u'в tokens.css нет меток STATIC-FONTS'
    t = t[:i] + BEGIN + u'\n' + u'\n'.join(css) + u'\n' + t[j:]
    io.open(TOKENS, 'w', encoding='utf-8', newline='').write(t)
    print('файлов %d, всего %d КБ; tokens.css переписан' % (len(css), total // 1024))


if __name__ == '__main__':
    sys.exit(main())
