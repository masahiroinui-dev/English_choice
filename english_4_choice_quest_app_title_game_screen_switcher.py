import csv
import io
import json
import random
from pathlib import Path
import streamlit as st

# ページ基本設定
st.set_page_config(
    page_title="英語4択クエスト",
    page_icon="⚔️",
    layout="centered",
)

DEFAULT_CSV_PATH = Path(__file__).parent / "questions.csv"
XP_PER_LEVEL = 100
MAX_LIFELINES_PER_RUN = 2
QUESTIONS_PER_SESSION = 10


def calc_level(xp: int) -> tuple[int, int]:
    """累計XPから (現在レベル, 次のレベルまでの残りXP) を返す。"""
    level = (xp // XP_PER_LEVEL) + 1
    rem = XP_PER_LEVEL - (xp % XP_PER_LEVEL)
    return level, rem


def compute_badges(profile: dict) -> list[tuple[str, str]]:
    """実績に応じて獲得バッジ一覧を返す。"""
    badges = []
    total_answered = profile.get("total_answered", 0)
    total_correct = profile.get("total_correct", 0)
    best_combo = profile.get("best_combo", 0)
    level, _ = calc_level(profile.get("xp", 0))
    perfect_runs = profile.get("perfect_runs", 0)

    if total_answered >= 1:
        badges.append(("🌱 初陣", "はじめて問題に回答"))
    if best_combo >= 3:
        badges.append(("🔥 3コンボ", "3問連続正解を達成"))
    if best_combo >= 7:
        badges.append(("⚡ 7コンボ", "7問連続正解を達成"))
    if total_correct >= 30:
        badges.append(("📚 積み上げ", "累計30問正解"))
    if perfect_runs >= 1:
        badges.append(("👑 パーフェクト", "1セッション全問正解"))
    if level >= 3:
        badges.append(("🏅 Lv.3到達", "レベル3に到達"))
    return badges


def get_all_badge_definitions() -> list[tuple[str, str, str]]:
    """バッジ棚表示用の全バッジ定義（キー, 表示名, 解放条件）。"""
    return [
        ("🌱 初陣", "初陣", "はじめて問題に回答"),
        ("🔥 3コンボ", "3コンボ", "3問連続正解を達成"),
        ("⚡ 7コンボ", "7コンボ", "7問連続正解を達成"),
        ("📚 積み上げ", "積み上げ", "累計30問正解"),
        ("👑 パーフェクト", "パーフェクト", "1セッション全問正解"),
        ("🏅 Lv.3到達", "Lv.3到達", "レベル3に到達"),
    ]


def inject_pattern_b_styles() -> None:
    """パターンB（ダーク基調・パープル＆ゴールド・クエスト風UI）のCSSを注入する。"""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=Noto+Sans+JP:wght@400;600;700&display=swap');

        .stApp {
            background: radial-gradient(circle at 15% 10%, #1e1b4b 0%, #0f172a 45%, #090d16 100%);
            color: #f8fafc;
            font-family: 'Inter', 'Noto Sans JP', sans-serif;
        }

        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #111827 0%, #1e1b4b 100%);
            border-right: 1px solid rgba(167, 139, 250, 0.25);
            color: #f8fafc;
        }

        [data-testid="stSidebar"] h1,
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] span,
        [data-testid="stSidebar"] div {
            color: #e2e8f0;
        }

        [data-testid="stSidebar"] code {
            background: rgba(124, 58, 237, 0.28);
            color: #fef08a;
            border: 1px solid rgba(196, 181, 253, 0.35);
        }

        [data-testid="stFileUploaderDropzone"] {
            background: rgba(30, 41, 59, 0.9) !important;
            border: 1px dashed rgba(196, 181, 253, 0.55) !important;
            color: #f8fafc !important;
        }

        [data-testid="stFileUploaderDropzone"] * {
            color: #e2e8f0 !important;
        }

        [data-testid="stFileUploader"] section button,
        [data-testid="stDownloadButton"] button {
            background: rgba(51, 65, 85, 0.95) !important;
            color: #f8fafc !important;
            border: 1px solid rgba(196, 181, 253, 0.45) !important;
        }

        [data-testid="stSidebar"] input[type="number"] {
            background: rgba(15, 23, 42, 0.9) !important;
            color: #f8fafc !important;
            border: 1px solid rgba(148, 163, 184, 0.45) !important;
        }

        .rpg-hero {
            background: linear-gradient(135deg, rgba(124, 58, 237, 0.22), rgba(245, 158, 11, 0.14));
            border: 1px solid rgba(196, 181, 253, 0.35);
            border-radius: 18px;
            padding: 1.1rem 1.3rem;
            margin-bottom: 0.9rem;
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
        }

        .rpg-pill {
            display: inline-block;
            background: rgba(124, 58, 237, 0.28);
            border: 1px solid rgba(196, 181, 253, 0.5);
            color: #ede9fe;
            font-size: 0.78rem;
            font-weight: 700;
            padding: 0.2rem 0.7rem;
            border-radius: 999px;
            letter-spacing: 0.04em;
        }

        .rpg-pill-gold {
            background: rgba(245, 158, 11, 0.2);
            border-color: rgba(251, 191, 36, 0.55);
            color: #fef3c7;
        }

        .quest-card {
            background: rgba(15, 23, 42, 0.85);
            border: 1px solid rgba(139, 92, 246, 0.45);
            border-radius: 18px;
            padding: 1.35rem 1.5rem;
            margin: 0.75rem 0 1rem 0;
            box-shadow: 0 10px 28px rgba(76, 29, 149, 0.22);
        }

        .quest-body {
            font-size: 1.32rem;
            line-height: 1.8;
            color: #f8fafc;
            margin-top: 0.55rem;
            font-weight: 600;
        }

        .badge-shelf {
            display: flex;
            flex-wrap: wrap;
            gap: 0.5rem;
            margin: 0.4rem 0 1rem 0;
        }

        .badge-chip {
            padding: 0.35rem 0.75rem;
            border-radius: 12px;
            font-size: 0.82rem;
            font-weight: 700;
            border: 1px solid;
        }

        .badge-unlocked {
            background: linear-gradient(135deg, rgba(245, 158, 11, 0.22), rgba(124, 58, 237, 0.28));
            border-color: rgba(251, 191, 36, 0.75);
            color: #fef08a;
            box-shadow: 0 0 14px rgba(245, 158, 11, 0.28);
        }

        .badge-locked {
            background: rgba(30, 41, 59, 0.55);
            border-color: rgba(148, 163, 184, 0.22);
            color: rgba(148, 163, 184, 0.55);
            filter: grayscale(1);
        }

        .eliminated-note {
            font-size: 0.85rem;
            color: #fbbf24;
            background: rgba(245, 158, 11, 0.12);
            border: 1px dashed rgba(251, 191, 36, 0.45);
            border-radius: 10px;
            padding: 0.45rem 0.75rem;
            margin-bottom: 0.6rem;
        }

        div[data-testid="stMetric"] {
            background: rgba(30, 41, 59, 0.85);
            border: 1px solid rgba(148, 163, 184, 0.35);
            border-radius: 14px;
            padding: 0.65rem 0.8rem;
        }

        [data-testid="stMetricLabel"],
        [data-testid="stMetricLabel"] * {
            color: #cbd5e1 !important;
        }

        [data-testid="stMetricValue"],
        [data-testid="stMetricValue"] * {
            color: #f8fafc !important;
        }

        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #7c3aed 0%, #6d28d9 55%, #d97706 160%);
            border: 1px solid rgba(251, 191, 36, 0.45);
            color: #ffffff;
            font-weight: 700;
            border-radius: 12px;
        }

        .stButton > button {
            border-radius: 12px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def export_save_json(profile: dict) -> str:
    """進捗データをJSON文字列化する。"""
    payload = {
        "version": 1,
        "profile": {
            "xp": profile.get("xp", 0),
            "streak": profile.get("streak", 0),
            "best_combo": profile.get("best_combo", 0),
            "total_answered": profile.get("total_answered", 0),
            "total_correct": profile.get("total_correct", 0),
            "perfect_runs": profile.get("perfect_runs", 0),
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
        return {
            "xp": max(0, int(prof.get("xp", 0))),
            "streak": max(0, int(prof.get("streak", 0))),
            "best_combo": max(0, int(prof.get("best_combo", 0))),
            "total_answered": max(0, int(prof.get("total_answered", 0))),
            "total_correct": max(0, int(prof.get("total_correct", 0))),
            "perfect_runs": max(0, int(prof.get("perfect_runs", 0))),
            "mastered_ids": mastered_set,
        }
    except Exception:
        return None


def parse_csv_content(text: str) -> list[dict]:
    """
    CSVテキストを解析し、4択問題リストに変換する。
    列仕様（ヘッダーあり）:
      A列(index 0): 問題番号（例: Q1, Q01）
      B列(index 1): 出題英文
      C列(index 2): 正解選択肢（シャッフル前の基準）
      D〜F列(index 3..5): その他の選択肢1〜3
      G列(index 6): 詳細解説
    """
    questions = []
    cleaned = text.lstrip("\ufeff")
    reader = csv.reader(io.StringIO(cleaned))
    rows = [row for row in reader if any(cell.strip() for cell in row)]

    if not rows:
        return questions

    first_row = [c.strip() for c in rows[0]]
    header_keywords = {"問題番号", "出題英文", "正解選択肢", "詳細解説", "id", "question", "answer"}
    start_index = 1 if any(k in first_row[0].lower() or k in first_row for k in header_keywords) else 0

    for row_num, row in enumerate(rows[start_index:], start=start_index + 1):
        if len(row) < 6:
            st.warning(f"{row_num}行目は列数が不足しているためスキップしました（6列以上必要）。")
            continue

        question_id = row[0].strip() or f"Q{row_num}"
        body = row[1].strip()
        correct_answer = row[2].strip()
        choices = [row[i].strip() for i in range(2, 6) if i < len(row) and row[i].strip()]
        explanation = row[6].strip() if len(row) >= 7 else ""

        if not correct_answer or len(choices) < 2:
            st.warning(f"{row_num}行目は選択肢または正答が不足しているためスキップしました。")
            continue

        questions.append(
            {
                "id": question_id,
                "instruction": "4択問題",
                "body": body,
                "correct_answer": correct_answer,
                "raw_choices": choices,
                "explanation": explanation,
            }
        )

    return questions


def load_default_questions() -> list[dict]:
    """GitHubリポジトリ同梱の questions.csv を読み込む。"""
    if not DEFAULT_CSV_PATH.exists():
        return []
    for encoding in ("utf-8-sig", "utf-8", "cp932"):
        try:
            content = DEFAULT_CSV_PATH.read_text(encoding=encoding)
            return parse_csv_content(content)
        except UnicodeDecodeError:
            continue
    return []


def build_session_questions(
    source_questions: list[dict],
    shuffle_order: bool = True,
    seed_salt: int = 0,
    max_questions: int | None = QUESTIONS_PER_SESSION,
) -> list[dict]:
    """各問題の選択肢をシャッフル（必要なら出題順もシャッフルし、指定数まで抽出）してセッション用データを作る。"""
    prepared = []
    for idx, q in enumerate(source_questions):
        rng = random.Random(f"{q['id']}-{q['correct_answer']}-{seed_salt}-{idx}")
        shuffled_choices = q["raw_choices"].copy()
        rng.shuffle(shuffled_choices)
        prepared.append(
            {
                **q,
                "shuffled_choices": shuffled_choices,
            }
        )
    if shuffle_order:
        order_rng = random.Random(f"order-{seed_salt}")
        order_rng.shuffle(prepared)
    if max_questions is not None and max_questions > 0:
        prepared = prepared[:max_questions]
    return prepared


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
            "mastered_ids": set(),
        }
    return st.session_state.profile


def init_state(
    source_questions: list[dict],
    source_key: str,
    shuffle_order: bool,
    max_questions: int = QUESTIONS_PER_SESSION,
) -> None:
    """セッション状態とやり込みプロフィールを初期化する。"""
    ensure_profile()

    if "screen" not in st.session_state:
        st.session_state.screen = "title"

    if (
        "source_key" not in st.session_state
        or st.session_state.source_key != source_key
        or "quiz_questions" not in st.session_state
    ):
        st.session_state.source_key = source_key
        st.session_state.seed_salt = 0
        st.session_state.quiz_questions = build_session_questions(
            source_questions,
            shuffle_order=shuffle_order,
            seed_salt=0,
            max_questions=max_questions,
        )
        st.session_state.current_idx = 0
        st.session_state.answers = {}
        st.session_state.wrong_indices = []
        st.session_state.review_mode = False
        st.session_state.lifelines_left = MAX_LIFELINES_PER_RUN
        st.session_state.eliminated_by_idx = {}
        st.session_state.run_awarded = False


def restart_quiz(
    source_questions: list[dict],
    shuffle_order: bool = True,
    only_wrong: bool = False,
    max_questions: int = QUESTIONS_PER_SESSION,
) -> None:
    """クイズをやり直す（通常モードまたは復習モード）。"""
    st.session_state.seed_salt += 1
    if only_wrong and st.session_state.wrong_indices:
        target = [st.session_state.quiz_questions[i] for i in st.session_state.wrong_indices]
        base = [
            {
                "id": q["id"],
                "instruction": q["instruction"],
                "body": q["body"],
                "correct_answer": q["correct_answer"],
                "raw_choices": q["raw_choices"],
                "explanation": q["explanation"],
            }
            for q in target
        ]
        st.session_state.review_mode = True
        limit = None
    else:
        base = source_questions
        st.session_state.review_mode = False
        limit = max_questions

    st.session_state.quiz_questions = build_session_questions(
        base,
        shuffle_order=shuffle_order,
        seed_salt=st.session_state.seed_salt,
        max_questions=limit,
    )
    st.session_state.current_idx = 0
    st.session_state.answers = {}
    st.session_state.wrong_indices = []
    st.session_state.lifelines_left = MAX_LIFELINES_PER_RUN
    st.session_state.eliminated_by_idx = {}
    st.session_state.run_awarded = False
    st.session_state.screen = "game"


def render_title_screen(
    profile: dict,
    source_questions: list[dict],
    shuffle_order: bool,
    questions_per_session: int,
) -> None:
    """タイトル画面を描画する。"""
    level, rem_xp = calc_level(profile["xp"])
    badges = compute_badges(profile)
    unlocked_names = {name for name, _ in badges}

    st.markdown(
        """
        <div class="rpg-hero" style="text-align:center; padding: 1.8rem 1.5rem;">
            <span class="rpg-pill rpg-pill-gold">QUEST LOG · PATTERN B</span>
            <h1 style="margin:0.65rem 0 0.35rem 0; font-size:2.1rem; color:#f8fafc;">⚔️ 英語4択クエスト</h1>
            <div style="color:#fde68a; font-size:1.12rem; font-weight:700; margin-top:0.35rem;">
                空欄に入る適語を選びなさい。
            </div>
            <div style="color:#cbd5e1; font-size:0.9rem; margin-top:0.55rem;">
                1セッション <b>10問</b> ランダム出題（CSVのC列が正答・選択肢は毎回シャッフル）
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Lv.", f"{level}", help=f"次のLvまであと {rem_xp} XP")
    s2.metric("累計XP", f"{profile['xp']}")
    s3.metric("最高コンボ", f"{profile['best_combo']} 🔥")
    s4.metric("習得済み", f"{len(profile['mastered_ids'])} 問")

    st.markdown("#### 🏆 バッジコレクション")
    shelf_html = ['<div class="badge-shelf">']
    for badge_key, label, desc in get_all_badge_definitions():
        cls = "badge-unlocked" if badge_key in unlocked_names else "badge-locked"
        status = "解放済み" if badge_key in unlocked_names else "未解放"
        shelf_html.append(
            f'<div class="badge-chip {cls}" title="{desc}（{status}）">{badge_key}</div>'
        )
    shelf_html.append("</div>")
    st.markdown("".join(shelf_html), unsafe_allow_html=True)

    st.markdown("")
    if st.button("▶ クエストを開始する", type="primary", use_container_width=True):
        restart_quiz(
            source_questions,
            shuffle_order=shuffle_order,
            only_wrong=False,
            max_questions=int(questions_per_session),
        )
        st.session_state.screen = "game"
        st.rerun()


def main() -> None:
    inject_pattern_b_styles()
    profile = ensure_profile()

    # サイドバー：CSV読み込み・設定・セーブデータ
    with st.sidebar:
        st.header("画面・出題設定")
        screen_label = st.radio(
            "表示画面",
            options=["タイトル画面", "ゲーム画面"],
            index=0 if st.session_state.get("screen", "title") == "title" else 1,
            key="screen_selector",
        )
        target_screen = "title" if screen_label == "タイトル画面" else "game"
        if target_screen != st.session_state.get("screen", "title"):
            st.session_state.screen = target_screen
            st.rerun()

        st.divider()
        st.header("出題データの設定")
        st.markdown(
            """
            - **A列**: 問題番号（例: `Q1`）
            - **B列**: 出題英文
            - **C列**: 正解選択肢
            - **D〜F列**: その他の選択肢1〜3
            - **G列**: 詳細解説
            """
        )

        uploaded_csv = st.file_uploader("CSVをアップロード（任意）", type=["csv"], key="csv_uploader")
        shuffle_order = st.checkbox("出題順もランダムにする", value=True)
        questions_per_session = st.number_input(
            "1回の出題数",
            min_value=1,
            max_value=100,
            value=QUESTIONS_PER_SESSION,
            step=1,
        )

        if uploaded_csv is not None:
            raw_bytes = uploaded_csv.getvalue()
            decoded = None
            for encoding in ("utf-8-sig", "utf-8", "cp932"):
                try:
                    decoded = raw_bytes.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            if decoded is None:
                st.error("CSVの文字コードを判別できませんでした。")
                source_questions = []
            else:
                source_questions = parse_csv_content(decoded)
            source_key = f"upload:{uploaded_csv.name}:{len(raw_bytes)}:{shuffle_order}:{questions_per_session}"
        else:
            source_questions = load_default_questions()
            source_key = f"default:{len(source_questions)}:{shuffle_order}:{questions_per_session}"

        st.divider()
        st.header("💾 進捗セーブ / ロード")
        st.download_button(
            "進捗をJSONで保存",
            data=export_save_json(profile),
            file_name="english_quiz_save.json",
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
        shuffle_order=shuffle_order,
        max_questions=int(questions_per_session),
    )
    questions = st.session_state.quiz_questions
    profile = st.session_state.profile

    if not questions:
        st.error("問題データが見つかりません。`questions.csv` を配置するか、サイドバーからCSVをアップロードしてください。")
        return

    if st.session_state.screen == "title":
        render_title_screen(
            profile=profile,
            source_questions=source_questions,
            shuffle_order=shuffle_order,
            questions_per_session=int(questions_per_session),
        )
        return

    top_left, top_right = st.columns([3, 1])
    with top_left:
        st.markdown(
            """
            <div class="rpg-hero" style="padding:0.9rem 1.15rem; margin-bottom:0.6rem;">
                <span class="rpg-pill rpg-pill-gold">QUEST LOG · PATTERN B</span>
                <div style="font-size:1.35rem; font-weight:800; color:#f8fafc; margin-top:0.2rem;">
                    ⚔️ 英語4択クエスト
                </div>
                <div style="color:#fde68a; font-size:0.92rem; font-weight:600;">
                    空欄に入る適語を選びなさい。
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with top_right:
        st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
        if st.button("🏠 タイトルへ", use_container_width=True):
            st.session_state.screen = "title"
            st.rerun()

    # ステータスバー（Lv / XP / コンボ / 習熟数）
    level, rem_xp = calc_level(profile["xp"])
    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Lv.", f"{level}", help=f"次のLvまであと {rem_xp} XP")
    s2.metric("累計XP", f"{profile['xp']}")
    s3.metric("連続コンボ", f"{profile['streak']} 🔥", help=f"最高: {profile['best_combo']}")
    s4.metric("習得済み", f"{len(profile['mastered_ids'])} 問")
    st.progress((profile["xp"] % XP_PER_LEVEL) / XP_PER_LEVEL)

    # バッジコレクション棚
    badges = compute_badges(profile)
    unlocked_names = {name for name, _ in badges}
    shelf_html = ['<div class="badge-shelf">']
    for badge_key, label, desc in get_all_badge_definitions():
        cls = "badge-unlocked" if badge_key in unlocked_names else "badge-locked"
        status = "解放済み" if badge_key in unlocked_names else "未解放"
        shelf_html.append(
            f'<div class="badge-chip {cls}" title="{desc}（{status}）">{badge_key}</div>'
        )
    shelf_html.append("</div>")
    st.markdown("".join(shelf_html), unsafe_allow_html=True)

    total = len(questions)
    idx = st.session_state.current_idx

    # モード表示と進捗バー
    mode_label = "🔁 リベンジ・クエスト（誤答復習）" if st.session_state.review_mode else "⚔️ メイン・クエスト"
    st.markdown(
        f'<span class="rpg-pill">{mode_label}</span> '
        f'<span class="rpg-pill rpg-pill-gold">STAGE {idx + 1} / {total}</span>',
        unsafe_allow_html=True,
    )
    st.progress((idx + 1) / total)

    current_q = questions[idx]

    # 問題カード表示（クエストカード）
    mastered_mark = (
        ' <span class="rpg-pill rpg-pill-gold">✅ MASTERED</span>'
        if str(current_q["id"]) in profile["mastered_ids"]
        else ""
    )
    escaped_body = current_q["body"].replace(
        "_____",
        "<u style='color:#fbbf24; text-underline-offset:5px;'>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;</u>",
    )
    st.markdown(
        f"""
        <div class="quest-card">
            <div><span class="rpg-pill">{current_q['id']}</span> <span class="rpg-pill">{current_q['instruction']}</span>{mastered_mark}</div>
            <div class="quest-body">{escaped_body}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 回答フォーム（50:50ライフライン対応）
    already_answered = idx in st.session_state.answers
    saved_choice = st.session_state.answers.get(idx)
    eliminated = list(st.session_state.eliminated_by_idx.get(idx, []))
    eliminated_set = set(eliminated)
    choices = [c for c in current_q["shuffled_choices"] if c not in eliminated_set]
    if already_answered and saved_choice not in choices:
        choices = current_q["shuffled_choices"]

    if eliminated:
        removed_text = " / ".join(eliminated)
        st.markdown(
            f'<div class="eliminated-note">🪄 50:50発動：<s>{removed_text}</s> を除外しました</div>',
            unsafe_allow_html=True,
        )

    if not already_answered:
        life_col, _ = st.columns([1.4, 2.6])
        with life_col:
            can_use_5050 = (
                st.session_state.lifelines_left > 0
                and len(eliminated) == 0
                and len(current_q["shuffled_choices"]) >= 3
            )
            if st.button(
                f"🪄 50:50（残{st.session_state.lifelines_left}）",
                disabled=not can_use_5050,
                use_container_width=True,
                help="誤答を1つ除外します（XP獲得量は少し減ります）",
            ):
                wrong_pool = [c for c in current_q["shuffled_choices"] if c != current_q["correct_answer"]]
                if wrong_pool:
                    removed = random.choice(wrong_pool)
                    st.session_state.eliminated_by_idx[idx] = [removed]
                    st.session_state.lifelines_left -= 1
                    st.rerun()

    default_index = choices.index(saved_choice) if saved_choice in choices else 0
    selected = st.radio(
        "選択肢を選んでください",
        options=choices,
        index=default_index,
        disabled=already_answered,
        key=f"radio_{st.session_state.seed_salt}_{idx}",
    )

    col_submit, col_prev, col_next = st.columns([2, 1, 1])

    with col_submit:
        if st.button("回答する", type="primary", disabled=already_answered, use_container_width=True):
            st.session_state.answers[idx] = selected
            is_correct = selected == current_q["correct_answer"]
            used_5050 = len(eliminated) > 0

            profile["total_answered"] += 1
            if is_correct:
                profile["streak"] += 1
                profile["best_combo"] = max(profile["best_combo"], profile["streak"])
                profile["total_correct"] += 1
                profile["mastered_ids"].add(str(current_q["id"]))

                base_xp = 15 if used_5050 else 25
                combo_bonus = min(profile["streak"] * 5, 25)
                gained_xp = base_xp + combo_bonus
                profile["xp"] += gained_xp
                st.session_state.last_xp_gain = (idx, gained_xp, profile["streak"])
            else:
                profile["streak"] = 0
                st.session_state.last_xp_gain = (idx, 0, 0)
                if idx not in st.session_state.wrong_indices:
                    st.session_state.wrong_indices.append(idx)
            st.rerun()

    with col_prev:
        if st.button("← 前へ", disabled=(idx == 0), use_container_width=True):
            st.session_state.current_idx -= 1
            st.rerun()

    with col_next:
        if st.button("次へ →", disabled=(idx >= total - 1), use_container_width=True):
            st.session_state.current_idx += 1
            st.rerun()

    # 正誤判定と解説表示
    if already_answered:
        user_ans = st.session_state.answers[idx]
        correct_ans = current_q["correct_answer"]
        is_correct = user_ans == correct_ans

        if is_correct:
            last_gain = st.session_state.get("last_xp_gain")
            xp_note = f"（+{last_gain[1]} XP / {last_gain[2]}コンボ）" if last_gain and last_gain[0] == idx else ""
            if last_gain and last_gain[0] == idx and last_gain[2] >= 3:
                st.success(f"クリティカル正解！{xp_note} 🔥 勢いが止まらない！")
            else:
                st.success(f"正解です！{xp_note}")
        else:
            st.error(f"ミス！正答は「**{correct_ans}**」です。")
            st.write(current_q["explanation"] if current_q["explanation"] else "解説はありません。")

    # 全問回答後のサマリー
    if len(st.session_state.answers) == total:
        st.divider()
        correct_count = sum(
            1 for i, q in enumerate(questions) if st.session_state.answers.get(i) == q["correct_answer"]
        )
        accuracy = (correct_count / total) * 100

        if not st.session_state.run_awarded:
            st.session_state.run_awarded = True
            if correct_count == total:
                profile["perfect_runs"] += 1
                profile["xp"] += 50
                st.balloons()

        st.subheader("📊 結果サマリー")
        st.metric("正解率", f"{correct_count} / {total} 問（{accuracy:.1f}%）")
        if correct_count == total:
            st.success("全問正解ボーナス +50 XP を獲得しました！")

        c1, c2 = st.columns(2)
        with c1:
            if st.button("全問やり直す（再シャッフル）", use_container_width=True):
                restart_quiz(
                    source_questions,
                    shuffle_order=shuffle_order,
                    only_wrong=False,
                    max_questions=int(questions_per_session),
                )
                st.rerun()
        with c2:
            wrong_cnt = len(st.session_state.wrong_indices)
            if wrong_cnt > 0:
                if st.button(f"間違えた {wrong_cnt} 問だけ復習する", type="primary", use_container_width=True):
                    restart_quiz(
                        source_questions,
                        shuffle_order=shuffle_order,
                        only_wrong=True,
                        max_questions=int(questions_per_session),
                    )
                    st.rerun()
            else:
                st.info("全問正解です！")


if __name__ == "__main__":
    main()