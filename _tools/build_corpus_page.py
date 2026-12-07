# -*- coding: utf-8 -*-
"""Оболочка страницы отчёта о приёмке корпуса: /corpus/index.html.

Страница появилась 2026-11-09 одиночным HTML со своими стилями (сборщик
Продвижение/Прибор/сборка_страницы_корпуса_2026-11-09.py переносил текст с
scortescu.eu/method/). Шапки, подвала, иконки, описания и счётчика у неё не
было, цвета стояли литералами - preflight_launch.py ронял на ней 7 проверок
из 23. 2026-12-07 на неё повела ссылка из библиотеки документов, и страница
получила общую оболочку сайта.

🚨 ЧТО ЗДЕСЬ МАСТЕР. Текст отчёта (таблица 261 числовой ячейки и находки)
живёт в самой странице, между метками corpus-body-start/end: его сверяет
Продвижение/Известность/проверка_страницы_метода.py, второго источника тех же
чисел быть не должно. Этот сборщик меняет только оболочку вокруг меток.
Текст правится в HTML между метками, оболочка - здесь.

🚨 ЗАКРЫТА ОТ ПОИСКА решением 2026-11-09 (noindex, nofollow) и в sitemap не
входит. Это решение сборщик сохраняет; открывать страницу - отдельное решение.

Использование:
  python build_corpus_page.py           пересобрать оболочку
  python build_corpus_page.py --check   выход 1, если файл отстал от сборщика
"""
import io, os, re, sys, html, argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_site_docs as b
import chrome

b.THEME = 'v2'

OUT = os.path.join(b.SITE, '_v2', 'corpus', 'index.html')
URL = b.ORIGIN + '/corpus/'
LANG = 'en'
TITLE = u'The corpus and its acceptance | Earthlings'
DESC = (u'Acceptance report for the translations of the Earthlings corpus: '
        u'28 documents in nine languages, word counts by language and every '
        u'divergence the acceptance found.')
START, END = '<!--corpus-body-start-->', '<!--corpus-body-end-->'


def first_wrap(main):
    u"""Однократный перевод прежней одиночной страницы в разметку темы.

    Слова и числа не трогаются: меняются только тег заголовка и два класса.
    Каждая замена обязана найтись ровно столько раз, сколько ожидается.
    """
    def one(s, old, new, n=1):
        assert s.count(old) == n, (u'ожидалось %d вхождений %r, найдено %d'
                                   % (n, old, s.count(old)))
        return s.replace(old, new)
    h1 = '<h1>The corpus and its acceptance</h1>'
    main = one(main, h1, '<header class="doc-head col"><h1 class="doc-title">'
               'The corpus and its acceptance</h1>'
               '<div class="rule-double"></div></header>')
    main = one(main, '<div class="scroll">', '<div class="tbl-wrap">')
    main = one(main, '<td class="doc">', '<td class="doc-name">',
               main.count('<td class="doc">'))
    return main


def body_of(page):
    if START in page:
        assert page.count(START) == 1 and page.count(END) == 1, u'метки сбиты'
        return page.split(START, 1)[1].split(END, 1)[0].strip('\n')
    m = re.search(r'(?s)<main>(.*)</main>', page)
    assert m, u'не найден <main> прежней страницы: %s' % OUT
    return first_wrap(m.group(1).strip('\n'))


def head():
    esc = lambda x: html.escape(x, quote=True)          # noqa: E731
    assets = chrome.font_preloads(LANG) + [
        '<link rel="stylesheet" href="/css/tokens.css">',
        '<link rel="stylesheet" href="/css/chrome.css">',
        '<link rel="stylesheet" href="/css/doc.css">',
        '<script defer src="/js/chrome.js"></script>',
    ] + chrome.script_css(LANG)
    return '\n'.join([
        '<!DOCTYPE html>',
        '<html lang="%s">' % LANG,
        '<head>',
        '<meta charset="UTF-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<title>%s</title>' % esc(TITLE),
        '<meta name="description" content="%s">' % esc(DESC),
        b.HEAD_ICONS,
    ] + assets + [
        '<meta name="robots" content="noindex, nofollow">',
        '<meta property="og:type" content="article">',
        '<meta property="og:url" content="%s">' % URL,
        '<meta property="og:title" content="%s">' % esc(TITLE),
        '<meta property="og:description" content="%s">' % esc(DESC),
        '<meta property="og:image" content="%s%s">' % (b.ORIGIN, chrome.og_image(LANG)),
        '<meta property="og:site_name" content="Earthlings">',
        '<meta property="og:locale" content="%s">' % b.OG_LOCALE[LANG],
        '<meta name="twitter:card" content="summary_large_image">',
        '<meta name="twitter:title" content="%s">' % esc(TITLE),
        '<meta name="twitter:description" content="%s">' % esc(DESC),
        '<meta name="twitter:image" content="%s%s">' % (b.ORIGIN, chrome.og_image(LANG)),
        '<link rel="canonical" href="%s">' % URL,
        '</head>',
    ])


def build(page):
    body = body_of(page)
    assert len(body) > 20000, u'пустой ввод: тело отчёта %d знаков' % len(body)
    assert body.count('<td class="n">') > 200, u'таблица потеряна'
    href = lambda n: b.doc_href(n, LANG)                # noqa: E731
    have_doc = lambda n: b.has_doc(n, LANG)             # noqa: E731
    # Отчёт только на английском: переключатель ведёт в библиотеку языка.
    lang_url = lambda c: '/documents/%s/index.html' % c  # noqa: E731
    return '\n'.join([
        head(),
        '<body>',
        chrome.header_html(LANG, doc_href=href, lang_url=lang_url,
                           home_url='/%s/' % LANG, has_doc=have_doc),
        '<main class="%s" id="main">' % b.ROOT,
        '<div class="sheet">',
        START, body, END,
        '</div>',
        '</main>',
        chrome.footer_html(LANG, doc_href=href, has_doc=have_doc),
        b.UMAMI,
        '</body>',
        '</html>',
        '',
    ])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    cur = io.open(OUT, encoding='utf-8').read()
    page = build(cur)
    if a.check:
        if cur != page:
            print(u'отстал от сборщика: %s' % OUT)
            sys.exit(1)
        return
    with io.open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        f.write(page)
    print(u'записан %s (%d байт)' % (OUT, len(page.encode('utf-8'))))


if __name__ == '__main__':
    main()
