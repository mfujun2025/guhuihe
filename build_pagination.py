# -*- coding: utf-8 -*-
"""骨灰盒.cn 首页资讯静态分页重建器（可重复运行）

用法：python build_pagination.py [每页篇数]
流程：新增文章 → 把卡片插入 index.html 的 news-grid → 运行本脚本 → 重建 sitemap → 推送。
本脚本会按当前显示顺序收集 index.html + page-N.html 中的全部卡片，
去重后重新切成每页 N 篇，重写首页与全部 page-N.html，因此可反复运行而不会重复或丢卡片。
"""
import os, re, sys, math

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
PER = int(sys.argv[1]) if len(sys.argv) > 1 else 12
BASE = "https://xn--0nx29kk17a.cn/"

CARD_RE = re.compile(r'      <a class="news-card" href="(news/[^"]+)">.*?\n      </a>', re.S)
GRID_RE = re.compile(r'(<div class="news-grid">)(.*?)(\n    </div>)', re.S)
PAGER_RE = re.compile(r'<nav class="pager" id="news-pager".*?</nav>', re.S)

CSS_ADD = """.sec-head h1{font-family:var(--serif);font-weight:900;font-size:clamp(24px,3.2vw,34px);line-height:1.3;margin:0}
.sec-head a{color:var(--teal);text-decoration:underline;text-underline-offset:3px}
.pager a.pg,.pager span.pg{display:inline-flex;align-items:center;justify-content:center;min-width:36px;height:36px;padding:0 12px;font-size:13.5px;font-weight:600;color:var(--teal-deep);background:var(--card);border:1px solid var(--line);border-radius:8px;text-decoration:none;transition:.15s;line-height:1}
.pager a.pg:hover{background:var(--bg-2);border-color:rgba(58,90,107,.45)}
.pager span.pg.cur{background:var(--teal);border-color:var(--teal);color:#F3EFE3;cursor:default}
.pager span.pg.dis{opacity:.38;cursor:default}
.pager .pin{flex-basis:100%;text-align:center;font-size:12.5px;color:var(--muted);margin-top:2px}
@media(max-width:480px){.pager a.pg,.pager span.pg{min-width:32px;height:32px;padding:0 9px;font-size:12.5px}}
"""


def cards_of(path):
    h = open(path, encoding="utf-8").read()
    m = GRID_RE.search(h)
    return CARD_RE.findall(m.group(2)) if m else []


# 1) 按当前显示顺序收集全部卡片
ordered, seen = [], set()
sources = ["index.html"] + ["page-%d.html" % p for p in range(2, 400) if os.path.exists("page-%d.html" % p)]
sources.sort(key=lambda s: 0 if s == "index.html" else int(re.search(r"\d+", s).group(0)))
for f in sources:
    for block in CARD_RE.finditer(open(f, encoding="utf-8").read()):
        href = block.group(1)
        if href in seen:
            continue
        seen.add(href)
        ordered.append(block.group(0))

total_cards = len(ordered)
T = max(1, math.ceil(total_cards / PER))
print("来源文件 %d 个，去重后卡片 %d 篇，每页 %d 篇 → 共 %d 页" % (len(sources), total_cards, PER, T))
missing = [h for h in seen if not os.path.exists(h)]
if missing:
    print("警告：卡片指向不存在的文章 %d 个，例如 %s" % (len(missing), missing[:3]))


def pager_html(page, from_home):
    def href(p):
        if p == 1:
            return None if from_home else "index.html"
        return "page-%d.html" % p

    out = ['<nav class="pager" id="news-pager" aria-label="资讯列表分页，共 %d 页">' % T]
    out.append('  <span class="pg dis" aria-disabled="true">← 上一页</span>' if page == 1
               else '  <a class="pg" rel="prev" href="%s">← 上一页</a>' % href(page - 1))
    for p in range(1, T + 1):
        out.append('  <span class="pg cur" aria-current="page">%d</span>' % p if p == page
                   else '  <a class="pg" href="%s">%d</a>' % (href(p), p))
    out.append('  <span class="pg dis" aria-disabled="true">下一页 →</span>' if page == T
               else '  <a class="pg" rel="next" href="%s">下一页 →</a>' % href(page + 1))
    out.append('  <span class="pin">共 %d 篇资讯 · 第 %d / %d 页 · 每页 %d 篇</span>' % (total_cards, page, T, PER))
    out.append("</nav>")
    return "\n".join(out)


# 2) 首页：网格放第一页，pager 换静态链接，补样式与 rel=next
home = open("index.html", encoding="utf-8").read()
if ".pager a.pg" not in home:
    home = home.replace("</style>", CSS_ADD + "</style>", 1)
if 'rel="next" href="%spage-2.html"' % BASE not in home and T > 1:
    home = home.replace("</head>", '<link rel="next" href="%spage-2.html">\n</head>' % BASE, 1)
home = GRID_RE.sub(lambda m: m.group(1) + "\n" + "\n".join(ordered[:PER]) + m.group(3), home, count=1)
home = PAGER_RE.sub(lambda m: pager_html(1, True), home, count=1)
home = re.sub(r"\n?<script>\s*\(function \(\) \{\s*var grid.*?</script>\n?", "\n", home, flags=re.S)
open("index.html", "w", encoding="utf-8", newline="\n").write(home)

# 3) 分页页：从首页 head/顶栏/页脚派生
src = open("index.html", encoding="utf-8").read()
head = src[: src.index("</head>") + len("</head>")]
topbar = src[src.index('<div class="topbar">'): src.index("<!-- Hero -->")].rstrip()
footer = src[src.index('<footer class="footer">'): src.index("</footer>") + len("</footer>")]
tb = topbar.replace('href="#', 'href="index.html#')
tb = tb.replace('<a href="index.html#top" class="on">首页</a>', '<a href="index.html">首页</a>')

for p in range(2, T + 1):
    seg = ordered[(p - 1) * PER: p * PER]
    h = head
    h = re.sub(r"<title>.*?</title>", "<title>行业资讯 第 %d 页（共 %d 页） - 骨灰盒.cn</title>" % (p, T), h, count=1, flags=re.S)
    desc = "骨灰盒.cn 行业资讯第 %d 页，共 %d 页，收录殡葬政策法规、骨灰盒材质选购、安葬方式与治丧实务等文章，按发布时间倒序排列。" % (p, T)
    h = re.sub(r'(<meta name="description" content=").*?(">)', lambda m: m.group(1) + desc + m.group(2), h, count=1, flags=re.S)
    h = re.sub(r'(<link rel="canonical" href=")[^"]*(">)', lambda m: m.group(1) + BASE + "page-%d.html" % p + m.group(2), h, count=1)
    h = re.sub(r'<link rel="next"[^>]*>\n?', "", h)
    pre = '<link rel="prev" href="%s">' % (BASE if p == 2 else BASE + "page-%d.html" % (p - 1))
    nxt = '<link rel="next" href="%spage-%d.html">' % (BASE, p + 1) if p < T else ""
    h = h.replace("</head>", pre + "\n" + nxt + "\n</head>")

    sec = """<section class="sec" id="news">
  <div class="wrap">
    <div class="sec-head">
      <div class="kicker">NEWS · PAGE %d</div>
      <h1>行业资讯 · 第 %d 页</h1>
      <p>共 %d 篇，每页 %d 篇，按发布时间倒序排列；<a href="index.html#news">回到第 1 页</a>。</p>
    </div>
    <div class="news-grid">
%s
    </div>
%s
  </div>
</section>""" % (p, p, total_cards, PER, "\n".join(seg), pager_html(p, False))

    page_html = ('<!DOCTYPE html>\n<html lang="zh-CN">\n' + h + "\n<body>\n\n<!-- 顶部导航 -->\n" + tb +
                 "\n\n" + sec + "\n\n" + footer + "\n\n</body>\n</html>\n")
    open("page-%d.html" % p, "w", encoding="utf-8", newline="\n").write(page_html)

# 4) 清理多余分页页（仅在总页数变少时发生）
for f in os.listdir("."):
    m = re.fullmatch(r"page-(\d+)\.html", f)
    if m and int(m.group(1)) > T:
        os.remove(f)
        print("已删除超出总页数的旧文件:", f)

print("首页卡片数:", len(CARD_RE.findall(open("index.html", encoding="utf-8").read())))
print("分页页:", "page-2.html ~ page-%d.html" % T)
print("各页卡片数:", [len(cards_of("page-%d.html" % p)) for p in range(2, T + 1)])
