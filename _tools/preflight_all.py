# -*- coding: utf-8 -*-
u"""Одна команда приёмки: прогоняет все проверки корпуса и сайта.

Зачем. Проверок семь, живут они в двух репозиториях, вызываются руками и
поодиночке. Из-за этого одна из них - `verify_md_html.py` - молча не работала
десять дней: она падала на импорте, а вызывать её было неоткуда, и заметить
поломку нечем. Проверка, которую надо вспомнить, чтобы запустить, рано или
поздно не запускается.

Здесь они собраны в одну таблицу «проверка - результат». Запуск:

    python _tools/preflight_all.py            все проверки
    python _tools/preflight_all.py --fast     без аудита девяти языков
    python _tools/preflight_all.py --live     континуитет спрашивать у сайта

Про `--live`. Проверка «континуитет: адреса боевого sitemap» умеет два
способа ответить: быстрый - по дереву файлов и снимку nginx, и точный -
запросом к боевому сайту. По умолчанию быстрый, потому что предполёт гоняют
помногу и не всегда при сети. Перед тем как сказать «выкачено и работает»,
гонять с `--live`: после подмены дерево отвечает не на тот вопрос.

Код возврата 0, если провалов нет. Ненулевой - число проваленных проверок.

Правило одно и оно жёсткое: **проверка, которая не смогла запуститься,
считается ПРОВАЛЕННОЙ, а не пропущенной.** Ровно на этом различении и был
потерян десяток дней.
"""
import io
import json
import os
import re
import subprocess
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(TOOLS)
SITE = os.environ.get('EARTHLINGS_SITE') or os.path.join(
    os.path.dirname(REPO), 'earth-lings-site')

LANGS = ['ar', 'de', 'en', 'es', 'fr', 'hi', 'ka', 'ru', 'zh']


class Row(object):
    def __init__(self, name, ok, note):
        self.name, self.ok, self.note = name, ok, note


def run(args, cwd=None):
    u"""Запускает проверку и возвращает (код, вывод). Не упавший процесс с
    ненулевым кодом - это провал проверки; не запустившийся - тоже."""
    env = dict(os.environ)
    env['PYTHONIOENCODING'] = 'utf-8'
    env['PYTHONUTF8'] = '1'
    try:
        p = subprocess.run([sys.executable] + args, cwd=cwd or REPO,
                           capture_output=True, env=env, timeout=1800)
    except Exception as e:                       # noqa: BLE001
        return 99, u'не запустилась: %s' % e
    out = (p.stdout or b'').decode('utf-8', 'replace')
    err = (p.stderr or b'').decode('utf-8', 'replace')
    return p.returncode, (out + err)


def tail(text, n=1):
    lines = [x for x in text.split('\n') if x.strip()]
    return ' | '.join(lines[-n:])[:110] if lines else u'(пусто)'


def check_verify():
    code, out = run([os.path.join('_tools', 'verify_md_html.py'), 'all', 'all'])
    m = re.search(r'итого: (\d+) из (\d+)', out)
    if code == 99 or not m:
        return Row(u'мастер против страницы', False, tail(out))
    bad, total = int(m.group(1)), int(m.group(2))
    return Row(u'мастер против страницы', code == 0 and bad == 0,
               u'проверено %d, расхождений %d' % (total, bad))


def check_home():
    u"""Главные и Обращение против мастеров: страница устарела, если
    пересборка её меняет.

    Отдельной проверкой, потому что «мастер против страницы» смотрит только
    на 225 страниц корпуса. Девять главных, девять Обращений и корень в неё
    не входили, и их устаревание не ловилось ничем - это уже стоило дефекта
    2026-09-06: девятнадцать страниц были собраны прежней версией
    генератора, с порванным <meta description> и текстом полос, отставшим на
    две редакции.
    """
    name = u'главные и Обращение против мастеров'
    code, out = run([os.path.join('_tools', 'build_home_v2.py'), '--check'])
    m = re.search(r'проверено (\d+), отстало (\d+)', out)
    if code == 99 or not m:
        return Row(name, False, tail(out))
    total, bad = int(m.group(1)), int(m.group(2))
    return Row(name, code == 0 and bad == 0,
               u'проверено %d, отстало %d' % (total, bad))


def check_quotes():
    u"""Цитаты Декларации в документах 02 и 04 - против эталона в репозитории.

    Эталон `_tools/quotes-baseline.json` снят 2026-09-06, после того как две
    немецкие цитаты статьи 9 были приведены к дословности. Когда цитата
    меняется законно, вместе с самой Декларацией, эталон пересоздаётся
    `--save` В ТОМ ЖЕ КОММИТЕ, что и правка: иначе зелёная приёмка получается
    молча, без единого слова о том, что именно изменилось.
    """
    name = u'цитаты Декларации против эталона'
    code, out = run([os.path.join('_tools', 'check_quotes.py')])
    m = re.search(r'пропало цитат (\d+)', out)
    if code == 99 or not m:
        return Row(name, False, tail(out))
    lost = int(m.group(1))
    total = re.search(r'итого: (\d+)', out)
    return Row(name, code == 0 and lost == 0,
               u'цитат %s, пропало %d'
               % (total.group(1) if total else u'?', lost))


def check_kyc_drift():
    u"""Копии документов внутри KYC против мастеров корпуса.

    Добавлено в приёмку 2026-09-26. Прежде проверка существовала, но её никто
    не звал: старое ТЗ и отчёты утверждали, что `preflight_all` её включает, а
    в коде не было ни одного упоминания. Она и молчала неделями, пока копии
    документов 01 и 29 отставали.

    Копии в KYC синхронизируются ВРУЧНУЮ, поэтому правка корпуса красит эту
    строку до тех пор, пока копию не обновят. Это не помеха, а сигнал: KYC -
    работающая система с оплатой, и устаревший правовой текст на странице
    регистрации виден людям.

    Стоит две секунды при пятидесяти у всей приёмки.
    """
    name = u'копии документов в KYC против мастеров'
    code, out = run([os.path.join('_tools', 'kyc_drift.py')])
    m = re.search(r'разошлось: (\d+) из (\d+)', out)
    if m is None:
        return Row(name, False, tail(out))
    bad, total = int(m.group(1)), int(m.group(2))
    return Row(name, code == 0 and bad == 0,
               u'пар %d, разошлось %d' % (total, bad))


def check_nav():
    code, out = run([os.path.join('_tools', 'check_nav_sync.py')])
    return Row(u'меню: constants.js против chrome.py', code == 0, tail(out))


def check_audit(fast):
    if fast:
        return Row(u'машинная вычитка девяти языков', True, u'пропущено по --fast')
    code, out = run([os.path.join('_tools', 'audit_lang.py'), '--all'])
    if code == 99:
        return Row(u'машинная вычитка девяти языков', False, tail(out))
    # Отчёты пишутся в файлы; смотрим на жёсткие замки в каждом.
    hard = []
    for lang in LANGS:
        p = os.path.join(TOOLS, 'audit-report-%s.txt' % lang)
        if not os.path.isfile(p):
            hard.append(u'%s: отчёта нет' % lang)
            continue
        s = io.open(p, encoding='utf-8').read()
        n = len(re.findall(r'^  ДЕФЕКТ ', s, re.M))
        if n:
            hard.append(u'%s: %d' % (lang, n))
    return Row(u'машинная вычитка девяти языков', not hard,
               u'жёстких замков сработало: %s'
               % (', '.join(hard) if hard else u'ни одного'))


# Документы, у которых расхождение разметки с русским законно и временно.
# 2026-09-23: документ 02 сокращён вдвое на русском и английском - двух
# аутентичных текстах по статье 11 Декларации; семь остальных языков держат
# прежнюю редакцию до своего захода перевода, и там у него вдвое больше строк.
# Исключение названо поимённо, с датой и причиной. Когда переводы догонят,
# строка удаляется, и проверка снова покрывает девять языков без изъятий.
LAYOUT_EXCEPT = {'02': ['ar', 'de', 'es', 'fr', 'hi', 'ka', 'zh']}


def lagging_pairs():
    u"""Пары (документ, язык), помеченные на сайте как отстающие от мастера.

    Источник один - `lagging_translations.json`, по которому сборщик ставит
    на странице плашку «перевод отстаёт». 2026-12-03 документ 31 правился на
    пяти языках, а zh, ar, hi, ka получили плашку - и эта проверка падала на
    законном, объявленном отставании, потому что знала только LAYOUT_EXCEPT.
    Второй ручной перечень рядом с реестром разошёлся бы с ним; поэтому
    отставание читается из реестра, и снятое там снимается и здесь."""
    p = os.path.join(TOOLS, 'lagging_translations.json')
    data = json.load(io.open(p, encoding='utf-8'))
    return set((r['doc'], lang) for r in data['lagging'] for lang in r['langs'])


def check_layout():
    u"""Одинаковое число строк у девяти языков в каждом документе.

    Сверка мастер-против-страницы этого не видит: она сравнивает слова. А
    расхождение разметки означает, что где-то у одного языка появился или
    пропал блок, - и найдено оно бывает только так.
    """
    import glob
    ru = {}
    for p in sorted(glob.glob(os.path.join(REPO, 'ru', '[0-9][0-9]-*.md'))):
        ru[os.path.basename(p)[:2]] = len(
            io.open(p, encoding='utf-8').read().split('\n'))
    if not ru:
        return Row(u'разметка совпадает у девяти языков', False,
                   u'русских мастеров не найдено')
    bad, waived = [], []
    lag = lagging_pairs()
    for lang in LANGS:
        if lang == 'ru':
            continue
        for p in sorted(glob.glob(os.path.join(REPO, lang, '[0-9][0-9]-*.md'))):
            num = os.path.basename(p)[:2]
            if num not in ru:
                continue
            n = len(io.open(p, encoding='utf-8').read().split('\n'))
            if n == ru[num]:
                continue
            if lang in LAYOUT_EXCEPT.get(num, []) or (num, lang) in lag:
                waived.append(u'%s%s' % (lang, num))
                continue
            bad.append(u'%s%s %d/%d' % (lang, num, ru[num], n))
    return Row(u'разметка совпадает у девяти языков', not bad,
               u'документов у ru %d, расхождений %d%s%s'
               % (len(ru), len(bad),
                  (': ' + ', '.join(bad[:4])) if bad else '',
                  (u'; отложено переводом: %s' % ', '.join(waived))
                  if waived else ''))


def check_sitemap():
    p = os.path.join(SITE, '_v2', 'sitemap.xml')
    if not os.path.isfile(p):
        return Row(u'сайтмап черновика', False, u'файла нет - сборка не запускалась')
    s = io.open(p, encoding='utf-8').read()
    numeric = re.findall(
        r'<loc>[^<]*/documents/[a-z]{2}/[a-z]{2}[0-9]{2}\.html</loc>', s)
    total = s.count('<loc>')
    return Row(u'сайтмап черновика', not numeric and total > 200,
               u'адресов %d, числовых адресов документов %d'
               % (total, len(numeric)))


def check_site(script, name):
    # Инструменты лежат в репозитории сборки, а не в дереве сайта: после
    # подмены _v2 становится веб-корнем, и .py в нём наружу не нужны.
    p = os.path.join(TOOLS, 'v2', script)
    if not os.path.isfile(p):
        return Row(name, False, u'скрипта нет: %s' % p)
    code, out = run([p], cwd=SITE)
    return Row(name, code == 0, tail(out))


def check_verification_links():
    u"""Ссылки внутри /verification/ ведут в файлы, а не в 403.

    Страница подписей пережила пять подписей со ссылками в никуда, потому
    что их никто не мерил (2026-10-02). С --live каждая местная ссылка
    спрашивается у боевого сайта, как у check_launch(). Проверка, заодно,
    сверяет, что страница подписей не отстала от дерева подписей.
    """
    name = u'ссылки в /verification/'
    p = os.path.join(TOOLS, 'v2', 'verification_links.py')
    if not os.path.isfile(p):
        return Row(name, False, u'скрипта нет: %s' % p)
    code, out = run([p] + (['--live'] if '--live' in sys.argv else []), cwd=SITE)
    note = tail(out)
    b = os.path.join(TOOLS, 'build_verification_index.py')
    bcode, bout = run([b, '--check'])
    if bcode != 0:
        note += u'; страница подписей отстала от дерева'
    return Row(name, code == 0 and bcode == 0, note)


def check_prod_untouched():
    u"""Боевое дерево не тронуто: в рабочей копии сайта нет изменённых файлов
    вне _v2/ и разрешённого списка. Замок этапа 0 ловит это на коммите, здесь -
    до него."""
    try:
        p = subprocess.run(['git', 'status', '--porcelain'], cwd=SITE,
                           capture_output=True, timeout=120)
    except Exception as e:                       # noqa: BLE001
        return Row(u'боевое дерево не тронуто', False, u'git не запустился: %s' % e)
    # Каталоги, которые живой сайт отдаёт из ПРЕЖНЕГО дерева через
    # `location @shared`, берутся из site_guard.SHARED, а не переписываются
    # сюда списком. Замок разрешает в них писать - значит и проверка,
    # которая объявляет себя тем же замком «до коммита», обязана их
    # пропускать. Разошлись они 2026-09-06: правка книги прошла замок и
    # покраснела здесь.
    if TOOLS not in sys.path:
        sys.path.insert(0, TOOLS)
    import site_guard
    assert site_guard.SHARED, u'список общих каталогов пуст'
    shared = '|'.join(re.escape(d) + '/' for d in site_guard.SHARED)
    allowed = re.compile(
        r'^(_v2/|' + shared + r'|\.githooks/|\.gitignore$|'
        r'package(-lock)?\.json$|'
        r'README\.md$|CLAUDE\.md$|build\.sh$|sw\.js$)')
    bad = []
    stray = []
    for line in (p.stdout or b'').decode('utf-8', 'replace').split('\n'):
        if not line.strip():
            continue
        path = line[3:].strip().strip('"')
        if line[:2] == '??':
            # Раньше здесь стоял `continue` с доводом «неотслеживаемое не
            # коммитится». Довод неверен: `git add -A` делает его
            # отслеживаемым одним движением, и ровно так в боевое дерево
            # попала ka02-civic-voice.html - выход сборки, запущенной без
            # --theme v2. Файл пролежал там неделю, невидимый для этой
            # проверки, которая всё это время говорила «не тронуто».
            if not allowed.match(path):
                stray.append(path)
            continue
        if not allowed.match(path):
            bad.append(path)
    note = u'изменённых файлов вне _v2: %d' % len(bad)
    if bad:
        note += u' (' + u', '.join(bad[:3]) + u')'
    if stray:
        note += u'; НЕОТСЛЕЖИВАЕМЫХ: %d (%s)' % (len(stray),
                                                 u', '.join(stray[:3]))
    return Row(u'боевое дерево не тронуто', not bad and not stray, note)


def check_guard():
    u"""Замок на запись в боевое дерево исправен.

    Сам замок стоит в site_guard.py и вызывается из каждого места записи.
    Здесь проверяется, что он и запирается, и отпирается: ослабленный замок
    выглядит точно как исправный, пока в него не постучат.
    """
    if TOOLS not in sys.path:
        sys.path.insert(0, TOOLS)
    try:
        import site_guard
        bad = site_guard.selftest()
    except Exception as e:                       # noqa: BLE001
        return Row(u'замок на боевое дерево', False,
                   u'не запустился: %s: %s' % (type(e).__name__, e))
    return Row(u'замок на боевое дерево', not bad,
               u'исправен' if not bad else u'; '.join(bad)[:110])


def check_launch():
    u"""Готовность к подмене - девятнадцать проверок из `preflight_launch.py`.

    Отдельным файлом, потому что вопросы разные: здесь корпус, там - что
    перестанет отдаваться в момент смены корня nginx. Вызывается отсюда,
    чтобы ответ давала одна команда: проверка, которую надо вспомнить, чтобы
    запустить, рано или поздно не запускается.
    """
    if TOOLS not in sys.path:
        sys.path.insert(0, TOOLS)
    try:
        import preflight_launch
        return preflight_launch.run_checks(live='--live' in sys.argv)
    except Exception as e:                       # noqa: BLE001
        return [Row(u'готовность к подмене', False,
                    u'не запустилась: %s: %s' % (type(e).__name__, e))]


def main():
    fast = '--fast' in sys.argv
    corpus = [check_verify(), check_home(), check_quotes(), check_kyc_drift(),
              check_layout(), check_nav(), check_audit(fast),
              check_sitemap(),
              check_site('contrast_check.py', u'контраст меню'),
              check_site('menu_fits.py', u'меню помещается в шапку'),
              check_verification_links(),
              check_prod_untouched(), check_guard()]
    launch = [] if '--corpus' in sys.argv else check_launch()
    rows = corpus + launch

    width = max(len(r.name) for r in rows)
    line = '=' * (width + 60)
    print('')
    print(u'ПРЕДПОЛЁТ: %d проверок' % len(rows))
    print(line)
    print(u'  -- корпус ' + '-' * (width + 48))
    for r in corpus:
        print(u'  %-6s %-*s  %s' % (u'ok' if r.ok else u'ПРОВАЛ', width,
                                    r.name, r.note))
    if launch:
        print(u'  -- готовность к подмене ' + '-' * (width + 34))
        for r in launch:
            print(u'  %-6s %-*s  %s' % (u'ok' if r.ok else u'ПРОВАЛ', width,
                                        r.name, r.note))
    print(line)
    bad = [r for r in rows if not r.ok]
    print(u'провалено: %d из %d' % (len(bad), len(rows)))
    if any(not r.ok for r in launch):
        print(u'подробности по подмене: python _tools/preflight_launch.py -v')
    return len(bad)


if __name__ == '__main__':
    sys.exit(main())
