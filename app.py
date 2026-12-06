import io
import json
import pandas as pd
import streamlit as st
from google import genai
from google.genai import types

AUTHOR = "จิตราภรณ์-เย็นสินธุ์ (6840029022)"
MODEL = "gemini-3.5-flash-lite"  

st.set_page_config(page_title="Thai→English Vocab Builder", page_icon="📚", layout="wide")
st.title("📚 Thai → English Translator + Vocab Builder")
st.caption(f"Created by: {AUTHOR} | Programming for NLP – PA4")

if "GEMINI_API_KEY" not in st.secrets:
    st.error("ไม่พบ GEMINI_API_KEY ใน Streamlit secrets (Settings → Secrets)")
    st.stop()

client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

PROMPT = """You are an English teacher for Thai learners.
Do ALL of the following with the Thai text below:
1. Translate it into natural, fluent English.
2. Pick {n} interesting vocabulary items from YOUR ENGLISH TRANSLATION
   (skip trivial words like "the", "is", "and").
3. For each item give:
   - word (base form)
   - part_of_speech (noun / verb / adjective / adverb / etc.)
   - meaning_th (short Thai meaning)
   - cefr (A1, A2, B1, B2, C1 or C2)
   - example (a NEW English sentence using the word)
4. Sort the vocabulary from easiest to hardest CEFR level.
Return ONLY valid JSON in exactly this format:
{{"translation": "...", "vocab": [{{"word": "", "part_of_speech": "", "meaning_th": "", "cefr": "", "example": ""}}]}}

Thai text:
{text}"""

COLS = {
    "word": "คำศัพท์",
    "part_of_speech": "ชนิดคำ",
    "meaning_th": "คำแปล",
    "cefr": "ระดับ CEFR",
    "example": "ตัวอย่างประโยค",
}


def ask_gemini(text: str, n: int) -> dict:
    res = client.models.generate_content(
        model=MODEL,
        contents=PROMPT.format(text=text, n=n),
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    return json.loads(res.text)


def vocab_df(data: dict) -> pd.DataFrame:
    df = pd.DataFrame(data.get("vocab", []))
    return df.reindex(columns=list(COLS)).rename(columns=COLS)


def to_excel(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    return buf.getvalue()


with st.sidebar:
    st.header("⚙️ ตั้งค่า")
    n = st.slider("จำนวนคำศัพท์ต่อข้อความ", 3, 15, 8)
    st.markdown("**วิธีใช้**\n1. พิมพ์ข้อความ หรืออัปโหลดไฟล์\n2. กดปุ่มประมวลผล\n3. ดูตารางและดาวน์โหลดผล")

tab1, tab2 = st.tabs(["✍️ พิมพ์ข้อความ", "📁 อัปโหลด CSV / Excel"])


with tab1:
    text = st.text_area("ใส่ข้อความภาษาไทย", height=150,
                        placeholder="เช่น เมื่อวานฉันไปตลาดน้ำกับครอบครัว อากาศร้อนมากแต่อาหารอร่อยสุดๆ")
    if st.button("🚀 แปลและสร้างตารางคำศัพท์", type="primary"):
        if not text.strip():
            st.warning("กรุณาใส่ข้อความก่อน")
        else:
            try:
                with st.spinner("Gemini กำลังประมวลผล..."):
                    data = ask_gemini(text, n)
                st.subheader("🔤 คำแปลภาษาอังกฤษ")
                st.success(data.get("translation", ""))
                df = vocab_df(data)
                st.subheader("📖 ตารางคำศัพท์ (เรียงจากง่ายไปยาก)")
                st.dataframe(df, use_container_width=True, hide_index=True)
                c1, c2 = st.columns(2)
                c1.download_button("⬇️ ดาวน์โหลด CSV", df.to_csv(index=False).encode("utf-8-sig"),
                                   "vocab.csv", "text/csv")
                c2.download_button("⬇️ ดาวน์โหลด Excel", to_excel(df), "vocab.xlsx",
                                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            except Exception as e:
                st.error(f"เกิดข้อผิดพลาด: {e}")


with tab2:
    st.write("ไฟล์ต้องมีคอลัมน์ชื่อ **text** (ข้อความภาษาไทยหนึ่งแถวต่อหนึ่งข้อความ)")
    f = st.file_uploader("เลือกไฟล์ CSV หรือ Excel", type=["csv", "xlsx"])
    if f:
        src = pd.read_csv(f) if f.name.endswith(".csv") else pd.read_excel(f)
        st.dataframe(src.head(), use_container_width=True)
        if "text" not in src.columns:
            st.error("ไม่พบคอลัมน์ชื่อ 'text' ในไฟล์")
        else:
            limit = st.number_input("ประมวลผลสูงสุดกี่แถว", 1, 30, 5)
            if st.button("🚀 ประมวลผลทุกแถว", type="primary"):
                rows, bar = [], st.progress(0.0)
                items = src["text"].dropna().astype(str).head(int(limit)).tolist()
                for i, t in enumerate(items, 1):
                    try:
                        d = ask_gemini(t, n)
                        for v in d.get("vocab", []):
                            rows.append({"ข้อความไทย": t, "คำแปลอังกฤษ": d.get("translation", ""),
                                         **{COLS.get(k, k): val for k, val in v.items()}})
                    except Exception as e:
                        st.warning(f"แถวที่ {i} ผิดพลาด: {e}")
                    bar.progress(i / len(items))
                out = pd.DataFrame(rows)
                st.subheader("📖 ผลลัพธ์ทั้งหมด")
                st.dataframe(out, use_container_width=True, hide_index=True)
                c1, c2 = st.columns(2)
                c1.download_button("⬇️ ดาวน์โหลด CSV", out.to_csv(index=False).encode("utf-8-sig"),
                                   "result.csv", "text/csv")
                c2.download_button("⬇️ ดาวน์โหลด Excel", to_excel(out), "result.xlsx",
                                   "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
