
import streamlit as st
import requests
import math
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import unquote

# ==========================================
# 1. 기본 설정
# ==========================================

st.set_page_config(
    page_title="우리 동네 날씨",
    page_icon="🌤️",
    layout="wide"
)

KST = ZoneInfo("Asia/Seoul")

KMA_URL = (
    "https://apis.data.go.kr/1360000/"
    "VilageFcstInfoService_2.0"
)

AIR_URL = "https://apis.data.go.kr/B552584"

REGION_URL = (
    "https://raw.githubusercontent.com/"
    "swuhalee/korea-regions-with-coords/"
    "main/korea-regions-with-coords.json"
)

st.markdown("""
<style>
.stApp {
    background-color: #F3F8FC;
}

.main-title {
    text-align: center;
    color: #244C70;
    font-size: 34px;
    font-weight: 800;
    margin-bottom: 5px;
}

.sub-title {
    text-align: center;
    color: #71869A;
    margin-bottom: 25px;
}

.weather-main {
    background: linear-gradient(135deg, #B8E1FF, #E5F4FF);
    border-radius: 22px;
    padding: 28px;
    text-align: center;
    color: #17466B;
    margin: 15px 0;
}

.big-temp {
    font-size: 65px;
    font-weight: 800;
}

.weather-card {
    background: white;
    border: 1px solid #DFEAF3;
    border-radius: 17px;
    padding: 18px;
    margin-bottom: 12px;
}

.weather-card h3 {
    color: #244C70;
}

.small-label {
    color: #71869A;
    font-size: 14px;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# 2. API 키
# ==========================================

try:
    KMA_KEY = unquote(str(st.secrets["kam_api"]).strip())

    if not KMA_KEY:
        raise ValueError("API 키가 비어 있습니다.")

except Exception:
    st.error(
        "기상청 API 키를 찾을 수 없습니다. "
        "Streamlit Secrets에 kam_api를 확인해 주세요."
    )
    st.stop()


# 에어코리아 키가 별도로 있으면 사용
# 없으면 kam_api로 우선 요청
try:
    AIR_KEY = unquote(
        str(st.secrets.get("air_api", KMA_KEY)).strip()
    )
except Exception:
    AIR_KEY = KMA_KEY


# ==========================================
# 3. 전국 행정구역 데이터
# ==========================================

@st.cache_data(ttl=86400)
def load_regions():

    response = requests.get(
        REGION_URL,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    return data["sido"]


def get_children(region):

    return region.get("children", [])


@st.cache_data(ttl=86400)
def get_region_data():

    return load_regions()


# ==========================================
# 4. 위도, 경도 -> 기상청 격자 좌표
# ==========================================

def latlon_to_grid(lat, lon):

    RE = 6371.00877
    GRID = 5.0

    SLAT1 = 30.0
    SLAT2 = 60.0

    OLON = 126.0
    OLAT = 38.0

    XO = 43
    YO = 136

    DEGRAD = math.pi / 180.0

    re = RE / GRID

    slat1 = SLAT1 * DEGRAD
    slat2 = SLAT2 * DEGRAD

    olon = OLON * DEGRAD
    olat = OLAT * DEGRAD

    sn = math.tan(math.pi * 0.25 + slat2 * 0.5) / (
        math.tan(math.pi * 0.25 + slat1 * 0.5)
    )

    sn = math.log(math.cos(slat1) / math.cos(slat2)) / math.log(sn)

    sf = math.tan(math.pi * 0.25 + slat1 * 0.5)

    sf = (
        sf ** sn
        * math.cos(slat1)
        / sn
    )

    ro = math.tan(math.pi * 0.25 + olat * 0.5)

    ro = re * sf / (ro ** sn)

    ra = math.tan(
        math.pi * 0.25 + lat * DEGRAD * 0.5
    )

    ra = re * sf / (ra ** sn)

    theta = lon * DEGRAD - olon

    if theta > math.pi:
        theta -= 2.0 * math.pi

    if theta < -math.pi:
        theta += 2.0 * math.pi

    theta *= sn

    nx = int(ra * math.sin(theta) + XO + 0.5)

    ny = int(ro - ra * math.cos(theta) + YO + 0.5)

    return nx, ny


# ==========================================
# 5. API 응답 처리
# ==========================================

def extract_items(data):

    try:

        response = data["response"]

        header = response.get("header", {})

        if header.get("resultCode") != "00":
            raise ValueError(
                header.get("resultMsg", "API 응답 오류")
            )

        items = (
            response
            .get("body", {})
            .get("items", {})
            .get("item", [])
        )

        if isinstance(items, dict):
            items = [items]

        return items or []

    except (KeyError, TypeError):
        raise ValueError(
            "API 응답 형식을 확인할 수 없습니다."
        )


def call_kma(endpoint, params):

    params["serviceKey"] = KMA_KEY
    params["dataType"] = "JSON"

    url = KMA_URL + "/" + endpoint

    response = requests.get(
        url,
        params=params,
        timeout=25
    )

    response.raise_for_status()

    data = response.json()

    return extract_items(data)


# ==========================================
# 6. 기상청 단기예보 발표시간
# ==========================================

def forecast_base_candidates(now):

    cutoff = now - timedelta(minutes=45)

    candidates = []

    for day_offset in range(2):

        day = cutoff.date() - timedelta(days=day_offset)

        for hour in [23, 20, 17, 14, 11, 8, 5, 2]:

            candidate = datetime(
                day.year,
                day.month,
                day.day,
                hour,
                0,
                tzinfo=KST
            )

            if candidate <= cutoff:
                candidates.append(candidate)

    return candidates[:6]


# ==========================================
# 7. 3일 예보 가져오기
# ==========================================

@st.cache_data(ttl=1800)
def get_forecast(nx, ny, date_string):

    now = datetime.now(KST)

    candidates = forecast_base_candidates(now)

    last_error = None

    for base in candidates:

        try:

            items = call_kma(
                "getVilageFcst",
                {
                    "pageNo": 1,
                    "numOfRows": 1000,
                    "base_date": base.strftime("%Y%m%d"),
                    "base_time": base.strftime("%H%M"),
                    "nx": nx,
                    "ny": ny
                }
            )

            if items:
                return items

        except Exception as e:
            last_error = e

    raise RuntimeError(
        "기상청 예보를 가져오지 못했습니다: "
        + str(last_error)
    )


# ==========================================
# 8. 현재 실황 가져오기
# ==========================================

@st.cache_data(ttl=300)
def get_nowcast(nx, ny):

    now = datetime.now(KST)

    # 최근 발표된 10분 단위 자료부터 시도
    ref = now - timedelta(minutes=10)

    minute = (ref.minute // 10) * 10

    ref = ref.replace(
        minute=minute,
        second=0,
        microsecond=0
    )

    for i in range(5):

        base = ref - timedelta(minutes=i * 10)

        try:

            items = call_kma(
                "getUltraSrtNcst",
                {
                    "pageNo": 1,
                    "numOfRows": 1000,
                    "base_date": base.strftime("%Y%m%d"),
                    "base_time": base.strftime("%H%M"),
                    "nx": nx,
                    "ny": ny
                }
            )

            if items:
                return {
                    item["category"]: item["obsrValue"]
                    for item in items
                }

        except Exception:
            continue

    return {}


# ==========================================
# 9. 예보 데이터 정리
# ==========================================

def organize_forecast(items):

    result = {}

    for item in items:

        date = item["fcstDate"]
        time = item["fcstTime"]
        category = item["category"]
        value = item["fcstValue"]

        key = (date, time)

        if key not in result:
            result[key] = {}

        result[key][category] = value

    return result


def find_value(data, date, target_time, category):

    candidates = []

    for (d, t), values in data.items():

        if d != date:
            continue

        if category not in values:
            continue

        hour = int(t[:2])
        minute = int(t[2:])

        target_hour = int(target_time[:2])
        target_minute = int(target_time[2:])

        distance = abs(
            (hour * 60 + minute)
            - (target_hour * 60 + target_minute)
        )

        candidates.append(
            (distance, values[category])
        )

    if not candidates:
        return None

    candidates.sort(key=lambda x: x[0])

    if candidates[0][0] > 180:
        return None

    return candidates[0][1]


# ==========================================
# 10. 날씨 상태
# ==========================================

def weather_description(pty, sky):

    try:
        pty = int(float(pty))
    except (TypeError, ValueError):
        pty = 0

    try:
        sky = int(float(sky))
    except (TypeError, ValueError):
        sky = 1

    if pty == 1:
        return "🌧️ 비"

    if pty == 2:
        return "🌨️ 비/눈"

    if pty == 3:
        return "❄️ 눈"

    if pty == 4:
        return "🌦️ 소나기"

    if sky == 1:
        return "☀️ 맑음"

    if sky == 3:
        return "⛅ 구름 많음"

    if sky == 4:
        return "☁️ 흐림"

    return "🌤️ 날씨 정보"


# ==========================================
# 11. 체감온도 계산
# ==========================================

def calculate_feels_like(temp, humidity, wind):

    if temp is None or humidity is None:
        return None

    try:

        temp = float(temp)
        humidity = float(humidity)

        wind = float(wind or 0)

        vapor_pressure = (
            humidity / 100
            * 6.105
            * math.exp(
                17.27 * temp / (237.7 + temp)
            )
        )

        apparent = (
            temp
            + 0.33 * vapor_pressure
            - 0.70 * wind
            - 4.00
        )

        return round(apparent, 1)

    except (ValueError, ZeroDivisionError, OverflowError):
        return None


# ==========================================
# 12. 미세먼지 API
# ==========================================

def get_air_json(endpoint, params):

    params["serviceKey"] = AIR_KEY
    params["returnType"] = "json"

    response = requests.get(
        AIR_URL + "/" + endpoint,
        params=params,
        timeout=20
    )

    response.raise_for_status()

    data = response.json()

    return extract_items(data)


@st.cache_data(ttl=1800)
def get_air_quality(sido, sigungu):

    address = sido + " " + sigungu

    stations = get_air_json(
        "MsrstnInfoInqireSvc/getMsrstnList",
        {
            "addr": address,
            "numOfRows": 100,
            "pageNo": 1
        }
    )

    if not stations:
        return None

    station = stations[0].get("stationName")

    if not station:
        return None

    measurements = get_air_json(
        "ArpltnInforInqireSvc/"
        "getMsrstnAcctoRltmMesureDnsty",
        {
            "stationName": station,
            "dataTerm": "DAILY",
            "numOfRows": 1,
            "pageNo": 1,
            "ver": "1.0"
        }
    )

    if not measurements:
        return None

    return {
        "station": station,
        "pm10": measurements[0].get("pm10Value"),
        "pm25": measurements[0].get("pm25Value"),
        "time": measurements[0].get("dataTime")
    }


def dust_grade(value):

    try:
        value = float(value)
    except (TypeError, ValueError):
        return "정보 없음"

    if value < 0:
        return "정보 없음"

    if value <= 30:
        return "좋음"

    if value <= 80:
        return "보통"

    if value <= 150:
        return "나쁨"

    return "매우 나쁨"


# ==========================================
# 13. 화면 제목
# ==========================================

st.markdown(
    '<div class="main-title">🌤️ 우리 동네 날씨</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="sub-title">'
    '기상청 API로 확인하는 실시간 날씨와 3일 예보'
    '</div>',
    unsafe_allow_html=True
)

# ==========================================
# 14. 지역 선택
# ==========================================

try:

    regions = get_region_data()

except Exception as e:

    st.error(
        "전국 지역 정보를 불러오지 못했습니다. "
        "인터넷 연결을 확인해 주세요."
    )

    st.exception(e)
    st.stop()


sido_names = [
    x["name"] for x in regions
]

selected_sido_name = st.selectbox(
    "📍 시·도 선택",
    sido_names
)

selected_sido = next(
    x for x in regions
    if x["name"] == selected_sido_name
)

districts = get_children(selected_sido)

if not districts:
    st.error("선택한 지역의 하위 행정구역이 없습니다.")
    st.stop()

district_names = [
    x["name"] for x in districts
]

selected_district_name = st.selectbox(
    "🏙️ 시·군·구 선택",
    district_names
)

selected_district = next(
    x for x in districts
    if x["name"] == selected_district_name
)

dongs = get_children(selected_district)

# 좌표가 있는 읍·면·동만 표시
dong_options = [
    x for x in dongs
    if x.get("lat") is not None
    and x.get("lng") is not None
    and x.get("kind") in ["dong", "eup", "myeon"]
]

if not dong_options:

    st.error(
        "이 지역의 읍·면·동 좌표를 찾지 못했습니다."
    )
    st.stop()


dong_names = [
    x["name"] for x in dong_options
]

selected_dong_name = st.selectbox(
    "🏡 읍·면·동 선택",
    dong_names
)

selected_dong = next(
    x for x in dong_options
    if x["name"] == selected_dong_name
)

# 좌표
lat = float(selected_dong["lat"])
lon = float(selected_dong["lng"])

nx, ny = latlon_to_grid(lat, lon)

full_address = (
    selected_sido_name
    + " "
    + selected_district_name
    + " "
    + selected_dong_name
)

st.caption(
    f"선택 지역: {full_address} "
    f"· 기상청 격자: {nx}, {ny}"
)


# ==========================================
# 15. 날씨 조회 버튼
# ==========================================

if st.button("🌤️ 날씨 확인하기", type="primary", use_container_width=True):

    st.session_state["weather_location"] = full_address
    st.session_state["weather_coords"] = (nx, ny)
    st.session_state["weather_sido"] = selected_sido_name
    st.session_state["weather_district"] = selected_district_name

if "weather_location" not in st.session_state:

    st.info("지역을 선택한 후 날씨 확인하기를 눌러 주세요.")

    st.stop()


location = st.session_state["weather_location"]

nx, ny = st.session_state["weather_coords"]

sido = st.session_state["weather_sido"]
sigungu = st.session_state["weather_district"]


# ==========================================
# 16. 날씨 데이터 가져오기
# ==========================================

try:

    with st.spinner("기상청에서 날씨 정보를 가져오는 중입니다..."):

        now = datetime.now(KST)

        forecast_items = get_forecast(
            nx,
            ny,
            now.strftime("%Y%m%d")
        )

        forecast_data = organize_forecast(
            forecast_items
        )

        nowcast = get_nowcast(nx, ny)

except Exception as e:

    st.error("날씨 정보를 가져오지 못했습니다.")

    st.exception(e)

    st.stop()


# ==========================================
# 17. 현재 날씨 계산
# ==========================================

today = now.strftime("%Y%m%d")

current_temp = nowcast.get("T1H")
humidity = nowcast.get("REH")
wind = nowcast.get("WSD")
current_pty = nowcast.get("PTY")

# 실황이 없으면 가장 가까운 예보 사용
if current_temp is None:

    current_temp = find_value(
        forecast_data,
        today,
        now.strftime("%H00"),
        "TMP"
    )

if humidity is None:

    humidity = find_value(
        forecast_data,
        today,
        now.strftime("%H00"),
        "REH"
    )

if wind is None:

    wind = find_value(
        forecast_data,
        today,
        now.strftime("%H00"),
        "WSD"
    )

current_sky = find_value(
    forecast_data,
    today,
    now.strftime("%H00"),
    "SKY"
)

if current_pty is None:

    current_pty = find_value(
        forecast_data,
        today,
        now.strftime("%H00"),
        "PTY"
    )

feels_like = calculate_feels_like(
    current_temp,
    humidity,
    wind
)

# 오늘 최고 / 최저
today_temps = []

for (date, time), values in forecast_data.items():

    if date == today and "TMP" in values:

        try:
            today_temps.append(float(values["TMP"]))
        except ValueError:
            pass

high = find_value(
    forecast_data,
    today,
    "1500",
    "TMX"
)

low = find_value(
    forecast_data,
    today,
    "0600",
    "TMN"
)

if high is None and today_temps:
    high = max(today_temps)

if low is None and today_temps:
    low = min(today_temps)


# ==========================================
# 18. 현재 날씨 표시
# ==========================================

description = weather_description(
    current_pty,
    current_sky
)

st.markdown(
    f"""
    <div class="weather-main">
        <div style="font-size:20px;font-weight:600;">
            📍 {location}
        </div>
        <div style="font-size:20px;margin-top:15px;">
            {description}
        </div>
        <div class="big-temp">
            {current_temp if current_temp is not None else '--'}℃
        </div>
        <div style="font-size:16px;">
            현재 기온
        </div>
    </div>
    """,
    unsafe_allow_html=True
)


# ==========================================
# 19. 오늘의 상세 정보
# ==========================================

st.subheader("🌡️ 오늘의 상세 날씨")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "최고 기온",
    f"{high}℃" if high is not None else "정보 없음"
)

c2.metric(
    "최저 기온",
    f"{low}℃" if low is not None else "정보 없음"
)

c3.metric(
    "체감온도",
    f"{feels_like}℃" if feels_like is not None else "정보 없음"
)

c4.metric(
    "습도",
    f"{humidity}%" if humidity is not None else "정보 없음"
)

st.caption(
    "체감온도는 기온·습도·풍속을 이용한 근사 계산값입니다. "
    "기상청 공식 체감온도와 다를 수 있습니다."
)


# ==========================================
# 20. 3일 예보
# ==========================================

st.divider()

st.subheader("📅 앞으로 3일간의 날씨 예보")

st.caption(
    "아침 06시 · 정오 12시 · 저녁 18시 기준"
)

forecast_dates = [
    now.date() + timedelta(days=i)
    for i in range(3)
]

time_slots = [
    ("🌅 아침", "0600"),
    ("☀️ 정오", "1200"),
    ("🌙 저녁", "1800")
]

cols = st.columns(3)

for i, day in enumerate(forecast_dates):

    date_string = day.strftime("%Y%m%d")

    day_label = day.strftime("%m월 %d일")

    with cols[i]:

        st.markdown(
            f"""
            <div class="weather-card">
                <h3 style="text-align:center;">
                    {day_label}
                </h3>
                <p style="text-align:center;color:#71869A;">
                    {['오늘', '내일', '모레'][i]}
                </p>
            </div>
            """,
            unsafe_allow_html=True
        )

        # 일별 최고 최저
        daily_temps = []

        for (d, t), values in forecast_data.items():

            if d == date_string and "TMP" in values:

                try:
                    daily_temps.append(
                        float(values["TMP"])
                    )
                except ValueError:
                    pass

        daily_high = find_value(
            forecast_data,
            date_string,
            "1500",
            "TMX"
        )

        daily_low = find_value(
            forecast_data,
            date_string,
            "0600",
            "TMN"
        )

        if daily_high is None and daily_temps:
            daily_high = max(daily_temps)

        if daily_low is None and daily_temps:
            daily_low = min(daily_temps)

        st.markdown(
            f"**🔺 최고 {daily_high if daily_high is not None else '--'}℃**"
            f"　**🔻 최저 {daily_low if daily_low is not None else '--'}℃**"
        )

        for label, target_time in time_slots:

            hour = int(target_time[:2])

            target_datetime = datetime(
                day.year,
                day.month,
                day.day,
                hour,
                tzinfo=KST
            )

            st.markdown(
                '<div class="weather-card">',
                unsafe_allow_html=True
            )

            st.markdown(f"**{label}**")

            if target_datetime < now:

                st.caption("이미 지난 시간")

            else:

                temp = find_value(
                    forecast_data,
                    date_string,
                    target_time,
                    "TMP"
                )

                sky = find_value(
                    forecast_data,
                    date_string,
                    target_time,
                    "SKY"
                )

                pty = find_value(
                    forecast_data,
                    date_string,
                    target_time,
                    "PTY"
                )

                pop = find_value(
                    forecast_data,
                    date_string,
                    target_time,
                    "POP"
                )

                status = weather_description(
                    pty,
                    sky
                )

                st.markdown(
                    f"### {temp if temp is not None else '--'}℃"
                )

                st.write(status)

                st.caption(
                    f"🌧️ 강수확률: "
                    f"{pop if pop is not None else '--'}%"
                )

            st.markdown(
                '</div>',
                unsafe_allow_html=True
            )


# ==========================================
# 21. 미세먼지
# ==========================================

st.divider()

st.subheader("🍃 우리 동네 미세먼지")

try:

    with st.spinner("에어코리아 대기질 정보를 확인하는 중입니다..."):

        air = get_air_quality(
            sido,
            sigungu
        )

    if air is None:

        st.warning(
            "해당 지역의 미세먼지 측정소를 찾지 못했습니다."
        )

    else:

        a, b = st.columns(2)

        pm10 = air.get("pm10")
        pm25 = air.get("pm25")

        with a:

            st.metric(
                "미세먼지 PM10",
                f"{pm10} ㎍/㎥" if pm10 not in [None, "-", ""] else "정보 없음"
            )

            st.write(
                "상태: " + dust_grade(pm10)
            )

        with b:

            st.metric(
                "초미세먼지 PM2.5",
                f"{pm25} ㎍/㎥" if pm25 not in [None, "-", ""] else "정보 없음"
            )

            st.write(
                "상태: " + dust_grade(pm25)
            )

        st.caption(
            f"측정소: {air['station']} · "
            f"측정 시각: {air.get('time', '정보 없음')}"
        )

except Exception:

    st.warning(
        "미세먼지 정보를 가져오지 못했습니다. "
        "에어코리아 API 활용 신청 여부와 인증키를 확인해 주세요."
    )


# ==========================================
# 22. 출처
# ==========================================

st.divider()

st.caption(
    "날씨 데이터: 기상청 단기예보 조회서비스"
)

st.caption(
    "대기질 데이터: 한국환경공단 에어코리아"
)

st.caption(
    "지역 좌표 데이터: korea-regions-with-coords "
    "(법정동 중심 좌표)"
)

st.caption(
    f"마지막 화면 조회: {now.strftime('%Y-%m-%d %H:%M')} "
    "(대한민국 표준시)"
)
