import os
import requests
import urllib3
import streamlit as st
import extra_streamlit_components as stx
from urllib3.util.retry import Retry
from requests.adapters import HTTPAdapter
from dotenv import load_dotenv

# ==========================================
# 0. 시스템 초기화 및 네트워크 설정
# ==========================================
st.set_page_config(page_title="현장 메모 공문서 스타일 변환기", page_icon="📑", layout="wide")
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
load_dotenv()

FACTCHAT_BASE_URL = os.getenv("FACTCHAT_BASE_URL")

# CSS 디자인 주입
st.markdown("""
<style>
    .memo-input { background-color: #fff9db; border: 1px solid #f1c40f; padding: 15px; border-radius: 8px; }
    .doc-output { background-color: #ffffff; border: 1px solid #dee2e6; padding: 30px; border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); min-height: 400px; }
    .doc-title { text-align: center; font-size: 22px; font-weight: bold; margin-bottom: 25px; color: #2c3e50; }
    .doc-section { margin-bottom: 15px; }
    .doc-h { font-size: 16px; font-weight: bold; color: #1a73e8; margin-bottom: 8px; }
    .doc-p { font-size: 15px; line-height: 1.6; color: #333; margin-left: 10px; }
</style>
""", unsafe_allow_html=True)

# 통신 세션 및 쿠키 매니저 최적화
@st.cache_resource
def get_network_session():
    session = requests.Session()
    retry = Retry(total=3, backoff_factor=0.5, status_forcelist=[429, 500, 502, 503, 504])
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session

session = get_network_session()
cookie_manager = stx.CookieManager(key="factchat_cookie_manager_m2")

# ==========================================
# 1. 사내 LLM 공문서 포맷팅 모듈
# ==========================================
def convert_memo_to_official_doc(memo_text, api_key):
    """현장 메모를 공문서 규격으로 변환하는 LLM 파이프라인"""
    if not api_key:
        return "⚠️ 좌측 사이드바에서 FACTCHAT API KEY를 입력해야 한다."
    if not FACTCHAT_BASE_URL:
        return "⚠️ FACTCHAT_BASE_URL 환경변수가 누락되었다."
        
    system_prompt = """
    당신은 용인시청 기획조정실의 20년 경력 수석 검토관이다.
    제공된 두서없는 메모를 바탕으로, 즉시 결재를 올릴 수 있는 '표준 공문서(내부 기안)' 형태로 변환하라.
    말투는 극도로 전문적이고 건조한 '다/임/함' 형태의 개조식을 사용하라. 없는 내용을 지어내지 말고, 메모의 팩트만 정제하라.
    
    [문서 필수 출력 구조 (마크다운)]
    <div class="doc-title">문서 제목 (사업명 또는 목적 명시)</div>
    <div class="doc-section"><div class="doc-h">1. 추진 배경 및 목적</div><div class="doc-p">- 내용...</div></div>
    <div class="doc-section"><div class="doc-h">2. 현황 및 문제점</div><div class="doc-p">- 내용...</div></div>
    <div class="doc-section"><div class="doc-h">3. 개선 방안 및 조치 사항</div><div class="doc-p">- 내용...</div></div>
    <div class="doc-section"><div class="doc-h">4. 향후 계획 및 행정 사항</div><div class="doc-p">- 내용...</div></div>
    """
    
    user_prompt = f"[현장 메모 원본]\n{memo_text}"
    
    payload = {
        "model": "gpt-5.4",
        "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
        "temperature": 0.1 # 공문서 특성상 할루시네이션(환각) 억제를 위해 온도 최소화
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    
    try:
        res = session.post(f"{FACTCHAT_BASE_URL}/chat/completions", headers=headers, json=payload, verify=False, timeout=30)
        res.raise_for_status()
        return res.json()['choices'][0]['message']['content'].strip()
    except Exception as e:
        return f"❌ 문서 변환 중 통신 오류 발생: {e}"

# ==========================================
# 2. 화면 UI 렌더링
# ==========================================

# --- [사이드바: 인증 및 제어반] ---
with st.sidebar:
    st.header("🔑 사내 LLM 인증")
    saved_api_key = cookie_manager.get(cookie="factchat_api_key")
    initial_key_value = saved_api_key if saved_api_key else ""
    user_api_key = st.text_input("FACTCHAT API KEY 입력", value=initial_key_value, type="password", placeholder="본인의 사내 API 키 입력")
    
    if user_api_key and user_api_key != saved_api_key:
        cookie_manager.set("factchat_api_key", user_api_key, max_age=31536000)
    elif not user_api_key and saved_api_key:
        cookie_manager.delete("factchat_api_key")
        
    if not user_api_key:
        st.caption("⚠️ 문서 변환 기능을 사용하려면 키를 입력해야 한다.")
    else:
        st.caption("✅ 디바이스에 API 키 연동 완료")
        
    st.divider()
    st.info("💡 **사용 팁:**\n현장 점검 시 스마트폰의 음성 인식(받아쓰기) 기능으로 기록한 텍스트를 그대로 붙여넣으면 효율적이다.")

# --- [메인 화면] ---
st.title("📑 현장 메모 원클릭 공문서 변환기")
st.markdown("정리되지 않은 현장 기록을 용인시청 표준 기안(보고서) 양식으로 즉각 변환한다.")

# 레이아웃 1:1 분할 (입력부 / 출력부)
col_input, col_output = st.columns(2)

with col_input:
    st.subheader("✏️ Raw Data 입력")
    memo_text = st.text_area("현장 메모 (두서없이 작성 가능)", height=350, placeholder="여기에 현장 메모나 음성 텍스트를 붙여넣어라.\n\n(예: 오늘 남사읍 도로 공사현장 갔는데 비와서 흙 다 무너짐. 배수로 확보 안됨. 다음주까지 조치하라고 시공사에 말해야겠음. 예산은 재난기금 써야할듯.)")
    
    generate_btn = st.button("🚀 표준 공문서 양식으로 변환", type="primary", use_container_width=True)

with col_output:
    st.subheader("📄 공식 기안(보고서) 산출물")
    
    # 세션 상태에 결과물 저장하여 새로고침 시 증발 방지
    if 'generated_doc' not in st.session_state:
        st.session_state.generated_doc = ""
        
    if generate_btn:
        if not user_api_key:
            st.error("⚠️ 좌측 메뉴에서 FACTCHAT API KEY를 입력하라.")
        elif not memo_text.strip():
            st.warning("변환할 현장 메모를 입력하라.")
        else:
            with st.spinner("전문적인 행정 용어로 정제 및 포맷팅 중이다..."):
                st.session_state.generated_doc = convert_memo_to_official_doc(memo_text, user_api_key)
                
    if st.session_state.generated_doc:
        # 산출물 렌더링 컨테이너
        st.markdown(f'<div class="doc-output">{st.session_state.generated_doc}</div>', unsafe_allow_html=True)
        
        # 텍스트 파일로 다운로드 기능 제공
        # HTML 태그를 정규식으로 제거하여 순수 텍스트(TXT) 형태로 다운로드
        import re
        clean_text = re.sub('<[^<]+>', '', st.session_state.generated_doc)
        st.download_button(
            label="💾 산출물 텍스트 파일(TXT)로 다운로드",
            data=clean_text,
            file_name="공문서_초안.txt",
            mime="text/plain",
            use_container_width=True
        )
    else:
        st.markdown('<div class="doc-output" style="display:flex; align-items:center; justify-content:center; color:#adb5bd;">좌측에 메모를 입력하고 변환 버튼을 클릭하라.</div>', unsafe_allow_html=True)