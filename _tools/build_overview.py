# -*- coding: utf-8 -*-
"""Сборка меморандума о проекте: /overview/<lang>.html.

Меморандум не входит в корпус и ничего не устанавливает (решение 2026-12-05:
он заменил обзорную справку Артура от 21.10.2026 по тем же адресам). Поэтому
у страницы нет номера документа, её нет в меню, в подвале, в библиотеке и в
sitemap, и она закрыта от индексации дважды: meta robots здесь и
`Disallow: /overview/` в robots.txt. Довод Артура от 22.10.2026 в силе:
на витрине пересказ конкурировал бы с корпусом за авторитет.

Мастер - `earthlings-documents/_overview/<lang>.md`. HTML руками не править:
следующая сборка его перезапишет.

Использование:
  python build_overview.py            все языки, у которых есть мастер
  python build_overview.py ru en      только эти
  python build_overview.py --check    собрать в память и сравнить с файлами на
                                      диске; выход 1, если HTML отстал от мастера
"""
import io, os, sys, html, argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_site_docs as b
import md2doc
import chrome

b.THEME = 'v2'

SRC = os.path.join(b.REPO, '_overview')
OUT = os.path.join(b.SITE, '_v2', 'overview')

DESC = {
    'ru': u'Earthlings: концепция, правовая позиция, устройство и фактическое '
          u'состояние проекта. Меморандум команды, не входит в корпус.',
    'en': u'Earthlings: concept, legal position, design and actual state of the '
          u'project. A memorandum by the team, not part of the corpus.',
}


def langs_available():
    return sorted(os.path.splitext(f)[0] for f in os.listdir(SRC)
                  if f.endswith('.md') and os.path.splitext(f)[0] in DESC)


def page_url(lang):
    return '/overview/%s.html' % lang


def head(lang, title, have):
    esc = lambda x: html.escape(x or '', quote=True)  # noqa: E731
    url = b.ORIGIN + page_url(lang)
    alts = ''.join('<link rel="alternate" hreflang="%s" href="%s%s">\n'
                   % (l, b.ORIGIN, page_url(l)) for l in have)
    assets = chrome.font_preloads(lang) + [
        '<link rel="stylesheet" href="/css/tokens.css">',
        '<link rel="stylesheet" href="/css/chrome.css">',
        '<link rel="stylesheet" href="/css/doc.css">',
        '<script defer src="/js/chrome.js"></script>',
    ] + chrome.script_css(lang)
    return '\n'.join([
        '<!DOCTYPE html>',
        '<html lang="%s"%s>' % (lang, ' dir="rtl"' if lang in chrome.RTL else ''),
        '<head>',
        '<meta charset="UTF-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<title>%s</title>' % esc(title),
        '<meta name="description" content="%s">' % esc(DESC[lang]),
        b.HEAD_ICONS,
    ] + assets + [
        # Закрыта от поисковиков намеренно: страницу дают читателю ссылкой.
        '<meta name="robots" content="noindex, nofollow">',
        '<meta property="og:type" content="article">',
        '<meta property="og:url" content="%s">' % url,
        '<meta property="og:title" content="%s">' % esc(title),
        '<meta property="og:description" content="%s">' % esc(DESC[lang]),
        '<meta property="og:image" content="%s%s">' % (b.ORIGIN, chrome.og_image(lang)),
        '<meta property="og:site_name" content="Earthlings">',
        '<meta property="og:locale" content="%s">' % b.OG_LOCALE[lang],
        '<link rel="canonical" href="%s">' % url,
        alts.rstrip(),
        '</head>',
    ])


def build(lang, have):
    path = os.path.join(SRC, lang + '.md')
    md = io.open(path, encoding='utf-8').read()
    assert md.strip(), u'пустой мастер: %s' % path
    doc = md2doc.parse(md)
    assert doc['title'], u'нет H1: %s' % path
    assert doc['parts'] and doc['parts'][0]['articles'], u'нет разделов ##: %s' % path

    # Строка курсивом сразу под H1 - подзаголовок, как у документов корпуса.
    subtitle = ''
    lead = doc['lead']
    if lead and lead[0][0] == 'p' and len(lead[0][1]) == 1:
        s = lead[0][1][0].strip()
        if s.startswith('*') and s.endswith('*') and not s.startswith('**'):
            subtitle = md2doc.inline(s[1:-1])
            doc['lead'] = lead[1:]

    top = '<header class="doc-head col"><h1 class="doc-title">%s</h1>' % html.escape(doc['title'])
    if subtitle:
        top += '<p class="doc-subtitle">%s</p>' % subtitle
    top += '<div class="rule-double"></div></header>'
    toc = ('<nav class="toc col" aria-label="%s"><h2 class="toc-title">%s</h2>%s</nav>'
           % (b.ui(lang, 'toc'), b.ui(lang, 'toc'), md2doc.render_toc(doc)))
    body = md2doc.render_body(doc)

    href = lambda n: b.doc_href(n, lang)          # noqa: E731
    have_doc = lambda n: b.has_doc(n, lang)       # noqa: E731

    def lang_url(code):
        # Меморандума на этом языке нет - ведём в библиотеку языка, как
        # переключатель документа корпуса.
        return page_url(code) if code in have else '/documents/%s/index.html' % code

    title = u'%s | Earthlings' % doc['title']
    return '\n'.join([
        head(lang, title, have),
        '<body>',
        chrome.header_html(lang, doc_href=href, lang_url=lang_url,
                           home_url='/%s/' % lang, has_doc=have_doc),
        '<main class="%s" id="main">' % b.ROOT,
        '<div class="sheet">',
        top, toc, body,
        '</div>',
        '</main>',
        chrome.footer_html(lang, doc_href=href, has_doc=have_doc),
        b.UMAMI,
        '</body>',
        '</html>',
        '',
    ])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('langs', nargs='*')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    have = langs_available()
    assert have, u'нет ни одного мастера в %s' % SRC
    todo = a.langs or have
    for l in todo:
        assert l in have, u'нет мастера %s/%s.md' % (SRC, l)
    stale = []
    for l in todo:
        page = build(l, have)
        out = os.path.join(OUT, l + '.html')
        if a.check:
            cur = io.open(out, encoding='utf-8').read() if os.path.isfile(out) else ''
            if cur != page:
                stale.append(out)
            continue
        os.makedirs(OUT, exist_ok=True)
        with io.open(out, 'w', encoding='utf-8', newline='\n') as f:
            f.write(page)
        print(u'записан %s (%d байт)' % (out, len(page.encode('utf-8'))))
    if stale:
        print(u'HTML отстал от мастера:\n  ' + '\n  '.join(stale))
        sys.exit(1)


if __name__ == '__main__':
    main()
