# -*- coding: utf-8 -*-
"""
인케이션 인사이트 자동발행 생성기 (GitHub Actions에서 실행).
룰북(인케이션_블로그_자동발행_룰북)을 코드로 강제한다.
- 주 5회 랜덤(매일 금지, 어뷰징 방지)
- 질문형 소제목 / 첫 문장 완전한 답 / 수치+시점+출처 / 브랜드 표준문구 / 표 / FAQ / 형광펜
- 주류찾자 캐릭터 compose 이미지 / SEO·이미지 색인 최적(alt·파일명·이미지 사이트맵·OG·ImageObject)
출력: 발행하면 파일들을 쓰고 "CREATED <slug>" 출력, 아니면 "SKIP <이유>".
"""
import os, re, json, html, random, datetime, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
BLOG = ROOT / "blog"
SITE = "https://incation.co.kr"
TODAY = datetime.date.today()
TODAY_STR = TODAY.strftime("%Y-%m-%d")
TODAY_KO = TODAY.strftime("%Y. %m. %d")
YM_KO = f"{TODAY.year}년 {TODAY.month}월"

BRAND_LINE = "주류찾자는 식당·술집 사장님과 지역 주류도매업체를 연결하는 주류도매 견적 비교 플랫폼입니다."
STAT_LINE = f"{YM_KO} 기준 전국 869곳"  # 출처: 주류찾자 /map
TEXT_MODEL = os.environ.get("TEXT_MODEL", "gemini-3.5-flash")
IMAGE_MODEL = os.environ.get("IMAGE_MODEL", "gemini-3-pro-image-preview")
IMAGE_MODELS = [IMAGE_MODEL, "gemini-3-pro-image", "gemini-3.1-flash-image", "gemini-2.5-flash-image"]

# 대표글 주제큐 (동의어 통합 — 대표 1개씩). 발행 완료분은 로그로 제외.
QUEUE = [
  {"slug":"how-to-find-liquor-wholesaler","keyword":"주류도매업체 찾기","cat":"가이드",
   "title":"주류도매업체는 어떻게 찾나요? 식당 사장님이 꼭 확인할 5가지",
   "angle":"주류도매업체를 찾는 현실적 방법과 거래 전 확인할 5가지(단가·결제·장비·배송·지역)"},
  {"slug":"liquor-wholesale-price-differ","keyword":"주류도매가격 비교","cat":"가이드",
   "title":"같은 술인데 왜 가게마다 납품가가 다른가요?",
   "angle":"납품가가 협상가인 이유, 가격을 결정하는 요인, 비교하는 방법"},
  {"slug":"change-liquor-supplier","keyword":"주류도매상 변경","cat":"가이드",
   "title":"거래 중인 주류도매업체를 바꿔도 되나요?",
   "angle":"거래처 변경 가능 여부·절차·주의점, 현재 거래처 제외 비교"},
  {"slug":"bar-restaurant-opening-liquor","keyword":"신규 식당 주류 발주","cat":"가이드",
   "title":"신규 식당, 첫 주류 발주는 어떻게 준비하나요?",
   "angle":"창업 매장 첫 주류 발주 순서·준비물·수량 잡는 법"},
  {"slug":"draft-beer-machine-support","keyword":"생맥주 기계 무상지원","cat":"가이드",
   "title":"생맥주 기계는 무상으로 지원받을 수 있나요?",
   "angle":"생맥주 기계 무상/임대 지원 조건, 계약 전 확인할 점"},
  {"slug":"liquor-wholesale-license-legal","keyword":"주류 납품 합법","cat":"가이드",
   "title":"마트에서 산 술을 가게에서 팔아도 되나요?",
   "angle":"영업용 주류의 합법 납품 경로, 재판매 불법 여부, 면허"},
  {"slug":"business-soju-price","keyword":"업소용 소주 가격","cat":"가이드",
   "title":"업소용 소주 가격은 어떻게 정해지나요?",
   "angle":"업소용 소주 납품단가 구조와 결정 요인, 비교 방법"},
  {"slug":"business-beer-price","keyword":"업소용 맥주 가격","cat":"가이드",
   "title":"업소용 맥주 가격은 어떻게 정해지나요?",
   "angle":"병맥주·생맥주 납품가 차이와 결정 요인"},
  {"slug":"gogitjip-liquor-supply","keyword":"고깃집 주류납품","cat":"가이드",
   "title":"고깃집 주류납품, 어떻게 골라야 하나요?",
   "angle":"고깃집 소주·맥주 납품 기준, 단가 외에 봐야 할 조건"},
  {"slug":"chicken-draft-beer-supplier","keyword":"치킨집 생맥주 업체","cat":"가이드",
   "title":"치킨집 생맥주 업체는 어떻게 고르나요?",
   "angle":"치킨집 생맥주 납품·기계·케그 기준"},
]

def read(p, default=""):
    try: return pathlib.Path(p).read_text(encoding="utf-8")
    except Exception: return default

def published_slugs():
    log = read(BLOG / "_발행로그.md")
    posts = json.loads(read(BLOG / "posts.json", "[]"))
    s = set(p.get("slug") for p in posts)
    for m in re.finditer(r"\|\s*([a-z0-9\-]+)\s*\|\s*$", log, re.M): s.add(m.group(1))
    for m in re.finditer(r"([a-z0-9\-]{6,})\s*\|?\s*$", log, re.M): s.add(m.group(1))
    return s

def recent_post_count(days=7):
    posts = json.loads(read(BLOG / "posts.json", "[]"))
    cut = TODAY - datetime.timedelta(days=days)
    n = 0
    for p in posts:
        try:
            d = datetime.date.fromisoformat(p.get("date",""))
            if d >= cut: n += 1
        except Exception: pass
    return n

def should_publish():
    # 룰북 0장: 주 5회, 매일 금지
    if recent_post_count(7) >= 5:
        return False, "최근 7일 5건 도달"
    # 약 7분의 2 확률로 오늘은 건너뜀 (랜덤)
    if random.random() < (2/7):
        return False, "랜덤 스킵(어뷰징 방지)"
    return True, "ok"

def gemini():
    from google import genai
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"])

TEXT_MODELS = [TEXT_MODEL, "gemini-3.8-flash", "gemini-flash-latest", "gemini-2.5-flash"]

def gen_text(client, topic):
    prompt = f"""너는 '주류찾자'를 운영하는 ㈜인케이션의 블로그 에디터다. 식당·술집 사장님 대상 고품질 정보 글을 쓴다.
주제: {topic['title']}  (핵심 키워드: {topic['keyword']})
관점: {topic['angle']}

반드시 지킬 규칙:
- 소제목(H2)은 '사장님이 실제로 묻는 질문' 형태로 3~4개.
- 각 소제목의 '첫 문장(answer)'은 그 질문에 완전히 답하는 결론 한 문장.
- 수치를 쓸 땐 기준 시점·출처를 함께. (예: "{STAT_LINE}의 주류도매업체")
- 지시어(이것/위 내용/앞서) 최소화. 한 문단만 떼어 읽어도 뜻이 통하게.
- 과장(최저가 보장 등) 금지. 주류찾자는 판매·중개 당사자가 아니라 정보 전달·매칭 플랫폼.
- 전문적이되 '~해요/~입니다' 섞인 따뜻한 설명체.
- **통계 수치를 지어내지 마라.** 업체 수·시장규모·점유율 같은 숫자가 필요하면 오직 '{STAT_LINE}의 전국 주류도매업체'라는 표현만 사용하라. 그 외에 '약 N,NNN곳', 'N여 곳', '국세청 통계포털 2024년 기준 N곳' 같은 임의의 수치·연도별 통계는 절대 쓰지 마라. 2026년이 아닌 과거 연도(2023·2024 등)를 기준 시점으로 제시하지 마라. 허용되는 유일한 공식 수치는 '{STAT_LINE}'뿐이다.
- 단, 숫자 없는 제도 설명(예: "국세청 고시에 따라 출고가 기준이 정해진다")은 괜찮다. 수치만 지어내지 않으면 된다.
- 가짜 후기·가상 인물 인용 금지.

아래 JSON으로만 답하라(설명 금지):
{{
 "title": "글 제목(질문형 가능, 40자 내외)",
 "meta": "검색 설명 120~150자(키워드 포함)",
 "excerpt": "목록 요약 90~130자",
 "intro": "결론부터 요약 2~3문장(핵심 수치 포함)",
 "sections": [{{"q":"질문형 소제목","answer":"그 질문에 답하는 결론 한 문장","body":"3~5문장 본문(근거·구체설명)"}}],
 "table": {{"head":["확인 항목","이것만은 꼭 체크"],"rows":[["항목","설명"],["항목","설명"]]}},
 "faq": [{{"q":"자주 묻는 질문","a":"결론 먼저, 이어서 근거·예외 2~3문장"}}],
 "quote": "핵심을 찌르는 한 줄 인용",
 "img": "이 글만의 히어로 장면을 영문 1~2문장으로. 소주잔·맥주잔 마스코트가 '이 글 주제에 맞는 구체적 행동'을 하는 서로 다른 장면(예: 저울로 비교, 돋보기로 박스 살펴보기, 개업 카운터에서 첫 발주 받기, 금화로 가격 비교 등). 글마다 포즈·소품·구도가 달라야 함. 텍스트·숫자·실제 사람·실사 창고 금지."
}}
sections 3~4개, faq 3개, table rows 4~5개로."""
    from google.genai import types
    last = None
    for m in TEXT_MODELS:
        try:
            r = client.models.generate_content(model=m, contents=[prompt],
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.6))
            txt = re.sub(r"^```(json)?|```$", "", (r.text or "").strip()).strip()
            return json.loads(txt)
        except Exception as e:
            last = e
    raise RuntimeError(f"텍스트 생성 실패: {last}")

def gen_image(client, slug, scene):
    out = BLOG / f"{slug}-hero.png"
    if os.environ.get("REUSE_IMAGE") == "1" and out.exists():
        return f"/blog/{slug}-hero.png"
    from google.genai import types
    from PIL import Image
    ref = Image.open(ROOT / "scripts" / "char-ref.png")
    # 브랜드 일관(마스코트+3D클레이+순백 스튜디오)은 유지하되, 글마다 scene을 반영해 '서로 다른' 포즈·소품·구도로 뽑는다.
    # (예전엔 scene을 안 쓰고 고정 프롬프트라 전 글 이미지가 똑같았음 → scene을 본문에 삽입.)
    # 실사 창고·선반·실제 사람·텍스트/숫자 금지.
    base = (
      "Cute 3D clay-render illustration, clean minimal editorial brand style. "
      "Feature the two brand mascot characters from the reference image: "
      "a clear glass soju-cup character holding a golden-rimmed magnifying glass, "
      "and a frothy golden beer-mug character with a handle. "
      "Keep their character design, proportions, colors and friendly happy faces consistent with the reference, "
      "but give them a clearly NEW pose and composition for this specific scene. "
      "Background: pure seamless off-white (#FAF8FC) studio backdrop, soft even studio lighting, subtle soft floor shadow. "
      "STRICTLY NO realistic warehouse, NO shelves or racks, NO real human people, NO photographic room, "
      "NO text, letters, numbers or price tags anywhere. Warm consistent 3D clay render, clean product-hero look. ")
    scene_line = (f"Scene for this article: {scene}. "
      "Compose it with distinctive props and layout so it looks clearly different from other articles.")
    prompt = base + scene_line
    last = None
    for m in IMAGE_MODELS:
        try:
            r = client.models.generate_content(model=m, contents=[prompt, ref],
                config=types.GenerateContentConfig(response_modalities=["TEXT","IMAGE"],
                    image_config=types.ImageConfig(aspect_ratio="3:2", image_size="2K")))
            for part in r.parts:
                if getattr(part, "inline_data", None):
                    part.as_image().save(out)
                    return f"/blog/{slug}-hero.png"
            last = RuntimeError(f"{m}: 이미지 파트 없음")
        except Exception as e:
            last = e
    raise RuntimeError(f"이미지 생성 실패: {last}")

def esc(s): return html.escape(str(s or ""), quote=True)

def g(d, *keys, default=""):
    """키명 변형(q/question, a/answer 등) 모두 수용."""
    for k in keys:
        v = d.get(k)
        if v: return v
    return default

def build_html(topic, c, img_path):
    slug = topic["slug"]; url = f"{SITE}/blog/{slug}"
    alt = f"{topic['keyword']} 관련 일러스트 — 주류찾자"
    secs = ""
    for i,s in enumerate(c["sections"]):
        secs += (f'\n  <h2 id="s{i}">{esc(g(s,"q","question","title"))}</h2>'
                 f'\n  <p class="answer">{esc(g(s,"answer","a"))}</p>'
                 f'\n  <p>{esc(g(s,"body","text","content"))}</p>')
    toc = "".join(f'<a href="#s{i}">{esc(g(s,"q","question","title"))}</a>' for i,s in enumerate(c["sections"]))
    toc += '<a href="#faq">자주 묻는 질문</a>'
    tb = c.get("table") or {}
    head = tb.get("head") or ["확인 항목","설명"]
    rows = "".join("<tr>"+"".join("<td>"+esc(x)+"</td>" for x in (r if isinstance(r,(list,tuple)) else [r]))+"</tr>" for r in tb.get("rows",[]))
    thead = "<tr>"+"".join("<th>"+esc(h)+"</th>" for h in head)+"</tr>"
    faq = c.get("faq") or []
    faqs = "".join(f'<details><summary>{esc(g(f,"q","question"))}</summary><div class="a">{esc(g(f,"a","answer"))}</div></details>' for f in faq)
    faq_ld = json.dumps({"@context":"https://schema.org","@type":"FAQPage","mainEntity":[
        {"@type":"Question","name":g(f,"q","question"),"acceptedAnswer":{"@type":"Answer","text":g(f,"a","answer")}} for f in faq]}, ensure_ascii=False)
    title = g(c,"title",default=topic["title"]); meta = g(c,"meta","description",default=title); intro = g(c,"intro","summary")
    art_ld = json.dumps({"@context":"https://schema.org","@type":"Article","headline":title,
        "datePublished":TODAY_STR,"image":[SITE+img_path],
        "author":{"@type":"Organization","name":"주식회사 인케이션"},
        "publisher":{"@type":"Organization","name":"주식회사 인케이션","logo":{"@type":"ImageObject","url":SITE+"/favicon-512.png"}},
        "mainEntityOfPage":url}, ensure_ascii=False)
    tmpl = read(ROOT / "scripts" / "post_template.html")
    return (tmpl
        .replace("{{TITLE}}", esc(title))
        .replace("{{META}}", esc(meta))
        .replace("{{DATE_KO}}", TODAY_KO)
        .replace("{{IMG}}", img_path).replace("{{IMG_ABS}}", SITE+img_path).replace("{{ALT}}", esc(alt))
        .replace("{{INTRO}}", esc(intro))
        .replace("{{BRAND}}", BRAND_LINE).replace("{{STAT}}", STAT_LINE)
        .replace("{{TOC}}", toc).replace("{{SECTIONS}}", secs)
        .replace("{{THEAD}}", thead).replace("{{ROWS}}", rows)
        .replace("{{QUOTE}}", esc(g(c,"quote","pullquote",default="계약하기 전에, 주류찾자."))).replace("{{FAQS}}", faqs)
        .replace("{{ART_LD}}", art_ld).replace("{{FAQ_LD}}", faq_ld)
        .replace("{{URL}}", url))

def update_manifest(topic, c, img_path):
    posts = json.loads(read(BLOG / "posts.json", "[]"))
    posts = [p for p in posts if p.get("slug") != topic["slug"]]
    posts.insert(0, {"slug":topic["slug"],"title":g(c,"title",default=topic["title"]),"date":TODAY_STR,
                     "category":topic["cat"],"excerpt":g(c,"excerpt","meta","intro",default=topic["title"]),"cover":img_path})
    (BLOG/"posts.json").write_text(json.dumps(posts, ensure_ascii=False, indent=2), encoding="utf-8")
    # 사이트맵(이미지+lastmod 포함)
    urls = [f'  <url><loc>{SITE}/</loc><lastmod>{TODAY_STR}</lastmod><changefreq>weekly</changefreq><priority>1.0</priority></url>',
            f'  <url><loc>{SITE}/blog</loc><lastmod>{TODAY_STR}</lastmod><changefreq>daily</changefreq><priority>0.8</priority></url>']
    for p in posts:
        iu = SITE+p["cover"]
        urls.append(f'  <url><loc>{SITE}/blog/{p["slug"]}</loc><lastmod>{p.get("date",TODAY_STR)}</lastmod><changefreq>monthly</changefreq><priority>0.7</priority>'
                    f'<image:image><image:loc>{esc(iu)}</image:loc><image:title>{esc(p["title"])}</image:title></image:image></url>')
    sm = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
          'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n' + "\n".join(urls) + "\n</urlset>\n")
    (BLOG/"sitemap.xml").write_text(sm, encoding="utf-8")
    (ROOT/"sitemap.xml").write_text(sm, encoding="utf-8")
    (ROOT/"posts.json").write_text(json.dumps(posts, ensure_ascii=False, indent=2), encoding="utf-8")
    # 발행로그
    logp = BLOG/"_발행로그.md"
    log = read(logp) or "# 인케이션 인사이트 발행 로그\n\n| 발행일 | 카테고리 | 주제/대표키워드 | 슬러그 |\n|---|---|---|---|\n"
    log += f"| {TODAY_STR} | {topic['cat']} | {topic['keyword']}(대표) | {topic['slug']} |\n"
    logp.write_text(log, encoding="utf-8")

def all_text(c):
    parts = [g(c,"intro","summary"), g(c,"title"), g(c,"meta")]
    for s in c.get("sections",[]): parts += [g(s,"q","question","title"), g(s,"answer","a"), g(s,"body","text","content")]
    for f in c.get("faq",[]): parts += [g(f,"q","question"), g(f,"a","answer")]
    for r in (c.get("table") or {}).get("rows",[]): parts += list(r) if isinstance(r,(list,tuple)) else [r]
    return " ".join(str(p) for p in parts)

def fabrication_hits(c):
    """날조 '수치' 탐지(룰북 §2·원칙8). 숫자 없는 제도 설명(예: '국세청 고시')은 허용.
    차단 대상: 통계 인용 자체를 드러내는 표현, 과거 연도 기준 수치, 869 아닌 업체 수."""
    t = all_text(c)
    hits = []
    # 통계 인용 tell (숫자 동반 여부와 무관하게 출처 날조 위험 높음)
    for bad in ["통계포털","통계청","통계자료","국세통계"]:
        if bad in t: hits.append(bad)
    # 과거 연도를 '기준'으로 제시 (2018~2025년 기준/말/현재 등)
    for m in re.finditer(r"20(1[89]|2[0-5])\s*년\s*(기준|말|현재|에는|부터|까지|동안|자료)", t):
        hits.append(m.group(0).strip())
    # 869 아닌 'N곳/N개 업체/N개 도매' 류 임의 수치 (한 자리 수는 제외: '3곳 비교' 등 정상 표현)
    for m in re.finditer(r"([0-9][0-9,\.]{1,7})\s*(여\s*)?(곳|개(?:의)?\s*(?:업체|도매))", t):
        num = m.group(1).replace(",","").replace(".","")
        if num not in ("869",) and len(num) >= 2: hits.append(m.group(0).strip())
    return hits

def main():
    if os.environ.get("FORCE") != "1":
        ok, why = should_publish()
        if not ok:
            print("SKIP", why); return
    done = published_slugs()
    topic = next((t for t in QUEUE if t["slug"] not in done), None)
    if not topic:
        print("SKIP 미발행 주제 없음(큐 소진)"); return
    client = gemini()
    # 품질·날조 게이트를 통과하는 원고를 얻을 때까지 최대 3회 재생성
    c = None
    for attempt in range(3):
        cand = gen_text(client, topic)
        if len(cand.get("sections",[]))<3 or not cand.get("table") or len(cand.get("faq",[]))<2 or len(cand.get("intro",""))<40:
            print(f"재시도{attempt+1}: 품질게이트 미달"); continue
        fh = fabrication_hits(cand)
        if fh:
            print(f"재시도{attempt+1}: 날조수치 탐지 {', '.join(fh[:4])}"); continue
        c = cand; break
    if c is None:
        print("SKIP 3회 재생성 모두 게이트 미통과"); return
    try:
        fallback_scene = f"the mascots act out '{topic['angle']}' (keyword: {topic['keyword']}) with distinctive props relevant to that topic"
        img_path = gen_image(client, topic["slug"], c.get("img") or fallback_scene)
    except Exception as e:
        print("SKIP 이미지 실패:", e); return
    (BLOG/f"{topic['slug']}.html").write_text(build_html(topic, c, img_path), encoding="utf-8")
    update_manifest(topic, c, img_path)
    print("CREATED", topic["slug"])

if __name__ == "__main__":
    try:
        random.seed()
        main()
    except Exception as e:
        # 예상치 못한 오류는 워크플로우를 '실패(빨강)'로 만들어 GitHub가 메일 알림 보내게 함.
        # 정상 스킵(랜덤/주5회/큐소진)은 main()이 정상 반환하므로 여기 안 옴.
        print("ERROR", repr(e)); sys.exit(1)
