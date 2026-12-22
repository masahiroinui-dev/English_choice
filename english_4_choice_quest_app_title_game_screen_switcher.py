# ... existing code ...
XP_PER_LEVEL = 100
MAX_LIFELINES_PER_RUN = 2
QUESTIONS_PER_SESSION = 10
SHODAN_XP_THRESHOLD = 900  # 10級(0) -> ... -> 1級(800) -> 初段(900+)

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

EXPECTED_HEADERS = [
# ... existing code ...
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
# ... existing code ...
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
# ... existing code ...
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
# ... existing code ...
    next_hint = (
        "最高境地・ゴッド到達！"
        if next_xp is None
        else f"次の段位まであと {max(0, next_xp - profile['xp'])} XP（初段解放: {'済' if unlocked else '未'}）"
    )

    st.markdown(
        f"""
        <div class="rpg-hero" style="text-align:center; padding: 1.8rem 1.5rem;">
            <span class="rpg-pill rpg-pill-gold">DOJO · 10級 → 10段 → ゴッド</span>
            <h1 style="margin:0.65rem 0 0.35rem 0; font-size:2.1rem; color:#f8fafc;">🏯 英語四択道場</h1>
# ... existing code ...
def main() -> None:
    profile = ensure_profile()
    rank_name, _, _ = calc_dojo_rank(profile["xp"])
    inject_dojo_styles(rank_name=rank_name)

    beginner_questions = load_questions_from_path(BEGINNER_CSV_PATH)
# ... existing code ...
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
# ... existing code ...
            if st.session_state.pop("just_unlocked_advanced", False):
                st.balloons()
                st.success("🥋 初段に到達しました！タイトル画面から「上級編」が選択できるようになりました！")
            special_rank_msg = st.session_state.pop("just_reached_special_rank", None)
            if special_rank_msg:
                st.balloons()
                st.success(f"✨ 覚醒！段位が「{special_rank_msg}」に到達し、専用背景エフェクトが発動しました！")

    if st.session_state.current_idx >= total:
# ... existing code ...