import threading, http.server, functools, sys, time, random
from playwright.sync_api import sync_playwright

import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
Handler.log_message = lambda *a: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8765), Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = 'http://127.0.0.1:8765/index.html'
SHOTS = os.path.join(ROOT, 'tests', 'shots')
import os; os.makedirs(SHOTS, exist_ok=True)

errors = []
def check(cond, msg):
    print(('OK   ' if cond else 'FAIL ') + msg)
    if not cond: errors.append(msg)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get('CHROME') or None, args=['--no-sandbox'])
    pg = b.new_page(viewport={'width': 1280, 'height': 900})
    pg.on('console', lambda m: (m.type == 'error') and errors.append('console: ' + m.text))
    pg.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    pg.goto(URL)
    pg.wait_for_selector('.pitch .tok', timeout=30000)
    check(pg.locator('.pitch .tok').count() == 11, 'home pitch has 11 players')
    pg.screenshot(path=f'{SHOTS}/home.png')

    # ---------- tournament: liga ----------
    pg.click('text=Criar torneio')
    pg.wait_for_selector('#nt-name')
    pg.fill('#nt-name', 'Liga Teste')
    ins = pg.locator('input[data-in=np][data-k=o]')
    for i, n in enumerate(['Ana', 'Beto', 'Caio', 'Duda']):
        ins.nth(i).fill(n)
    pg.click('summary:has-text("Sortear clubes")')
    pg.wait_for_selector('[data-act=rndClubs]:not([disabled])', timeout=30000)
    pg.click('[data-act=rndClubs]')
    tm = pg.locator('input[data-in=np][data-k=tm]').nth(0).input_value()
    check(len(tm) > 0, f'random club assigned: {tm}')
    pg.click('[data-act=ntCreate]')
    pg.wait_for_selector('text=Tabela')
    pg.click('.sub button:has-text("Jogos")')
    scores = pg.locator('input[data-ch=sc]')
    n = scores.count()
    check(n == 12, f'liga 4 teams -> 6 matches (12 inputs), got {n}')
    for i in range(n):
        el = pg.locator('input[data-ch=sc]').nth(i)
        el.fill(str(random.randint(0, 4)))
        el.press('Tab')
        pg.wait_for_timeout(30)
    pg.wait_for_timeout(300)
    check(pg.locator('text=Campeão').count() > 0, 'liga champion shown')
    pg.click('.sub button:has-text("Tabela")')
    pg.screenshot(path=f'{SHOTS}/liga.png', full_page=True)

    # scorers
    pg.click('.sub button:has-text("Jogos")')
    pg.locator('[data-act=glTog]').first.click()
    pg.fill('input[data-ch=gl] >> nth=0', 'Messi 2, Neymar')
    pg.locator('input[data-ch=gl]').nth(0).press('Tab')
    pg.wait_for_timeout(200)
    pg.click('.sub button:has-text("Artilharia")')
    check(pg.locator('text=Messi').count() > 0, 'scorer appears in artilharia')

    # ---------- tournament: mata-mata with 5 teams ----------
    pg.goto(URL + '#torneios'); pg.wait_for_timeout(300)
    pg.click('[data-act=ntOpen]')
    pg.click('[data-act=ntFmt][data-k=mata]')
    pg.click('[data-act=npAdd]')
    ins = pg.locator('input[data-in=np][data-k=o]')
    for i, n in enumerate(['Ana', 'Beto', 'Caio', 'Duda', 'Edu']):
        ins.nth(i).fill(n)
    pg.select_option('#nt-third', '1')
    pg.fill('#nt-name', 'Copa KO')
    pg.click('[data-act=ntCreate]')
    pg.wait_for_selector('text=Quartas de final')
    for rnd in range(4):
        inputs = pg.locator('input[data-ch=sc]:not([disabled])')
        cnt = inputs.count()
        filled = 0
        for i in range(cnt):
            el = pg.locator('input[data-ch=sc]:not([disabled])').nth(i)
            if el.input_value() == '':
                el.fill('1'); el.press('Tab'); pg.wait_for_timeout(40); filled += 1
        pens = pg.locator('input[data-ch=pen]')
        for i in range(pens.count()):
            el = pg.locator('input[data-ch=pen]').nth(i)
            if el.input_value() == '':
                el.fill(str(5 if i % 2 == 0 else 3)); el.press('Tab'); pg.wait_for_timeout(40)
        pg.wait_for_timeout(200)
    check(pg.locator('text=Campeão').count() > 0, 'mata-mata champion with penalties')
    pg.click('.sub button:has-text("Chaveamento")')
    pg.screenshot(path=f'{SHOTS}/bracket.png', full_page=True)

    # ---------- grupos ----------
    pg.goto(URL + '#torneios'); pg.wait_for_timeout(300)
    pg.click('[data-act=ntOpen]')
    pg.click('[data-act=ntFmt][data-k=grupos]')
    for _ in range(4): pg.click('[data-act=npAdd]')
    ins = pg.locator('input[data-in=np][data-k=o]')
    for i in range(8): ins.nth(i).fill('P' + str(i + 1))
    pg.fill('#nt-name', 'Mundial')
    pg.click('[data-act=ntCreate]')
    pg.wait_for_selector('text=Grupo A')
    pg.click('.sub button:has-text("Jogos")')
    cnt = pg.locator('input[data-ch=sc]').count()
    check(cnt == 24, f'2 groups of 4 -> 12 matches, inputs {cnt}')
    for i in range(cnt):
        el = pg.locator('input[data-ch=sc]').nth(i)
        el.fill(str(random.randint(0, 3))); el.press('Tab'); pg.wait_for_timeout(25)
    pg.wait_for_timeout(300)
    check(pg.locator('text=Semifinal').count() > 0, 'KO generated after groups')
    pg.click('.sub button:has-text("Chaveamento")')
    txt = pg.inner_text('#view')
    check('A definir' in txt or 'Final' in txt, 'bracket rendered')

    # ---------- draft ----------
    pg.goto(URL + '#inicio'); pg.wait_for_timeout(300)
    pg.click('[data-act=newDraft]')
    pg.wait_for_selector('#nd-t-0')
    pg.fill('#nd-t-0', 'Ana'); pg.fill('#nd-t-1', 'Beto')
    pg.click('[data-act=ndTDel][data-i="3"]'); pg.click('[data-act=ndTDel][data-i="2"]')
    pg.click('[data-act=ndCreate]')
    pg.wait_for_selector('.pitch')
    pg.click('[data-act=dvAuto]')
    pg.wait_for_timeout(500)
    filled = pg.locator('.pitch .tok:not(.empty)').count()
    check(filled == 11, f'auto-fill filled {filled}/11')
    rem = pg.inner_text('.card b >> nth=0')
    print('   remaining after auto:', rem)
    pg.screenshot(path=f'{SHOTS}/draft.png', full_page=True)
    # team 2 manual buy
    pg.click('.sub button:has-text("Beto")')
    pg.locator('.pitch .tok').nth(9).click()
    pg.wait_for_selector('#pk-res .prow')
    pg.fill('#pk-q', 'mbap')
    pg.wait_for_timeout(200)
    first = pg.locator('#pk-res .prow').first.inner_text()
    print('   picker first:', first.replace('\n', ' | ')[:120])
    btn = pg.locator('#pk-res [data-act=pk]').first
    if btn.count():
        btn.click(); pg.wait_for_timeout(300)
    else:
        pg.fill('#pk-q', ''); pg.wait_for_timeout(200); pg.locator('#pk-res [data-act=pk]').first.click(); pg.wait_for_timeout(300)
    check(pg.locator('.pitch .tok:not(.empty)').count() == 1, 'manual buy placed one player')
    pg.click('[data-act=dvCmp]')
    pg.screenshot(path=f'{SHOTS}/draft_cmp.png')

    # ---------- career ----------
    pg.goto(URL + '#inicio'); pg.wait_for_timeout(300)
    pg.click('[data-act=ncGo]')
    pg.wait_for_selector('[data-act=ncClub]:not([disabled])', timeout=30000)
    pg.click('[data-act=ncClub]')
    pg.fill('#ck-q', 'Sevilla')
    pg.wait_for_timeout(200)
    pg.locator('#ck-res [data-act=ck]').first.click()
    pg.wait_for_selector('#nc-budget')
    print('   budget est:', pg.input_value('#nc-budget'), 'wb est:', pg.input_value('#nc-wb'))
    pg.click('[data-act=ncCreate]')
    pg.wait_for_selector('text=Carências do elenco')
    pg.screenshot(path=f'{SHOTS}/career.png', full_page=True)
    pg.click('.sub button:has-text("Mercado")')
    pg.wait_for_timeout(300)
    nrows = pg.locator('#view .prow').count()
    check(nrows > 0, f'market suggestions: {nrows}')
    print('   top suggestion:', pg.locator('#view .prow').first.inner_text().replace('\n', ' | ')[:200])
    pg.screenshot(path=f'{SHOTS}/market.png', full_page=False)
    for k in ['young', 'bargain', 'loan', 'depth']:
        pg.click(f'[data-act=cCat][data-k={k}]'); pg.wait_for_timeout(200)
        print(f'   {k}:', pg.locator('#view .prow').count(), '|', (pg.locator('#view .prow').first.inner_text().replace('\n', ' | ')[:140] if pg.locator('#view .prow').count() else '-'))
    pg.click('[data-act=cCat][data-k=ready]')
    pg.locator('[data-act=cSign]').first.click()
    pg.click('[data-act=cSignOk]')
    pg.wait_for_timeout(300)
    pg.click('.sub button:has-text("Transferências")')
    check(pg.locator('text=Chegou').count() > 0, 'signing logged')
    pg.click('.sub button:has-text("Vendas")')
    print('   sales:', pg.locator('#view .prow').count())
    pg.click('.sub button:has-text("Elenco")')
    pg.locator('tr.click').first.click()
    pg.click('[data-act=cSell]')
    pg.wait_for_timeout(200)
    pg.click('.sub button:has-text("Temporadas")')
    pg.fill('#se-pos', '3'); pg.fill('#se-tit', 'Copa do Rei')
    pg.click('[data-act=cSeason]')
    pg.wait_for_timeout(300)
    check(pg.locator('text=Temporada 2').count() > 0, 'season advanced')
    pg.click('.sub button:has-text("Visão geral")')
    pg.screenshot(path=f'{SHOTS}/career_s2.png')

    # ---------- players ----------
    pg.goto(URL + '#jogadores'); pg.wait_for_selector('#pl-q')
    pg.fill('#pl-q', 'messi'); pg.wait_for_timeout(300)
    check('Messi' in pg.inner_text('#pl-res'), 'search messi')
    pg.locator('#pl-res tr.click').first.click(); pg.wait_for_timeout(200)
    pg.screenshot(path=f'{SHOTS}/player.png')
    pg.click('[data-act=close]')

    # ---------- amigos ----------
    pg.goto(URL + '#amigos'); pg.wait_for_timeout(400)
    check(pg.locator('text=Ranking da resenha').count() > 0, 'friends ranking')
    pg.screenshot(path=f'{SHOTS}/amigos.png', full_page=True)

    # ---------- PES 2020 ----------
    pg.goto(URL + '#inicio'); pg.wait_for_timeout(300)
    pg.click('.pin:has-text("PES 2020")')
    pg.wait_for_selector('h1:has-text("PES 2020")')
    pg.wait_for_selector('.pitch .tok', timeout=30000)
    pg.wait_for_timeout(500)
    pg.screenshot(path=f'{SHOTS}/pes.png')
    print('   pes xi:', pg.inner_text('.pitch').replace('\n', ' ')[:300])

    # mobile (same context so saved data is there)
    m = pg
    m.set_viewport_size({'width': 390, 'height': 844})
    m.goto(URL + '#inicio'); m.wait_for_selector('.pitch .tok', timeout=30000); m.wait_for_timeout(300)
    m.screenshot(path=f'{SHOTS}/m_home.png')
    sw = m.evaluate('document.documentElement.scrollWidth'); check(sw <= 392, f'no horizontal scroll on mobile home ({sw})')
    m.goto(URL + '#torneios'); m.wait_for_timeout(500)
    m.locator('.item').first.click(); m.wait_for_timeout(500)
    m.screenshot(path=f'{SHOTS}/m_tour.png', full_page=True)
    sw = m.evaluate('document.documentElement.scrollWidth'); check(sw <= 392, f'mobile torneio width {sw}')
    m.click('.sub button:has-text("Jogos")'); m.wait_for_timeout(300)
    m.screenshot(path=f'{SHOTS}/m_games.png')
    sw = m.evaluate('document.documentElement.scrollWidth'); check(sw <= 392, f'mobile jogos width {sw}')
    m.goto(URL + '#draft'); m.wait_for_timeout(500)
    try:
        m.locator('#view .item').first.click(); m.wait_for_selector('#view .pitch', timeout=8000); m.wait_for_timeout(300)
    except Exception as ex:
        m.screenshot(path=f'{SHOTS}/m_draft_fail.png', full_page=True); print('   draft fail; url', m.url, m.inner_text('#view')[:300])
    m.screenshot(path=f'{SHOTS}/m_draft.png', full_page=True)
    sw = m.evaluate('document.documentElement.scrollWidth'); check(sw <= 392, f'mobile draft width {sw}')
    m.goto(URL + '#carreira'); m.wait_for_timeout(300); m.locator('.item').first.click(); m.wait_for_timeout(600)
    m.click('.sub button:has-text("Mercado")'); m.wait_for_timeout(300)
    m.screenshot(path=f'{SHOTS}/m_market.png')
    sw = m.evaluate('document.documentElement.scrollWidth'); check(sw <= 392, f'mobile market width {sw}')
    m.goto(URL + '#jogadores'); m.wait_for_timeout(600)
    sw = m.evaluate('document.documentElement.scrollWidth'); check(sw <= 392, f'mobile players width {sw}')
    m.screenshot(path=f'{SHOTS}/m_players.png')
    # dark
    pg.set_viewport_size({'width': 1280, 'height': 900})
    pg.emulate_media(color_scheme='dark')
    pg.goto(URL + '#torneios'); pg.wait_for_timeout(600)
    pg.locator('.item').nth(1).click(); pg.wait_for_timeout(500)
    pg.screenshot(path=f'{SHOTS}/dark_tour.png')
    pg.goto(URL + '#inicio'); pg.wait_for_timeout(800)
    pg.screenshot(path=f'{SHOTS}/dark_home.png')
    b.close()

print('\nERRORS:' if errors else '\nALL GOOD', *errors, sep='\n  ')
