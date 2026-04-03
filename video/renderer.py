"""
토익 Part 5 영상 프레임 렌더러 — v2
요일별 컬러 테마 + 원형 타이머 + 진행 도트 + 좌측바 선택지 + 오답 취소선
"""

import numpy as np
from datetime import date
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

W, H = 1080, 1920

FONT_DIR  = Path(__file__).parent.parent / "assets" / "fonts"
FONT_EB   = str(FONT_DIR / "NanumSquareEB.ttf")
FONT_BOLD = str(FONT_DIR / "NanumSquareB.ttf")
FONT_REG  = str(FONT_DIR / "NanumSquareR.ttf")

# ── 고정 색상 ─────────────────────────────────────────────
BG        = "#0D1117"
WHITE     = "#F0F0F0"
GRAY      = "#6B7280"
GRAY_SOFT = "#9CA3AF"
DARK_CARD = "#161B27"
BORDER    = "#2A2F45"
RED       = "#EF4444"

LEVEL_COLOR = {
    "하": {"bg": "#0D2818", "border": "#22C55E", "text": "#22C55E"},
    "중": {"bg": "#271D00", "border": "#F59E0B", "text": "#F59E0B"},
    "상": {"bg": "#270D0D", "border": "#EF4444", "text": "#EF4444"},
}

# ── 요일별 테마 (월=0 … 일=6) ─────────────────────────────
THEMES = {
    0: {  # 월 — Indigo
        "accent":      "#5B8AF0",
        "accent_dim":  "#1E3A70",
        "accent_dark": "#080E1C",
        "bg_top":      "#080E1C",
        "bg_bot":      "#0D1117",
    },
    1: {  # 화 — Purple
        "accent":      "#A855F7",
        "accent_dim":  "#4B1A80",
        "accent_dark": "#100818",
        "bg_top":      "#100818",
        "bg_bot":      "#0D1117",
    },
    2: {  # 수 — Teal
        "accent":      "#00C9A7",
        "accent_dim":  "#004A3A",
        "accent_dark": "#041410",
        "bg_top":      "#041814",
        "bg_bot":      "#0D1117",
    },
    3: {  # 목 — Orange
        "accent":      "#FB923C",
        "accent_dim":  "#6A3010",
        "accent_dark": "#160A04",
        "bg_top":      "#160A04",
        "bg_bot":      "#0D1117",
    },
    4: {  # 금 — Pink
        "accent":      "#F472B6",
        "accent_dim":  "#601A3A",
        "accent_dark": "#180810",
        "bg_top":      "#180810",
        "bg_bot":      "#0D1117",
    },
    5: {  # 토 — Lime
        "accent":      "#84CC16",
        "accent_dim":  "#2E5008",
        "accent_dark": "#0C1404",
        "bg_top":      "#0C1404",
        "bg_bot":      "#0D1117",
    },
    6: {  # 일 — Gold
        "accent":      "#F7C948",
        "accent_dim":  "#7A6520",
        "accent_dark": "#161000",
        "bg_top":      "#161000",
        "bg_bot":      "#0D1117",
    },
}


def get_theme() -> dict:
    return THEMES[date.today().weekday()]


# ── 유틸 ──────────────────────────────────────────────────

def _hex_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def make_gradient_bg(top_hex: str, bot_hex: str) -> Image.Image:
    top = np.array(_hex_rgb(top_hex), dtype=float)
    bot = np.array(_hex_rgb(bot_hex), dtype=float)
    t   = np.linspace(0, 1, H).reshape(-1, 1, 1)
    arr = (top * (1 - t) + bot * t).astype(np.uint8)
    return Image.fromarray(np.broadcast_to(arr, (H, W, 3)).copy(), "RGB")


def draw_rrect(draw, xy, radius=20, fill=None, outline=None, width=2):
    draw.rounded_rectangle(list(xy), radius=radius,
                           fill=fill, outline=outline, width=width)


def wrap_text(text: str, font, max_width: int, draw) -> list[str]:
    words   = text.split()
    lines   = []
    current = ""
    for word in words:
        test = (current + " " + word).strip()
        if draw.textbbox((0, 0), test, font=font)[2] > max_width and current:
            lines.append(current)
            current = word
        else:
            current = test
    if current:
        lines.append(current)
    return lines


def text_center_x(draw, text: str, font) -> int:
    """bounding box offset까지 고려한 정확한 수평 중앙 x 반환"""
    bx = draw.textbbox((0, 0), text, font=font)
    return W // 2 - (bx[0] + bx[2]) // 2


def draw_centered(draw, text: str, font, y: int, color: str,
                  max_width: int | None = None, gap: int = 12) -> int:
    lines = wrap_text(text, font, max_width, draw) if max_width else [text]
    lh    = draw.textbbox((0, 0), "A", font=font)[3]
    total = len(lines) * lh + (len(lines) - 1) * gap
    cy    = y - total // 2
    for line in lines:
        draw.text((text_center_x(draw, line, font), cy), line, font=font, fill=color)
        cy += lh + gap
    return cy


# ── 공통 헤더 ─────────────────────────────────────────────

def draw_header(draw, question: dict, q_num: int, theme: dict):
    f = load_font(FONT_BOLD, 34)

    # 난이도 뱃지
    level = question.get("level", "중")
    c     = LEVEL_COLOR.get(level, LEVEL_COLOR["중"])
    label = f"Lv.{level}"
    bx    = draw.textbbox((0, 0), label, font=f)
    pw, ph = bx[2] - bx[0] + 40, 52
    draw_rrect(draw, (60, 80, 60 + pw, 80 + ph),
               radius=12, fill=c["bg"], outline=c["border"], width=2)
    draw.text((60 + 20, 80 + 10), label, font=f, fill=c["text"])

    # 진행 도트 ●○○
    dot_r   = 11
    dot_gap = 32
    total_w = 3 * dot_r * 2 + 2 * dot_gap
    dx      = (W - total_w) // 2
    dy      = 80 + ph // 2
    for i in range(3):
        x = dx + i * (dot_r * 2 + dot_gap) + dot_r
        if i + 1 == q_num:
            draw.ellipse((x-dot_r, dy-dot_r, x+dot_r, dy+dot_r), fill=theme["accent"])
        else:
            draw.ellipse((x-dot_r, dy-dot_r, x+dot_r, dy+dot_r),
                         outline=BORDER, width=2)

    # Q번호
    draw.text((W - 130, 88), f"Q{q_num}", font=f, fill=GRAY)

    # 구분선
    draw.line([(60, 150), (W - 60, 150)], fill=BORDER, width=1)


# ── 문제 기본 레이아웃 ────────────────────────────────────

def make_base(question: dict, q_num: int, theme: dict) -> Image.Image:
    img  = make_gradient_bg(theme["bg_top"], theme["bg_bot"])
    draw = ImageDraw.Draw(img)
    f    = load_font(FONT_BOLD, 50)

    draw_header(draw, question, q_num, theme)

    # 문제 카드
    cx1, cy1, cx2, cy2 = 50, 176, W - 50, 566
    draw_rrect(draw, (cx1, cy1, cx2, cy2),
               radius=20, fill=DARK_CARD, outline=BORDER, width=1)
    # 왼쪽 accent bar
    draw.rounded_rectangle([cx1, cy1, cx1 + 6, cy2], radius=20, fill=theme["accent"])

    draw_centered(draw, question.get("sentence", ""), f,
                  y=(cy1 + cy2) // 2, color=WHITE, max_width=cx2 - cx1 - 80)
    return img


# ── 선택지 (질문/카운트다운 화면) ─────────────────────────

def _draw_choice_content(draw, key, text, f_let, f_text,
                          y, h, bar, letter_c, text_c, strikethrough=False):
    """알파벳 + 텍스트를 카드 내 수평 중앙 정렬로 그린다"""
    lb = draw.textbbox((0, 0), key,  font=f_let)
    tb = draw.textbbox((0, 0), text, font=f_text)
    letter_w = lb[2] - lb[0]
    text_w   = tb[2] - tb[0]
    gap_inner = 22

    total_w      = letter_w + gap_inner + text_w
    avail_start  = 50 + bar + 16
    avail_w      = (W - 50) - avail_start
    content_x    = avail_start + (avail_w - total_w) // 2

    # 알파벳
    lx = content_x - lb[0]
    ly = y + h // 2 - (lb[1] + lb[3]) // 2
    draw.text((lx, ly), key, font=f_let, fill=letter_c)

    # 텍스트
    tx = content_x + letter_w + gap_inner - tb[0]
    ty = y + h // 2 - (tb[1] + tb[3]) // 2
    draw.text((tx, ty), text, font=f_text, fill=text_c)

    if strikethrough:
        mid = y + h // 2
        draw.line([(tx, mid), (tx + text_w, mid)], fill="#2A2F45", width=2)


def draw_choices_normal(draw, question: dict, theme: dict):
    f_let  = load_font(FONT_EB,   44)
    f_text = load_font(FONT_BOLD, 44)
    ch     = question.get("choices", {})
    sy, gap, h, bar = 596, 10, 128, 8

    for i, key in enumerate(["A", "B", "C", "D"]):
        y    = sy + i * (h + gap)
        text = ch.get(key, "")

        draw_rrect(draw, (50, y, W - 50, y + h),
                   radius=16, fill=DARK_CARD, outline=None)
        draw.rounded_rectangle([50, y, 50 + bar, y + h], radius=16, fill=BORDER)
        _draw_choice_content(draw, key, text, f_let, f_text,
                             y, h, bar, GRAY_SOFT, WHITE)


# ── 선택지 (해설 화면 — 정답/오답 표시) ──────────────────

def draw_choices_result(draw, question: dict, theme: dict, start_y: int = 596):
    f_let  = load_font(FONT_EB,   36)
    f_text = load_font(FONT_BOLD, 36)
    ch     = question.get("choices", {})
    ans    = question.get("answer", "")
    sy, gap, h, bar = start_y, 8, 92, 6

    for i, key in enumerate(["A", "B", "C", "D"]):
        y      = sy + i * (h + gap)
        text   = ch.get(key, "")
        is_ans = (key == ans)

        if is_ans:
            card_bg  = theme["accent_dark"]
            bar_col  = theme["accent"]
            letter_c = theme["accent"]
            text_c   = theme["accent"]
        else:
            card_bg  = "#0F1117"
            bar_col  = "#1C2030"
            letter_c = "#343850"
            text_c   = "#343850"

        draw_rrect(draw, (50, y, W - 50, y + h),
                   radius=14, fill=card_bg, outline=None)
        draw.rounded_rectangle([50, y, 50 + bar, y + h], radius=14, fill=bar_col)
        _draw_choice_content(draw, key, text, f_let, f_text,
                             y, h, bar, letter_c, text_c,
                             strikethrough=not is_ans)


# ── 구간별 프레임 ─────────────────────────────────────────

def make_question_frame(question: dict, q_num: int) -> Image.Image:
    theme = get_theme()
    img   = make_base(question, q_num, theme)
    draw  = ImageDraw.Draw(img)
    draw_choices_normal(draw, question, theme)

    f = load_font(FONT_BOLD, 40)
    draw_centered(draw, "정답을 골라보세요!", f, y=1540, color=GRAY)
    return img


def make_countdown_frame(question: dict, q_num: int, count: int) -> Image.Image:
    theme = get_theme()
    img   = make_base(question, q_num, theme)
    draw  = ImageDraw.Draw(img)
    draw_choices_normal(draw, question, theme)

    # 원형 타이머
    cx, cy, r, ring_w = W // 2, 1680, 108, 14
    arc_color = RED if count <= 3 else theme["accent"]

    # 트랙 (배경 링)
    draw.ellipse((cx-r, cy-r, cx+r, cy+r), outline="#1C2030", width=ring_w)

    # 남은 시간 arc (12시 방향 기준 시계방향)
    span = int(360 * count / 5)
    draw.arc((cx-r, cy-r, cx+r, cy+r),
             start=-90, end=-90 + span,
             fill=arc_color, width=ring_w)

    # 숫자 — bounding box 중심을 원 중심에 정확히 맞춤
    f_num = load_font(FONT_EB, 112)
    nb    = draw.textbbox((0, 0), str(count), font=f_num)
    draw.text(
        (cx - (nb[0] + nb[2]) // 2,
         cy - (nb[1] + nb[3]) // 2),
        str(count), font=f_num, fill=arc_color,
    )

    return img


def make_explanation_frame(question: dict, q_num: int) -> Image.Image:
    theme = get_theme()
    img   = make_gradient_bg(theme["bg_top"], theme["bg_bot"])
    draw  = ImageDraw.Draw(img)

    f_title   = load_font(FONT_EB,   50)
    f_label   = load_font(FONT_BOLD, 36)
    f_body    = load_font(FONT_REG,  36)
    f_formula = load_font(FONT_BOLD, 40)

    draw_header(draw, question, q_num, theme)

    ans_key  = question.get("answer", "")
    ans_word = question.get("choices", {}).get(ans_key, "")

    # ── 높이 사전 계산 (수직 중앙 배치용) ──
    BANNER_H   = 108
    CHOICE_H   = 92
    CHOICE_GAP = 8
    CHOICES_H  = 4 * CHOICE_H + 3 * CHOICE_GAP   # 392
    LABEL_H    = 48
    DIVIDER_H  = 18
    SEC_GAP    = 24

    lh_body = draw.textbbox((0, 0), "Ag", font=f_body)[3] - draw.textbbox((0, 0), "Ag", font=f_body)[1]
    body_lines: list[str] = []
    for sent in question.get("explanation_full", "").replace(". ", ".\n").split("\n"):
        s = sent.strip()
        if s:
            body_lines += wrap_text(s, f_body, W - 120, draw)
    body_lines = body_lines[:6]          # 최대 6줄
    body_h = len(body_lines) * (lh_body + 12)

    lh_form    = draw.textbbox((0, 0), "Ag", font=f_formula)[3] - draw.textbbox((0, 0), "Ag", font=f_formula)[1]
    form_lines = wrap_text(question.get("explanation_short", ""), f_formula, W - 160, draw)
    form_card_h = len(form_lines) * (lh_form + 12) + 48

    total_h = (BANNER_H + SEC_GAP +
               CHOICES_H + SEC_GAP +
               LABEL_H + DIVIDER_H + body_h + SEC_GAP +
               LABEL_H + DIVIDER_H + form_card_h)

    HEADER_H = 158
    avail_h  = H - HEADER_H - 60
    cur_y    = HEADER_H + max(30, (avail_h - total_h) // 2)

    # ── 정답 배너 ──
    draw_rrect(draw, (50, cur_y, W - 50, cur_y + BANNER_H),
               radius=20, fill=theme["accent_dark"], outline=theme["accent"], width=2)
    draw.rounded_rectangle([50, cur_y, 58, cur_y + BANNER_H],
                           radius=20, fill=theme["accent"])
    draw_centered(draw, f"정답  {ans_key}.  {ans_word}",
                  f_title, y=cur_y + BANNER_H // 2, color=theme["accent"])
    cur_y += BANNER_H + SEC_GAP

    # ── 선택지 (정답·오답 표시) ──
    draw_choices_result(draw, question, theme, start_y=cur_y)
    cur_y += CHOICES_H + SEC_GAP

    # ── 상세해설 ──
    draw_centered(draw, "상세해설", f_label, y=cur_y + LABEL_H // 2, color=GRAY)
    cur_y += LABEL_H
    draw.line([(60, cur_y), (W - 60, cur_y)], fill=BORDER, width=1)
    cur_y += DIVIDER_H

    for line in body_lines:
        bx = draw.textbbox((0, 0), line, font=f_body)
        draw.text(((W - (bx[2] - bx[0])) // 2, cur_y), line, font=f_body, fill=WHITE)
        cur_y += lh_body + 12
    cur_y += SEC_GAP

    # ── 핵심공식 ──
    draw_centered(draw, "핵심공식", f_label, y=cur_y + LABEL_H // 2, color=GRAY)
    cur_y += LABEL_H
    draw.line([(60, cur_y), (W - 60, cur_y)], fill=BORDER, width=1)
    cur_y += DIVIDER_H

    draw_rrect(draw, (50, cur_y, W - 50, cur_y + form_card_h),
               radius=18, fill=theme["accent_dark"], outline=theme["accent"], width=2)
    ty = cur_y + 24
    for fl in form_lines:
        bx = draw.textbbox((0, 0), fl, font=f_formula)
        draw.text(((W - (bx[2] - bx[0])) // 2, ty), fl,
                  font=f_formula, fill=theme["accent"])
        ty += lh_form + 12

    return img


def make_transition_frame(next_q_num: int, total: int = 3) -> Image.Image:
    theme = get_theme()
    img   = make_gradient_bg(theme["bg_top"], theme["bg_bot"])
    draw  = ImageDraw.Draw(img)

    f_big  = load_font(FONT_EB,   96)
    f_sub  = load_font(FONT_BOLD, 40)
    f_hint = load_font(FONT_REG,  34)

    cx, cy = W // 2, H // 2 - 60

    # 가로 장식선
    draw.line([(80, cy - 210), (W - 80, cy - 210)], fill=theme["accent_dim"], width=1)
    draw.line([(80, cy + 210), (W - 80, cy + 210)], fill=theme["accent_dim"], width=1)

    # 중앙 원
    r = 170
    draw.ellipse((cx-r, cy-r, cx+r, cy+r),
                 fill=theme["accent_dark"], outline=theme["accent"], width=3)
    # accent glow ring (얇게)
    draw.ellipse((cx-r-10, cy-r-10, cx+r+10, cy+r+10),
                 outline=theme["accent_dim"], width=1)

    draw_centered(draw, f"Q{next_q_num}", f_big, y=cy - 20, color=theme["accent"])
    draw_centered(draw, "다음 문제",       f_sub, y=cy + 80, color=GRAY_SOFT)

    # 힌트 텍스트
    draw_centered(draw, "정답을 맞혔나요?", f_hint, y=cy + 240, color=GRAY)

    # 진행 도트
    dot_r   = 13
    dot_gap = 36
    total_w = 3 * dot_r * 2 + 2 * dot_gap
    dx      = (W - total_w) // 2
    dy      = cy + 310
    for i in range(3):
        x = dx + i * (dot_r * 2 + dot_gap) + dot_r
        if i + 1 == next_q_num:
            draw.ellipse((x-dot_r, dy-dot_r, x+dot_r, dy+dot_r), fill=theme["accent"])
        elif i + 1 < next_q_num:
            # 이미 지난 문제: 작은 채운 점
            sr = dot_r - 4
            draw.ellipse((x-sr, dy-sr, x+sr, dy+sr), fill=theme["accent_dim"])
        else:
            draw.ellipse((x-dot_r, dy-dot_r, x+dot_r, dy+dot_r),
                         outline=BORDER, width=2)

    return img


def make_outro_frame() -> Image.Image:
    theme = get_theme()
    img   = make_gradient_bg(theme["bg_top"], theme["bg_bot"])
    draw  = ImageDraw.Draw(img)

    f_big  = load_font(FONT_EB,   68)
    f_mid  = load_font(FONT_BOLD, 42)
    f_sub  = load_font(FONT_REG,  34)
    f_hint = load_font(FONT_REG,  30)

    cy = H // 2 - 40

    # 상단 accent 라인
    draw.line([(80, cy - 190), (W - 80, cy - 190)], fill=theme["accent"], width=2)

    # 채널명
    draw_centered(draw, "매일 토익 Part 5", f_big, y=cy - 80, color=theme["accent"])

    # 구분선 (좁은)
    draw.line([(W//2 - 60, cy - 16), (W//2 + 60, cy - 16)], fill=theme["accent_dim"], width=1)

    draw_centered(draw, "구독하면 매일 문제가 쌓여요", f_mid, y=cy + 50, color=WHITE)
    draw_centered(draw, "맞은 문제 수 댓글로 알려주세요!", f_sub, y=cy + 130, color=GRAY_SOFT)

    # 하단 accent 라인
    draw.line([(80, cy + 200), (W - 80, cy + 200)], fill=theme["accent"], width=2)

    # 하단 힌트
    draw_centered(draw, "매일 오전 업로드", f_hint, y=cy + 270, color=GRAY)

    return img
