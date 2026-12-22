import base64
import csv
import io
import json
import random
import re
from pathlib import Path

import streamlit as st

st.set_page_config(
    page_title="英語四択道場",
    page_icon="🏯",
    layout="centered",
)

DEFAULT_CSV_PATH = Path(__file__).parent / "questions.csv"
BEGINNER_CSV_PATH = Path(__file__).parent / "questions_beginner.csv"
BG_IMAGE_CANDIDATES = [
    Path(__file__).parent / "background.png",
    Path(__file__).parent / "background.jpg",
    Path(__file__).parent / "background.jpeg",
    Path(__file__).parent / "background.webp",
]

XP_PER_LEVEL = 100
MAX_LIFELINES_PER_RUN = 2
QUESTIONS_PER_SESSION = 10
SHODAN_XP_THRESHOLD = 900  # 10級(0) -> ... -> 1級(800) -> 初段(900+)

EXPECTED_HEADERS = [
    "問題番号",
    "出題英文",
    "正解選択肢",
    "その他の選択肢１",
    "その他の選択肢２",
    "その他の選択肢３",
    "詳細解説",
]


def calc_level(xp: int) -> tuple[int, int]:
    """累計XPから (現在レベル, 次のレベルまでの残りXP) を返す。"""
    safe_xp = max(0, int(xp))
    level = (safe_xp // XP_PER_LEVEL) + 1
    rem = XP_PER_LEVEL - (safe_xp % XP_PER_LEVEL)
    return level, rem


def calc_dojo_rank(xp: int) -> tuple[str, int, int | None]:
    """
    累計XPから道場の段位を返す。
    10級(0) -> 9級(100) -> ... -> 1級(800) -> 初段(900+)
    """
    safe_xp = max(0, int(xp))
    step = safe_xp // XP_PER_LEVEL
    if step >= 9:
        return "初段", 9, None
    kyu = 10 - step
    return f"{kyu}級", step, (step + 1) * XP_PER_LEVEL


def is_advanced_unlocked(profile: dict) -> bool:
    """初段到達（またはセーブ復元時の解放フラグ）で上級編を解放する。"""
    if profile.get("advanced_unlocked", False):
        return True
    _, rank_idx, _ = calc_dojo_rank(profile.get("xp", 0))
    return rank_idx >= 9


def compute_badges(profile: dict) -> list[tuple[str, str]]:
    """プロフィールから獲得済みバッジ一覧を計算する。"""
    badges: list[tuple[str, str]] = []
    total_correct = profile.get("total_correct", 0)
    best_combo = profile.get("best_combo", 0)
    mastered_count = len(profile.get("mastered_ids", set()))
    perfect_runs = profile.get("perfect_runs", 0)
    level, _ = calc_level(profile.get("xp", 0))

    if total_correct >= 1:
        badges.append(("🌱 初陣", "はじめて正解した"))
    if best_combo >= 3:
        badges.append(("🔥 3コンボ", "3問連続正解を達成"))
    if best_combo >= 7:
        badges.append(("⚡ 7コンボ", "7問連続正解を達成"))
    if mastered_count >= 5:
        badges.append(("📚 積み上げ", "5問以上を習得"))
    if perfect_runs >= 1:
        badges.append(("👑 パーフェクト", "1セッション全問正解"))
    if level >= 3:
        badges.append(("🏅 Lv.3到達", "レベル3に到達"))
    if is_advanced_unlocked(profile):
        badges.append(("🥋 初段免許", "初段に到達し上級編を解放"))
    return badges


def get_all_badge_definitions() -> list[tuple[str, str, str]]:
    """バッジコレクション棚に表示する全バッジ定義。"""
    return [
        ("🌱 初陣", "初陣", "はじめて正解した"),
        ("🔥 3コンボ", "3コンボ", "3問連続正解を達成"),
        ("⚡ 7コンボ", "7コンボ", "7問連続正解を達成"),
        ("📚 積み上げ", "積み上げ", "5問以上を習得"),
        ("👑 パーフェクト", "パーフェクト", "1セッション全問正解"),
        ("🏅 Lv.3到達", "Lv.3到達", "レベル3に到達"),
        ("🥋 初段免許", "初段免許", "初段に到達し上級編を解放"),
    ]


def load_background_data_uri() -> str | None:
    """リポジトリに配置された背景画像を探し、CSS用Data URIを返す。"""
    mime_map = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }
    for path in BG_IMAGE_CANDIDATES:
        if path.exists() and path.is_file():
            try:
                mime = mime_map.get(path.suffix.lower(), "image/png")
                encoded = base64.b64encode(path.read_bytes()).decode("ascii")
                return f"data:{mime};base64,{encoded}"
            except Exception:
                continue
    return None


def inject_dojo_styles() -> None:
    """ダーク基調・パープル＆ゴールド・道場風UI＋背景画像対応のCSSを注入する。"""
    bg_uri = load_background_data_uri()
    if bg_uri:
        app_bg_css = (
            f"background: linear-gradient(rgba(9, 13, 22, 0.72), rgba(15, 23, 42, 0.82)), "
            f"url('{bg_uri}') center / cover fixed no-repeat;"
        )
    else:
        app_bg_css = (
            "background: radial-gradient(circle at 15% 10%, #1e1b4b 0%, #0f172a 45%, #090d16 100%);"
        )

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=Noto+Sans+JP:wght@400;600;700&display=swap');

        .stApp {{
            {app_bg_css}
            color: #f8fafc;
            font-family: 'Inter', 'Noto Sans JP', sans-serif;
        }}

        /* 1画面に収めるための余白・密度調整 */
        .block-container {{
            padding-top: 0.55rem !important;
            padding-bottom: 0.65rem !important;
            max-width: 900px !important;
        }}
        hr {{
            margin: 0.25rem 0 !important;
        }}
        div[data-testid="stVerticalBlock"] > div {{
            gap: 0.32rem !important;
        }}
        hr {{
            margin: 0.45rem 0 !important;
        }}

        [data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #11162a 0%, #0b0f1d 100%);
            border-right: 1px solid rgba(139, 92, 246, 0.35);
        }}
        [data-testid="stSidebar"] * {{
            color: #e2e8f0;
        }}
        [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {{
            background: rgba(30, 41, 59, 0.92);
            border: 1px dashed rgba(196, 181, 253, 0.55);
            border-radius: 12px;
        }}
        [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] * {{
            color: #f8fafc !important;
        }}

        [data-testid="stMetric"] {{
            background: rgba(15, 23, 42, 0.88);
            border: 1px solid rgba(148, 163, 184, 0.28);
            border-radius: 12px;
            padding: 0.42rem 0.65rem;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.30);
        }}
        [data-testid="stMetricLabel"],
        [data-testid="stMetricLabel"] * {{
            color: #cbd5e1 !important;
            font-weight: 700 !important;
            font-size: 0.74rem !important;
        }}
        [data-testid="stMetricValue"],
        [data-testid="stMetricValue"] * {{
            color: #f8fafc !important;
            font-weight: 800 !important;
            font-size: 1.05rem !important;
        }}

        .rpg-hero {{
            background: linear-gradient(135deg, rgba(124, 58, 237, 0.30), rgba(245, 158, 11, 0.20));
            border: 1px solid rgba(196, 181, 253, 0.40);
            border-radius: 14px;
            padding: 0.65rem 0.95rem;
            margin-bottom: 0.45rem;
            box-shadow: 0 8px 20px rgba(0, 0, 0, 0.35);
            backdrop-filter: blur(6px);
        }}
        .rpg-pill {{
            display: inline-block;
            padding: 0.14rem 0.55rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.03em;
            background: rgba(139, 92, 246, 0.30);
            border: 1px solid rgba(196, 181, 253, 0.55);
            color: #ede9fe;
            margin-right: 0.32rem;
        }}
        .rpg-pill-gold {{
            background: rgba(245, 158, 11, 0.25);
            border: 1px solid rgba(251, 191, 36, 0.65);
            color: #fde68a;
        }}
        .quest-card {{
            background: rgba(15, 23, 42, 0.92);
            border: 1px solid rgba(139, 92, 246, 0.50);
            border-radius: 12px;
            padding: 0.55rem 0.85rem;
            margin: 0.15rem 0 0.3rem 0;
            box-shadow: 0 6px 16px rgba(76, 29, 149, 0.25);
            backdrop-filter: blur(6px);
        }}
        .question-prompt {{
            font-size: 1.02rem;
            line-height: 1.35;
            font-weight: 700;
            color: #f8fafc;
            margin-top: 0.22rem;
        }}
        .question-prompt {{
            font-size: 1.12rem;
            line-height: 1.5;
            font-weight: 700;
            color: #f8fafc;
            margin-top: 0.35rem;
        }}
        .blank-highlight {{
            display: inline-block;
            min-width: 4.5rem;
            text-align: center;
            padding: 0.02rem 0.45rem;
            margin: 0 0.12rem;
            border-bottom: 2px solid #fbbf24;
            background: rgba(245, 158, 11, 0.18);
            border-radius: 6px;
            color: #fde68a;
            font-weight: 800;
        }}
        .badge-shelf {{
            display: flex;
            flex-wrap: wrap;
            gap: 0.32rem;
            margin: 0.25rem 0 0.45rem 0;
        }}
        .badge-chip {{
            padding: 0.2rem 0.55rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 700;
            border: 1px solid transparent;
        }}
        .badge-unlocked {{
            background: linear-gradient(135deg, rgba(124, 58, 237, 0.40), rgba(245, 158, 11, 0.32));
            border-color: rgba(251, 191, 36, 0.75);
            color: #fef3c7;
            box-shadow: 0 0 10px rgba(245, 158, 11, 0.22);
        }}
        .badge-locked {{
            background: rgba(30, 41, 59, 0.72);
            border-color: rgba(100, 116, 139, 0.40);
            color: #94a3b8;
            opacity: 0.75;
        }}
        .eliminated-box {{
            background: rgba(30, 41, 59, 0.75);
            border: 1px dashed rgba(148, 163, 184, 0.45);
            border-radius: 8px;
            padding: 0.32rem 0.65rem;
            color: #cbd5e1;
            text-decoration: line-through;
            font-size: 0.82rem;
            margin-bottom: 0.4rem;
        }}
        .feedback-card {{
            background: rgba(15, 23, 42, 0.94);
            border-left: 4px solid #38bdf8;
            border-top: 1px solid rgba(148, 163, 184, 0.28);
            border-right: 1px solid rgba(148, 163, 184, 0.28);
            border-bottom: 1px solid rgba(148, 163, 184, 0.28);
            border-radius: 12px;
            padding: 0.6rem 0.85rem;
            margin-top: 0.45rem;
            font-size: 0.88rem;
            line-height: 1.45;
        }}
        .feedback-ok {{
            border-left-color: #22c55e;
        }}
        .feedback-ng {{
            border-left-color: #ef4444;
        }}

        div[data-testid="stRadio"] > label,
        div[data-testid="stRadio"] > label * {{
            color: #f8fafc !important;
            font-weight: 700 !important;
            font-size: 0.84rem !important;
            margin-bottom: 0.15rem !important;
            opacity: 1 !important;
            visibility: visible !important;
        }}
        /* 選択肢を2x2グリッド化して縦幅を節約 */
        div[data-testid="stRadio"] div[role="radiogroup"] {{
            display: grid !important;
            grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
            gap: 0.38rem !important;
        }}
        @media (max-width: 640px) {{
            div[data-testid="stRadio"] div[role="radiogroup"] {{
                grid-template-columns: 1fr !important;
            }}
        }}
        div[data-testid="stRadio"] div[role="radiogroup"] label {{
            display: flex !important;
            align-items: center !important;
            background: rgba(15, 23, 42, 0.92) !important;
            border: 1px solid rgba(148, 163, 184, 0.45) !important;
            border-radius: 9px !important;
            padding: 0.28rem 0.58rem !important;
            margin-bottom: 0 !important;
            opacity: 1 !important;
            visibility: visible !important;
            transition: border-color 0.15s ease, background 0.15s ease;
        }}
        div[data-testid="stRadio"] div[role="radiogroup"] label:hover {{
            border-color: rgba(251, 191, 36, 0.85) !important;
            background: rgba(30, 41, 59, 0.98) !important;
        }}
        div[data-testid="stRadio"] div[role="radiogroup"] label,
        div[data-testid="stRadio"] div[role="radiogroup"] label * {{
            color: #f8fafc !important;
            font-size: 0.95rem !important;
            font-weight: 600 !important;
            opacity: 1 !important;
            visibility: visible !important;
        }}

        .stButton > button,
        .stDownloadButton > button,
        button[data-testid="stBaseButton-secondary"],
        button[data-testid="stBaseButton-primary"] {{
            border-radius: 10px !important;
            font-weight: 700 !important;
            padding: 0.35rem 0.7rem !important;
            min-height: 2.25rem !important;
            border: 1px solid rgba(196, 181, 253, 0.45) !important;
            background: rgba(30, 41, 59, 0.94) !important;
            color: #f8fafc !important;
        }}
        .stButton > button:hover:not(:disabled),
        .stDownloadButton > button:hover:not(:disabled),
        button[data-testid="stBaseButton-secondary"]:hover:not(:disabled) {{
            border-color: rgba(251, 191, 36, 0.85) !important;
            background: rgba(51, 65, 85, 0.98) !important;
            color: #ffffff !important;
        }}
        .stButton > button[kind="primary"],
        button[data-testid="stBaseButton-primary"] {{
            background: linear-gradient(90deg, #7c3aed 0%, #db2777 55%, #d97706 100%) !important;
            border: none !important;
            color: #ffffff !important;
        }}
        .stButton > button:disabled,
        .stButton > button[disabled],
        .stDownloadButton > button:disabled,
        .stDownloadButton > button[disabled],
        button:disabled,
        button[disabled] {{
            background: rgba(30, 41, 59, 0.88) !important;
            border: 1px solid rgba(148, 163, 184, 0.45) !important;
            color: #cbd5e1 !important;
            -webkit-text-fill-color: #cbd5e1 !important;
            opacity: 0.92 !important;
        }}
        .stButton > button:disabled *,
        button:disabled * {{
            color: #cbd5e1 !important;
            -webkit-text-fill-color: #cbd5e1 !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def format_question_html(text: str) -> str:
    """英文中の空欄表記（_____ や ( )）を強調表示用HTMLに変換する。"""
    escaped = (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    escaped = re.sub(r"_{2,}", r'<span class="blank-highlight">　　　</span>', escaped)
    escaped = re.sub(r"\(\s*\)", r'<span class="blank-highlight">(　)</span>', escaped)
    return escaped


def export_save_json(profile: dict) -> str:
    """進捗データをJSON文字列化する。"""
    payload = {
        "version": 2,
        "profile": {
            "xp": profile.get("xp", 0),
            "streak": profile.get("streak", 0),
            "best_combo": profile.get("best_combo", 0),
            "total_answered": profile.get("total_answered", 0),
            "total_correct": profile.get("total_correct", 0),
            "perfect_runs": profile.get("perfect_runs", 0),
            "advanced_unlocked": bool(is_advanced_unlocked(profile)),
            "mastered_ids": sorted(str(x) for x in profile.get("mastered_ids", set())),
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def import_save_json(text: str) -> dict | None:
    """JSON文字列から進捗プロフィールを復元する。"""
    try:
        data = json.loads(text)
        prof = data.get("profile", data)
        raw_mastered = prof.get("mastered_ids", [])
        mastered_set = {str(x).strip() for x in raw_mastered if str(x).strip()}
        xp_val = max(0, int(prof.get("xp", 0)))
        _, rank_idx, _ = calc_dojo_rank(xp_val)
        return {
            "xp": xp_val,
            "streak": max(0, int(prof.get("streak", 0))),
            "best_combo": max(0, int(prof.get("best_combo", 0))),
            "total_answered": max(0, int(prof.get("total_answered", 0))),
            "total_correct": max(0, int(prof.get("total_correct", 0))),
            "perfect_runs": max(0, int(prof.get("perfect_runs", 0))),
            "advanced_unlocked": bool(prof.get("advanced_unlocked", False)) or (rank_idx >= 9),
            "mastered_ids": mastered_set,
        }
    except Exception:
        return None


def parse_csv_content(content: str) -> list[dict]:
    """
    ヘッダーありCSV（A〜G列）をパースする。
    A: 問題番号, B: 出題英文, C: 正解選択肢, D〜F: その他の選択肢1〜3, G: 詳細解説
    """
    reader = csv.reader(io.StringIO(content))
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if not rows:
        return []

    first_row = [c.strip() for c in rows[0]]
    has_header = (
        len(first_row) >= 3
        and (first_row[0] == "問題番号" or first_row[1] == "出題英文" or first_row[2] == "正解選択肢")
    )
    data_rows = rows[1:] if has_header else rows

    if has_header and first_row != EXPECTED_HEADERS:
        st.warning(
            "CSVヘッダーが想定と一部異なります。A〜G列の順番（問題番号, 出題英文, 正解選択肢, "
            "その他の選択肢１, その他の選択肢２, その他の選択肢３, 詳細解説）で読み込みます。"
        )

    questions: list[dict] = []
    for idx, row in enumerate(data_rows, start=1):
        padded = row + [""] * max(0, 7 - len(row))
        q_id = padded[0].strip() or f"Q{idx}"
        prompt = padded[1].strip()
        correct = padded[2].strip()
        distractors = [c.strip() for c in padded[3:6] if c.strip()]
        explanation = padded[6].strip()

        if not prompt or not correct:
            continue

        options = [correct] + distractors
        deduped_options = list(dict.fromkeys(options))
        if len(deduped_options) < 2:
            continue

        questions.append(
            {
                "id": q_id,
                "q_type": "空欄補充",
                "prompt": prompt,
                "answer": correct,
                "options": deduped_options,
                "explanation": explanation,
            }
        )
    return questions


def load_questions_from_path(csv_path: Path) -> list[dict]:
    """指定パスのCSVを読み込む。"""
    if not csv_path.exists():
        return []
    for encoding in ("utf-8-sig", "utf-8", "cp932"):
        try:
            content = csv_path.read_text(encoding=encoding)
            return parse_csv_content(content)
        except UnicodeDecodeError:
            continue
    return []


def ensure_profile() -> dict:
    """進捗プロフィールの初期化と返却。"""
    if "profile" not in st.session_state:
        st.session_state.profile = {
            "xp": 0,
            "streak": 0,
            "best_combo": 0,
            "total_answered": 0,
            "total_correct": 0,
            "perfect_runs": 0,
            "advanced_unlocked": False,
            "mastered_ids": set(),
        }
    return st.session_state.profile


def build_session_questions(
    source_questions: list[dict],
    shuffle_order: bool,
    max_questions: int = QUESTIONS_PER_SESSION,
) -> list[dict]:
    """出題リストを作成し、各問題の選択肢をシャッフルする。"""
    pool = list(source_questions)
    if shuffle_order:
        random.shuffle(pool)
    if max_questions > 0:
        pool = pool[:max_questions]

    session_qs: list[dict] = []
    for q in pool:
        opts = list(q["options"])
        random.shuffle(opts)
        session_qs.append({**q, "shuffled_options": opts})
    return session_qs


def init_state(
    source_questions: list[dict],
    source_key: str,
    shuffle_order: bool = True,
    max_questions: int = QUESTIONS_PER_SESSION,
) -> None:
    """セッション状態の初期化。"""
    if "screen" not in st.session_state:
        st.session_state.screen = "title"

    if "source_key" not in st.session_state:
        st.session_state.source_key = source_key
        st.session_state.quiz_questions = build_session_questions(
            source_questions, shuffle_order, max_questions=max_questions
        )
        st.session_state.current_idx = 0
        st.session_state.answers = {}
        st.session_state.wrong_indices = []
        st.session_state.review_mode = False
        st.session_state.lifelines_left = MAX_LIFELINES_PER_RUN
        st.session_state.eliminated_by_q = {}
        st.session_state.run_correct = 0
        st.session_state.run_recorded = False


def restart_quiz(
    source_questions: list[dict],
    shuffle_order: bool = True,
    only_wrong: bool = False,
    max_questions: int = QUESTIONS_PER_SESSION,
) -> None:
    """クイズをリセットしてゲーム画面へ遷移する。"""
    if only_wrong and st.session_state.get("wrong_indices"):
        wrong_qs = [
            st.session_state.quiz_questions[i]
            for i in st.session_state.wrong_indices
            if i < len(st.session_state.quiz_questions)
        ]
        session_qs = []
        for q in wrong_qs:
            opts = list(q["options"])
            random.shuffle(opts)
            session_qs.append({**q, "shuffled_options": opts})
        st.session_state.quiz_questions = session_qs
        st.session_state.review_mode = True
    else:
        st.session_state.quiz_questions = build_session_questions(
            source_questions, shuffle_order, max_questions=max_questions
        )
        st.session_state.review_mode = False

    st.session_state.current_idx = 0
    st.session_state.answers = {}
    st.session_state.wrong_indices = []
    st.session_state.lifelines_left = MAX_LIFELINES_PER_RUN
    st.session_state.eliminated_by_q = {}
    st.session_state.run_correct = 0
    st.session_state.run_recorded = False
    st.session_state.screen = "game"


def render_title_screen(
    profile: dict,
    beginner_questions: list[dict],
    advanced_questions: list[dict],
) -> None:
    """道場タイトル画面を描画する。"""
    rank_name, _, next_xp = calc_dojo_rank(profile["xp"])
    unlocked = is_advanced_unlocked(profile)
    if unlocked:
        profile["advanced_unlocked"] = True

    badges = compute_badges(profile)
    unlocked_names = {name for name, _ in badges}

    next_hint = (
        "初段到達！上級編の門が開かれています"
        if next_xp is None
        else f"次の段位まであと {max(0, next_xp - profile['xp'])} XP（初段まで {max(0, SHODAN_XP_THRESHOLD - profile['xp'])} XP）"
    )

    st.markdown(
        f"""
        <div class="rpg-hero" style="text-align:center; padding: 1.8rem 1.5rem;">
            <span class="rpg-pill rpg-pill-gold">DOJO · 10級 → 初段</span>
            <h1 style="margin:0.65rem 0 0.35rem 0; font-size:2.1rem; color:#f8fafc;">🏯 英語四択道場</h1>
            <div style="color:#fde68a; font-size:1.12rem; font-weight:700; margin-top:0.35rem;">
                空欄に入る適語を選びなさい。
            </div>
            <div style="color:#e2e8f0; font-size:0.95rem; font-weight:700; margin-top:0.55rem;">
                現在の段位：<b>{rank_name}</b> ／ {next_hint}
            </div>
            <div style="color:#cbd5e1; font-size:0.86rem; margin-top:0.35rem;">
                1稽古 <b>10問</b> ランダム出題（CSVのC列が正答・選択肢は毎回シャッフル）
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    s1, s2, s3, s4 = st.columns(4)
    s1.metric("段位", rank_name)
    s2.metric("累計XP", f"{profile['xp']}")
    s3.metric("最高コンボ", f"{profile['best_combo']} 🔥")
    s4.metric("習得済み", f"{len(profile['mastered_ids'])} 問")

    st.markdown("#### 🏆 バッジコレクション")
    shelf_html = ['<div class="badge-shelf">']
    for badge_key, _, desc in get_all_badge_definitions():
        cls = "badge-unlocked" if badge_key in unlocked_names else "badge-locked"
        status = "解放済み" if badge_key in unlocked_names else "未解放"
        shelf_html.append(
            f'<div class="badge-chip {cls}" title="{desc}（{status}）">{badge_key}</div>'
        )
    shelf_html.append("</div>")
    st.markdown("".join(shelf_html), unsafe_allow_html=True)

    st.markdown("#### 🚪 道場の入口を選択")
    col_beg, col_adv = st.columns(2)

    with col_beg:
        st.markdown(
            f"""
            <div class="quest-card" style="margin:0 0 0.75rem 0;">
                <span class="rpg-pill rpg-pill-gold">解放済み</span>
                <div style="font-size:1.2rem; font-weight:800; color:#f8fafc; margin-top:0.4rem;">
                    🌱 入門編の門
                </div>
                <div style="color:#cbd5e1; font-size:0.88rem; margin-top:0.25rem;">
                    対象：10級〜初段 ／ 収録：{len(beginner_questions)}問
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("🌱 入門編で稽古開始", type="primary", use_container_width=True):
            st.session_state.course = "beginner"
            st.session_state.source_key = f"beginner:{len(beginner_questions)}"
            restart_quiz(
                beginner_questions,
                shuffle_order=True,
                only_wrong=False,
                max_questions=QUESTIONS_PER_SESSION,
            )
            st.rerun()

    with col_adv:
        adv_badge = "初段免許・解放済み" if unlocked else "🔒 初段で解放"
        adv_pill_cls = "rpg-pill-gold" if unlocked else "rpg-pill"
        st.markdown(
            f"""
            <div class="quest-card" style="margin:0 0 0.75rem 0; opacity:{'1.0' if unlocked else '0.68'};">
                <span class="{adv_pill_cls}">{adv_badge}</span>
                <div style="font-size:1.2rem; font-weight:800; color:#f8fafc; margin-top:0.4rem;">
                    ⚔️ 上級編の門
                </div>
                <div style="color:#cbd5e1; font-size:0.88rem; margin-top:0.25rem;">
                    対象：初段以上 ／ 収録：{len(advanced_questions)}問
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button(
            "⚔️ 上級編で稽古開始" if unlocked else "🔒 上級編（初段で解放）",
            type="primary" if unlocked else "secondary",
            disabled=not unlocked,
            use_container_width=True,
        ):
            st.session_state.course = "advanced"
            st.session_state.source_key = f"advanced:{len(advanced_questions)}"
            restart_quiz(
                advanced_questions,
                shuffle_order=True,
                only_wrong=False,
                max_questions=QUESTIONS_PER_SESSION,
            )
            st.rerun()


def main() -> None:
    inject_dojo_styles()
    profile = ensure_profile()

    beginner_questions = load_questions_from_path(BEGINNER_CSV_PATH)
    advanced_questions = load_questions_from_path(DEFAULT_CSV_PATH)

    if "course" not in st.session_state:
        st.session_state.course = "beginner"

    active_course = st.session_state.course
    if active_course == "advanced" and is_advanced_unlocked(profile):
        source_questions = advanced_questions
        course_label = "⚔️ 上級編"
    else:
        active_course = "beginner"
        st.session_state.course = "beginner"
        source_questions = beginner_questions
        course_label = "🌱 入門編"

    source_key = f"{active_course}:{len(source_questions)}"

    # サイドバー：進捗状況のセーブ / ロードのみ
    with st.sidebar:
        st.header("💾 進捗状況のセーブ")
        st.download_button(
            "進捗をJSONで保存",
            data=export_save_json(profile),
            file_name="english_dojo_save.json",
            mime="application/json",
            use_container_width=True,
        )
        save_upload = st.file_uploader("セーブJSONを読み込む", type=["json"], key="save_loader")
        if save_upload is not None:
            restored = import_save_json(save_upload.getvalue().decode("utf-8", errors="ignore"))
            if restored is not None:
                st.session_state.profile = restored
                st.success("進捗を復元しました！")
            else:
                st.error("JSONの形式が正しくありません。")

    init_state(
        source_questions,
        source_key,
        shuffle_order=True,
        max_questions=QUESTIONS_PER_SESSION,
    )
    questions = st.session_state.quiz_questions
    profile = st.session_state.profile

    if st.session_state.screen == "title":
        if not beginner_questions and not advanced_questions:
            st.error(
                "問題CSVが見つかりません。GitHubリポジトリに `questions_beginner.csv` と `questions.csv` を配置してください。"
            )
            return
        render_title_screen(
            profile=profile,
            beginner_questions=beginner_questions,
            advanced_questions=advanced_questions,
        )
        return

    top_left, top_right = st.columns([3.5, 1])
    with top_left:
        st.markdown(
            f"""
            <div class="rpg-hero" style="padding:0.55rem 0.9rem; margin-bottom:0.35rem;">
                <span class="rpg-pill rpg-pill-gold">DOJO · {course_label}</span>
                <span style="font-size:1.12rem; font-weight:800; color:#f8fafc; margin-left:0.2rem;">
                    🏯 英語四択道場
                </span>
                <span style="color:#fde68a; font-size:0.84rem; font-weight:600; margin-left:0.5rem;">
                    空欄に入る適語を選びなさい。
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with top_right:
        st.markdown("<div style='height:0.32rem;'></div>", unsafe_allow_html=True)
        if st.button("🏠 タイトルへ", use_container_width=True):
            st.session_state.screen = "title"
            st.rerun()

    rank_name, _, _ = calc_dojo_rank(profile["xp"])
    s1, s2, s3, s4 = st.columns(4)
    s1.metric("段位", rank_name, help="10級スタート・初段(900XP)で上級編解放")
    s2.metric("累計XP", f"{profile['xp']}")
    s3.metric("連続コンボ", f"{profile['streak']} 🔥", help=f"最高: {profile['best_combo']}")
    s4.metric("習得済み", f"{len(profile['mastered_ids'])} 問")

    total = max(1, len(questions))
    idx = st.session_state.current_idx
    is_finished = idx >= total
    display_stage = min(idx + 1, total)
    mode_label = "🔁 リベンジ稽古" if st.session_state.review_mode else "⚔️ 通常稽古"
    stage_col, life_col = st.columns([2.6, 1.4])
    with stage_col:
        st.markdown(
            f'<span class="rpg-pill">{mode_label}</span>'
            f'<span class="rpg-pill rpg-pill-gold">STAGE {display_stage} / {total}</span>',
            unsafe_allow_html=True,
        )
        st.progress(min(1.0, max(0.0, display_stage / total)))

    current_q = questions[min(idx, total - 1)]
    answered = idx in st.session_state.answers
    eliminated = st.session_state.eliminated_by_q.get(idx, [])

    with life_col:
        can_use_5050 = (
            (not is_finished)
            and (not answered)
            and (not eliminated)
            and (st.session_state.lifelines_left > 0)
            and (len(current_q["shuffled_options"]) >= 3)
        )
        if st.button(
            f"🪄 50:50（残{st.session_state.lifelines_left}）",
            disabled=not can_use_5050,
            use_container_width=True,
            help="誤答を最大2つ除外します（使用すると獲得XPが-10）",
        ):
            wrong_opts = [o for o in current_q["shuffled_options"] if o != current_q["answer"]]
            remove_count = min(2, len(wrong_opts))
            removed = random.sample(wrong_opts, k=remove_count)
            st.session_state.eliminated_by_q[idx] = removed
            st.session_state.lifelines_left -= 1
            st.rerun()

    if not is_finished:
        prompt_html = format_question_html(current_q["prompt"])
        st.markdown(
            f"""
            <div class="quest-card">
                <span class="rpg-pill">{current_q['id']}</span>
                <span class="rpg-pill">{current_q['q_type']}</span>
                <div class="question-prompt">{prompt_html}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if eliminated:
            st.markdown(
                f'<div class="eliminated-box">除外された選択肢: {" / ".join(eliminated)}</div>',
                unsafe_allow_html=True,
            )

        visible_options = [o for o in current_q["shuffled_options"] if o not in eliminated]
        default_choice = st.session_state.answers.get(idx, visible_options[0])
        if default_choice not in visible_options:
            default_choice = visible_options[0]

        selected = st.radio(
            "選択肢を選んでください",
            options=visible_options,
            index=visible_options.index(default_choice),
            key=f"radio_{st.session_state.source_key}_{idx}_{len(visible_options)}",
            disabled=answered,
        )

        act_col1, act_col2, act_col3 = st.columns([1.4, 1, 1])
        with act_col1:
            submit_clicked = st.button(
                "回答する",
                type="primary",
                disabled=answered,
                use_container_width=True,
            )
        with act_col2:
            prev_clicked = st.button("← 前へ", disabled=(idx == 0), use_container_width=True)
        with act_col3:
            next_label = "結果を見る" if idx == total - 1 else "次へ →"
            next_clicked = st.button(next_label, use_container_width=True)

        if submit_clicked:
            correct_ans = current_q["answer"]
            is_correct = selected == correct_ans
            st.session_state.answers[idx] = selected

            profile["total_answered"] += 1
            if is_correct:
                profile["total_correct"] += 1
                profile["streak"] += 1
                profile["best_combo"] = max(profile["best_combo"], profile["streak"])
                profile["mastered_ids"].add(str(current_q["id"]))
                st.session_state.run_correct += 1

                base_xp = 20 if not eliminated else 10
                combo_bonus = min(profile["streak"] - 1, 5) * 5
                gained_xp = base_xp + combo_bonus

                prev_unlocked = is_advanced_unlocked(profile)
                profile["xp"] += gained_xp
                if is_advanced_unlocked(profile):
                    profile["advanced_unlocked"] = True
                    if not prev_unlocked:
                        st.session_state.just_unlocked_advanced = True
                st.session_state.last_xp_gain = (idx, gained_xp, profile["streak"])
            else:
                profile["streak"] = 0
                st.session_state.last_xp_gain = (idx, 0, 0)
                if idx not in st.session_state.wrong_indices:
                    st.session_state.wrong_indices.append(idx)
            st.rerun()

        if prev_clicked and idx > 0:
            st.session_state.current_idx -= 1
            st.rerun()

        if next_clicked:
            if idx < total - 1:
                st.session_state.current_idx += 1
            else:
                st.session_state.current_idx = total
            st.rerun()

        if answered:
            chosen = st.session_state.answers[idx]
            correct_ans = current_q["answer"]
            is_correct = chosen == correct_ans
            last_gain = st.session_state.get("last_xp_gain")
            xp_note = (
                f"（+{last_gain[1]} XP / {last_gain[2]}コンボ）"
                if last_gain and last_gain[0] == idx
                else ""
            )
            if is_correct:
                headline = (
                    f"✅ クリティカル正解！{xp_note} 🔥"
                    if last_gain and last_gain[0] == idx and last_gain[2] >= 3
                    else f"✅ 正解です！{xp_note}"
                )
                card_cls = "feedback-ok"
            else:
                headline = f"❌ ミス！正答は「<b>{correct_ans}</b>」です。"
                card_cls = "feedback-ng"

            explanation_text = (
                current_q["explanation"] if current_q["explanation"] else "解説はありません。"
            )
            st.markdown(
                f"""
                <div class="feedback-card {card_cls}">
                    <div style="font-weight:800; color:#f8fafc; margin-bottom:0.2rem;">{headline}</div>
                    <div style="color:#e2e8f0;"><b>解説：</b>{explanation_text}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.session_state.pop("just_unlocked_advanced", False):
                st.balloons()
                st.success("🥋 初段に到達しました！タイトル画面から「上級編」が選択できるようになりました！")

    if st.session_state.current_idx >= total:
        st.divider()
        correct_count = sum(
            1 for i, q in enumerate(questions) if st.session_state.answers.get(i) == q["answer"]
        )
        if not st.session_state.run_recorded:
            if correct_count == total and total > 0:
                profile["perfect_runs"] += 1
            st.session_state.run_recorded = True

        rank_after, _, _ = calc_dojo_rank(profile["xp"])
        st.subheader("稽古結果")
        st.write(f"正解数: **{correct_count} / {total}** ／ 現在の段位: **{rank_after}**")
        if correct_count == total and total > 0:
            st.balloons()
            st.success("👑 全問正解パーフェクト達成！")

        wrong_count = len(st.session_state.wrong_indices)
        r_col1, r_col2, r_col3 = st.columns(3)
        with r_col1:
            if st.button("もう一度10問稽古", type="primary", use_container_width=True):
                restart_quiz(
                    source_questions,
                    shuffle_order=True,
                    only_wrong=False,
                    max_questions=QUESTIONS_PER_SESSION,
                )
                st.rerun()
        with r_col2:
            if wrong_count > 0 and st.button(
                f"間違えた{wrong_count}問を復習", use_container_width=True
            ):
                restart_quiz(
                    source_questions,
                    shuffle_order=True,
                    only_wrong=True,
                    max_questions=QUESTIONS_PER_SESSION,
                )
                st.rerun()
        with r_col3:
            if st.button("🏠 タイトルへ戻る", use_container_width=True):
                st.session_state.screen = "title"
                st.rerun()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        st.error("アプリの実行中にエラーが発生しました。")
        st.exception(exc)
