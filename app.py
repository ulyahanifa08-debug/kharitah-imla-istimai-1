import asyncio
import concurrent.futures
import difflib
import hashlib
import hmac
import html
import io
import os
import re
import shutil
import unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
import streamlit as st
import streamlit.components.v1 as components

# ---------------------------------------------------------------------------
# 1. KONFIGURASI HALAMAN & TEMA (Selaras dengan خَرِيطَةُ الْإِمْلَاءِ)
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="خَرِيطَةُ الْإِمْلَاءِ — الإملاء الاستماعي",
    page_icon="🎧",
    layout="centered",
    initial_sidebar_state="collapsed",
)

PRIMARY = "#2bb5a0"
PRIMARY_DARK = "#1f8f7e"
PRIMARY_SOFT = "#eaf8f6"
BORDER_SOFT = "#b8e6de"
TTS_CACHE_DIR = Path("/tmp/kharitah_imla_tts")

st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&family=Noto+Naskh+Arabic:wght@400;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {{
        font-family: 'Plus Jakarta Sans', sans-serif;
    }}
    .hero-card {{
        background: linear-gradient(135deg, {PRIMARY} 0%, {PRIMARY_DARK} 100%);
        color: #ffffff;
        padding: 1.4rem 1.6rem;
        border-radius: 16px;
        text-align: center;
        margin-bottom: 1.2rem;
        box-shadow: 0 6px 18px rgba(43, 181, 160, 0.22);
    }}
    .hero-title-ar {{
        font-family: 'Amiri', 'Traditional Arabic', 'Noto Naskh Arabic', serif;
        font-size: 2.3rem;
        font-weight: 700;
        direction: rtl;
        margin: 0;
        line-height: 1.35;
    }}
    .hero-sub-ar {{
        font-family: 'Noto Naskh Arabic', 'Traditional Arabic', serif;
        font-size: 1.15rem;
        direction: rtl;
        opacity: 0.96;
        margin: 0.2rem 0 0.35rem 0;
    }}
    .hero-sub-id {{
        font-size: 0.9rem;
        opacity: 0.9;
        margin: 0;
    }}
    .rtl-box {{
        direction: rtl;
        text-align: right;
        font-family: 'Noto Naskh Arabic', 'Traditional Arabic', 'Amiri', serif;
        font-size: 1.15rem;
        line-height: 1.8;
    }}
    .info-card {{
        background-color: {PRIMARY_SOFT};
        border: 1px solid {BORDER_SOFT};
        border-right: 5px solid {PRIMARY};
        border-radius: 12px;
        padding: 0.95rem 1.1rem;
        margin-bottom: 1rem;
    }}
    .warn-pill {{
        background-color: #fff6e5;
        border: 1px solid #f5d28c;
        border-right: 5px solid #e09f2d;
        border-radius: 10px;
        padding: 0.7rem 1rem;
        margin-bottom: 1rem;
        font-size: 0.92rem;
        color: #5c3d00;
    }}
    .audio-card {{
        background-color: #ffffff;
        border: 1.5px solid {BORDER_SOFT};
        border-radius: 14px;
        padding: 1rem 1.15rem;
        margin-bottom: 0.95rem;
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.04);
    }}
    .item-label-ar {{
        direction: rtl;
        text-align: right;
        font-family: 'Noto Naskh Arabic', 'Traditional Arabic', serif;
        font-size: 1.05rem;
        font-weight: 600;
        color: {PRIMARY_DARK};
        margin: 0.55rem 0 0.15rem 0;
    }}
    input[type="text"], textarea {{
        direction: rtl !important;
        text-align: right !important;
        font-family: 'Noto Naskh Arabic', 'Traditional Arabic', 'Amiri', serif !important;
        font-size: 1.22rem !important;
    }}
    div.stButton > button, div.stFormSubmitButton > button, div.stDownloadButton > button {{
        background-color: {PRIMARY};
        color: #ffffff;
        border: none;
        border-radius: 10px;
        font-weight: 600;
        padding: 0.5rem 1.1rem;
    }}
    div.stButton > button:hover, div.stFormSubmitButton > button:hover, div.stDownloadButton > button:hover {{
        background-color: {PRIMARY_DARK};
        color: #ffffff;
    }}
    .eval-item {{
        border: 1px solid #e5ecea;
        border-radius: 10px;
        padding: 0.75rem 0.95rem;
        margin-bottom: 0.65rem;
        background: #ffffff;
    }}
    .eval-ok {{
        border-right: 5px solid #2bb5a0;
        background: #f3fbf9;
    }}
    .eval-err {{
        border-right: 5px solid #d9534f;
        background: #fff7f7;
    }}
    .w-ok {{
        background: #d8f3ee;
        color: #0e5a4e;
        padding: 1px 6px;
        border-radius: 6px;
        margin: 0 2px;
        display: inline-block;
    }}
    .w-err {{
        background: #ffd9d8;
        color: #8b1e1b;
        padding: 1px 6px;
        border-radius: 6px;
        margin: 0 2px;
        text-decoration: underline wavy #d9534f;
        display: inline-block;
    }}
    .w-miss {{
        background: #f2f2f2;
        color: #666;
        padding: 1px 6px;
        border-radius: 6px;
        margin: 0 2px;
        font-style: italic;
        display: inline-block;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# 2. UTILITAS SECRETS, PARAMETER URL & BANK SOAL (BAB 1: الْهَمْزَةُ)
# ---------------------------------------------------------------------------
def get_secret(key: str, default: str = "") -> str:
    try:
        return str(st.secrets.get(key, default)).strip()
    except Exception:
        return default


def get_param(key: str, default: str = "") -> str:
    try:
        val = st.query_params.get(key, default)
        if isinstance(val, list):
            return str(val[0]) if val else default
        return str(val)
    except Exception:
        return default


VOICE_OPTIONS = {
    "Hamed — Pria (Saudi, Fuṣḥā)": "ar-SA-HamedNeural",
    "Zariyah — Wanita (Saudi, Fuṣḥā)": "ar-SA-ZariyahNeural",
    "Shakir — Pria (Mesir, Fuṣḥā)": "ar-EG-ShakirNeural",
    "Salma — Wanita (Mesir, Fuṣḥā)": "ar-EG-SalmaNeural",
}

ARABIC_ORD = [
    "الْأُولَى",
    "الثَّانِيَةُ",
    "الثَّالِثَةُ",
    "الرَّابِعَةُ",
    "الْخَامِسَةُ",
    "السَّادِسَةُ",
    "السَّابِعَةُ",
    "الثَّامِنَةُ",
    "التَّاسِعَةُ",
    "الْعَاشِرَةُ",
    "الْحَادِيَةَ عَشْرَةَ",
    "الثَّانِيَةَ عَشْرَةَ",
    "الثَّالِثَةَ عَشْرَةَ",
    "الرَّابِعَةَ عَشْرَةَ",
    "الْخَامِسَةَ عَشْرَةَ",
]

DATA_SOAL = {
    "1": {
        "judul_ar": "الْفَصْلُ الْأَوَّلُ: الْهَمْزَةُ",
        "judul_id": "Bab 1: Al-Hamzah (Washal, Qatha’, Mutawassithah & Mutatharrifah)",
        "levels": {
            "1": {
                "label": "المستوى ١: كلمات مفردة (١٥ كلمة)",
                "tab_title": "المستوى 1 (15 Kata)",
                "tipe": "kata",
                "ord_prefix_ar": "الْكَلِمَةُ",
                "default_repeat": 3,
                "default_rep_pause": 2,
                "default_write_pause": 14,
                "muqaddimah_ar": (
                    "بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ. "
                    "السَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ. "
                    "أَهْلًا بِكُمْ فِي تَدْرِيبِ الْإِمْلَاءِ الِاسْتِمَاعِيِّ، فِي بَابِ الْهَمْزَةِ، لِلْمُسْتَوَى الْأَوَّلِ. "
                    "سَأَقْرَأُ كُلَّ كَلِمَةٍ ثَلَاثَ مَرَّاتٍ. اِسْتَمِعُوا جَيِّدًا، ثُمَّ اكْتُبُوا الْكَلِمَةَ. "
                    "هَلْ أَنْتُمْ مُسْتَعِدُّونَ؟ لِنَبْدَأْ!"
                ),
                "penutup_ar": (
                    "اِنْتَهَى تَدْرِيبُ الْإِمْلَاءِ. رَاجِعُوا كِتَابَتَكُمْ مَرَّةً أُخْرَى. "
                    "بَارَكَ اللَّهُ فِيكُمْ، وَالسَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ."
                ),
                "instruksi_ar": "أَوْقِفُوا التَّصْحِيحَ التِّلْقَائِيَّ ← اِسْتَمِعُوا لِلصَّوْتِ (٣ مَرَّاتٍ لِكُلِّ كَلِمَةٍ) ← اُكْتُبُوا ١٥ كَلِمَةً ← اِنْقُرُوا عَلَى زِرِّ الْإِرْسَالِ.",
                "instruksi_id": "Klik Buat & Putar Audio Dikte (setiap kata dibaca 3 kali dengan jeda tulis 12–15 detik), atau gunakan tombol Putar Ulang Per Nomor bila ingin mengulang kata tertentu.",
                "audio_secret_key": "AUDIO_BAB1_L1_URL",
                "local_audio_candidates": [
                    "audio/bab1_istimai_l1.mp3",
                    "audio/bab1_istimai_l1.wav",
                ],
                "items": [
                    "اِخْتِبَارٌ",
                    "اِسْتِخْرَاجٌ",
                    "اِسْمٌ",
                    "إِتْقَانٌ",
                    "أُسْلُوبٌ",
                    "أَفْكَارٌ",
                    "تَأْلِيفٌ",
                    "مُؤَلِّفٌ",
                    "رُؤْيَةٌ",
                    "فَائِدَةٌ",
                    "قِرَاءَةٌ",
                    "مَبْدَأٌ",
                    "تَكَافُؤٌ",
                    "مُبْتَدِئٌ",
                    "جُزْءٌ",
                ],
            },
            "2": {
                "label": "المستوى ٢: جمل قصيرة (٧ جمل)",
                "tab_title": "المستوى 2 (7 Kalimat)",
                "tipe": "kalimat",
                "ord_prefix_ar": "الْجُمْلَةُ",
                "default_repeat": 2,
                "default_rep_pause": 3,
                "default_write_pause": 16,
                "muqaddimah_ar": (
                    "بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ. "
                    "السَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ. "
                    "أَهْلًا بِكُمْ فِي تَدْرِيبِ الْإِمْلَاءِ الِاسْتِمَاعِيِّ، فِي بَابِ الْهَمْزَةِ، لِلْمُسْتَوَى الثَّانِي. "
                    "سَأَقْرَأُ كُلَّ جُمْلَةٍ مَرَّتَيْنِ. اِسْتَمِعُوا جَيِّدًا، ثُمَّ اكْتُبُوا الْجُمْلَةَ كَامِلَةً. "
                    "هَلْ أَنْتُمْ مُسْتَعِدُّونَ؟ لِنَبْدَأْ!"
                ),
                "penutup_ar": (
                    "اِنْتَهَى تَدْرِيبُ الْإِمْلَاءِ. رَاجِعُوا كِتَابَتَكُمْ مَرَّةً أُخْرَى. "
                    "بَارَكَ اللَّهُ فِيكُمْ، وَالسَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ."
                ),
                "instruksi_ar": "أَوْقِفُوا التَّصْحِيحَ التِّلْقَائِيَّ ← اِسْتَمِعُوا لِلصَّوْتِ ← اُكْتُبُوا ٧ جُمَلٍ كَامِلَةٍ ← اِنْقُرُوا عَلَى زِرِّ الْإِرْسَالِ.",
                "instruksi_id": "Klik Buat & Putar Audio Dikte untuk 7 kalimat pendek (dibaca 2 kali per kalimat). Anda bisa menekan jeda (pause) atau mengulang per nomor.",
                "audio_secret_key": "AUDIO_BAB1_L2_URL",
                "local_audio_candidates": [
                    "audio/bab1_istimai_l2.mp3",
                    "audio/bab1_istimai_l2.wav",
                ],
                "items": [
                    "اِخْتَبَرَ الْأُسْتَاذُ مَهَارَةَ الطُّلَّابِ فِي كِتَابَةِ الْهَمَزَاتِ.",
                    "أَشَارَ الْبَاحِثُ إِلَى أَهَمِّيَّةِ تَأْلِيفِ الْمَعَاجِمِ الْعَرَبِيَّةِ.",
                    "اِسْتَخْرَجَتِ الطَّالِبَةُ جُزْءًا مُهِمًّا مِنْ مَصَادِرِ التُّرَاثِ.",
                    "يَطْلُبُ الْمُؤَلِّفُ رُؤْيَةً وَاضِحَةً قَبْلَ إِتْمَامِ الْفَصْلِ الثَّانِي.",
                    "قِرَاءَةُ النُّصُوصِ بِتَمَعُّنٍ تُعَزِّزُ الْفَائِدَةَ الْعِلْمِيَّةَ لِلْمُبْتَدِئِ.",
                    "أَتْقَنَ الزَّمِيلُ أُسْلُوبَ الْحِوَارِ الْهَادِئِ دَاخِلَ الْقَاعَةِ.",
                    "تَسْعَى الْجَامِعَةُ إِلَى تَكَافُؤِ الْفُرَصِ وَتَنْمِيَةِ أَفْكَارِ الطَّلَبَةِ.",
                ],
            },
            "3": {
                "label": "المستوى ٣: نصوص أكاديمية (٣ فقرات)",
                "tab_title": "المستوى 3 (3 Paragraf)",
                "tipe": "paragraf",
                "ord_prefix_ar": "الْفِقْرَةُ",
                "default_repeat": 1,
                "default_rep_pause": 2,
                "default_write_pause": 10,
                "muqaddimah_ar": (
                    "بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ. "
                    "السَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ. "
                    "أَهْلًا بِكُمْ فِي تَدْرِيبِ الْإِمْلَاءِ الِاسْتِمَاعِيِّ، فِي بَابِ الْهَمْزَةِ، لِلْمُسْتَوَى الثَّالِثِ. "
                    "سَأَقْرَأُ ثَلَاثَ فِقَرَاتٍ بِتَمَهُّلٍ. اِسْتَمِعُوا جَيِّدًا، ثُمَّ اكْتُبُوا كُلَّ فِقْرَةٍ فِي خَانَتِهَا. "
                    "هَلْ أَنْتُمْ مُسْتَعِدُّونَ؟ لِنَبْدَأْ!"
                ),
                "penutup_ar": (
                    "اِنْتَهَى تَدْرِيبُ الْإِمْلَاءِ. رَاجِعُوا كِتَابَتَكُمْ مَرَّةً أُخْرَى. "
                    "بَارَكَ اللَّهُ فِيكُمْ، وَالسَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ."
                ),
                "instruksi_ar": "أَوْقِفُوا التَّصْحِيحَ التِّلْقَائِيَّ ← اِسْتَمِعُوا لِلنَّصِّ ← اُكْتُبُوا كُلَّ فِقْرَةٍ فِي خَانَتِهَا ← اِنْقُرُوا عَلَى زِرِّ الْإِرْسَالِ.",
                "instruksi_id": "Klik Buat & Putar Audio Dikte untuk 3 paragraf teks akademik. Gunakan tombol jeda (pause) atau Putar Ulang Per Nomor saat mengetik.",
                "audio_secret_key": "AUDIO_BAB1_L3_URL",
                "local_audio_candidates": [
                    "audio/bab1_istimai_l3.mp3",
                    "audio/bab1_istimai_l3.wav",
                ],
                "items": [
                    "إِنَّ الِاسْتِمَاعَ الدَّقِيقَ يُسَاعِدُ الطَّالِبَ عَلَى إِتْقَانِ الْإِمْلَاءِ الْعَرَبِيِّ. فَالطَّالِبُ الَّذِي يُمَيِّزُ بَيْنَ هَمْزَةِ الْوَصْلِ وَالْقَطْعِ أَثْنَاءَ النُّطْقِ يَتَمَكَّنُ مِنْ كِتَابَةِ الْجُمَلِ بِأُسْلُوبٍ سَلِيمٍ وَيَتَجَنَّبُ الْأَخْطَاءَ الشَّائِعَةَ.",
                    "عِنْدَ تَأْلِيفِ الْأَبْحَاثِ يَحْتَاجُ الْبَاحِثُ إِلَى قِرَاءَةِ الْمَرَاجِعِ بِدِقَّةٍ وَرُؤْيَةٍ وَاضِحَةٍ. كَمَا يَنْبَغِي لَهُ أَنْ يَسْتَخْدِمَ فِئَةً مُتَنَوِّعَةً مِنَ الْمَصَادِرِ الْمَوْثُوقَةِ، حَتَّى تَكُونَ لِدِرَاسَتِهِ فَائِدَةٌ عِلْمِيَّةٌ مَلْمُوسَةٌ.",
                    "يُعَدُّ تَكَافُؤُ الْفِكْرِ وَالدِّقَّةُ فِي الْأَدَاءِ مِنْ أُسُسِ الْكِتَابَةِ الْعِلْمِيَّةِ النَّاجِحَةِ. فَإِنَّ كُلَّ مُبْتَدِئٍ يَبْدَأُ خُطْوَتَهُ بِجُزْءٍ يَسِيرٍ مِنَ التَّدْرِيبِ الْهَادِئِ سَيَصِلُ إِلَى مَبْدَأِ التَّفَوُّقِ وَالْإِنْشَاءِ السَّلِيمِ.",
                ],
            },
        },
    }
}


# ---------------------------------------------------------------------------
# 3. MESIN AUDIO: FILE LOKAL / GOOGLE DRIVE / GENERATOR TTS OTOMATIS (PARALEL)
# ---------------------------------------------------------------------------
def safe_play_audio(audio_data, fmt: str = "audio/mp3", autoplay: bool = False):
    if autoplay:
        try:
            st.audio(audio_data, format=fmt, autoplay=True)
            return
        except TypeError:
            pass
    st.audio(audio_data, format=fmt)


def extract_gdrive_id(url: str) -> str | None:
    if not url:
        return None
    for pat in (r"/file/d/([a-zA-Z0-9_-]+)", r"[?&]id=([a-zA-Z0-9_-]+)"):
        match = re.search(pat, url)
        if match:
            return match.group(1)
    if re.fullmatch(r"[a-zA-Z0-9_-]{20,}", url.strip()):
        return url.strip()
    return None


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_gdrive_audio(drive_id: str) -> tuple[bytes | None, str]:
    dl_urls = [
        f"https://drive.usercontent.google.com/download?id={drive_id}&export=download&confirm=t",
        f"https://drive.google.com/uc?export=download&id={drive_id}",
    ]
    headers = {"User-Agent": "Mozilla/5.0"}
    for u in dl_urls:
        try:
            r = requests.get(u, headers=headers, timeout=(10, 30), allow_redirects=True)
            if r.status_code != 200 or not r.content:
                continue
            ctype = r.headers.get("Content-Type", "").lower()
            head = r.content[:200].lower()
            if b"<html" in head or b"<!doctype html" in head:
                continue
            if "audio/wav" in ctype or r.content.startswith(b"RIFF"):
                return r.content, "audio/wav"
            if (
                "audio/mpeg" in ctype
                or r.content.startswith(b"ID3")
                or r.content[:2] in (b"\xff\xfb", b"\xff\xf3")
            ):
                return r.content, "audio/mp3"
            if "audio" in ctype or "octet-stream" in ctype:
                return r.content, "audio/mp3"
        except Exception:
            continue
    return None, ""


def _run_async(coro):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


async def _edge_tts_bytes(text: str, voice: str, rate_str: str, timeout_s: float = 10.0) -> bytes:
    import edge_tts

    async def _collect() -> bytes:
        comm = edge_tts.Communicate(text=text, voice=voice, rate=rate_str)
        buf = io.BytesIO()
        async for chunk in comm.stream():
            if chunk.get("type") == "audio":
                buf.write(chunk["data"])
        return buf.getvalue()

    data = await asyncio.wait_for(_collect(), timeout=timeout_s)
    if not data:
        raise RuntimeError("edge-tts mengembalikan audio kosong.")
    return data


def _gtts_bytes(text: str, slow: bool = False) -> bytes:
    from gtts import gTTS

    buf = io.BytesIO()
    gTTS(text=text, lang="ar", slow=slow).write_to_fp(buf)
    data = buf.getvalue()
    if not data:
        raise RuntimeError("gTTS mengembalikan audio kosong.")
    return data


def _tts_cache_path(engine: str, voice: str, rate_pct: int, text: str) -> Path:
    digest = hashlib.sha256(f"{engine}|{voice}|{rate_pct}|{text}".encode("utf-8")).hexdigest()[:24]
    return TTS_CACHE_DIR / f"{digest}.mp3"


def synthesize_segment(text: str, voice: str, rate_pct: int, engine: str = "edge") -> tuple[bytes, str]:
    """Menghasilkan klip MP3 untuk satu potongan teks Arab dengan cache disk."""
    TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    rate_str = f"{rate_pct:+d}%"

    if engine == "edge":
        cpath = _tts_cache_path("edge", voice, rate_pct, text)
        if cpath.exists() and cpath.stat().st_size > 200:
            return cpath.read_bytes(), "edge"
        try:
            data = _run_async(_edge_tts_bytes(text, voice, rate_str))
            cpath.write_bytes(data)
            return data, "edge"
        except Exception:
            # Fallback otomatis ke gTTS bila edge-tts gagal/timeout/dibatasi
            engine = "gtts"

    slow_flag = rate_pct <= -15
    cpath = _tts_cache_path("gtts", "ar", int(slow_flag), text)
    if cpath.exists() and cpath.stat().st_size > 200:
        return cpath.read_bytes(), "gtts"
    data = _gtts_bytes(text, slow=slow_flag)
    cpath.write_bytes(data)
    return data, "gtts"


def has_audio_merger() -> bool:
    if not shutil.which("ffmpeg"):
        return False
    try:
        import pydub  # noqa: F401
        return True
    except Exception:
        return False


@st.cache_data(ttl=86400, show_spinner=False)
def build_full_dictation_mp3(
    bab: str,
    level_id: str,
    voice: str,
    rate_pct: int,
    repeat_count: int,
    rep_pause_s: int,
    write_pause_s: int,
    engine_pref: str = "edge",
) -> tuple[bytes, str]:
    """Menggabungkan muqaddimah, semua soal (paralel & cepat), dan penutup menjadi 1 file MP3."""
    if not has_audio_merger():
        raise RuntimeError(
            "Penggabungan audio penuh membutuhkan `ffmpeg` (tambahkan `ffmpeg` di file `packages.txt`) "
            "dan pustaka `pydub`. Gunakan tombol **Putar Ulang Per Nomor** di bawah sambil melengkapi `packages.txt`."
        )

    from pydub import AudioSegment

    cfg = DATA_SOAL[bab]["levels"][level_id]

    # 1. Buat muqaddimah dulu untuk mendeteksi mesin suara aktif (fast-fail bila edge-tts macet)
    muq_bytes, active_engine = synthesize_segment(
        cfg["muqaddimah_ar"], voice, rate_pct, engine=engine_pref
    )
    raw_map: dict[str, bytes] = {cfg["muqaddimah_ar"]: muq_bytes}

    # 2. Sintesis semua potongan teks unik secara paralel (6 sekaligus)
    ord_labels = [
        f"{cfg['ord_prefix_ar']} {ARABIC_ORD[idx]}"
        if idx < len(ARABIC_ORD)
        else f"{cfg['ord_prefix_ar']} {idx + 1}"
        for idx in range(len(cfg["items"]))
    ]
    all_texts = [cfg["penutup_ar"], *ord_labels, *cfg["items"]]
    unique_texts = [t for t in dict.fromkeys(all_texts) if t not in raw_map]

    if unique_texts:
        def _worker(txt: str) -> tuple[str, bytes]:
            data, _used = synthesize_segment(txt, voice, rate_pct, engine=active_engine)
            return txt, data

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            for txt, data in pool.map(_worker, unique_texts):
                raw_map[txt] = data

    # 3. Rangkai audio + jeda hening & ekspor bitrate 48k agar cepat dan ringan di HP
    def to_seg(txt: str) -> AudioSegment:
        return AudioSegment.from_file(io.BytesIO(raw_map[txt]), format="mp3")

    combined = AudioSegment.silent(duration=300)
    combined += to_seg(cfg["muqaddimah_ar"])
    combined += AudioSegment.silent(duration=2500)

    for ord_label, item_text in zip(ord_labels, cfg["items"]):
        combined += to_seg(ord_label)
        combined += AudioSegment.silent(duration=1000)

        item_seg = to_seg(item_text)
        for rep in range(repeat_count):
            combined += item_seg
            if rep < repeat_count - 1:
                combined += AudioSegment.silent(duration=rep_pause_s * 1000)

        combined += AudioSegment.silent(duration=write_pause_s * 1000)

    combined += to_seg(cfg["penutup_ar"])
    combined += AudioSegment.silent(duration=500)

    out = io.BytesIO()
    combined.export(out, format="mp3", bitrate="48k")
    label = f"edge-tts ({voice})" if active_engine == "edge" else "gTTS (Arab)"
    return out.getvalue(), label


@st.cache_data(ttl=86400, show_spinner=False)
def build_single_item_mp3(
    text: str,
    voice: str,
    rate_pct: int,
    repeat_count: int,
    rep_pause_s: int,
    engine_pref: str = "edge",
) -> tuple[bytes, str]:
    raw, used = synthesize_segment(text, voice, rate_pct, engine=engine_pref)
    label = f"edge-tts ({voice})" if used == "edge" else "gTTS (Arab)"
    if repeat_count <= 1 or not has_audio_merger():
        return raw, label

    from pydub import AudioSegment

    seg = AudioSegment.from_file(io.BytesIO(raw), format="mp3")
    silence = AudioSegment.silent(duration=rep_pause_s * 1000)
    combined = AudioSegment.silent(duration=150)
    for rep in range(repeat_count):
        combined += seg
        if rep < repeat_count - 1:
            combined += silence
    combined += AudioSegment.silent(duration=250)

    out = io.BytesIO()
    combined.export(out, format="mp3", bitrate="48k")
    return out.getvalue(), label


def find_external_audio(level_cfg: dict) -> tuple[str | None, str, str]:
    """Mencari audio manual: file lokal repo -> Secrets URL. Return (kind, payload, mime)."""
    for path in level_cfg["local_audio_candidates"]:
        if os.path.exists(path):
            fmt = "audio/wav" if path.lower().endswith(".wav") else "audio/mp3"
            return "local", path, fmt

    url = get_secret(level_cfg["audio_secret_key"])
    if url:
        if "drive.google.com" in url or re.fullmatch(r"[a-zA-Z0-9_-]{20,}", url):
            drive_id = extract_gdrive_id(url)
            if drive_id:
                audio_bytes, mime = fetch_gdrive_audio(drive_id)
                if audio_bytes:
                    return "bytes", audio_bytes, mime
                return "iframe", f"https://drive.google.com/file/d/{drive_id}/preview", ""
        fmt = "audio/wav" if ".wav" in url.lower() else "audio/mp3"
        return "url", url, fmt

    return None, "", ""


def render_audio_section(bab: str, level_id: str, cfg: dict) -> str:
    """Menampilkan audio dikte utama (manual bila ada, atau generator TTS otomatis) + putar per nomor."""
    st.markdown('<div class="audio-card">', unsafe_allow_html=True)
    st.markdown(f"**🎧 Audio Dikte — {cfg['tab_title']}**")

    ext_kind, ext_data, ext_mime = find_external_audio(cfg)
    status_label = "Generator TTS otomatis"

    with st.expander("⚙️ Pengaturan Suara Otomatis (Opsional)", expanded=False):
        c_v, c_r = st.columns(2)
        with c_v:
            voice_label = st.selectbox(
                "Pilihan Suara Arab:",
                options=list(VOICE_OPTIONS.keys()),
                index=0,
                key=f"voice_b{bab}_l{level_id}",
            )
        with c_r:
            rate_pct = st.slider(
                "Tempo Baca (%):",
                min_value=-25,
                max_value=10,
                value=-10,
                step=5,
                key=f"rate_b{bab}_l{level_id}",
            )
        c_rep, c_wp = st.columns(2)
        with c_rep:
            repeat_count = st.number_input(
                "Pengulangan per nomor:",
                min_value=1,
                max_value=5,
                value=int(cfg["default_repeat"]),
                step=1,
                key=f"rep_b{bab}_l{level_id}",
            )
        with c_wp:
            write_pause_s = st.slider(
                "Jeda Tulis (detik):",
                min_value=3,
                max_value=25,
                value=int(cfg["default_write_pause"]),
                step=1,
                key=f"wpause_b{bab}_l{level_id}",
            )
        voice_code = VOICE_OPTIONS[voice_label]
        rep_pause_s = int(cfg["default_rep_pause"])

    if ext_kind == "local":
        safe_play_audio(ext_data, fmt=ext_mime)
        status_label = f"File lokal ({ext_data})"
    elif ext_kind in ("bytes", "url"):
        safe_play_audio(ext_data, fmt=ext_mime)
        status_label = "Google Drive / URL langsung"
    elif ext_kind == "iframe":
        components.iframe(ext_data, height=84, scrolling=False)
        st.caption(
            "Jika pemutar tidak muncul, pastikan izin link Google Drive diatur ke "
            "**Siapa saja yang memiliki tautan — Pelihat**."
        )
        status_label = "Google Drive (iframe preview)"
    else:
        st.caption(
            "Audio dikte dibuat otomatis langsung di halaman ini (*muqaddimah*, pengulangan, jeda tulis, dan penutup). "
            "Klik tombol di bawah untuk memutar rekaman penuh, atau buka **Putar Ulang Per Nomor**."
        )
        full_state_key = f"auto_full_audio_b{bab}_l{level_id}"
        c_gen, c_dl = st.columns([2, 1])
        with c_gen:
            gen_clicked = st.button(
                "🔊 Buat & Muat Audio Dikte Lengkap",
                key=f"btn_gen_full_b{bab}_l{level_id}",
                use_container_width=True,
            )
        if gen_clicked:
            with st.spinner("Sedang membuat audio dikte (biasanya 5–15 detik saat pertama kali)..."):
                try:
                    mp3_bytes, engine_used = build_full_dictation_mp3(
                        bab=bab,
                        level_id=level_id,
                        voice=voice_code,
                        rate_pct=int(rate_pct),
                        repeat_count=int(repeat_count),
                        rep_pause_s=rep_pause_s,
                        write_pause_s=int(write_pause_s),
                        engine_pref="edge",
                    )
                    st.session_state[full_state_key] = {
                        "bytes": mp3_bytes,
                        "engine": engine_used,
                        "meta": f"{int(repeat_count)}× ulang • jeda {int(write_pause_s)} detik • tempo {int(rate_pct):+d}%",
                    }
                except Exception as exc:
                    st.warning(f"Audio penuh belum dapat digabungkan: {exc}")

        saved_full = st.session_state.get(full_state_key)
        if saved_full:
            with c_dl:
                st.download_button(
                    "⬇️ Unduh MP3",
                    data=saved_full["bytes"],
                    file_name=f"bab{bab}_istimai_l{level_id}.mp3",
                    mime="audio/mp3",
                    key=f"dl_full_b{bab}_l{level_id}",
                    use_container_width=True,
                )
            safe_play_audio(saved_full["bytes"], fmt="audio/mp3")
            st.caption(f"Mesin suara: **{saved_full['engine']}** | {saved_full['meta']}")
            status_label = f"Auto TTS ({saved_full['engine']})"

    st.markdown("</div>", unsafe_allow_html=True)

    # Panel Putar Ulang Per Nomor (di luar st.form agar aman dari error Streamlit)
    active_item_key = f"active_item_audio_b{bab}_l{level_id}"
    with st.expander(
        "🔁 Putar Ulang Per Nomor (Klik nomor untuk mendengarkan)",
        expanded=(ext_kind is None and not has_audio_merger()),
    ):
        n_items = len(cfg["items"])
        n_cols = 5 if n_items >= 10 else (4 if n_items >= 5 else 3)
        cols = st.columns(n_cols)
        for idx, item_text in enumerate(cfg["items"]):
            with cols[idx % n_cols]:
                if st.button(
                    f"No. {idx + 1}",
                    key=f"play_item_b{bab}_l{level_id}_i{idx + 1}",
                    use_container_width=True,
                ):
                    with st.spinner(f"Memuat audio No. {idx + 1}..."):
                        try:
                            item_bytes, item_engine = build_single_item_mp3(
                                text=item_text,
                                voice=voice_code,
                                rate_pct=int(rate_pct),
                                repeat_count=int(repeat_count),
                                rep_pause_s=rep_pause_s,
                                engine_pref="edge",
                            )
                            st.session_state[active_item_key] = {
                                "no": idx + 1,
                                "bytes": item_bytes,
                                "engine": item_engine,
                            }
                        except Exception as exc:
                            st.error(f"Gagal memuat suara No. {idx + 1}: {exc}")

        active_item = st.session_state.get(active_item_key)
        if active_item:
            st.markdown(f"**Memutar Nomor {active_item['no']}** *({active_item['engine']})*")
            safe_play_audio(active_item["bytes"], fmt="audio/mp3", autoplay=True)

    return status_label


# ---------------------------------------------------------------------------
# 4. NORMALISASI & EVALUASI ARAB (Hamzah Dijaga Ketat!)
# ---------------------------------------------------------------------------
HARAKAT_RE = re.compile(r"[\u064B-\u0652\u0670\u0640]")
INVISIBLE_RE = re.compile(r"[\u200B-\u200F\u202A-\u202E\uFEFF]")
PUNCT_RE = re.compile(r"[.,،؛;:?؟!()\[\]\"'«»—\-_]")


def normalize_arabic(text: str) -> str:
    if not text:
        return ""
    # NFC terlebih dahulu agar kombinasi huruf+hamzah menyatu utuh
    cleaned = unicodedata.normalize("NFC", text)
    cleaned = INVISIBLE_RE.sub("", cleaned)
    # Hapus harakat dasar, sukun, syaddah, dagger alif, tatweel — HAMZAH TIDAK DIHAPUS
    cleaned = HARAKAT_RE.sub("", cleaned)
    cleaned = cleaned.replace("\u0671", "\u0627")  # Alif washlah -> alif
    cleaned = PUNCT_RE.sub(" ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def build_word_diff_html(expected_raw: str, actual_raw: str) -> str:
    exp_words = normalize_arabic(expected_raw).split()
    act_words = normalize_arabic(actual_raw).split()
    if not act_words:
        return '<span class="w-miss">(kosong)</span>'

    sm = difflib.SequenceMatcher(None, exp_words, act_words)
    parts = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for w in act_words[j1:j2]:
                parts.append(f'<span class="w-ok">{html.escape(w)}</span>')
        elif tag in ("replace", "insert"):
            for w in act_words[j1:j2]:
                parts.append(f'<span class="w-err">{html.escape(w)}</span>')
        elif tag == "delete":
            for w in exp_words[i1:i2]:
                parts.append(f'<span class="w-miss">[kurang: {html.escape(w)}]</span>')
    return " ".join(parts)


def evaluate_submission(expected_items: list[str], student_items: list[str]) -> dict:
    details = []
    benar = 0
    wrong_numbers = []
    total_words_exp = 0
    total_words_match = 0

    for idx, (exp_raw, stu_raw) in enumerate(zip(expected_items, student_items), start=1):
        exp_norm = normalize_arabic(exp_raw)
        stu_norm = normalize_arabic(stu_raw)
        is_ok = bool(stu_norm) and (exp_norm == stu_norm)

        exp_w = exp_norm.split()
        stu_w = stu_norm.split()
        total_words_exp += len(exp_w)
        sm = difflib.SequenceMatcher(None, exp_w, stu_w)
        total_words_match += sum(block.size for block in sm.get_matching_blocks())

        if is_ok:
            benar += 1
        else:
            wrong_numbers.append(idx)

        details.append(
            {
                "no": idx,
                "expected": exp_raw,
                "student": stu_raw.strip(),
                "is_ok": is_ok,
                "diff_html": build_word_diff_html(exp_raw, stu_raw),
            }
        )

    total = len(expected_items)
    salah = total - benar
    persen_benar = round((benar / total) * 100, 1) if total else 0.0
    persen_salah = round((salah / total) * 100, 1) if total else 0.0
    akurasi_kata = round((total_words_match / total_words_exp) * 100, 1) if total_words_exp else 0.0

    ringkasan = f"Nomor salah: {', '.join(map(str, wrong_numbers))}" if wrong_numbers else "Semua benar"
    return {
        "benar": benar,
        "salah": salah,
        "total": total,
        "persen_benar": persen_benar,
        "persen_salah": persen_salah,
        "akurasi_kata": akurasi_kata,
        "ringkasan": ringkasan,
        "wrong_numbers": wrong_numbers,
        "details": details,
    }


# ---------------------------------------------------------------------------
# 5. PENJELASAN AI (GEMINI API) & PENGIRIMAN KE GOOGLE SHEETS
# ---------------------------------------------------------------------------
def get_ai_feedback(details: list[dict], level_label: str) -> str | None:
    api_key = get_secret("GEMINI_API_KEY")
    if not api_key:
        return "_GEMINI_API_KEY belum diisi di Streamlit Secrets._"

    wrong_items = [d for d in details if not d["is_ok"]]
    if not wrong_items:
        return "ما شاء الله! Semua jawaban sudah tepat pada penulisan hamzah dan ejaan bakunya."

    lines = []
    for d in wrong_items[:15]:
        stu_txt = d["student"] if d["student"] else "(kosong)"
        lines.append(f"No {d['no']} | Seharusnya: {d['expected']} | Jawaban: {stu_txt}")

    prompt = (
        f"Anda dosen Bahasa Arab (ahli qawa'id al-imla') untuk mahasiswa PBA. "
        f"Berikut kesalahan mahasiswa pada latihan Imla' Istima'i Bab 1 (Hamzah) - {level_label}:\n"
        + "\n".join(lines)
        + "\n\nBerikan penjelasan singkat, ramah, dan padat dalam Bahasa Indonesia (maksimal 1–2 kalimat per nomor yang salah). "
        "Fokus pada kaidah penulisan hamzah (washal/qatha'/mutawassithah/mutatharrifah) atau huruf yang keliru. "
        "Hindari pengantar panjang."
    )

    model_name = get_secret("GEMINI_MODEL", "gemini-3.8-flash")
    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(model=model_name, contents=prompt)
        return (resp.text or "").strip() or None
    except Exception as exc:
        err_msg = str(exc)
        if "404" in err_msg:
            return f"_Model `{html.escape(model_name)}` tidak ditemukan (HTTP 404). Cek nilai `GEMINI_MODEL` di Secrets._"
        if "400" in err_msg or "API_KEY_INVALID" in err_msg:
            return "_`GEMINI_API_KEY` tidak valid (HTTP 400). Periksa kembali salinan kunci API di Secrets._"
        if "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg:
            return "_Kuota API Gemini sedang habis/terbatas (HTTP 429). Coba lagi beberapa saat. Skor di layar tetap valid._"
        if "503" in err_msg or "UNAVAILABLE" in err_msg:
            return "_Server Gemini sedang padat sementara (HTTP 503). Coba kirim ulang sebentar lagi. Skor di layar tetap valid._"
        return f"_Umpan balik AI gagal dimuat ({html.escape(err_msg[:140])})._"


def send_to_gsheet(bab: str, level_label: str, jawaban_gabungan: str, res: dict) -> tuple[bool, str]:
    webapp_url = get_secret("GSHEET_WEBAPP_URL")
    token = get_secret("GSHEET_TOKEN") or get_secret("SHEET_TOKEN")
    if not webapp_url:
        return False, "GSHEET_WEBAPP_URL belum diatur di Streamlit Secrets."

    if "script.google.com/macros/s/" not in webapp_url or not webapp_url.rstrip("/").endswith("/exec"):
        return (
            False,
            "Format GSHEET_WEBAPP_URL salah. Gunakan URL Web app Apps Script yang diawali "
            "https://script.google.com/macros/s/ dan diakhiri /exec (bukan link spreadsheet /edit atau /dev).",
        )

    payload = {
        "token": token,
        "bab": str(bab),
        "latihan": "istimai",
        "level": level_label,
        "jawaban": jawaban_gabungan,
        "benar": res["benar"],
        "salah": res["salah"],
        "total": res["total"],
        "persen_benar": res["persen_benar"],
        "persen_salah": res["persen_salah"],
        "ringkasan": res["ringkasan"],
    }

    try:
        r = requests.post(webapp_url, json=payload, timeout=20, allow_redirects=True)
        if r.status_code == 200:
            body = r.text.strip()
            ctype = r.headers.get("Content-Type", "").lower()
            if "json" in ctype or body.startswith("{"):
                try:
                    resp_json = r.json()
                except ValueError:
                    return False, f"Respons Google Sheets bukan JSON valid: {body[:120]}"
                if (
                    resp_json.get("status") == "ok"
                    or resp_json.get("ok") is True
                    or resp_json.get("result") == "success"
                ):
                    return True, "Hasil berhasil direkam ke rekap."
                return False, f"Ditolak Apps Script: {resp_json.get('message', body[:120])}"
            if "<html" in body.lower() or "accounts.google.com" in r.url:
                return (
                    False,
                    "Apps Script mengarah ke halaman HTML/login. Pastikan deployment diset: "
                    "Execute as = Me, Who has access = Anyone.",
                )
            return True, "Hasil berhasil direkam ke rekap."
        return False, f"Gagal menyimpan ke rekap (HTTP {r.status_code}) — URL respons: {r.url[:90]}"
    except Exception as exc:
        return False, f"Gagal menghubungi Google Sheets ({exc})."


# ---------------------------------------------------------------------------
# 6. MODE ADMIN (?mode=admin atau sidebar)
# ---------------------------------------------------------------------------
def render_admin_panel(bab: str):
    st.markdown(
        """
        <div class="hero-card">
            <p class="hero-title-ar">لوحة الإدارة — خَرِيطَةُ الْإِمْلَاءِ</p>
            <p class="hero-sub-id">Dashboard Admin • Imlā’ Istimā’ī</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    admin_pass = get_secret("ADMIN_PASSWORD")
    if not admin_pass:
        st.error("`ADMIN_PASSWORD` belum diatur di Streamlit Secrets.")
        return

    if not st.session_state.get("admin_auth"):
        pwd = st.text_input("Masukkan kata sandi admin:", type="password", key="admin_pwd_input")
        if st.button("Masuk Admin", key="btn_admin_login"):
            if hmac.compare_digest(pwd, admin_pass):
                st.session_state["admin_auth"] = True
                st.rerun()
            else:
                st.error("Kata sandi tidak sesuai.")
        return

    if st.button("Keluar Mode Admin", key="btn_admin_logout"):
        st.session_state["admin_auth"] = False
        st.rerun()

    st.subheader("Status Sistem")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Gemini API", "Aktif" if get_secret("GEMINI_API_KEY") else "Belum diatur")
    c2.metric("GSheet Webhook", "Aktif" if get_secret("GSHEET_WEBAPP_URL") else "Belum diatur")
    c3.metric("GSheet Token", "Aktif" if (get_secret("GSHEET_TOKEN") or get_secret("SHEET_TOKEN")) else "Kosong")
    c4.metric("FFmpeg / Merge", "Tersedia" if has_audio_merger() else "Tidak ada")

    st.subheader(f"Generator Audio & Kunci Jawaban — Bab {bab}")
    bab_data = DATA_SOAL.get(bab)
    if not bab_data:
        st.warning(f"Data Bab {bab} belum tersedia.")
        return

    for lvl_id, cfg in bab_data["levels"].items():
        with st.expander(f"{cfg['label']}", expanded=(lvl_id == "1")):
            status = render_audio_section(bab, f"admin_{lvl_id}", cfg)
            st.caption(f"Status audio: **{status}**")
            st.markdown("**Kunci Jawaban:**")
            for i, ans in enumerate(cfg["items"], start=1):
                st.markdown(f'<div class="rtl-box">{i}. {html.escape(ans)}</div>', unsafe_allow_html=True)

    st.info("Rekap lengkap pengerjaan mahasiswa tersimpan otomatis di Google Sheets pada kolom `Latihan = istimai`.")


# ---------------------------------------------------------------------------
# 7. TAMPILAN UTAMA (PENGERJAAN MAHASISWA)
# ---------------------------------------------------------------------------
def main():
    bab = get_param("bab", "1")
    mode = get_param("mode", "").lower()
    level_param = get_param("level", "1")

    with st.sidebar:
        st.markdown("### Navigasi")
        if mode == "admin":
            if st.button("Kembali ke Latihan", key="sb_to_student"):
                st.query_params["mode"] = "latihan"
                st.rerun()
        else:
            if st.button("Mode Admin", key="sb_to_admin"):
                st.query_params["mode"] = "admin"
                st.rerun()

    if mode == "admin":
        render_admin_panel(bab)
        return

    if bab not in DATA_SOAL:
        st.error(f"Materi untuk Bab {bab} belum tersedia di aplikasi ini.")
        return

    bab_data = DATA_SOAL[bab]
    st.markdown(
        f"""
        <div class="hero-card">
            <p class="hero-title-ar">خَرِيطَةُ الْإِمْلَاءِ</p>
            <p class="hero-sub-ar">تَدْرِيبُ الْإِمْلَاءِ الِاسْتِمَاعِيِّ — {bab_data['judul_ar']}</p>
            <p class="hero-sub-id">{bab_data['judul_id']} • Mustawa 1–3</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    level_keys = list(bab_data["levels"].keys())
    default_idx = level_keys.index(level_param) if level_param in level_keys else 0
    selected_level_id = st.radio(
        "Pilih Level Latihan (المستوى):",
        options=level_keys,
        index=default_idx,
        format_func=lambda k: bab_data["levels"][k]["tab_title"],
        horizontal=True,
        key=f"selector_b{bab}",
    )
    cfg = bab_data["levels"][selected_level_id]

    st.markdown(
        f"""
        <div class="info-card">
            <div class="rtl-box" style="font-weight:700; color:{PRIMARY_DARK}; margin-bottom:0.25rem;">
                {cfg['label']}
            </div>
            <div class="rtl-box" style="font-size:1.02rem; margin-bottom:0.35rem;">
                {cfg['instruksi_ar']}
            </div>
            <div style="font-size:0.9rem; color:#2b4c47;">
                {cfg['instruksi_id']}
            </div>
        </div>
        <div class="warn-pill">
            <strong>⚠️ Penting:</strong> Matikan fitur koreksi otomatis (<em>autocorrect</em>) pada keyboard HP sebelum mengetik (أَوْقِفُوا التَّصْحِيحَ التِّلْقَائِيَّ).
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_audio_section(bab, selected_level_id, cfg)

    if "logged_hashes" not in st.session_state:
        st.session_state["logged_hashes"] = set()

    form_key = f"form_istimai_b{bab}_l{selected_level_id}"
    with st.form(key=form_key):
        st.markdown(f"#### Lembar Jawaban ({cfg['tab_title']})")
        student_inputs = []

        if cfg["tipe"] == "kata":
            cols = st.columns(3)
            for idx in range(len(cfg["items"])):
                ord_ar = ARABIC_ORD[idx] if idx < len(ARABIC_ORD) else str(idx + 1)
                with cols[idx % 3]:
                    st.markdown(
                        f'<div class="item-label-ar">{idx + 1}. {cfg["ord_prefix_ar"]} {ord_ar}</div>',
                        unsafe_allow_html=True,
                    )
                    val = st.text_input(
                        f"Kata {idx + 1}",
                        label_visibility="collapsed",
                        placeholder="اكتب الكلمة...",
                        key=f"ans_b{bab}_l{selected_level_id}_i{idx + 1}",
                    )
                    student_inputs.append(val)

        elif cfg["tipe"] == "kalimat":
            for idx in range(len(cfg["items"])):
                ord_ar = ARABIC_ORD[idx] if idx < len(ARABIC_ORD) else str(idx + 1)
                st.markdown(
                    f'<div class="item-label-ar">{idx + 1}. {cfg["ord_prefix_ar"]} {ord_ar}</div>',
                    unsafe_allow_html=True,
                )
                val = st.text_input(
                    f"Kalimat {idx + 1}",
                    label_visibility="collapsed",
                    placeholder="اكتب الجملة كاملة...",
                    key=f"ans_b{bab}_l{selected_level_id}_i{idx + 1}",
                )
                student_inputs.append(val)

        else:
            for idx in range(len(cfg["items"])):
                ord_ar = ARABIC_ORD[idx] if idx < len(ARABIC_ORD) else str(idx + 1)
                st.markdown(
                    f'<div class="item-label-ar">{idx + 1}. {cfg["ord_prefix_ar"]} {ord_ar}</div>',
                    unsafe_allow_html=True,
                )
                val = st.text_area(
                    f"Paragraf {idx + 1}",
                    label_visibility="collapsed",
                    height=130,
                    placeholder="اكتب الفقرة هنا...",
                    key=f"ans_b{bab}_l{selected_level_id}_i{idx + 1}",
                )
                student_inputs.append(val)

        submitted = st.form_submit_button("Periksa & Kirim Jawaban (إرسال وتحقق)", use_container_width=True)

    result_state_key = f"result_b{bab}_l{selected_level_id}"
    if submitted:
        if all(not x.strip() for x in student_inputs):
            st.warning("Silakan ketik minimal satu jawaban sebelum mengirim.")
        else:
            eval_res = evaluate_submission(cfg["items"], student_inputs)

            if cfg["tipe"] == "kata":
                jawaban_gabungan = " , ".join(x.strip() for x in student_inputs)
            elif cfg["tipe"] == "kalimat":
                jawaban_gabungan = " | ".join(x.strip() for x in student_inputs)
            else:
                jawaban_gabungan = "\n---\n".join(x.strip() for x in student_inputs)

            sig = hashlib.sha256(
                f"{bab}|istimai|{selected_level_id}|{jawaban_gabungan}".encode("utf-8")
            ).hexdigest()

            if sig not in st.session_state["logged_hashes"]:
                with st.spinner("Menyimpan hasil ke rekap..."):
                    ok, msg = send_to_gsheet(bab, cfg["label"], jawaban_gabungan, eval_res)
                    sheet_status = (ok, msg)
                    if ok:
                        st.session_state["logged_hashes"].add(sig)
            else:
                sheet_status = (True, "Jawaban yang sama sudah tercatat sebelumnya (tidak diduplikasi).")

            with st.spinner("Menyiapkan umpan balik kaidah hamzah..."):
                ai_feedback = get_ai_feedback(eval_res["details"], cfg["label"])

            waktu_wib = datetime.now(ZoneInfo("Asia/Jakarta")).strftime("%Y-%m-%d %H:%M:%S")
            st.session_state[result_state_key] = {
                "eval": eval_res,
                "ai": ai_feedback,
                "sheet": sheet_status,
                "waktu": waktu_wib,
            }

    saved = st.session_state.get(result_state_key)
    if saved:
        res = saved["eval"]
        st.divider()
        st.subheader("Hasil Evaluasi")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Benar", f"{res['benar']} / {res['total']}")
        m2.metric("Salah", f"{res['salah']}")
        m3.metric("Akurasi Item", f"{res['persen_benar']}%")
        m4.metric("Akurasi Kata", f"{res['akurasi_kata']}%")

        st.progress(min(max(res["persen_benar"] / 100.0, 0.0), 1.0))

        sheet_ok, sheet_msg = saved["sheet"]
        if sheet_ok:
            st.success(f"✅ {sheet_msg} ({saved['waktu']} WIB)")
        else:
            st.warning(f"⚠️ {sheet_msg}")

        if saved["ai"]:
            st.markdown("#### Penjelasan Kaidah (AI)")
            st.info(saved["ai"])

        st.markdown("#### Rincian Perbandingan Jawaban")
        for d in res["details"]:
            cls = "eval-ok" if d["is_ok"] else "eval-err"
            badge = "✅ Benar" if d["is_ok"] else "❌ Perlu diperbaiki"
            st.markdown(
                f"""
                <div class="eval-item {cls}">
                    <div style="font-size:0.85rem; font-weight:600; margin-bottom:0.25rem;">
                        No. {d['no']} — {badge}
                    </div>
                    <div class="rtl-box" style="font-size:1.1rem;">
                        <strong>Jawaban Anda:</strong> {d['diff_html']}
                    </div>
                    <div class="rtl-box" style="font-size:1.1rem; color:{PRIMARY_DARK};">
                        <strong>Kunci:</strong> {html.escape(d['expected'])}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


if __name__ == "__main__":
    main()
