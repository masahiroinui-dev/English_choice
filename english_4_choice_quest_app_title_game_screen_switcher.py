# ... existing code ...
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
SHODAN_XP_THRESHOLD = 900  # 10級(0) -> ... -> 1級(800) -> 初段(900)


def calc_level(xp: int) -> tuple[int, int]:
    """累計XPから (現在レベル, 次のレベルまでの残りXP) を返す。"""
    level = (xp // XP_PER_LEVEL) + 1
    rem = XP_PER_LEVEL - (xp % XP_PER_LEVEL)
    return level, rem


def calc_dojo_rank(xp: int) -> tuple[str, int, int | None]:
    """
    累計XPから道場の段位を返す。
    10級(0) -> 9級(100) -> ... -> 1級(800) -> 初段(900+)
    戻り値: (段位名, 現在の段位インデックス, 次の段位に必要な累計XP or None)
    """
    step = max(0, xp // XP_PER_LEVEL)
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
# ... existing code ...
    if level >= 3:
        badges.append(("🏅 Lv.3到達", "レベル3に到達"))
    if is_advanced_unlocked(profile):
        badges.append(("🥋 初段免許", "初段に到達し上級編を解放"))
    return badges


def get_all_badge_definitions() -> list[tuple[str, str, str]]:
# ... existing code ...
        ("👑 パーフェクト", "パーフェクト", "1セッション全問正解"),
        ("🏅 Lv.3到達", "Lv.3到達", "レベル3に到達"),
        ("🥋 初段免許", "初段免許", "初段に到達し上級編を解放"),
    ]


def load_background_data_uri() -> str | None:
    """リポジトリに配置された背景画像を探し、CSS用Data URIを返す。"""
    import base64

    mime_map = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }
    for path in BG_IMAGE_CANDIDATES:
        if path.exists() and path.is_file():
            mime = mime_map.get(path.suffix.lower(), "image/png")
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            return f"data:{mime};base64,{encoded}"
    return None


def inject_pattern_b_styles() -> None:
    """パターンB（ダーク基調・パープル＆ゴールド・道場風UI＋背景画像対応）のCSSを注入する。"""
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
# ... existing code ...
        .rpg-hero {{
            background: linear-gradient(135deg, rgba(124, 58, 237, 0.28), rgba(245, 158, 11, 0.18));
            border: 1px solid rgba(196, 181, 253, 0.35);
            border-radius: 18px;
            padding: 1.1rem 1.3rem;
            margin-bottom: 0.9rem;
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
            backdrop-filter: blur(6px);
        }}
# ... existing code ...
        .quest-card {{
            background: rgba(15, 23, 42, 0.88);
            border: 1px solid rgba(139, 92, 246, 0.45);
            border-radius: 18px;
            padding: 1.35rem 1.5rem;
            margin: 0.75rem 0 1rem 0;
            box-shadow: 0 10px 28px rgba(76, 29, 149, 0.28);
            backdrop-filter: blur(6px);
        }}
# ... existing code ...
        </style>
        """,
        unsafe_allow_html=True,
    )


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
# ... existing code ...
def load_default_questions() -> list[dict]:
    """GitHubリポジトリ同梱の questions.csv（上級編）を読み込む。"""
    return load_questions_from_path(DEFAULT_CSV_PATH)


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
# ... existing code ...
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
# ... existing code ...
def render_title_screen(
    profile: dict,
    beginner_questions: list[dict],
    advanced_questions: list[dict],
) -> None:
    """道場タイトル画面を描画する。"""
    rank_name, rank_idx, next_xp = calc_dojo_rank(profile["xp"])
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
    for badge_key, label, desc in get_all_badge_definitions():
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
    inject_pattern_b_styles()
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

    if not questions:
        st.error(f"{course_label} のCSVが見つかりません。GitHubリポジトリに配置してください。")
        return

    top_left, top_right = st.columns([3, 1])
    with top_left:
        st.markdown(
            f"""
            <div class="rpg-hero" style="padding:0.9rem 1.15rem; margin-bottom:0.6rem;">
                <span class="rpg-pill rpg-pill-gold">DOJO · {course_label}</span>
                <div style="font-size:1.35rem; font-weight:800; color:#f8fafc; margin-top:0.2rem;">
                    🏯 英語四択道場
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

    # ステータスバー（段位 / XP / コンボ / 習熟数）
    rank_name, rank_idx, next_xp = calc_dojo_rank(profile["xp"])
    s1, s2, s3, s4 = st.columns(4)
    s1.metric("段位", rank_name, help="10級スタート・初段(900XP)で上級編解放")
    s2.metric("累計XP", f"{profile['xp']}")
    s3.metric("連続コンボ", f"{profile['streak']} 🔥", help=f"最高: {profile['best_combo']}")
    s4.metric("習得済み", f"{len(profile['mastered_ids'])} 問")
    st.progress((profile["xp"] % XP_PER_LEVEL) / XP_PER_LEVEL)
# ... existing code ...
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
# ... existing code ...
        if is_correct:
            last_gain = st.session_state.get("last_xp_gain")
            xp_note = f"（+{last_gain[1]} XP / {last_gain[2]}コンボ）" if last_gain and last_gain[0] == idx else ""
            if last_gain and last_gain[0] == idx and last_gain[2] >= 3:
                st.success(f"クリティカル正解！{xp_note} 🔥 勢いが止まらない！")
            else:
                st.success(f"正解です！{xp_note}")
            if st.session_state.pop("just_unlocked_advanced", False):
                st.balloons()
                st.success("🥋 初段に到達しました！タイトル画面から「上級編」が選択できるようになりました！")
        else:
            st.error(f"ミス！正答は「**{correct_ans}**」です。")
            st.write(current_q["explanation"] if current_q["explanation"] else "解説はありません。")
# ... existing code ...