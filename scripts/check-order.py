#!/usr/bin/env python3
"""Every menu, footer and list follows the one order in site-order.json (WORKFLOW.md, "One order everywhere").

It reads the pages as they are written and fails, naming the page and line, when:
  1. a page has no shared header, or the header menu, a footer column, the three-sites strip, the page-not-found page's list or a
     backup menu (for a browser without JavaScript) has an item out of order, missing, extra or
     under another name;
  2. a list of two or more guides or tools is in another order (cards, bullet lists, the footer's
     Pathways column, and the list that search engines read);
  3. a guide exists that the lists do not show, or the order file does not name;
  4. a jump menu is in a different order from the sections it jumps to;
  5. the numbered parts of the legal notice are in another order;
  6. a list that runs by date is not newest first.

  python3 scripts/check-order.py            this site
  python3 scripts/check-order.py --copies   also: the three sites hold the same order, versions and shared wording

Sentences are left alone: only lists and menus have an order to keep.
Added 22 December 2026, after LightKey's home page and footer listed the guides in different orders.
"""
import datetime, json, re, subprocess, sys
from html.parser import HTMLParser
from pathlib import Path

VOID = set('area base br col embed hr img input link meta source track wbr'.split())
MONTHS = {m: i + 1 for i, m in enumerate('january february march april may june july august september october november december'.split())}


class Node:
    def __init__(self, tag, attrs, line, up):
        self.tag, self.attrs, self.line, self.up, self.kids, self.text = tag, dict(attrs), line, up, [], []

    def cls(self): return set((self.attrs.get('class') or '').split())

    def walk(self):
        for k in self.kids:
            yield k
            yield from k.walk()

    def words(self):
        out = []
        for t in self.text: out.append(t if isinstance(t, str) else t.words())
        return re.sub(r'\s+', ' ', ' '.join(out)).strip()


class Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = self.at = Node('root', {}, 0, None)

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.getpos()[0], self.at)
        self.at.kids.append(n); self.at.text.append(n)
        if tag not in VOID: self.at = n

    def handle_startendtag(self, tag, attrs):
        n = Node(tag, attrs, self.getpos()[0], self.at)
        self.at.kids.append(n); self.at.text.append(n)

    def handle_endtag(self, tag):
        n = self.at
        while n and n.tag != tag: n = n.up
        if n and n.up: self.at = n.up

    def handle_data(self, d): self.at.text.append(d)


def tree(source):
    t = Tree(); t.feed(source); return t.root


def tidy(href):
    href = re.sub(r'(?:index)?\.html$', '', href.strip())
    href = re.sub(r'^https?://www\.', 'https://', href)
    return href if href in ('/', '#') else href.rstrip('/')


def label(a):
    """The words a reader sees: hidden notes such as "opens in a new tab" are not part of the name."""
    def seen(n):
        if n.cls() & {'visually-hidden', 'sr-only'} or n.attrs.get('aria-hidden') == 'true': return ''
        return ' '.join(t if isinstance(t, str) else seen(t) for t in n.text)
    return re.sub(r'\s+', ' ', seen(a)).strip()


def when(text):
    """The last date written in a piece of text, as (year, month, day), or None. A month alone has day 0."""
    m = re.search(r'\b(\d{4})-(\d\d)(?:-(\d\d))?\b', text)
    if m: return int(m[1]), int(m[2]), int(m[3] or 0)
    m = re.search(r'\b(?:(\d{1,2}) )?([A-Z][a-z]+) (?:(\d{1,2}), )?(\d{4})\b', text)
    if m:
        month = next((v for k, v in MONTHS.items() if len(m[2]) >= 3 and k.startswith(m[2].lower())), None)
        if month: return int(m[4]), month, int(m[1] or m[3] or 0)
    return None


def check(root):
    """Every problem on one site, and what was looked at."""
    root = Path(root)
    order = json.loads((root / 'site-order.json').read_text(encoding='utf-8'))
    host = (root / 'CNAME').read_text(encoding='utf-8').strip()
    me = order['sites'][host]
    bad, seen = [], dict(menus=0, lists=0, jumps=0, dated=0)
    want_menu = [tuple(x) for x in me['menu']]
    whole = [('Home', '/'), *want_menu, *map(tuple, me['more']), *map(tuple, me['others'])]

    def same(where, got, want, what):
        seen['menus'] += 1
        if got == want: return
        for x in want:
            if x not in got:
                near = next((g for g in got if g[1] == x[1]), None)
                bad.append(f'{where}: {what} calls {x[1]} "{near[0]}". Everywhere else it is "{x[0]}".' if near else f'{where}: {what} is missing "{x[0]}" ({x[1]}).')
        extra = [g for g in got if g[1] not in [w[1] for w in want]]
        bad.extend(f'{where}: {what} has "{g[0]}" ({g[1]}), which site-order.json does not list.' for g in extra)
        a, b = [g[1] for g in got if g in want], [w[1] for w in want if w in got]
        if a != b: bad.append(f'{where}: {what} is out of order. Wanted: {", ".join(w[0] for w in want)}.')

    def ranked(where, got, want, what):
        """The items that are there keep their order, and nothing is there that has no place."""
        for g in got:
            if g not in want: bad.append(f'{where}: {what} has "{g}", which site-order.json does not list.')
        got = [g for g in got if g in want]
        if got != sorted(got, key=want.index): bad.append(f'{where}: {what} is out of order: {", ".join(got)}. Wanted: {", ".join(w for w in want if w in got)}.')

    def links(node, skip=True):
        return [(label(a), tidy(a.attrs['href'])) for a in node.walk() if a.tag == 'a' and a.attrs.get('href')
                and not (skip and (a.attrs['href'].startswith('#') or 'brand' in a.cls()))]

    # 1. The shared header and footer
    js = (root / 'js/components.js').read_text(encoding='utf-8')
    blocks = [re.sub(r'\$\{[^}]*\}', '', b) for b in re.findall(r'`((?:[^`\\]|\\.)*)`', js)]  # ${…} is a drawing, not a name
    head = next((tree(b) for b in blocks if 'class="site-nav"' in b), None)
    foot = next((tree(b) for b in blocks if 'site-footer__cols' in b), None)
    if head is None or foot is None: return ['js/components.js: the header or the footer was not found, so nothing could be checked.'], seen
    nav = next(n for n in head.walk() if 'site-nav' in n.cls())
    same('js/components.js', links(nav), want_menu + [tuple(x) for x in me['others']], 'the header menu')
    cols = [n for n in foot.walk() if 'site-footer__col' in n.cls()]
    names = [next((k.words() for k in c.walk() if re.fullmatch('h[2-6]', k.tag)), '?') for c in cols]
    ranked('js/components.js', names, order['columns'], 'the row of footer columns')
    guides = order['guides']
    for c, n in zip(cols, names):
        if n == 'Site': same('js/components.js', links(c), [('Home', '/')] + want_menu, 'the footer\'s Site column')
        if n == 'More': same('js/components.js', links(c, False), [tuple(x) for x in me['more']] + [('Cookie settings', '#')], 'the footer\'s More column')
        if n == 'Pathways': same('js/components.js', links(c), [(t, f'/{guides["folder"]}/{s}') for t, s in guides['order']], 'the footer\'s Pathways column')
        if n == 'Elsewhere': ranked('js/components.js', [t for t, _ in links(c)], order['elsewhere'], 'the footer\'s Elsewhere column')
    strip = next((n for n in foot.walk() if 'family' in n.cls()), None)
    got = [label(a) for a in strip.kids if a.tag == 'a' and 'site-footer__totop' not in a.cls()] if strip else []
    if got != order['family']: bad.append(f'js/components.js: the three-sites strip reads {", ".join(got) or "nothing"}. Wanted: {", ".join(order["family"])}.')

    # The pages
    ours = {}
    for fam in ('guides', 'tools'):
        for i, (t, s) in enumerate(order[fam]['order']): ours[s] = (fam, i, t)
    pages = [p for p in sorted(root.rglob('*.html')) if not {'node_modules', 'templates', 'print', 'vendor'} & set(p.relative_to(root).parts)
             and not any(x.startswith(('_', '.')) for x in p.relative_to(root).parts) and 'template' not in p.name]

    def known(node):
        """The guides or tools a piece of a list links to, once each."""
        out = []
        for a in ([node] if node.tag == 'a' else []) + [x for x in node.walk() if x.tag == 'a']:
            h = a.attrs.get('href', '')
            site = re.match(r'https?://(?:www\.)?([^/]+)', h)
            if site and site[1] not in order['sites']: continue
            slug = tidy(re.sub(r'[?#].*', '', h)).split('/')[-1] if not h.startswith('#') else ''
            if slug in ours and ours[slug] not in out: out.append(ours[slug])
        return out

    listed = {}
    for p in pages:
        rel, source = str(p.relative_to(root)), p.read_text(encoding='utf-8')
        t = tree(source)
        nodes = list(t.walk())
        head_box = next((n for n in nodes if n.attrs.get('id') in ('shared-header', 'js-header', 'lk-nav')), None)
        if head_box is None:
            if f'{host}/{rel}' not in order['no_menu']: bad.append(f'{rel}: this page has no place for the shared header.')
        else:
            back = next((n for n in head_box.walk() if n.tag == 'nav'), None)
            if back is None or not any(n.tag == 'noscript' for n in head_box.walk()):
                bad.append(f'{rel}:{head_box.line}: there is no backup menu for a browser without JavaScript.')
            else: same(f'{rel}:{back.line}', links(back), whole, 'the backup menu')
        for n in nodes:
            inside = []
            up = n
            while up: inside.append(up.tag); up = up.up
            if 'nf-links' in n.cls(): same(f'{rel}:{n.line}', links(n), whole, 'the page-not-found list')
            # 2. Lists of guides or tools
            own = [c for c in n.cls() if c in order['own_order']]
            dated = [c for c in n.cls() if c in order['newest_first']]
            if (n.tag in ('ul', 'ol', 'nav') or 'index' in n.cls() or n.tag == 'div' and sum(k.tag == 'a' for k in n.kids) > 1) and not own and not dated:
                each = [known(k) for k in n.kids]
                run = [x[0] for x in each if len(x) == 1]
                for fam in ('guides', 'tools'):
                    r = [x for x in run if x[0] == fam]
                    if len(r) < 2: continue
                    seen['lists'] += 1
                    listed.setdefault((fam, rel), []).append([x[2] for x in r])
                    if [x[1] for x in r] != sorted(x[1] for x in r):
                        bad.append(f'{rel}:{n.line}: this list of {fam} is out of order: {", ".join(x[2] for x in r)}. Wanted: {", ".join(x[2] for x in sorted(r))}.')
            # 6. Lists by date
            if dated:
                rows = [(when(' '.join(x.attrs.get('datetime', '') for x in [k, *k.walk()]) ) or when(k.words()), k) for k in n.kids if k.tag in ('li', 'div', 'article', 'a')]
                for d, k in rows:
                    if d is None: bad.append(f'{rel}:{k.line}: a row in a list that runs by date has no date that can be read.')
                days = [(d, k) for d, k in rows if d]
                seen['dated'] += 1
                for (a, _), (b, k) in zip(days, days[1:]):
                    short = min(2 if not a[2] or not b[2] else 3, 3)
                    if b[:short] > a[:short]: bad.append(f'{rel}:{k.line}: this list runs newest first, but {"-".join(map(str, b))} comes after {"-".join(map(str, a))}.')
            # 4. Jump menus
            if n.tag == 'nav' or n.cls() & {'legal-toc', 'toc'}:
                ids = [a.attrs['href'][1:] for a in n.walk() if a.tag == 'a' and re.match(r'#[^#]+$', a.attrs.get('href', ''))]
                if len(ids) > 2:
                    where = {x.attrs['id']: i for i, x in enumerate(nodes) if x.attrs.get('id')}
                    seen['jumps'] += 1
                    lost = [i for i in ids if i not in where]
                    bad.extend(f'{rel}:{n.line}: the jump menu points to #{i}, which is not on the page.' for i in lost)
                    here = [i for i in ids if i in where]
                    if here != sorted(here, key=where.get): bad.append(f'{rel}:{n.line}: the jump menu is in another order from the page. The page has: {", ".join(sorted(here, key=where.get))}.')
            # 5. The legal notice
            if 'legal-toc' in n.cls():
                ranked(f'{rel}:{n.line}', [re.sub(r'^\d+\s*', '', label(a)) for a in n.walk() if a.tag == 'a'], order['legal'], 'the list of parts of the legal notice')
        # 2. The list search engines read
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', source, re.S):
            try: data = json.loads(block)
            except ValueError as e: bad.append(f'{rel}: the data for search engines cannot be read ({e}).'); continue
            stack = [data]
            while stack:
                x = stack.pop()
                if isinstance(x, dict):
                    stack.extend(x.values())
                elif isinstance(x, list):
                    stack.extend(x)
                    r = []
                    for y in x:
                        u = tidy(re.sub(r'[?#].*', '', str(y.get('url') or y.get('item') or ''))).split('/')[-1] if isinstance(y, dict) else ''
                        if u in ours: r.append(ours[u])
                    for fam in ('guides', 'tools'):
                        q = [z for z in r if z[0] == fam]
                        if len(q) > 1:
                            seen['lists'] += 1
                            if [z[1] for z in q] != sorted(z[1] for z in q): bad.append(f'{rel}: the list of {fam} for search engines is out of order: {", ".join(z[2] for z in q)}.')

    # 3. Nothing is left out
    for fam in ('guides', 'tools'):
        o = order[fam]
        if o['site'] != host: continue
        every = [t for t, _ in o['order']]
        if o.get('folder'):
            real = {d.name for d in (root / o['folder']).iterdir() if (d / 'index.html').is_file()}
            named = {s for _, s in o['order']}
            bad.extend(f'{o["folder"]}/{x}/: site-order.json does not say where this guide goes in the lists.' for x in sorted(real - named))
            bad.extend(f'site-order.json: {x} is listed, but there is no such guide.' for x in sorted(named - real))
        for rel in o['complete']:
            if not any(sorted(l) == sorted(every) for l in listed.get((fam, rel), [])):
                bad.append(f'{rel}: no list here shows all {len(every)} {fam}: {", ".join(every)}.')
    return bad, seen


def copies(root):
    """The three sites hold the same order, versions and shared wording as this one."""
    out = []
    for name in ('site-order.json', 'versions.json', 'shared-text.json'):
        mine = json.loads((Path(root) / name).read_text(encoding='utf-8'))
        for repo in ('glasscase', 'lightkey', 'jayspudvilas'):
            r = subprocess.run(['curl', '-sS', '--fail', '--max-time', '30', f'https://raw.githubusercontent.com/nuncprotunc/{repo}/main/{name}'], capture_output=True, text=True)
            if r.returncode: out.append(f'{repo}: its copy of {name} could not be read ({r.stderr.strip()[:120]}).')
            elif json.loads(r.stdout) != mine: out.append(f'{repo}: its copy of {name} is different from this one.')
    return out


if __name__ == '__main__':
    here = Path(__file__).resolve().parent.parent
    problems, looked = check(here)
    if '--copies' in sys.argv: problems += copies(here)
    if problems:
        print('Out of order:'); [print('  ' + p) for p in problems]
        sys.exit(f'{len(problems)} to fix. The order is in site-order.json.')
    print(f'Everything is in order: {looked["menus"]} menus and footer columns, {looked["lists"]} lists of guides or tools, '
          f'{looked["jumps"]} jump menus and {looked["dated"]} lists by date' + (', and the three sites hold the same copies.' if '--copies' in sys.argv else '.'))
