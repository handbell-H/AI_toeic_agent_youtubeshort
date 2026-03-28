"""
토익 Part 5 영상 프레임 렌더러
Pillow로 1080x1920 이미지를 구간별로 생성
"""

from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

W, H = 1080, 1920

BG         = "#0D1117"
WHITE      = "#F0F0F0"
GRAY       = "#8B8FA8"
YELLOW     = "#F7C948"
YELLOW_DIM = "#7A6520"
RED        = "#E05A5A"
BLUE_CARD  = "#161B27"
BORDER     = "#2A2F45"

LEVEL_COLOR = {
    "하": {"bg": "#0F2E1A", "border": "#2ECC71", "text": "#2ECC71"},
    "중": {"bg": "#2E2200", "border": "#F7C948", "text": "#F7C948"},
    "상": {"bg": "#2E0F0F", "border": "#E05A5A", "text": "#E05A5A"},
}

FONT_DIR  = Path(__file__).parent.parent / "assets" / "fonts"
FONT_BOLD = str(FONT_DIR / "NanumSquareB.ttf")
FONT_REG  = str(FONT_DIR / "NanumSquareR.ttf")


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def draw_rounded_rect(draw, xy, radius=30, fill=None, outline=None, width=2):
    x1, y1, x2, y2 = xy
    draw.rounded_rectangle([x1, y1, x2, y2], radius=radius,
                           fill=fill, outline=outline, width=width)


def wrap_text(text: str, font, max_width: int, draw) -> list[str]:
    words = text.split()
    lines, current = [], ""
    for word in words:
        test = (current + " " + word).strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] > max_width and current:
            lines.append(current)
            current = word
        else:
            current = test
    if current:
        lines.append(current)
    return lines


def draw_centered_text(draw, text, font, y, color, max_width=None, line_gap=12):
    lines = wrap_text(text, font, max_width, draw) if max_width else [text]
    lh = draw.textbbox((0, 0), "A", font=font)[3]
    total_h = len(lines) * lh + (len(lines) - 1) * line_gap
    cur_y = y - total_h // 2
    for line in lines:
        bx = draw.textbbox((0, 0), line, font=font)
        x = (W - (bx[2] - bx[0])) // 2
        draw.text((x, cur_y), line, font=font, fill=color)
        cur_y += lh + line_gap
    return cur_y


def draw_level_badge(draw, level: str, q_num: int):
    """좌측 난이도 배지 + 우측 문제 번호"""
    f = load_font(FONT_BOLD, 36)
    c = LEVEL_COLOR.get(level, LEVEL_COLOR["중"])

    label = f"난이도  {level}"
    bx = draw.textbbox((0, 0), label, font=f)
    pw = bx[2] - bx[0] + 48
    ph = bx[3] - bx[1] + 24
    draw_rounded_rect(draw, (60, 88, 60 + pw, 88 + ph),
                      radius=14, fill=c["bg"], outline=c["border"], width=2)
    draw.text((60 + 24, 88 + 12), label, font=f, fill=c["text"])

    draw.text((W - 130, 88), f"Q{q_num}", font=f, fill=GRAY)


def make_base(question: dict, q_num: int) -> Image.Image:
    """배경 + 난이도 배지 + 문제 카드"""
    img  = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    f_sent = load_font(FONT_BOLD, 46)

    draw_level_badge(draw, question.get("level", "중"), q_num)
    draw.line([(60, 152), (W - 60, 152)], fill=BORDER, width=2)

    card_x1, card_y1 = 50, 180
    card_x2, card_y2 = W - 50, 560
    draw_rounded_rect(draw, (card_x1, card_y1, card_x2, card_y2),
                      radius=24, fill=BLUE_CARD, outline=BORDER, width=2)
    draw_centered_text(
        draw, question.get("sentence", ""), f_sent,
        y=(card_y1 + card_y2) // 2,
        color=WHITE, max_width=card_x2 - card_x1 - 80,
    )
    return img


def draw_choices(draw, question: dict, highlight: str = None):
    f = load_font(FONT_BOLD, 40)
    choices = question.get("choices", {})
    start_y, gap = 620, 158

    for i, key in enumerate(["A", "B", "C", "D"]):
        y = start_y + i * gap
        if highlight is None:
            bg, bd, tc = BLUE_CARD, BORDER, WHITE
        elif key == highlight:
            bg, bd, tc = "#1E1A08", YELLOW, YELLOW
        else:
            bg, bd, tc = BLUE_CARD, BORDER, YELLOW_DIM

        draw_rounded_rect(draw, (50, y, W - 50, y + 118),
                          radius=20, fill=bg, outline=bd, width=2)

        cx, r = 110, 28
        draw.ellipse((cx - r, y + 59 - r, cx + r, y + 59 + r),
                     outline=YELLOW if (highlight and key == highlight) else BORDER, width=2)
        lb = draw.textbbox((0, 0), key, font=f)
        draw.text((cx - (lb[2] - lb[0]) // 2, y + 59 - (lb[3] - lb[1]) // 2),
                  key, font=f,
                  fill=YELLOW if (highlight and key == highlight) else GRAY)

        tb = draw.textbbox((0, 0), choices.get(key, ""), font=f)
        draw.text((cx + r + 24, y + 59 - (tb[3] - tb[1]) // 2),
                  choices.get(key, ""), font=f, fill=tc)


# ── 구간별 프레임 ─────────────────────────────────────────

def make_question_frame(question: dict, q_num: int) -> Image.Image:
    img  = make_base(question, q_num)
    draw = ImageDraw.Draw(img)
    draw_choices(draw, question)
    draw_centered_text(draw, "정답을 골라보세요!",
                       load_font(FONT_BOLD, 46), y=1520, color=WHITE)
    return img


def make_countdown_frame(question: dict, q_num: int, count: int) -> Image.Image:
    img    = make_question_frame(question, q_num)
    color  = RED if count <= 3 else YELLOW
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    cx, cy, r = W // 2, 1700, 120
    od.ellipse((cx - r, cy - r, cx + r, cy + r),
               fill=(*bytes.fromhex(BG[1:]), 220))
    img  = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(img)
    draw_centered_text(draw, str(count),
                       load_font(FONT_BOLD, 160), y=1700, color=color)
    return img


def make_explanation_frame(question: dict, q_num: int) -> Image.Image:
    """정답 배너 + 상세해설 + 핵심공식 — 수직 중앙 정렬"""
    img  = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    f_title  = load_font(FONT_BOLD, 48)
    f_label  = load_font(FONT_BOLD, 34)
    f_body   = load_font(FONT_REG,  34)
    f_formula = load_font(FONT_BOLD, 38)

    lh_body    = draw.textbbox((0, 0), "A", font=f_body)[3]
    lh_formula = draw.textbbox((0, 0), "A", font=f_formula)[3]

    ans_key  = question.get("answer", "")
    ans_word = question.get("choices", {}).get(ans_key, "")

    # 상세해설 줄 목록
    detail_lines = []
    for sent in question.get("explanation_full", "").replace(". ", ".\n").split("\n"):
        sent = sent.strip()
        if sent:
            detail_lines += wrap_text(sent, f_body, W - 120, draw)

    # 핵심공식 줄 목록
    formula_lines = wrap_text(question.get("explanation_short", ""), f_formula, W - 160, draw)

    BANNER_H    = 120
    LABEL_H     = 46
    DIVIDER_H   = 18
    LINE_H_BODY = lh_body + 12
    LINE_H_FORM = lh_formula + 10
    SECTION_GAP = 40
    FORMULA_PAD = 36   # 핵심공식 카드 상하 패딩

    formula_card_h = FORMULA_PAD * 2 + len(formula_lines) * LINE_H_FORM

    content_h = (
        BANNER_H + SECTION_GAP
        + LABEL_H + DIVIDER_H + len(detail_lines) * LINE_H_BODY
        + SECTION_GAP
        + LABEL_H + DIVIDER_H + formula_card_h
    )

    available_top = 170
    available_h   = H - 60 - available_top
    start_y = available_top + max(0, (available_h - content_h) // 2)

    # ── 그리기 ────────────────────────────────────────────
    draw_level_badge(draw, question.get("level", "중"), q_num)
    draw.line([(60, 152), (W - 60, 152)], fill=BORDER, width=2)

    cur_y = start_y

    # 정답 배너
    draw_rounded_rect(draw, (50, cur_y, W - 50, cur_y + BANNER_H),
                      radius=20, fill="#1E1A08", outline=YELLOW, width=2)
    draw_centered_text(draw, f"정답  {ans_key}.  {ans_word}",
                       f_title, y=cur_y + BANNER_H // 2, color=YELLOW)
    cur_y += BANNER_H + SECTION_GAP

    # 상세해설
    draw.text((60, cur_y), "상세해설", font=f_label, fill=GRAY)
    cur_y += LABEL_H
    draw.line([(60, cur_y), (W - 60, cur_y)], fill=BORDER, width=1)
    cur_y += DIVIDER_H

    for line in detail_lines:
        bx = draw.textbbox((0, 0), line, font=f_body)
        draw.text(((W - (bx[2] - bx[0])) // 2, cur_y), line, font=f_body, fill=WHITE)
        cur_y += LINE_H_BODY
    cur_y += SECTION_GAP

    # 핵심공식
    draw.text((60, cur_y), "핵심공식", font=f_label, fill=GRAY)
    cur_y += LABEL_H
    draw.line([(60, cur_y), (W - 60, cur_y)], fill=BORDER, width=1)
    cur_y += DIVIDER_H

    card_y1 = cur_y
    card_y2 = cur_y + formula_card_h
    draw_rounded_rect(draw, (50, card_y1, W - 50, card_y2),
                      radius=20, fill="#1A1400", outline=YELLOW, width=2)

    text_y = card_y1 + FORMULA_PAD
    for line in formula_lines:
        bx = draw.textbbox((0, 0), line, font=f_formula)
        draw.text(((W - (bx[2] - bx[0])) // 2, text_y), line, font=f_formula, fill=YELLOW)
        text_y += LINE_H_FORM

    return img


def make_transition_frame(next_q_num: int, total: int = 3) -> Image.Image:
    """문제 사이 전환 (1초)"""
    img  = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    draw_centered_text(draw, f"Q{next_q_num} / {total}",
                       load_font(FONT_BOLD, 72), y=940, color=YELLOW)
    draw_centered_text(draw, "다음 문제",
                       load_font(FONT_REG, 40), y=1040, color=GRAY)
    return img


def make_outro_frame() -> Image.Image:
    img  = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    draw_centered_text(draw, "매일 토익 Part 5",
                       load_font(FONT_BOLD, 64), y=880, color=YELLOW)
    draw_centered_text(draw, "구독하면 매일 문제가 쌓여요",
                       load_font(FONT_REG, 42), y=990, color=WHITE)
    return img
