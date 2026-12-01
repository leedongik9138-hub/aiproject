
import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI
from supabase import create_client
from datetime import datetime
import uuid
import html

# ==========================================
# 1. 기본 설정
# ==========================================

st.set_page_config(
    page_title="나의 배움 기록",
    page_icon="✍️",
    layout="wide"
)

# ==========================================
# 2. 디자인 CSS
# ==========================================

st.markdown("""
<style>
    .stApp {
        background: linear-gradient(
            135deg,
            #ffffff 0%,
            #f7f9fc 55%,
            #eef3fa 100%
        );
    }

    .main .block-container {
        max-width: 1100px;
        padding-top: 2rem;
        padding-bottom: 4rem;
    }

    .main-title {
        text-align: center;
        font-size: 38px;
        font-weight: 800;
        color: #26344a;
        margin-bottom: 8px;
    }

    .sub-title {
        text-align: center;
        color: #778397;
        font-size: 16px;
        margin-bottom: 30px;
    }

    .section-card {
        background: white;
        border: 1px solid #e8edf3;
        border-radius: 16px;
        padding: 22px;
        margin-bottom: 18px;
        box-shadow: 0 4px 15px rgba(30, 50, 80, 0.04);
    }

    .section-title {
        font-size: 21px;
        font-weight: 700;
        color: #29374c;
        margin-bottom: 12px;
    }

    .word-count {
        background: #edf3ff;
        color: #4269a8;
        border-radius: 10px;
        padding: 12px;
        text-align: center;
        font-weight: 700;
        margin: 10px 0 20px 0;
    }

    .result-card {
        background: white;
        border: 1px solid #e3eaf2;
        border-radius: 16px;
        padding: 24px;
        line-height: 2;
        color: #303c4e;
    }

    div.stButton > button {
        border-radius: 10px;
        font-weight: 600;
        min-height: 42px;
    }

    div[data-testid="stCheckbox"] {
        padding: 5px 0;
    }

    h1, h2, h3 {
        color: #29374c;
    }

    footer {
        visibility: hidden;
    }
</style>
""", unsafe_allow_html=True)

# ==========================================
# 3. 단어 45개
# ==========================================

WORD_GROUPS = {
    "💗 감정과 느낌": [
        "뿌듯함", "감동", "벅참", "설렘", "아쉬움", "경이로움",
        "감사함", "긴장감", "후련함", "안도감", "놀라움", "유쾌함"
    ],

    "💡 배움과 깨달음": [
        "깨달음", "통찰", "시야", "안목", "영감", "배움",
        "이해", "관점", "지식", "지혜", "터득", "발견"
    ],

    "🌱 성찰과 변화": [
        "성찰", "돌아봄", "성장", "발전", "변화", "극복",
        "도전", "인내", "협력", "소통", "공감"
    ],

    "🚀 다짐과 미래": [
        "다짐", "포부", "의지", "열정", "밑거름",
        "원동력", "발판", "목표", "실천", "기대"
    ]
}

ALL_WORDS = [
    word
    for group in WORD_GROUPS.values()
    for word in group
]

# ==========================================
# 4. 교육 분야
# ==========================================

EDUCATION_FIELDS = [
    "🤖 인공지능·디지털",
    "🔬 과학·기술",
    "🌱 환경·생태",
    "🎓 진로·직업",
    "🤝 인성·공동체",
    "🎨 문화·예술",
    "🏃 체육·스포츠",
    "📚 기타 교육"
]

# ==========================================
# 5. Supabase 연결
# ==========================================

@st.cache_resource
def get_supabase():
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]

    return create_client(url, key)


def save_record(
    record_id,
    student_alias,
    education_field,
    education_name,
    selected_words,
    short_reflection,
    essay
):
    db = get_supabase()

    data = {
        "id": record_id,
        "student_alias": student_alias,
        "education_field": education_field,
        "education_name": education_name,
        "selected_words": selected_words,
        "short_reflection": short_reflection,
        "essay": essay
    }

    db.table("reflections").insert(data).execute()


def get_records(student_alias):
    db = get_supabase()

    response = (
        db.table("reflections")
        .select("*")
        .eq("student_alias", student_alias)
        .order("created_at", desc=True)
        .limit(30)
        .execute()
    )

    return response.data or []


def update_record(record_id, student_alias, essay):
    db = get_supabase()

    db.table("reflections").update({
        "essay": essay
    }).eq(
        "id", record_id
    ).eq(
        "student_alias", student_alias
    ).execute()


# ==========================================
# 6. GPT 소감문 작성
# ==========================================

def generate_essay(
    education_field,
    education_name,
    selected_words,
    short_reflection
):
    client = OpenAI(
        api_key=st.secrets["gpt_api"]
    )

    words = ", ".join(selected_words)

    reflection_text = short_reflection.strip()

    if reflection_text == "":
        reflection_text = "학생이 별도의 소감을 입력하지 않았습니다."

    prompt = f"""
너는 학생의 교육 활동 소감문을 작성하는 글쓰기 도우미야.

다음 정보를 바탕으로 자연스러운 한국어 소감문을 작성해 줘.

[교육 분야]
{education_field}

[교육명]
{education_name}

[학생이 선택한 단어]
{words}

[학생이 간단하게 입력한 소감]
{reflection_text}

작성 조건:

1. 전체 분량은 공백 포함 약 500자로 작성해 줘.
2. 학생이 선택한 단어 중에서 교육 내용과 문맥에 어울리는
   단어만 골라 자연스럽게 활용해 줘.
3. 단어를 억지로 나열하지 마.
4. 선택한 단어를 굵게 표시하거나 색상으로 강조하지 마.
5. 교육을 통해 알게 된 점과 느낀 점을 구체적이고 자연스럽게 표현해 줘.
6. 자신의 생각을 돌아보는 내용도 포함해 줘.
7. 앞으로의 다짐이나 실천 계획으로 마무리해 줘.
8. 학생이 제공하지 않은 구체적인 활동 경험이나 사실을
   실제로 경험한 것처럼 지어내지 마.
9. 지나치게 어려운 표현이나 과장된 표현을 사용하지 마.
10. 제목은 작성하지 말고 소감문 본문만 출력해 줘.
11. 학생이 직접 작성한 것처럼 자연스럽고 진솔한 문체를 사용해 줘.

소감문 본문만 작성해 줘.
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": "너는 학생의 교육 활동 소감문 작성을 돕는 친절한 글쓰기 도우미야."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.7
    )

    return response.choices[0].message.content.strip()


# ==========================================
# 7. 소감문 생성 함수
# ==========================================

def create_new_essay():
    try:
        with st.spinner("✨ AI가 소감문을 작성하고 있어요..."):

            essay = generate_essay(
                st.session_state.education_field,
                st.session_state.education_name,
                st.session_state.selected_words,
                st.session_state.short_reflection
            )

            record_id = str(uuid.uuid4())

            st.session_state.essay_text = essay
            st.session_state.current_record_id = record_id

            try:
                save_record(
                    record_id,
                    st.session_state.student_alias,
                    st.session_state.education_field,
                    st.session_state.education_name,
                    st.session_state.selected_words,
                    st.session_state.short_reflection,
                    essay
                )

                st.session_state.save_message = (
                    "✅ 소감문이 작성되고 Supabase에 저장되었습니다."
                )

            except Exception as e:
                st.session_state.save_message = (
                    "⚠️ 소감문은 작성되었지만 저장하지 못했습니다. "
                    "Supabase 설정을 확인해 주세요."
                )
                st.error(f"저장 오류: {e}")

    except Exception as e:
        st.error(
            "소감문 작성 중 오류가 발생했습니다. "
            "GPT API 키와 인터넷 연결을 확인해 주세요."
        )
        st.error(str(e))


# ==========================================
# 8. 세션 상태 초기화
# ==========================================

defaults = {
    "essay_text": "",
    "current_record_id": None,
    "save_message": "",
    "selected_words": [],
    "student_alias": "",
    "education_field": EDUCATION_FIELDS[0],
    "education_name": "",
    "short_reflection": ""
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ==========================================
# 9. 상단 제목
# ==========================================

st.markdown(
    '<div class="main-title">✍️ 나의 배움 기록</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="sub-title">'
    '교육을 통해 배우고 느낀 점을 나만의 소감문으로 만들어 보세요.'
    '</div>',
    unsafe_allow_html=True
)

st.markdown("---")

# ==========================================
# 10. 학생 별명 입력
# ==========================================

st.markdown("### 👤 나의 기록")

st.caption(
    "이전 소감문을 다시 확인할 수 있도록 사용할 별명을 입력해 주세요. "
    "실명이나 민감한 개인정보는 입력하지 않는 것을 권장합니다."
)

student_alias = st.text_input(
    "사용할 별명",
    key="student_alias",
    placeholder="예: 배움이, 학생01"
)

st.markdown("---")

# ==========================================
# 11. 탭 구성
# ==========================================

tab1, tab2 = st.tabs([
    "✍️ 소감문 작성",
    "📚 이전 작성 기록"
])

# ==========================================
# 12. 소감문 작성 화면
# ==========================================

with tab1:

    st.markdown("## ① 어떤 교육을 받았나요?")

    col1, col2 = st.columns(2)

    with col1:
        education_field = st.selectbox(
            "교육 분야 선택",
            EDUCATION_FIELDS,
            key="education_field"
        )

    with col2:
        education_name = st.text_input(
            "구체적인 교육명 입력",
            key="education_name",
            placeholder="예: 인공지능과 미래 사회 교육"
        )

    st.markdown("---")

    st.markdown("## ② 교육을 통해 느낀 점을 선택해 주세요.")

    st.write(
        "아래 45개 단어 중에서 소감문에 포함하고 싶은 단어를 "
        "**최소 10개, 최대 15개** 선택해 주세요."
    )

    selected_count = sum(
        1 for word in ALL_WORDS
        if st.session_state.get("word_" + word, False)
    )

    st.markdown(
        f'<div class="word-count">'
        f'현재 선택한 단어: {selected_count}개 / 15개'
        f'</div>',
        unsafe_allow_html=True
    )

    for group_name, words in WORD_GROUPS.items():

        st.markdown(
            f'<div class="section-title">{group_name}</div>',
            unsafe_allow_html=True
        )

        cols = st.columns(3)

        for index, word in enumerate(words):
            with cols[index % 3]:
                st.checkbox(
                    word,
                    key="word_" + word
                )

    selected_words = [
        word
        for word in ALL_WORDS
        if st.session_state.get("word_" + word, False)
    ]

    st.session_state.selected_words = selected_words

    selected_count = len(selected_words)

    if selected_count < 10:
        st.warning(
            f"단어를 {10 - selected_count}개 더 선택해 주세요."
        )

    elif selected_count > 15:
        st.error(
            f"15개까지만 선택할 수 있어요. "
            f"{selected_count - 15}개를 해제해 주세요."
        )

    else:
        st.success(
            f"좋아요! {selected_count}개의 단어를 선택했어요."
        )

    st.markdown("---")

    # 선택 사항 소감 입력

    st.markdown("## ③ 간단한 소감을 입력해 주세요.")

    st.caption(
        "선택사항입니다. 기억에 남는 내용이나 새롭게 알게 된 점을 "
        "자유롭게 작성해 주세요."
    )

    short_reflection = st.text_area(
        "나의 간단한 소감",
        key="short_reflection",
        placeholder=(
            "예: 평소 잘 몰랐던 인공지능의 활용 방법을 알게 되었고, "
            "앞으로도 새로운 기술에 관심을 가져야겠다고 생각했다."
        ),
        height=130
    )

    st.markdown("---")

    st.markdown("## ④ 소감문 만들기")

    st.info(
        "선택한 단어와 입력한 내용을 바탕으로 "
        "AI가 약 500자 분량의 소감문을 작성합니다."
    )

    can_generate = (
        10 <= selected_count <= 15
        and bool(education_name.strip())
        and bool(student_alias.strip())
    )

    if not student_alias.strip():
        st.warning("기록을 저장하려면 별명을 입력해 주세요.")

    if not education_name.strip():
        st.warning("교육명을 입력해 주세요.")

    if st.button(
        "✨ AI 소감문 작성하기",
        type="primary",
        use_container_width=True,
        disabled=not can_generate
    ):
        create_new_essay()

# ==========================================
# 13. 작성 결과 및 수정
# ==========================================

st.markdown("---")

if st.session_state.essay_text:

    st.markdown("## 🎉 나의 소감문 완성!")

    if st.session_state.save_message:
        st.success(st.session_state.save_message)

    st.caption(
        "아래 입력창에서 소감문을 자유롭게 수정할 수 있어요."
    )

    edited_essay = st.text_area(
        "소감문 수정하기",
        key="essay_text",
        height=300
    )

    col1, col2 = st.columns(2)

    with col1:
        if st.button(
            "🔄 다시 작성하기",
            use_container_width=True
        ):
            create_new_essay()
            st.rerun()

    with col2:
        if st.button(
            "💾 수정 내용 저장하기",
            use_container_width=True
        ):

            if not edited_essay.strip():
                st.warning("소감문을 입력해 주세요.")

            elif not st.session_state.current_record_id:
                st.warning("저장할 기록이 없습니다.")

            else:
                try:
                    update_record(
                        st.session_state.current_record_id,
                        st.session_state.student_alias,
                        edited_essay
                    )
                    st.success("수정한 소감문이 저장되었습니다.")

                except Exception as e:
                    st.error(f"수정 저장 오류: {e}")

    # 복사하기

    st.markdown("### 📋 소감문 복사하기")

    safe_essay = html.escape(edited_essay)

    copy_html = f"""
    <div style="
        background:#f1f5f9;
        padding:14px;
        border-radius:12px;
        font-family:sans-serif;
    ">
        <button id="copyBtn" style="
            background:#4269a8;
            color:white;
            border:0;
            padding:10px 20px;
            border-radius:8px;
            cursor:pointer;
            font-size:14px;
        ">📋 소감문 복사하기</button>

        <span id="copyStatus"
        style="margin-left:10px;color:#4269a8;font-size:13px;">
        </span>

        <textarea id="copyText" style="
            position:absolute;
            left:-9999px;
        ">{safe_essay}</textarea>
    </div>

    <script>
    document.getElementById("copyBtn").addEventListener("click", async function() {
        const text = document.getElementById("copyText").value;
        const status = document.getElementById("copyStatus");

        try {
            await navigator.clipboard.writeText(text);
            status.innerText = "복사 완료!";
        } catch (e) {
            const textarea = document.getElementById("copyText");
            textarea.style.position = "static";
            textarea.select();
            document.execCommand("copy");
            textarea.style.position = "absolute";
            textarea.style.left = "-9999px";
            status.innerText = "복사 기능을 실행했습니다.";
        }
    });
    </script>
    """

    components.html(
        copy_html,
        height=65
    )

    # TXT 다운로드

    st.download_button(
        label="📥 TXT 파일 다운로드",
        data=edited_essay,
        file_name="나의_교육_소감문.txt",
        mime="text/plain",
        use_container_width=True
    )

# ==========================================
# 14. 이전 작성 기록
# ==========================================

with tab2:

    st.markdown("## 📚 이전 소감문 작성 기록")

    st.write(
        "별명을 입력하고 기록 불러오기 버튼을 누르면 "
        "저장된 소감문을 확인할 수 있어요."
    )

    if st.button(
        "🔍 이전 기록 불러오기",
        use_container_width=True
    ):

        if not student_alias.strip():
            st.warning("먼저 별명을 입력해 주세요.")

        else:
            try:
                records = get_records(student_alias)

                st.session_state.history_records = records

                if not records:
                    st.info("아직 저장된 소감문이 없습니다.")

            except Exception as e:
                st.error(
                    "기록을 불러오지 못했습니다. "
                    "Supabase 설정을 확인해 주세요."
                )
                st.error(str(e))

    records = st.session_state.get(
        "history_records", []
    )

    if records:

        st.success(
            f"총 {len(records)}개의 기록을 찾았습니다."
        )

        for index, record in enumerate(records):

            created = record.get("created_at", "")
            title = record.get("education_name", "교육 소감문")

            if created:
                try:
                    date_text = datetime.fromisoformat(
                        created.replace("Z", "+00:00")
                    ).strftime("%Y-%m-%d %H:%M")
                except Exception:
                    date_text = created
            else:
                date_text = "날짜 정보 없음"

            with st.expander(
                f"📄 {title} | {date_text}"
            ):

                st.write(
                    "**교육 분야:**",
                    record.get("education_field", "")
                )

                st.write(
                    "**선택한 단어:**",
                    ", ".join(record.get("selected_words") or [])
                )

                st.text_area(
                    "저장된 소감문",
                    value=record.get("essay", ""),
                    height=180,
                    key=f"history_{record['id']}"
                )

                if st.button(
                    "이 소감문을 불러와 수정하기",
                    key=f"load_{record['id']}",
                    use_container_width=True
                ):

                    st.session_state.essay_text = record.get(
                        "essay", ""
                    )

                    st.session_state.current_record_id = record["id"]

                    st.success(
                        "소감문을 불러왔습니다. "
                        "작성 화면 아래의 수정창에서 편집할 수 있어요."
                    )

    else:
        st.info(
            "별명을 입력하고 '이전 기록 불러오기'를 눌러 주세요."
        )

# ==========================================
# 15. 하단 안내
# ==========================================

st.markdown("---")

st.markdown(
    """
    <div style="
        text-align:center;
        color:#8792a2;
        padding:20px;
        font-size:13px;
    ">
        ✍️ 나의 배움 기록<br>
        오늘의 배움이 내일의 성장이 됩니다.
    </div>
    """,
    unsafe_allow_html=True
)
