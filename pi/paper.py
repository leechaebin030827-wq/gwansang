"""800×480 DSI, 240×135 TFT, 384-dot thermal paper and desktop monitor."""

import math

from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont, ImageOps
from reading import ASSETS, TOPICS, READING_SECONDS, reading_part

import numpy as np

INK = "#100B1D"
WHITE = "#FFFFFF"
PAPER = "#FFFCEC"
RED = "#F12510"
YELLOW = "#FFF600"
LIME = "#4FFF19"
GRAY = "#61626B"


@lru_cache(maxsize=90)
def font(size, style="sans"):
    names = {
        "sans": "NanumGothic-Bold.ttf",
        "title": "ChosunGs.TTF",
        "mono": "IBMPlexMono-Medium.ttf",
    }
    return ImageFont.truetype(str(ASSETS / names[style]), size)


def label(draw, x, y, text, size=18, color=INK, style="sans", anchor="lm"):
    draw.text((x, y), text, fill=color, font=font(size, style), anchor=anchor)


def paragraph(draw, x, y, text, size, width, spacing, color=INK, style="sans"):
    line = ""
    for word in text.split():
        candidate = (line + " " + word).strip()
        if line and draw.textlength(candidate, font=font(size, style)) > width:
            label(draw, x, y, line, size, color, style)
            line = word
            y += spacing
        else:
            line = candidate
    label(draw, x, y, line, size, color, style)
    return y


def dashed(draw, x, y, end, color=GRAY):
    for k in range(x, end, 10):
        draw.line((k, y, k + 4, y), fill=color)


def actions(s):
    return {
        "home": ("촬영 시작", "주제 변경"),
        "live": ("촬영하기" if s.ready else "얼굴 맞추기", "주제 변경"),
        "count": ("", "촬영 취소"),
        "review": ("다시 찍기", "관상 보기"),
        "reading": ("", ""),
        "result": (
            ("눈·코·입 풀이", "오늘의 처방", "새로 시작")[s.result_page],
            "출력 미리보기" if s.demo else "한 장 인쇄",
        ),
        "printing": ("", ""),
        "printed": ("새로 시작", "닫기"),
        "paper": (
            "처음으로",
            "아래로 보기" if s.page < s.last_sheet else ("닫기" if s.demo else "결과로 돌아가기"),
        ),
        "fault": ("처음으로", "다시 연결"),
        "unsure": ("처음으로", "결과로 돌아가기"),
        "camera_error": ("처음으로", "다시 연결"),
    }[s.phase]


@lru_cache(maxsize=1)
def sky():
    # A static, grainy sky made from multiple scales of value noise.
    rng = np.random.default_rng(1998)
    y = np.linspace(0, 1, 480)[:, None, None]
    base = (1 - y) * np.array([152, 209, 254]) + y * np.array([9, 100, 255])
    field = np.zeros((480, 800))
    for scale, weight in [(160, 1), (78, 0.63), (39, 0.34), (17, 0.19), (6, 0.09), (3, 0.04)]:
        plane = rng.normal(size=(480 // scale + 1, 800 // scale + 1)).astype("float32")
        field += (
            np.asarray(Image.fromarray(plane).resize((800, 480), Image.Resampling.BICUBIC)) * weight
        )
    mask = np.clip((field - 0.25) * 0.68, 0, 0.94)[:, :, None]
    rgb = base * (1 - mask) + mask * 255 + rng.normal(0, 6, (480, 800, 1))
    return Image.fromarray(np.clip(rgb, 0, 255).astype("uint8"))


@lru_cache(maxsize=1)
def sheet():
    return Image.open(ASSETS / "committee.png").convert("RGBA")


@lru_cache(maxsize=40)
def toy(which, w):
    src = sheet()
    cw, ch = src.width // 2, src.height // 2
    x, y = which % 2 * cw, which // 2 * ch
    piece = src.crop((x, y, x + cw, y + ch))
    return piece.resize((w, round(w * ch / cw)), Image.Resampling.LANCZOS)


def floatie(im, which, x, y, width, age):
    obj = toy(which, width)
    im.paste(obj, (x, y + int(math.sin(age * 2.5 + which) * 5)), obj)


def word(d, x, y, text, size, color=YELLOW, edge=INK, anchor="mm"):
    f = font(size, "title")
    outline = max(1, size // 27)
    for dx, dy, c in [(4, 5, edge), (0, 0, color)]:
        d.text(
            (x + dx, y + dy),
            text,
            font=f,
            fill=c,
            stroke_width=outline,
            stroke_fill=edge,
            anchor=anchor,
        )


def stage(d, text, x, y, w):
    d.rectangle((x, y, x + w, y + 29), fill="#000079", outline=WHITE)
    label(d, x + 9, y + 14, text, 17, WHITE)
    label(d, x + w - 12, y + 14, "오리 도사 감정소", 16, YELLOW, "title", "rm")


def button(d, box, fill):
    x, y, u, v = box
    d.rectangle(box, fill, outline=INK, width=2)
    d.line([(x + 2, v - 2), (x + 2, y + 2), (u - 2, y + 2)], WHITE, 3)
    d.line([(u - 3, y + 3), (u - 3, v - 3), (x + 3, v - 3)], "#59516D", 3)


def stamp(photo):
    im = Image.new("RGB", (236, 272), YELLOW)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 235, 271), outline=INK, width=3)
    mono = ImageOps.fit(photo, (216, 216)).convert("1").convert("L")
    im.paste(ImageOps.colorize(mono, "#0C0631", "#FBF8F1"), (10, 10))
    label(d, 118, 248, "금 일 의 관 상", 20, INK, "title", "mm")
    return im


def vertical(d, x, y, title, step, size, color):
    for i, c in enumerate(title):
        label(d, x, y + i * step, c, size, color, "title", "mm")


def home(im, d, s, age):
    d.rectangle((0, 0, 35, 413), RED)
    d.rectangle((36, 0, 81, 413), YELLOW)
    vertical(d, 18, 26, "오리도사직접감정", 44, 25, WHITE)
    vertical(d, 59, 26, "얼굴하나면됩니다", 44, 33, INK)
    floatie(im, 1, 112, 21, 104, age)
    floatie(im, 2, 375, 4, 111, age)
    floatie(im, 0, 493, 24, 298, age)
    floatie(im, 3, 639, 306, 108, age)
    d.ellipse((228, 21, 358, 81), "#FF65CB", INK, 2)
    label(d, 293, 51, "복비 0 원", 22, INK, "title", "mm")
    word(d, 301, 160, "관상우체국", 77)
    word(d, 309, 243, "얼굴 좀 봅시다.", 47, WHITE)
    button(d, (111, 303, 602, 365), "#CBC9D2")
    for i, topic in enumerate(TOPICS):
        x = 119 + i * 158
        if i == s.topic:
            d.rectangle((x, 311, x + 154, 355), LIME, INK, width=2)
        label(d, x + 77, 333, topic, 24, INK, "title", "mm")
    d.rectangle((110, 376, 597, 403), INK)
    label(d, 353, 390, "재미로만 보시오.  끝나면 사진은 지워지오.", 17, WHITE, "title", "mm")


PLAN_OK = (184, 397, 616, 458)


def plans(im, d, age):
    # One confirmation only. The three offers are a visual gag.
    d.rectangle((20, 21, 790, 476), INK)
    button(d, (11, 10, 782, 468), "#D4D1DD")
    stage(d, "관상 AI   /   감정 완료", 19, 18, 754)
    label(d, 400, 78, "귀하의 팔자, 어디까지 보시겠소?", 32, INK, "title", "mm")
    offers = (
        ("기본", "월 0원", "눈치껏 한쪽 눈만", "좋은 말 위주로 풀이", "#FFFCEC", 1),
        ("프로", "월 9,900원", "눈·코·입 정밀 풀이", "오늘의 처방까지", "#FFF600", 0),
        ("울트라", "월 99,000원", "전생까지 무제한 조회", "조상님과 1:1 상담", "#FFE4F4", 3),
    )
    for i in (0, 2, 1):
        title, price, line1, line2, fill, mascot = offers[i]
        pro = i == 1
        card = Image.new("RGBA", (268, 260))
        c = ImageDraw.Draw(card)
        top = 3 if pro else 20
        bottom = 250 if pro else 235
        edge = 3 if pro else 16
        c.rectangle((edge+5, top+5, 271-edge, bottom+5), INK)
        c.rectangle((edge, top, 266-edge, bottom), "#FFBB13" if pro else fill, INK, 3)
        if pro:
            c.rectangle((9, 9, 257, 244), "#FFF56B", "#FFFDDE", 3)
            c.ellipse((92, 19, 174, 101), "#BD5400", INK, 3)
            c.ellipse((92, 14, 174, 96), "#FFCB06", INK, 3)
            c.ellipse((99, 21, 167, 89), "#FFDF36", "#DA8100", 3)
            c.arc((97, 19, 169, 91), 194, 290, WHITE, 4)
            c.line([(111,38),(122,73),(133,43),(144,73),(155,38)], INK, 5, joint="curve")
            for y in (51,59):
                c.line((108,y,158,y), INK, 3)
            for j, (x,y) in enumerate(((38,65),(67,37),(197,49),(227,73),(51,100),(209,101))):
                r = round(9 + 5 * math.sin(age*5 + j*2))
                c.polygon([(x+dx*r,y+dy*r) for dx,dy in
                           ((0,-1.3),(.25,-.25),(1,0),(.25,.25),(0,1.3),(-.25,.25),(-1,0),(-.25,-.25))],
                          WHITE if j%2 else YELLOW, INK, 2)
            c.rectangle((75, 93, 191, 120), INK)
            label(c, 133, 106, "도사 추천  PRO", 16, YELLOW, "sans", "mm")
        else:
            floatie(card, mascot, 104, 27, 58, age)
            label(c, 133, 100, title, 21, INK, "title", "mm")
        label(c, 133, 148 if pro else 139, price, 40 if pro else 33, RED if pro else INK, "title", "mm")
        dashed(c, edge+15, 177 if pro else 162, 251-edge)
        for y, line in ((185, line1), (212, line2)):
            label(c, 133, y + (13 if pro else 0), line, 18, INK, "sans", "mm")
        if pro and age < .65:
            t = max(0, age/.65)
            scale = 1 + 2.7*(t-1)**3 + 1.7*(t-1)**2
            card = card.resize((max(1,round(268*scale)), max(1,round(260*scale))), Image.Resampling.BILINEAR)
        im.paste(card, (400+(i-1)*249-card.width//2, 224-card.height//2), card)
    label(d, 400, 369, "농담이오! 오늘은 도사가 쏩니다. 결제 없이 0원", 22, INK, "title", "mm")
    button(d, PLAN_OK, LIME)
    label(d, 400, 427, "오케이!   결과 보기", 27, INK, "title", "mm")


def main_display(s, t):
    im = sky().copy()
    d = ImageDraw.Draw(im)
    phase = s.phase
    age = t - s.entered
    if phase == "plans":
        plans(im, d, age)
        return im
    if phase in ("live", "count"):
        camera_view(im, d, s, age)
        return im
    if phase == "home":
        home(im, d, s, age)
    else:
        stage(
            d,
            "관상우체국  /  " + TOPICS[s.topic] + "    " + (" [ 견본 ]" if s.demo else ""),
            20,
            10,
            760,
        )
    if phase in ("review", "reading"):
        button(d, (19, 52, 374, 407), "#D4D1DD")
        square = s.photo.crop((80, 0, 560, 480)).resize((338, 338))
        im.paste(square, (27, 60))
        if phase == "review":
            title = "이분 맞소?"
            caption = "본인이면 OK를 누르시오."
            desc = "억울하게 나왔으면 트리거를 당기시오."
            floatie(im, 0, 517, 48, 152, age)
        else:
            part = reading_part(age)
            title = ["눈치 보는 중", "코끝 감정 중", "입복 보는 중"][part]
            _, caption, desc = s.letter.details[part]
            floatie(im, part + 1, 508, 47, 163, age)
            for i, (x, y) in enumerate(s.face[4:].reshape(5, 2)):
                px, py = 27 + (x - 80) * 338 / 480, 60 + y * 338 / 480
                active = i in ((0, 1), (2,), (3, 4))[part]
                d.ellipse((px - 7, py - 7, px + 7, py + 7), LIME if active else RED, INK, 2)
            scan = 61 + int(336 * min(1, age / READING_SECONDS))
            d.line((28, scan, 364, scan), YELLOW, 2)
        word(d, 590, 243, title, 47)
        button(d, (388, 297, 785, 399), "#E2DBFF")
        label(d, 586, 327, caption, 21, INK, "title", "mm")
        label(
            d,
            586,
            368,
            desc,
            20 if phase == "reading" else 17,
            INK,
            "title" if phase == "reading" else "sans",
            "mm",
        )
    elif phase == "result" and s.result_page:
        card = s.letter
        if s.result_page == 1:
            word(d, 400, 79, "눈·코·입 감정서", 34)
            for i, (part, observation, reading) in enumerate(card.details):
                y = 104 + i * 76
                button(d, (21, y, 778, y + 72), ("#FFF9D8", "#EFEDFF", "#FFE5F1", "#D9FFE4")[i])
                floatie(im, (i + 1) % 4, 38, y + 4, 62, age)
                label(d, 136, y + 36, part, 25, INK, "title", "mm")
                label(d, 176, y + 20, card.measurements[i], 18, "#403471")
                label(d, 176, y + 50, observation + " " + reading, 20, INK, "title")
        else:
            word(d, 400, 79, "오리 도사의 오늘 처방", 34)
            for i, (title, body) in enumerate(
                zip(("이때요", "해 볼 일", "조심할 일"), card.advice)
            ):
                y = 108 + i * 99
                button(d, (21, y, 778, y + 91), "#FFF9D8")
                d.rectangle((34, y + 10, 164, y + 80), (LIME, YELLOW, "#FF7DA9")[i])
                label(d, 99, y + 45, title, 22, INK, "title", "mm")
                long = font(23, "title").getlength(body) > 572
                paragraph(d, 181, y + (29 if long else 45), body, 23, 572, 33, INK, "title")
    elif phase == "result":
        card = s.letter
        im.paste(s.stamp, (31, 78))
        d.rectangle((31, 359, 267, 397), INK)
        label(d, 149, 378, "총평    1 / 3", 19, YELLOW, "title", "mm")
        d.rectangle((291, 65, 657, 103), LIME, INK, 2)
        label(d, 474, 84, card.lead_text, 18, INK, "title", "mm")
        floatie(im, 0, 667, 43, 108, age)
        word(d, 527, 166, card.title, 40)
        button(d, (288, 210, 780, 340), "#FEF9D8")
        paragraph(d, 306, 231, card.body, 22, 451, 29, INK, "title")
        d.rectangle((288, 356, 780, 397), "#FA70DB", INK, 2)
        label(
            d,
            534,
            376,
            "길한 색 " + card.color + "   /   부적 " + card.charm,
            20,
            INK,
            "title",
            "mm",
        )
    elif phase == "paper":
        offset = (s.receipt.height - 340) * s.page // max(1, s.last_sheet)
        im.paste(s.receipt.crop((0, offset, 384, offset + 340)).convert("RGB"), (23, 57))
        floatie(im, 0, 509, 46, 175, age)
        word(d, 598, 256, "관상 영수증", 43)
        button(d, (421, 305, 777, 393), "#C9C8C8")
        label(
            d,
            598,
            331,
            "견본은 종이를 아끼오." if s.demo else "결과 화면에서 OK로 인쇄하시오.",
            18,
            INK,
            "title",
            "mm",
        )
        label(d, 598, 368, f"0{s.page+1} / 0{s.last_sheet+1}", 17, INK, "mono", "mm")
    elif phase != "home":
        heading, desc = {
            "printing": ("천기를 누설하는 중", s.message),
            "printed": ("복을 뜯어 가시오!", "다음 분 오시기 전에 얼른 챙기시오."),
            "camera_error": ("천리안이 막혔소", s.message),
            "fault": ("프린터가 파업했소", s.message),
            "unsure": ("종이부터 보시오", s.message),
        }[phase]
        floatie(im, 0, 301, 48, 192, age)
        word(d, 400, 268, heading, 51)
        button(d, (84, 328, 716, 391), "#D1CFDB")
        label(d, 400, 360, desc, 20, INK, anchor="mm")
    remaining = s.timeout() - age
    if remaining <= 10 and phase != "printing":
        label(d, 550, 25, f"{math.ceil(remaining)}초 후 초기화", 16, YELLOW, anchor="mm")
    a, b = actions(s)
    d.rectangle((0, 412, 799, 479), INK)
    for i, (cap, title) in enumerate([("트리거", a), ("OK", b)]):
        if not title:
            continue
        x = 3 + i * 399
        fill = YELLOW if i else LIME
        button(d, (x, 414, x + 394, 477), fill)
        d.rectangle((x + 13, 426, x + 104, 464), INK)
        label(d, x + 58, 445, cap, 20, WHITE, "title", "mm")
        label(d, x + 244, 445, title, 27, INK, "title", "mm")
    if not (a or b):
        label(d, 400, 445, "잠 시 만   기 다 리 시 오  .  .  .", 23, YELLOW, "title", "mm")
    return im


def camera_view(im, d, s, age):
    if s.photo is None:
        d.rectangle((0, 0, 799, 479), INK)
        label(d, 400, 240, "천리안을 여는 중이오", 37, YELLOW, "title", "mm")
        return
    gray = s.photo.convert("L").crop((0, 48, 640, 432)).resize((800, 480))
    im.paste(ImageOps.colorize(gray, "#0D1017", "#F6F6F4"), (0, 0))
    guide = "#F02412"
    # The OV5647 preview and all five landmarks share this single transform.
    for x, dx in ((19, 1), (780, -1)):
        for y, dy in ((17, 1), (462, -1)):
            d.line([(x, y + dy * 33), (x, y), (x + dx * 33, y)], guide, 3)
    d.ellipse((234, 47, 566, 435), outline=guide, width=3)
    if s.face is not None:
        for i, (x, y) in enumerate(s.face[4:].reshape(5, 2)):
            cx, cy = x * 1.25, (y - 48) * 1.25
            d.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), YELLOW if i == 2 else guide, INK, 1)
    else:
        for x, y in [(341, 197), (459, 197), (354, 311), (446, 311)]:
            d.ellipse((x - 5, y - 5, x + 5, y + 5), outline=guide, width=2)
        d.ellipse((392, 246, 408, 262), YELLOW, guide, 2)
    if s.phase == "count":
        word(d, 122, 204, str(max(1, math.ceil(3 - age))), 132)
        word(d, 664, 226, "꼼짝 마시오.", 30, WHITE)
        d.rectangle((569, 399, 762, 444), INK)
        label(d, 666, 421, "OK   촬영 취소", 21, YELLOW, "title", "mm")
    else:
        d.rectangle((38, 32, 217, 73), INK)
        label(d, 128, 52, TOPICS[s.topic], 24, YELLOW, "title", "mm")
        word(d, 400, 373, s.hint, 23, WHITE)
        floatie(im, 0, 615, 53, 145, age)
        d.rectangle((38, 401, 232, 445), INK)
        label(
            d,
            135,
            423,
            "트리거  3초 촬영" if s.ready else "얼굴을 맞추시오",
            21,
            LIME if s.ready else WHITE,
            "title",
            "mm",
        )
        d.rectangle((569, 401, 762, 445), INK)
        label(d, 666, 423, "OK   주제 변경", 21, YELLOW, "title", "mm")


def small_display(s, t):
    im = Image.new("RGB", (240, 135), "#050406")
    d = ImageDraw.Draw(im)
    age = t - s.entered
    if s.phase == "home":
        floatie(im, 0, 0, 9, 113, age)
        label(d, 173, 43, "오리 도사", 22, YELLOW, "title", "mm")
        label(d, 173, 86, ["영업 중", "인연 모집", "일단 출근"][s.topic], 20, WHITE, "title", "mm")
    elif s.phase == "plans":
        label(d, 120, 43, "복비 0원", 30, YELLOW, "title", "mm")
        label(d, 120, 92, "노란 버튼을 눌러요", 21, WHITE, "title", "mm")
    elif s.phase == "live":
        if s.ready:
            label(d, 120, 68, "READY", 36, LIME, "mono", "mm")
        else:
            text = "TRY AGAIN" if s.photo else "WAIT"
            label(d, 120, 68, text, 29, "#FF4A2F", "mono", "mm")
    elif s.phase == "count":
        number = max(1, math.ceil(3 - age))
        d.arc((68, 15, 172, 119), -90, 270 - 360 * (age % 1), RED, 6)
        label(d, 120, 68, str(number), 62, YELLOW, "mono", "mm")
    elif s.phase == "result" and s.result_page:
        floatie(im, 0, 5, 15, 103, age)
        label(d, 172, 45, ("감정서", "처방전")[s.result_page - 1], 23, YELLOW, "title", "mm")
        label(d, 172, 86, f"{s.result_page+1} / 3", 22, WHITE, "mono", "mm")
    elif s.phase in ("review", "reading", "result", "paper"):
        if s.phase == "reading":
            part = reading_part(age)
            floatie(im, part + 1, 6, 14, 105, age)
            label(d, 172, 48, ["두 눈", "코끝", "입매"][part], 30, WHITE, "title", "mm")
            label(d, 172, 88, "감정 중", 21, YELLOW, "title", "mm")
        else:
            pic = s.letter.portrait if s.letter else s.photo.crop((80, 0, 560, 480))
            mono = ImageOps.fit(ImageOps.autocontrast(pic.convert("L")), (123, 123)).convert("1")
            im.paste(mono, (6, 6))
            label(d, 184, 43, "판 정" if s.letter else "본인", 22, YELLOW, "title", "mm")
            label(d, 184, 87, s.letter.symbol if s.letter else "맞소?", 19, WHITE, "title", "mm")
    else:
        text = {"printing": "PRINTING", "printed": "DONE"}.get(s.phase, "TRY AGAIN")
        color = {"printing": YELLOW, "printed": LIME}.get(s.phase, "#FF4A2F")
        label(d, 120, 68, text, 28, color, "mono", "mm")
    return im


MAIN_X, MAIN_Y = 275, 91
DESKTOP_SIZE = (1110, 742)
OK_CENTER = (555, 686)


@lru_cache(maxsize=1)
def housing():
    # Mac simulator: the left window, lamps, strip and grip follow the scanner photo.
    w, h = DESKTOP_SIZE
    canvas = Image.new("RGB", (w, h), "#202127")
    rng = np.random.default_rng(19)
    y, x = np.mgrid[:h, :w]
    base = 192 + 20 * np.cos(x * 0.012) + 7 * np.cos(y * 2.8) + rng.normal(0, 8, (h, w)) - y * 0.062
    texture = Image.fromarray(np.clip(base[:, :, None] + [14, 11, 0], 0, 255).astype("uint8"))
    d = ImageDraw.Draw(canvas)
    for box, r in [((408, 566, 701, 850), 44), ((4, 10, 1105, 623), 83)]:
        mask = Image.new("L", (w, h))
        ImageDraw.Draw(mask).rounded_rectangle(box, r, 255)
        canvas.paste(texture, (0, 0), mask)
        d.rounded_rectangle(box, r, outline="#B4B3A7", width=3)
        d.rounded_rectangle(
            (box[0] + 5, box[1] + 6, box[2] - 5, box[3] - 5), r - 4, outline="#EEEADB", width=2
        )
    for x, y, width, height in [(MAIN_X, MAIN_Y, 800, 480), (38, 91, 210, 118)]:
        d.rounded_rectangle(
            (x - 9, y - 9, x + width + 8, y + height + 8), 9, "#544D44", "#D8D5C8", 2
        )
        d.rounded_rectangle(
            (x - 6, y - 6, x + width + 5, y + height + 5), 6, "#17161A", "#292720", 2
        )
    for x in (143, 978):
        d.rounded_rectangle((x - 10, 625, x + 10, 658), 4, "#74746D", "#161412", 2)
        for k in range(627, 650, 3):
            d.line((x - 8, k, x + 8, k), "#C6C2B8")
    for r, color in [(47, "#514C3B"), (44, "#C48700"), (40, "#FFDA00"), (36, "#FFCD00")]:
        cx, cy = OK_CENTER
        d.ellipse((cx - r, cy - r, cx + r, cy + r), color)
    d.arc((516, 647, 594, 725), 200, 331, "#FFF6A3", 3)
    label(d, 555, 686, "OK", 22, INK, "mono", "mm")
    label(d, 27, 687, "SPACE  트리거     ENTER  노란 버튼", 16, PAPER)
    label(d, 1083, 687, "D  모드 전환    P  인쇄 미리보기    ESC  종료", 15, PAPER, anchor="rm")
    return canvas


def glow(canvas, x, y, color, r):
    overlay = Image.new("RGBA", (r * 2 + 1, r * 2 + 1))
    d = ImageDraw.Draw(overlay)
    for i in range(r, 0, -2):
        alpha = int(225 * (1 - i / r) ** 2)
        d.ellipse((r - i, r - i, r + i, r + i), fill=(*color, alpha))
    canvas.paste(overlay, (x - r, y - r), overlay)


def desktop(main, mini, green, pixels, demo):
    canvas = housing().copy()
    d = ImageDraw.Draw(canvas)
    canvas.paste(main, (MAIN_X, MAIN_Y))
    canvas.paste(mini.resize((210, 118), Image.Resampling.LANCZOS), (38, 91))
    for i, rgb in enumerate(pixels):
        x = 338 + 62 * i
        if any(rgb):
            glow(canvas, x, 29, rgb, 58)
        d.rounded_rectangle((x - 7, 14, x + 7, 20), 3, rgb if any(rgb) else "#A9A89A")
    for i, (rgb, off) in enumerate([((255, 24, 2), "#5A2C20"), ((40, 255, 15), "#2A4B25")]):
        y = 325 + i * 94
        if i == green:
            glow(canvas, 143, y, rgb, 77)
        d.ellipse(
            (118, y - 25, 168, y + 25), fill=rgb if i == green else off, outline="#655E4F", width=3
        )
        if i == green:
            d.ellipse(
                (126, y - 17, 160, y + 17),
                fill="#FFDF42" if not i else "#ADFF5B",
                outline=WHITE,
                width=1,
            )
        d.arc((123, y - 20, 163, y + 20), 212, 310, WHITE if i == green else "#97846C", 2)
    label(
        d,
        27,
        719,
        "견본 모드   /   NASA SAMPLE" if demo else "실촬영 모드   /   CAMERA + S1",
        14,
        YELLOW,
    )
    return canvas


def receipt_image(letter):
    page = Image.new("L", (384, 1800), 255)
    d = ImageDraw.Draw(page)
    label(d, 192, 32, "관 상 우 체 국", 32, 0, "title", "mm")
    label(d, 192, 69, letter.day + "    /    " + letter.topic, 18, 0, "title", "mm")
    dashed(d, 12, 93, 373, 0)
    page.paste(letter.portrait.resize((184, 184)).convert("1"), (100, 110))
    oracle = toy(0, 88)
    ink = Image.new("L", oracle.size, 255)
    ink.paste(oracle.convert("L"), (0, 0), oracle.getchannel("A"))
    page.paste(ink.convert("1"), (6, 106))
    d.rectangle((95, 105, 288, 298), outline=0, width=2)
    d.ellipse((269, 241, 343, 315), fill=255, outline=0, width=3)
    d.ellipse((273, 245, 339, 311), outline=0, width=1)
    label(d, 306, 266, "오리", 19, 0, "title", "mm")
    label(d, 306, 291, "도사", 19, 0, "title", "mm")
    label(d, 192, 330, letter.lead_text, 18, 0, anchor="mm")
    label(d, 192, 376, letter.title, 32, 0, "title", "mm")
    y = paragraph(d, 16, 432, letter.body, 22, 352, 32, 0, "title")
    dashed(d, 12, y + 31, 373, 0)
    y += 64
    for measurement, (part, line, reading) in zip(letter.measurements, letter.details):
        label(d, 16, y, measurement, 18, 0)
        label(d, 16, y + 28, line, 20, 0, "title")
        label(d, 16, y + 56, reading, 20, 0, "title")
        y += 96
    dashed(d, 12, y - 10, 373, 0)
    label(d, 192, y + 22, "오리 도사의 오늘 처방", 24, 0, "title", "mm")
    y += 67
    for heading, body in zip(("이때요", "해 볼 일", "조심할 일"), letter.advice):
        label(d, 16, y, heading, 19, 0)
        y = paragraph(d, 16, y + 27, body, 20, 350, 27, 0, "title") + 45
    dashed(d, 12, y - 8, 373, 0)
    label(d, 192, y + 25, letter.color + "   ·   " + letter.charm, 23, 0, "title", "mm")
    label(d, 192, y + 71, "재미로 보시오. 반품은 안 되오.", 18, 0, "title", anchor="mm")
    return page.crop((0, 0, 384, y + 97)).point(lambda v: 255 if v > 146 else 0, "1")
