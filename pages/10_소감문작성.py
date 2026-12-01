
import streamlit as st
from openai import OpenAI
from supabase import create_client
from datetime import datetime
import uuid

# ==========================================
# 1. 기본 설정
# ==========================================

st.set_page_config(
    page_title="나의 배움 기록",
    page_icon="✍️",
    layout="wide"
)

# ==========================================
# 2. 디자인
# ==========================================

st.markdown("""
<style>
.stApp {
    background: linear-gradient(135deg, #ffffff, #f4f7fb);
}

.main .block-container {
    max-width: 1050px;
    padding-top: 2rem;
    padding-bottom: 4rem;
}

.main-title {
    text-align: center;
    font-size: 38px;
    font-weight: 800;
    color: #29374c;
    margin-bottom: 8px;
}

.sub-title {
    text-align: center;
    color: #778397;
    font-size: 16px;
    margin-bottom: 30px;
}

.section-title {
    font-size: 21px;
    font-weight: 700;
    color: #29374c;
    margin-top: 15px;
    margin-bottom: 12px;
}

.word-count {
    background: #edf3ff;
    color: #4269a8;
    border-radius: 10px;
    padding: 13px;
    text-align: center;
    font-weight: 700;
    margin: 15px 0;
}

div.stButton > button {
    border-radius: 10px;
    font-weight: 600;
    min-height: 42px;
}

div[data-testid="stCheckbox"] {
    padding: 4px 0;
}

.result-box {
    background: white;
    border: 1px solid #e3eaf2;
    border-radius: 15px;
    padding: 20px;
}

footer {
    visibility: hidden;
}
</style>
""", unsafe_allow_html=True)


# ==========================================
# 3. 45개 단어
# ==========================================

WORD_GROUPS = {
    "💗 감정과 느낌": [
        "뿌듯함", "감동", "벅참", "설렘", "아쉬움",
        "경이로움", "감사함", "긴장감", "후련함",
        "안도감", "놀라움", "유쾌함"
    ],

    "💡 배움과 깨달음": [
        "깨달음", "통찰", "시야", "안목", "영감",
        "배움", "이해", "관점", "지식", "지혜",
        "터득", "발견"
    ],

    "🌱 성찰과 변화": [
        "성찰", "돌아봄", "성장", "발전", "변화",
        "극복", "도전", "인내", "협력", "소통",
        "공감"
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


# ==========================================
# 6. 기록 저장
# ==========================================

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


# ==========================================
# 7. 기록 불러오기
# ==========================================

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


# ==========================================
# 8. 기록 수정
# ==========================================

def update_record(record_id, student_alias, essay):

    db = get_supabase()

    response = (
        db.table("reflections")
        .update({"essay": essay})
        .eq("id", record_id)
        .eq("student_alias", student_alias)
        .execute()
    )

    return response


# ==========================================
# 9. GPT 소감문 생성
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

    if not short_reflection.strip():
        reflection_text = "학생이 별도의 간단한 소감을 입력하지 않았습니다."
    else:
        reflection_text = short_reflection

    prompt = f"""
너는 학생의 교육 활동 소감문 작성을 돕는 글쓰기 도우미야.

다음 내용을 바탕으로 자연스러운 한국어 소감문을 작성해 줘.

[교육 분야]
{education_field}

[교육명]
{education_name}

[학생이 선택한 단어]
{words}

[학생의 간단한 소감]
{reflection_text}

작성 조건:

1. 공백 포함 약 500자 분량으로 작성해 줘.
2. 선택한 단어 중 교육 내용과 문맥에 어울리는 단어만 사용해 줘.
3. 단어를 억지로 나열하지 마.
4. 선택한 단어는 일반 글씨로 작성해 줘.
5. 교육을 통해 알게 된 점과 느낀 점을 자연스럽게 표현해 줘.
6. 자기 생각을 돌아보는 내용도 포함해 줘.
7. 앞으로의 다짐과 실천 계획으로 마무리해 줘.
8. 학생이 제공하지 않은 구체적인 경험을 지어내지 마.
9. 지나치게 어려운 표현은 사용하지 마.
10. 제목 없이 소감문 본문만 출력해 줘.
11. 학생다운 진솔하고 자연스러운 문체를 사용해 줘.

소감문 본문만 작성해 줘.
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": "너는 친절한 학생 소감문 작성 도우미야."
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
# 10. 소감문 작성 함수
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
                "소감문이 작성되고 Supabase에 저장되었습니다."
            )

    except Exception as e:

        st.session_state.save_message = ""

        st.error(
            "소감문 작성 또는 저장 중 오류가 발생했습니다."
        )

        st.error(str(e))


# ==========================================
# 11. 기록 불러오기 함수
# ==========================================

def load_history_record(record):

    st.session_state.essay_text = record.get("essay", "")

    st.session_state.current_record_id = record["id"]


def refresh_history():

    try:

        records = get_records(
            st.session_state.student_alias
        )

        st.session_state.history_records = records

    except Exception as e:

        st.session_state.history_records = []

        st.error("이전 기록을 불러오지 못했습니다.")
        st.error(str(e))


# ==========================================
# 12. 세션 상태 초기화
# ==========================================

DEFAULTS = {
    "essay_text": "",
    "current_record_id": None,
    "save_message": "",
    "selected_words": [],
    "student_alias": "",
    "education_field": EDUCATION_FIELDS[0],
    "education_name": "",
    "short_reflection": "",
    "history_records": []
}

for key, value in DEFAULTS.items():

    if key not in st.session_state:

        st.session_state[key] = value


# ==========================================
# 13. 상단 제목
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
# 14. 학생 별명
# ==========================================

st.markdown("### 👤 나의 기록")

st.caption(
    "이전 소감문을 구분하기 위한 별명을 입력해 주세요. "
    "실명이나 개인정보는 입력하지 않는 것을 권장합니다."
)

st.text_input(
    "사용할 별명",
    key="student_alias",
    placeholder="예: 배움이, 학생01"
)

st.markdown("---")


# ==========================================
# 15. 탭 구성
# ==========================================

tab1, tab2 = st.tabs([
    "✍️ 소감문 작성",
    "📚 이전 작성 기록"
])


# ==========================================
# 16. 소감문 작성 화면
# ==========================================

with tab1:

    st.markdown("## ① 어떤 교육을 받았나요?")

    col1, col2 = st.columns(2)

    with col1:

        st.selectbox(
            "교육 분야 선택",
            EDUCATION_FIELDS,
            key="education_field"
        )

    with col2:

        st.text_input(
            "구체적인 교육명 입력",
            key="education_name",
            placeholder="예: 인공지능과 미래 사회 교육"
        )

    st.markdown("---")

    st.markdown("## ② 소감문에 들어갈 단어를 선택해 주세요.")

    st.write(
        "아래 45개 단어 중 최소 10개, 최대 15개를 선택해 주세요."
    )

    selected_count = sum(
        1
        for word in ALL_WORDS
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

    st.markdown("## ③ 간단한 소감을 입력해 주세요.")

    st.caption(
        "선택사항입니다. 기억에 남는 내용이나 새롭게 알게 된 점을 작성해 주세요."
    )

    st.text_area(
        "나의 간단한 소감",
        key="short_reflection",
        placeholder="예: 평소 몰랐던 새로운 사실을 알게 되었고 앞으로도 관심을 가지고 싶다.",
        height=130
    )

    st.markdown("---")

    st.markdown("## ④ 소감문 만들기")

    st.info(
        "GPT가 입력한 내용을 바탕으로 약 500자 소감문을 작성합니다."
    )

    can_generate = (
        10 <= selected_count <= 15
        and bool(st.session_state.education_name.strip())
        and bool(st.session_state.student_alias.strip())
    )

    if not st.session_state.student_alias.strip():

        st.warning("별명을 입력해 주세요.")

    if not st.session_state.education_name.strip():

        st.warning("교육명을 입력해 주세요.")

    st.button(
        "✨ AI 소감문 작성하기",
        type="primary",
        use_container_width=True,
        disabled=not can_generate,
        on_click=create_new_essay
    )


# ==========================================
# 17. 소감문 결과 화면
# ==========================================

if st.session_state.essay_text:

    st.markdown("---")

    st.markdown("## 🎉 나의 소감문 완성!")

    if st.session_state.save_message:

        st.success(st.session_state.save_message)

    st.caption(
        "아래 입력창에서 소감문을 자유롭게 수정할 수 있어요."
    )

    edited_essay = st.text_area(
        "소감문 직접 수정하기",
        key="essay_text",
        height=300
    )

    col1, col2 = st.columns(2)

    with col1:

        st.button(
            "🔄 다시 작성하기",
            use_container_width=True,
            on_click=create_new_essay
        )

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

                    st.success(
                        "수정한 소감문이 저장되었습니다."
                    )

                except Exception as e:

                    st.error("수정 내용을 저장하지 못했습니다.")
                    st.error(str(e))

    st.markdown("### 📋 소감문 복사하기")

    st.caption(
        "아래 소감문을 복사 버튼을 눌러 복사할 수 있어요."
    )

    st.code(
        edited_essay,
        language=None
    )

    st.download_button(
        label="📥 TXT 파일 다운로드",
        data=edited_essay.encode("utf-8-sig"),
        file_name="나의_교육_소감문.txt",
        mime="text/plain",
        use_container_width=True
    )


# ==========================================
# 18. 이전 작성 기록
# ==========================================

with tab2:

    st.markdown("## 📚 이전 소감문 작성 기록")

    st.write(
        "별명을 입력하고 기록 불러오기를 눌러 주세요."
    )

    st.button(
        "🔍 이전 기록 불러오기",
        use_container_width=True,
        on_click=refresh_history,
        disabled=not bool(st.session_state.student_alias.strip())
    )

    records = st.session_state.history_records

    if records:

        st.success(
            f"총 {len(records)}개의 기록을 찾았습니다."
        )

        for index, record in enumerate(records):

            created = record.get("created_at", "")

            if created:

                try:

                    date_text = datetime.fromisoformat(
                        created.replace("Z", "+00:00")
                    ).strftime("%Y-%m-%d %H:%M")

                except Exception:

                    date_text = created

            else:

                date_text = "날짜 정보 없음"

            title = record.get(
                "education_name",
                "교육 소감문"
            )

            with st.expander(
                f"📄 {title} | {date_text}"
            ):

                st.write(
                    "**교육 분야:**",
                    record.get("education_field", "")
                )

                st.write(
                    "**선택한 단어:**",
                    ", ".join(
                        record.get("selected_words") or []
                    )
                )

                st.text_area(
                    "저장된 소감문",
                    value=record.get("essay", ""),
                    height=180,
                    key=f"history_{record['id']}"
                )

                st.button(
                    "이 소감문을 불러와 수정하기",
                    key=f"load_{record['id']}",
                    use_container_width=True,
                    on_click=load_history_record,
                    args=(record,)
                )

    else:

        st.info(
            "저장된 기록이 없거나 아직 불러오지 않았습니다."
        )


# ==========================================
# 19. 하단 안내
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
