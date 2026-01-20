# app.py
import math
import streamlit as st
import pandas as pd

st.set_page_config(page_title="4대보험(근로자) 계산기", layout="centered")

st.title("4대보험 공제액 계산기 (근로자용)")
st.caption("입력 3개 + (선택) 요율 수정 | 산재 제외")

# -----------------------------
# Helpers
# -----------------------------
def floor_to_10won(x: float) -> int:
    """10원 미만 절사"""
    return int(math.floor(x / 10.0) * 10)

def clamp(x: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, x))

# -----------------------------
# Defaults (2026 기준, 근로자 부담)
# -----------------------------
DEFAULTS = {
    "health_emp_pct": 3.595,     # 건강보험 근로자 %
    "ltc_vs_health_pct": 13.14,  # 장기요양 = 건강보험료 × %
    "nps_emp_pct": 4.75,         # 국민연금 근로자 %
    "ei_emp_pct": 0.9,           # 고용보험(실업급여) 근로자 %
}

# 국민연금 기준소득월액 상·하한 (원) — 기본값
NPS_MIN_DEFAULT = 410_000
NPS_MAX_DEFAULT = 6_590_000

# -----------------------------
# Sidebar: rate overrides
# -----------------------------
st.sidebar.header("요율 설정(수정 가능)")
st.sidebar.caption("기본값은 2026년(근로자 기준)입니다. 필요하면 숫자만 바꿔서 사용하세요.")

health_emp_pct = st.sidebar.number_input(
    "건강보험 근로자 요율(%)", min_value=0.0, max_value=100.0,
    value=float(DEFAULTS["health_emp_pct"]), step=0.001, format="%.3f"
)

ltc_vs_health_pct = st.sidebar.number_input(
    "장기요양(건강보험료 대비 %)\n= 장기요양료 = 건강보험료 × (이 값/100)",
    min_value=0.0, max_value=100.0,
    value=float(DEFAULTS["ltc_vs_health_pct"]), step=0.01, format="%.2f"
)

nps_emp_pct = st.sidebar.number_input(
    "국민연금 근로자 요율(%)", min_value=0.0, max_value=100.0,
    value=float(DEFAULTS["nps_emp_pct"]), step=0.01, format="%.2f"
)

ei_emp_pct = st.sidebar.number_input(
    "고용보험(실업급여) 근로자 요율(%)", min_value=0.0, max_value=100.0,
    value=float(DEFAULTS["ei_emp_pct"]), step=0.01, format="%.2f"
)

with st.sidebar.expander("고급(선택): 국민연금 상·하한 수정"):
    nps_min = st.number_input("국민연금 하한(원)", min_value=0, value=int(NPS_MIN_DEFAULT), step=10_000)
    nps_max = st.number_input("국민연금 상한(원)", min_value=0, value=int(NPS_MAX_DEFAULT), step=10_000)
    if nps_min > nps_max:
        st.warning("하한이 상한보다 커서 자동으로 보정했습니다.")
        nps_min, nps_max = nps_max, nps_min

# % -> decimal
HEALTH_EMP = health_emp_pct / 100.0
LTC_VS_HEALTH = ltc_vs_health_pct / 100.0
NPS_EMP = nps_emp_pct / 100.0
EI_EMP = ei_emp_pct / 100.0

# -----------------------------
# Main inputs (3개)
# -----------------------------
with st.form("form"):
    gross = st.number_input("근로자 총급여 (월, 원)", min_value=0, value=3_000_000, step=10_000)
    nontax = st.number_input("이 중 비과세 (월, 원)", min_value=0, value=200_000, step=10_000)
    nps_std = st.number_input("국민연금 기준소득월액 (월, 원)", min_value=0, value=3_000_000, step=10_000)
    submitted = st.form_submit_button("계산하기")

if not submitted:
    st.stop()

# -----------------------------
# Bases
# -----------------------------
tax_base = max(0, int(gross - nontax))                  # 건강/장기요양/고용 기준(요청대로)
nps_base = clamp(int(nps_std), int(nps_min), int(nps_max))

# -----------------------------
# Calculations (근로자 공제액)
# -----------------------------
health = floor_to_10won(tax_base * HEALTH_EMP)
ltc = floor_to_10won(health * LTC_VS_HEALTH)            # 장기요양은 건강보험료 연동
nps = floor_to_10won(nps_base * NPS_EMP)
ei = floor_to_10won(tax_base * EI_EMP)

ins_total = nps + health + ltc + ei

# “실지급액” (4대보험만 공제한 값)
net_after_insurance = int(gross) - int(ins_total)

# -----------------------------
# Output
# -----------------------------
st.subheader("결과 (근로자 공제액)")

df = pd.DataFrame(
    [
        ["국민연금", nps_base, f"{nps_emp_pct:.2f}%", nps],
        ["건강보험", tax_base, f"{health_emp_pct:.3f}%", health],
        ["장기요양", health, f"건강보험료 × {ltc_vs_health_pct:.2f}%", ltc],
        ["고용보험(실업급여)", tax_base, f"{ei_emp_pct:.2f}%", ei],
    ],
    columns=["구분", "산정기준", "요율", "근로자 부담(원)"],
)

st.dataframe(df, use_container_width=True)

col1, col2 = st.columns(2)
with col1:
    st.metric("월 4대보험 공제 합계", f"{ins_total:,} 원")
with col2:
    st.metric("4대보험 공제 후 실지급액(가정)", f"{net_after_insurance:,} 원")

st.info("※ 위 ‘실지급액(가정)’은 **4대보험만 공제한 값**입니다. 실제 급여에는 **소득세·지방소득세(원천세)** 및 기타 공제(식대정산, 대출상환, 조합비 등)가 반영될 수 있으니 **별도 확인이 필요**합니다.")

with st.expander("계산 기준/적용값 보기"):
    st.write(f"- 과세 기준(총급여-비과세): **{tax_base:,}원**")
    st.write(f"- 국민연금 기준소득월액(상·하한 적용): **{nps_base:,}원**  (하한 {int(nps_min):,} / 상한 {int(nps_max):,})")
    st.write("- 끝수 처리: **10원 미만 절사**")
    st.write("**현재 적용 요율(근로자)**")
    st.write(f"- 건강보험: {health_emp_pct:.3f}%")
    st.write(f"- 장기요양: 건강보험료 × {ltc_vs_health_pct:.2f}%")
    st.write(f"- 국민연금: {nps_emp_pct:.2f}%")
    st.write(f"- 고용보험(실업급여): {ei_emp_pct:.2f}%")

csv = df.to_csv(index=False).encode("utf-8-sig")
st.download_button("결과 CSV 다운로드", data=csv, file_name="4ins_employee_result.csv", mime="text/csv")

if nontax > gross:
    st.info("비과세가 총급여보다 커서 과세 기준이 0원으로 처리되었습니다. 입력값을 확인해 주세요.")

# =========================
# 하단 푸터 (Footer) & 면책 공고
# =========================
st.markdown("---")  # 구분선

st.markdown(
    """
    <style>
    .footer-container {
        position: relative;
        bottom: 0;
        width: 100%;
        background-color: #f8f9fa;
        padding: 20px;
        border-radius: 10px;
        border: 1px solid #e9ecef;
        text-align: right;
        margin-top: 50px;
    }
    .disclaimer {
        font-size: 12px;
        color: #6c757d;
        margin-bottom: 8px;
        line-height: 1.6;
    }
    .contact-info {
        font-size: 15px;
        font-weight: bold;
        color: #212529;
    }
    .company-name {
        color: #004a99;
        font-weight: 800;
    }
    </style>

    <div class="footer-container">
        <div class="disclaimer">
            ※ 본 계산 결과는 입력된 데이터를 바탕으로 산출된 <b>단순 참고용</b>이며, 실제 급여 및 법적 판단과 차이가 있을 수 있습니다.<br>
            이로 인해 발생하는 결과에 대해 어떠한 <b>법적 책임도 지지 않습니다.</b> 정확한 산정은 전문가의 확인이 필요합니다.<br>
            또한 본 페이지의 ‘실지급액(가정)’은 4대보험만 반영한 값으로, <b>소득세·지방소득세(원천세)</b> 등은 별도 확인이 필요합니다.
        </div>
        <div class="contact-info">
            <span class="company-name">휴먼코아 & 노무법인 인본</span> | 인사관리 문의사항
            <a href="tel:02-527-0911" style="color: #212529; text-decoration: none;">📞 02-527-0911</a>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)
