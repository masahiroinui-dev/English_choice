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

SPECIAL_RANK_BG_CANDIDATES: dict[str, list[Path]] = {
    "超人": [
        Path(__file__).parent / "bg_superhuman.png",
        Path(__file__).parent / "bg_superhuman.jpg",
        Path(__file__).parent / "bg_superhuman.jpeg",
        Path(__file__).parent / "bg_superhuman.webp",
    ],
    "怪物": [
        Path(__file__).parent / "bg_monster.png",
        Path(__file__).parent / "bg_monster.jpg",
        Path(__file__).parent / "bg_monster.jpeg",
        Path(__file__).parent / "bg_monster.webp",
    ],
    "鬼": [
        Path(__file__).parent / "bg_oni.png",
        Path(__file__).parent / "bg_oni.jpg",
        Path(__file__).parent / "bg_oni.jpeg",
        Path(__file__).parent / "bg_oni.webp",
    ],
    "ゴッド": [
        Path(__file__).parent / "bg_god.png",
        Path(__file__).parent / "bg_god.jpg",
        Path(__file__).parent / "bg_god.jpeg",
        Path(__file__).parent / "bg_god.webp",
    ],
}

XP_PER_LEVEL = 100
MAX_LIFELINES_PER_RUN = 2
QUESTIONS_PER_SESSION = 10

DOJO_RANK_LADDER = [
    "10級",
    "9級",
    "8級",
    "7級",
    "6級",
    "5級",
    "4級",
    "3級",
    "2級",
    "1級",
    "初段",
    "2段",
    "3段",
    "4段",
    "5段",
    "6段",
    "7段",
    "8段",
    "9段",
    "10段",
    "超人",
    "怪物",
    "鬼",
    "ゴッド",
]

EXPECTED_HEADERS = [
    "問題番号",
    "出題英文",
    "正解選択肢",
    "その他の選択肢１",
    "その他の選択肢２",
    "その他の選択肢３",
    "詳細解説",
]

BADGE_DEFS = [
    ("first_clear", "初陣", "🌱", "1問正解する"),
    ("combo_3", "3コンボ", "🔥", "3問連続正解を達成"),
    ("combo_7", "7コンボ", "⚡", "7問連続正解を達成"),
    ("master_10", "積み上げ", "📚", "累計10問を習得"),
    ("perfect_run", "パーフェクト", "👑", "1セッション全問正解"),
    ("shodan", "初段免許", "🥋", "初段に到達して上級編を解放"),
]


def calc_dojo_rank(xp: int) -> tuple[str, int, int | None]:
    """
    累計XPから道場の段位を返す。
    10級(0) -> ... -> 1級(900) -> 初段(1000) -> ... -> 10段(1900)
    -> 超人(2000) -> 怪物(2100) -> 鬼(2200) -> ゴッド(2300+)
    """
    safe_xp = max(0, int(xp))
    step = safe_xp // XP_PER_LEVEL
    max_idx = len(DOJO_RANK_LADDER) - 1
    rank_idx = min(step, max_idx)
    rank_name = DOJO_RANK_LADDER[rank_idx]
    next_xp = None if rank_idx >= max_idx else (rank_idx + 1) * XP_PER_LEVEL
    return rank_name, rank_idx, next_xp


def is_advanced_unlocked(profile: dict) -> bool:
    """初段到達（またはセーブ復元時の解放フラグ）で上級編を解放する。"""
    if profile.get("advanced_unlocked", False):
        return True
    _, rank_idx, _ = calc_dojo_rank(profile.get("xp", 0))
    return rank_idx >= 10


def load_background_data_uri(rank_name: str | None = None) -> tuple[str | None, str | None]:
    """
    ランクに応じた背景画像（超人/怪物/鬼/ゴッド専用）または基本背景画像を探し、
    (data_uri, matched_rank) を返す。
    """
    mime_map = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }

    if rank_name in SPECIAL_RANK_BG_CANDIDATES:
        for path in SPECIAL_RANK_BG_CANDIDATES[rank_name]:
            if path.exists() and path.is_file():
                try:
                    mime = mime_map.get(path.suffix.lower(), "image/png")
                    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
                    return f"data:{mime};base64,{encoded}", rank_name
                except Exception:
                    continue

    for path in BG_IMAGE_CANDIDATES:
        if path.exists() and path.is_file():
            try:
                mime = mime_map.get(path.suffix.lower(), "image/png")
                encoded = base64.b64encode(path.read_bytes()).decode("ascii")
                return f"data:{mime};base64,{encoded}", None
            except Exception:
                continue
    return None, None


def inject_dojo_styles(rank_name: str = "10級") -> None:
    """ダーク基調・パープル＆ゴールド・道場風UI＋ランク別背景画像対応のCSSを注入する。"""
    bg_uri, special_rank = load_background_data_uri(rank_name)
    special_overlay = {
        "超人": "linear-gradient(135deg, rgba(14, 165, 233, 0.34), rgba(15, 23, 42, 0.78))",
        "怪物": "linear-gradient(135deg, rgba(147, 51, 234, 0.38), rgba(15, 23, 42, 0.82))",
        "鬼": "linear-gradient(135deg, rgba(220, 38, 38, 0.42), rgba(15, 23, 42, 0.82))",
        "ゴッド": "linear-gradient(135deg, rgba(245, 158, 11, 0.38), rgba(124, 58, 237, 0.32), rgba(9, 13, 22, 0.78))",
    }
    special_anim_css = ""
    if special_rank:
        special_anim_css = """
        @keyframes rankAuraPulse {
            0% { filter: saturate(1.05) brightness(0.98); }
            50% { filter: saturate(1.28) brightness(1.08); }
            100% { filter: saturate(1.05) brightness(0.98); }
        }
        .stApp::before {
            content: "";
            position: fixed;
            inset: 0;
            pointer-events: none;
            z-index: 0;
            animation: rankAuraPulse 4.5s ease-in-out infinite;
        }
        """
        if special_rank == "超人":
            special_anim_css += """
            .stApp::before {
                background: radial-gradient(circle at 50% 15%, rgba(56, 189, 248, 0.24), transparent 62%);
            }
            """
        elif special_rank == "怪物":
            special_anim_css += """
            .stApp::before {
                background: radial-gradient(circle at 25% 75%, rgba(168, 85, 247, 0.28), transparent 65%);
            }
            """
        elif special_rank == "鬼":
            special_anim_css += """
            .stApp::before {
                background: radial-gradient(circle at 50% 50%, rgba(239, 68, 68, 0.28), transparent 65%);
                box-shadow: inset 0 0 90px rgba(220, 38, 38, 0.35);
            }
            """
        elif special_rank == "ゴッド":
            special_anim_css += """
            .stApp::before {
                background: radial-gradient(circle at 50% 20%, rgba(251, 191, 36, 0.32), rgba(168, 85, 247, 0.16) 45%, transparent 72%);
            }
            """

    if bg_uri:
        overlay = special_overlay.get(
            special_rank or "",
            "linear-gradient(rgba(9, 13, 22, 0.72), rgba(15, 23, 42, 0.82))",
        )
        app_bg_css = f"background: {overlay}, url('{bg_uri}') center / cover fixed no-repeat;"
    else:
        overlay = special_overlay.get(special_rank or "", "")
        if overlay:
            app_bg_css = (
                f"background: {overlay}, "
                "radial-gradient(circle at 15% 10%, #1e1b4b 0%, #0f172a 45%, #090d16 100%);"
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
        {special_anim_css}

        .block-container {{
            padding-top: 1.1rem !important;
            padding-bottom: 1.2rem !important;
            max-width: 920px;
            position: relative;
            z-index: 1;
        }}

        [data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #111827 0%, #0b1020 100%);
            border-right: 1px solid rgba(148, 163, 184, 0.22);
        }}
        [data-testid="stSidebar"] * {{
            color: #f1f5f9 !important;
        }}
        [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {{
            background: rgba(30, 41, 59, 0.85) !important;
            border: 1px dashed rgba(148, 163, 184, 0.5) !important;
        }}

        .rpg-hero {{
            background: linear-gradient(135deg, rgba(124, 58, 237, 0.34), rgba(15, 23, 42, 0.88) 55%, rgba(245, 158, 11, 0.22));
            border: 1px solid rgba(167, 139, 250, 0.35);
            border-radius: 18px;
            padding: 1.15rem 1.4rem;
            box-shadow: 0 14px 34px rgba(0, 0, 0, 0.38);
            margin-bottom: 0.75rem;
        }}

        .rpg-pill {{
            display: inline-block;
            padding: 0.16rem 0.65rem;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            background: rgba(124, 58, 237, 0.28);
            border: 1px solid rgba(196, 181, 253, 0.45);
            color: #ede9fe;
            margin-right: 0.35rem;
        }}
        .rpg-pill-gold {{
            background: rgba(245, 158, 11, 0.22);
            border-color: rgba(251, 191, 36, 0.55);
            color: #fde68a;
        }}

        [data-testid="stMetric"] {{
            background: rgba(15, 23, 42, 0.82);
            border: 1px solid rgba(148, 163, 184, 0.24);
            border-radius: 12px;
            padding: 0.55rem 0.75rem;
        }}
        [data-testid="stMetricLabel"] {{
            color: #cbd5e1 !important;
            font-size: 0.74rem !important;
        }}
        [data-testid="stMetricValue"] {{
            color: #f8fafc !important;
            font-size: 1.35rem !important;
            font-weight: 800 !important;
        }}

        .badge-shelf {{
            display: flex;
            flex-wrap: wrap;
            gap: 0.4rem;
            margin: 0.35rem 0 0.65rem 0;
        }}
        .badge-chip {{
            display: inline-flex;
            align-items: center;
            gap: 0.3rem;
            padding: 0.26rem 0.62rem;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 700;
            border: 1px solid rgba(148, 163, 184, 0.28);
        }}
        .badge-unlocked {{
            background: linear-gradient(135deg, rgba(245, 158, 11, 0.25), rgba(124, 58, 237, 0.28));
            border-color: rgba(251, 191, 36, 0.65);
            color: #fef3c7;
        }}
        .badge-locked {{
            background: rgba(15, 23, 42, 0.65);
            color: #94a3b8;
            opacity: 0.68;
        }}

        .quest-card {{
            background: rgba(15, 23, 42, 0.88);
            border: 1px solid rgba(139, 92, 246, 0.42);
            border-radius: 14px;
            padding: 0.85rem 1.15rem;
            margin-bottom: 0.55rem;
            box-shadow: 0 8px 22px rgba(0, 0, 0, 0.3);
        }}
        .question-prompt {{
            font-size: 1.16rem;
            font-weight: 700;
            line-height: 1.55;
            color: #f8fafc;
            margin-top: 0.35rem;
        }}
        .blank-slot {{
            display: inline-block;
            min-width: 4.5rem;
            padding: 0.03rem 0.55rem;
            margin: 0 0.15rem;
            border-radius: 7px;
            background: rgba(245, 158, 11, 0.2);
            border-bottom: 2px solid #fbbf24;
            color: #fde68a;
            text-align: center;
            font-weight: 800;
        }}

        .eliminated-box {{
            font-size: 0.78rem;
            color: #cbd5e1;
            background: rgba(30, 41, 59, 0.78);
            border-left: 3px solid #f59e0b;
            padding: 0.28rem 0.65rem;
            border-radius: 6px;
            margin-bottom: 0.4rem;
        }}

        div[data-testid="stRadio"] > label {{
            color: #e2e8f0 !important;
            font-size: 0.84rem !important;
            font-weight: 700 !important;
            margin-bottom: 0.25rem !important;
        }}
        div[data-testid="stRadio"] div[role="radiogroup"] {{
            display: grid !important;
            grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
            gap: 0.4rem !important;
        }}
        div[data-testid="stRadio"] div[role="radiogroup"] > label {{
            display: flex !important;
            align-items: center !important;
            background: rgba(15, 23, 42, 0.88) !important;
            border: 1px solid rgba(148, 163, 184, 0.35) !important;
            border-radius: 10px !important;
            padding: 0.45rem 0.72rem !important;
            margin: 0 !important;
            cursor: pointer !important;
        }}
        div[data-testid="stRadio"] div[role="radiogroup"] > label * {{
            color: #f8fafc !important;
            font-size: 0.92rem !important;
            font-weight: 600 !important;
        }}

        .stButton > button,
        button[data-testid="stBaseButton-secondary"],
        button[data-testid="stBaseButton-primary"] {{
            border-radius: 10px !important;
            font-weight: 700 !important;
            padding: 0.42rem 0.8rem !important;
            min-height: 2.35rem !important;
        }}
        .stButton > button:not(:disabled) {{
            background: rgba(30, 41, 59, 0.92) !important;
            color: #f8fafc !important;
            border: 1px solid rgba(148, 163, 184, 0.45) !important;
        }}
        button[data-testid="stBaseButton-primary"]:not(:disabled) {{
            background: linear-gradient(135deg, #7c3aed 0%, #db2777 55%, #f59e0b 100%) !important;
            color: #ffffff !important;
            border: none !important;
        }}
        .stButton > button:disabled,
        button[data-testid="stBaseButton-secondary"]:disabled {{
            background: rgba(30, 41, 59, 0.65) !important;
            color: #cbd5e1 !important;
            border: 1px solid rgba(148, 163, 184, 0.25) !important;
            opacity: 0.75 !important;
        }}

        .feedback-card {{
            border-radius: 12px;
            padding: 0.65rem 0.9rem;
            margin-top: 0.45rem;
            border: 1px solid rgba(148, 163, 184, 0.35);
            background: rgba(15, 23, 42, 0.92);
        }}
        .feedback-ok {{
            border-color: rgba(34, 197, 94, 0.7);
            background: rgba(20, 83, 45, 0.55);
        }}
        .feedback-ng {{
            border-color: rgba(239, 68, 68, 0.75);
            background: rgba(127, 29, 29, 0.58);
        }}
        .feedback-title {{
            font-size: 0.95rem;
            font-weight: 800;
            color: #f8fafc;
            margin-bottom: 0.18rem;
        }}
        .feedback-exp {{
            font-size: 0.85rem;
            line-height: 1.45;
            color: #e2e8f0;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def detect_encoding_and_decode(raw_bytes: bytes) -> str:
    """CSVバイト列を文字コード自動判別してデコードする。"""
    for enc in ("utf-8-sig", "utf-8", "cp932", "shift_jis"):
        try:
            return raw_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def parse_questions_csv(text: str) -> tuple[list[dict], list[str]]:
    """ヘッダーありA〜G列CSVをパースして問題リストを返す。"""
    errors: list[str] = []
    cleaned = text.lstrip("\ufeff").strip()
    if not cleaned:
        return [], ["CSVが空です。"]

    sample = cleaned[:2048]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
    except csv.Error:
        dialect = csv.excel

    reader = csv.reader(io.StringIO(cleaned), dialect)
    rows = list(reader)
    if not rows:
        return [], ["CSVにデータ行がありません。"]

    header = [h.strip() for h in rows[0]]
    if header != EXPECTED_HEADERS:
        errors.append(
            f"ヘッダーは {EXPECTED_HEADERS} を想定しています（検出: {header}）。"
        )

    questions: list[dict] = []
    for row_idx, row in enumerate(rows[1:], start=2):
        if not row or all(not c.strip() for c in row):
            continue
        if len(row) < 6:
            errors.append(f"{row_idx}行目: 列数が不足しているためスキップしました。")
            continue

        padded = list(row) + [""] * max(0, 7 - len(row))
        q_id = padded[0].strip() or f"Q{row_idx - 1}"
        prompt = padded[1].strip()
        answer = padded[2].strip()
        distractors = [padded[3].strip(), padded[4].strip(), padded[5].strip()]
        explanation = padded[6].strip()

        if not prompt or not answer:
            errors.append(f"{row_idx}行目: 出題英文または正解選択肢が空のためスキップしました。")
            continue

        options: list[str] = []
        for opt in [answer] + distractors:
            if opt and opt not in options:
                options.append(opt)

        if len(options) < 2:
            errors.append(f"{row_idx}行目: 選択肢が不足しているためスキップしました。")
            continue

        questions.append(
            {
                "id": q_id,
                "q_type": detect_question_type(prompt),
                "prompt": prompt,
                "answer": answer,
                "options": options,
                "explanation": explanation,
            }
        )

    return questions, errors


def detect_question_type(prompt: str) -> str:
    """出題英文から問題種別ラベルを推定する。"""
    if re.search(r"_{2,}|\(\s*\)|（\s*）", prompt):
        return "空欄補充"
    if "並べ替" in prompt or "/" in prompt:
        return "語順・表現"
    return "四択問題"


def format_question_html(prompt: str) -> str:
    """英文中の空欄表現をハイライト表示用HTMLへ変換する。"""
    escaped = (
        prompt.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    return re.sub(
        r"_{2,}|\(\s*\)|（\s*）",
        '<span class="blank-slot">(　)</span>',
        escaped,
    )


@st.cache_data(show_spinner=False)
def load_questions_from_path(path_str: str, mtime: float) -> tuple[list[dict], list[str]]:
    """指定パスのCSVを読み込む（更新日時ベースでキャッシュ）。"""
    _ = mtime
    path = Path(path_str)
    if not path.exists() or not path.is_file():
        return [], [f"CSVファイルが見つかりません: {path.name}"]
    text = detect_encoding_and_decode(path.read_bytes())
    return parse_questions_csv(text)


def ensure_profile() -> dict:
    """セッション内の道場プロフィールを初期化する。"""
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


def get_unlocked_badges(profile: dict) -> set[str]:
    """現在のプロフィールから解放済みバッジID集合を返す。"""
    unlocked: set[str] = set()
    if profile["total_correct"] >= 1:
        unlocked.add("first_clear")
    if profile["best_combo"] >= 3:
        unlocked.add("combo_3")
    if profile["best_combo"] >= 7:
        unlocked.add("combo_7")
    if len(profile["mastered_ids"]) >= 10:
        unlocked.add("master_10")
    if profile["perfect_runs"] >= 1:
        unlocked.add("perfect_run")
    if is_advanced_unlocked(profile):
        unlocked.add("shodan")
    return unlocked


def render_badge_shelf(profile: dict) -> None:
    """バッジコレクション棚を描画する。"""
    unlocked = get_unlocked_badges(profile)
    chips = []
    for badge_id, label, icon, desc in BADGE_DEFS:
        is_open = badge_id in unlocked
        cls = "badge-unlocked" if is_open else "badge-locked"
        chips.append(
            f'<span class="badge-chip {cls}" title="{desc}">{icon} {label}</span>'
        )
    st.markdown(f'<div class="badge-shelf">{"".join(chips)}</div>', unsafe_allow_html=True)


def export_save_json(profile: dict) -> str:
    """進捗プロフィールをJSON文字列へ変換する。"""
    payload = {
        "version": 2,
        "profile": {
            "xp": profile["xp"],
            "streak": profile["streak"],
            "best_combo": profile["best_combo"],
            "total_answered": profile["total_answered"],
            "total_correct": profile["total_correct"],
            "perfect_runs": profile["perfect_runs"],
            "advanced_unlocked": is_advanced_unlocked(profile),
            "mastered_ids": sorted(profile["mastered_ids"]),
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
            "advanced_unlocked": bool(prof.get("advanced_unlocked", False)) or (rank_idx >= 10),
            "mastered_ids": mastered_set,
        }
    except Exception:
        return None


def start_session(
    questions: list[dict],
    source_key: str,
    course_label: str,
    review_mode: bool = False,
) -> None:
    """稽古セッションを開始する。"""
    pool = list(questions)
    random.shuffle(pool)
    selected = pool[: min(QUESTIONS_PER_SESSION, len(pool))]

    session_qs: list[dict] = []
    for q in selected:
        opts = list(q["options"])
        random.shuffle(opts)
        session_qs.append({**q, "shuffled_options": opts})

    st.session_state.active_questions = session_qs
    st.session_state.source_key = source_key
    st.session_state.course_label = course_label
    st.session_state.review_mode = review_mode
    st.session_state.current_idx = 0
    st.session_state.answers = {}
    st.session_state.eliminated_by_q = {}
    st.session_state.lifelines_left = MAX_LIFELINES_PER_RUN
    st.session_state.wrong_indices = []
    st.session_state.run_correct = 0
    st.session_state.run_perfect_recorded = False
    st.session_state.last_xp_gain = None
    st.session_state.screen = "game"


def render_sidebar(profile: dict) -> None:
    """サイドバーには進捗のセーブ／ロードのみを配置する。"""
    with st.sidebar:
        st.markdown("### 💾 進捗状況のセーブ")
        st.download_button(
            "進捗をJSONで保存",
            data=export_save_json(profile),
            file_name="dojo_save.json",
            mime="application/json",
            use_container_width=True,
        )
        uploaded_save = st.file_uploader(
            "セーブJSONを読み込む",
            type=["json"],
            key="save_uploader",
        )
        if uploaded_save is not None:
            restored = import_save_json(detect_encoding_and_decode(uploaded_save.getvalue()))
            if restored is not None:
                st.session_state.profile = restored
                st.success("進捗を復元しました。")
            else:
                st.error("JSONの形式が正しくありません。")


def render_title_screen(
    profile: dict,
    beginner_questions: list[dict],
    beginner_errors: list[str],
    advanced_questions: list[dict],
    advanced_errors: list[str],
) -> None:
    """道場タイトル画面（入門編・上級編の入口選択）。"""
    rank_name, _, next_xp = calc_dojo_rank(profile["xp"])
    unlocked = is_advanced_unlocked(profile)
    next_hint = (
        "最高境地・ゴッド到達！"
        if next_xp is None
        else f"次の段位まであと {max(0, next_xp - profile['xp'])} XP（初段で上級編解放）"
    )

    st.markdown(
        f"""
        <div class="rpg-hero" style="text-align:center;">
            <span class="rpg-pill rpg-pill-gold">DOJO · 10級 → 10段 → ゴッド</span>
            <h1 style="margin:0.45rem 0 0.25rem 0; font-size:2rem; color:#f8fafc;">🏯 英語四択道場</h1>
            <p style="margin:0; color:#cbd5e1; font-size:0.9rem;">{next_hint}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("段位", rank_name)
    c2.metric("累計XP", profile["xp"])
    c3.metric("最高コンボ", f"{profile['best_combo']} 🔥")
    c4.metric("習得済み", f"{len(profile['mastered_ids'])} 問")

    render_badge_shelf(profile)

    col_beg, col_adv = st.columns(2)
    with col_beg:
        st.markdown("#### 🥋 入門編の門")
        st.caption(f"収録: {len(beginner_questions)} 問（1セッション {QUESTIONS_PER_SESSION} 問）")
        if beginner_errors:
            st.warning(" / ".join(beginner_errors))
        if st.button(
            "▶ 入門編で稽古を始める",
            type="primary",
            disabled=len(beginner_questions) == 0,
            use_container_width=True,
            key="start_beginner_btn",
        ):
            start_session(beginner_questions, "beginner", "入門編", review_mode=False)
            st.rerun()

    with col_adv:
        st.markdown("#### ⚔️ 上級編の門")
        st.caption(f"収録: {len(advanced_questions)} 問（初段到達で解放）")
        if advanced_errors:
            st.warning(" / ".join(advanced_errors))
        if not unlocked:
            st.info("🔒 初段に到達すると選択できるようになります。")
        if st.button(
            "▶ 上級編で稽古を始める" if unlocked else "🔒 上級編（初段で解放）",
            type="primary" if unlocked else "secondary",
            disabled=(not unlocked) or (len(advanced_questions) == 0),
            use_container_width=True,
            key="start_advanced_btn",
        ):
            start_session(advanced_questions, "advanced", "上級編", review_mode=False)
            st.rerun()


def render_game_screen(profile: dict) -> None:
    """ゲーム画面（1画面内に問題・選択肢・回答・正誤解説を収める構成）。"""
    questions = st.session_state.get("active_questions", [])
    if not questions:
        st.session_state.screen = "title"
        st.rerun()

    rank_name, _, _ = calc_dojo_rank(profile["xp"])
    total = len(questions)
    idx = st.session_state.current_idx
    is_finished = idx >= total
    display_stage = min(idx + 1, total)

    top_l, top_r = st.columns([3.2, 1])
    with top_l:
        mode_label = "🔁 リベンジ" if st.session_state.review_mode else "⚔️ 稽古"
        course_label = st.session_state.get("course_label", "道場")
        st.markdown(
            f'<span class="rpg-pill">{course_label} · {mode_label}</span>'
            f'<span class="rpg-pill rpg-pill-gold">{rank_name}</span>'
            f'<span class="rpg-pill">STAGE {display_stage}/{total}</span>',
            unsafe_allow_html=True,
        )
    with top_r:
        if st.button("🏠 タイトルへ", use_container_width=True, key="back_title_btn"):
            st.session_state.screen = "title"
            st.rerun()

    st.progress(min(1.0, max(0.0, display_stage / total)))

    if not is_finished:
        current_q = questions[idx]
        answered = idx in st.session_state.answers
        eliminated = st.session_state.eliminated_by_q.get(idx, [])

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
                f'<div class="eliminated-box">除外: {" / ".join(eliminated)}</div>',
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

        can_use_5050 = (
            (not answered)
            and (not eliminated)
            and (st.session_state.lifelines_left > 0)
            and (len(current_q["shuffled_options"]) >= 3)
        )
        b1, b2, b3, b4 = st.columns([1.2, 1.15, 0.9, 1.0])
        with b1:
            submit_clicked = st.button(
                "回答する",
                type="primary",
                disabled=answered,
                use_container_width=True,
            )
        with b2:
            lifeline_clicked = st.button(
                f"🪄 50:50({st.session_state.lifelines_left})",
                disabled=not can_use_5050,
                use_container_width=True,
            )
        with b3:
            prev_clicked = st.button("← 前へ", disabled=(idx == 0), use_container_width=True)
        with b4:
            next_label = "結果へ" if idx == total - 1 else "次へ →"
            next_clicked = st.button(next_label, use_container_width=True)

        if lifeline_clicked:
            wrong_opts = [o for o in current_q["shuffled_options"] if o != current_q["answer"]]
            removed = random.sample(wrong_opts, k=min(2, len(wrong_opts)))
            st.session_state.eliminated_by_q[idx] = removed
            st.session_state.lifelines_left -= 1
            st.rerun()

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
                prev_rank, _, _ = calc_dojo_rank(profile["xp"])
                profile["xp"] += gained_xp
                new_rank, _, _ = calc_dojo_rank(profile["xp"])

                if is_advanced_unlocked(profile):
                    profile["advanced_unlocked"] = True
                    if not prev_unlocked:
                        st.session_state.just_unlocked_advanced = True
                if new_rank != prev_rank and new_rank in SPECIAL_RANK_BG_CANDIDATES:
                    st.session_state.just_reached_special_rank = new_rank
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
            st.session_state.current_idx = idx + 1 if idx < total - 1 else total
            st.rerun()

        if answered:
            chosen = st.session_state.answers[idx]
            correct_ans = current_q["answer"]
            is_correct = chosen == correct_ans
            exp_text = current_q["explanation"] if current_q["explanation"] else "解説はありません。"
            if is_correct:
                last_gain = st.session_state.get("last_xp_gain")
                xp_note = (
                    f" (+{last_gain[1]}XP / {last_gain[2]}コンボ)"
                    if last_gain and last_gain[0] == idx
                    else ""
                )
                st.markdown(
                    f'<div class="feedback-card feedback-ok">'
                    f'<div class="feedback-title">⭕ 正解！{xp_note}</div>'
                    f'<div class="feedback-exp">{exp_text}</div></div>',
                    unsafe_allow_html=True,
                )
                if st.session_state.pop("just_unlocked_advanced", False):
                    st.balloons()
                    st.success("🥋 初段に到達しました！タイトル画面から「上級編」が選択できます！")
                special_rank_msg = st.session_state.pop("just_reached_special_rank", None)
                if special_rank_msg:
                    st.balloons()
                    st.success(f"✨ 覚醒！「{special_rank_msg}」に到達し、専用背景エフェクトが発動！")
            else:
                st.markdown(
                    f'<div class="feedback-card feedback-ng">'
                    f'<div class="feedback-title">❌ 不正解（正答: {correct_ans}）</div>'
                    f'<div class="feedback-exp">{exp_text}</div></div>',
                    unsafe_allow_html=True,
                )

    if is_finished:
        correct_count = st.session_state.run_correct
        if correct_count == total and total > 0 and not st.session_state.run_perfect_recorded:
            profile["perfect_runs"] += 1
            st.session_state.run_perfect_recorded = True

        st.markdown(
            f"""
            <div class="quest-card">
                <h3 style="margin:0 0 0.35rem 0;">🏆 稽古結果</h3>
                <p style="margin:0; font-size:1.05rem;">
                    正解数: <b>{correct_count} / {total}</b> 問 ｜ 現在の段位: <b>{rank_name}</b>
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        wrong_qs = [questions[i] for i in st.session_state.wrong_indices if i < total]
        source_key = st.session_state.get("source_key", "beginner")
        base_source_key = source_key.removesuffix("_review")
        course_label = st.session_state.get("course_label", "道場")
        pool_questions = (
            st.session_state.get("advanced_pool", [])
            if base_source_key == "advanced"
            else st.session_state.get("beginner_pool", [])
        ) or questions

        r1, r2, r3 = st.columns(3)
        with r1:
            if wrong_qs and st.button(
                "🔁 間違えた問題でリベンジ",
                type="primary",
                use_container_width=True,
                key="revenge_btn",
            ):
                start_session(
                    wrong_qs,
                    f"{base_source_key}_review",
                    course_label,
                    review_mode=True,
                )
                st.rerun()
        with r2:
            if st.button(
                "🎲 ランダム稽古を続ける",
                type="primary" if not wrong_qs else "secondary",
                use_container_width=True,
                key="continue_random_btn",
            ):
                start_session(
                    pool_questions,
                    base_source_key,
                    course_label,
                    review_mode=False,
                )
                st.rerun()
        with r3:
            if st.button("🏠 タイトルへ戻る", use_container_width=True, key="result_back_title_btn"):
                st.session_state.screen = "title"
                st.rerun()


def main() -> None:
    profile = ensure_profile()
    rank_name, _, _ = calc_dojo_rank(profile["xp"])
    inject_dojo_styles(rank_name=rank_name)

    beg_mtime = BEGINNER_CSV_PATH.stat().st_mtime if BEGINNER_CSV_PATH.exists() else 0.0
    adv_mtime = DEFAULT_CSV_PATH.stat().st_mtime if DEFAULT_CSV_PATH.exists() else 0.0
    beginner_questions, beginner_errors = load_questions_from_path(str(BEGINNER_CSV_PATH), beg_mtime)
    advanced_questions, advanced_errors = load_questions_from_path(str(DEFAULT_CSV_PATH), adv_mtime)
    st.session_state.beginner_pool = beginner_questions
    st.session_state.advanced_pool = advanced_questions

    render_sidebar(profile)

    if st.session_state.get("screen", "title") == "game":
        render_game_screen(profile)
    else:
        render_title_screen(
            profile,
            beginner_questions,
            beginner_errors,
            advanced_questions,
            advanced_errors,
        )


if __name__ == "__main__":
    main()
