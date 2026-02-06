import streamlit as st
import pandas as pd
import plotly.express as px

# 1. 페이지 설정
st.set_page_config(page_title="부천바른정형외과 리포트", layout="wide")
st.markdown('<h2 style="color: #0369a1;">🏥 부천바른정형외과 경영 분석 리포트</h2>', unsafe_allow_html=True)

# 2. 사이드바 설정
with st.sidebar:
    st.header("📂 데이터 로드")
    f_rev = st.file_uploader("💰 1. 매출 데이터", type=["xlsx", "xls"], accept_multiple_files=True)
    st.markdown("---")
    files_all = st.file_uploader("👥 2. 전체 환자 명단", type=["xlsx", "xls"], accept_multiple_files=True)
    files_new = st.file_uploader("🆕 3. 초진 포함 명단", type=["xlsx", "xls"], accept_multiple_files=True)

def to_int(x):
    try:
        if pd.isna(x): return 0
        val = "".join(filter(str.isdigit, str(x)))
        return int(val) if val else 0
    except: return 0

# 🎨 원장님 지정 파스텔 컬러 (4진료실 독립 색상)
SOFT_PALETTE = ["#FFADAD", "#FDFFB6", "#CAFFBF", "#9BF6FF"]

if f_rev and files_all and files_new:
    try:
        def load_data(files, h):
            d_list = []
            for f in files:
                tdf = pd.read_excel(f, header=h)
                tdf.columns = [str(c).replace(' ', '').strip() for c in tdf.columns]
                d_list.append(tdf)
            return pd.concat(d_list).reset_index(drop=True) if d_list else None

        df_all = load_data(files_all, 1)
        df_new_raw = load_data(files_new, 2)
        
        # 🗓️ 날짜 컬럼 인식 (mixed format 적용으로 오류 원천 차단)
        date_col = next((c for c in df_all.columns if any(k in c for k in ['일', '날짜', 'Date'])), None)
        if date_col:
            df_all[date_col] = pd.to_datetime(df_all[date_col], errors='coerce', format='mixed')
            df_all = df_all.dropna(subset=[date_col])

        # --- [1. 매출 데이터 처리] ---
        rev_data = {}
        for f in f_rev:
            name = f.name.split(' ')[0].strip()
            df_r = pd.read_excel(f, header=None)
            t_idx = df_r[df_r.apply(lambda r: r.astype(str).str.contains('합계').any(), axis=1)].index[-1]
            row = df_r.iloc[t_idx]
            tot_rev = to_int(row[2]) + to_int(row[6])
            rev_data[name] = {
                "총매출": tot_rev, "급여": to_int(row[2]), "비급여": to_int(row[6]),
                "객단가": int(tot_rev / to_int(row[9])) if to_int(row[9]) > 0 else 0
            }

        # --- [2. 재진율 계산 (30일 재방문 로직)] ---
        target_rooms = ['1진료실', '2진료실', '3진료실', '4진료실']
        summary_list = []
        for room in target_rooms:
            r_all = df_all[df_all['진료실'] == room]
            r_new = df_new_raw[(df_new_raw['진료실'] == room) & (df_new_raw['신규환자'].astype(str).str.contains("신규", na=False))]
            new_names = r_new['수진자명'].unique()
            revisit_count = 0
            if date_col:
                for name in new_names:
                    p_visits = r_all[r_all['수진자명'] == name].sort_values(date_col)
                    if len(p_visits) > 1:
                        diff = (p_visits.iloc[1][date_col] - p_visits.iloc[0][date_col]).days
                        if 0 < diff <= 30: revisit_count += 1
            m = rev_data.get(room, {"총매출":0, "급여":0, "비급여":0, "객단가":0})
            summary_list.append({
                "진료실": room, "총매출": m["총매출"], "급여": m["급여"], "비급여": m["비급여"], "객단가": m["객단가"],
                "전체내원(건)": len(r_all), "신규환자(명)": len(r_new), "신규재방문(명)": revisit_count,
                "신환 재방문율(%)": round(revisit_count / len(r_new) * 100, 1) if len(r_new) > 0 else 0,
                "전체 대비 기여도(%)": round(revisit_count / len(r_all) * 100, 1) if len(r_all) > 0 else 0
            })
        df_final = pd.DataFrame(summary_list)

        # --- [섹션 A: 매출 분석 - 기존 유지 + 신규 그래프] ---
        st.write("### 💰 진료실별 매출 및 객단가 통계")
        st.table(df_final[['진료실', '총매출', '급여', '비급여', '객단가']].set_index('진료실').style.format("{:,}원"))
        
        m_c1, m_c2 = st.columns(2)
        with m_c1:
            fig1 = px.bar(df_final, x='진료실', y='총매출', color='진료실', color_discrete_sequence=SOFT_PALETTE, title="진료실별 총매출")
            fig1.update_layout(yaxis_tickformat=',d', showlegend=False)
            st.plotly_chart(fig1, use_container_width=True)
        with m_c2:
            fig2 = px.bar(df_final, x='진료실', y='객단가', color='진료실', color_discrete_sequence=SOFT_PALETTE, title="진료실별 객단가")
            fig2.update_layout(yaxis_tickformat=',d', showlegend=False)
            st.plotly_chart(fig2, use_container_width=True)

        # ⭐ [신규 추가] 급여/비급여 매출 비중 그래프
        st.write("#### 📊 진료실별 급여/비급여 실적 구성비")
        fig_ratio = px.bar(df_final, y='진료실', x=['급여', '비급여'], 
                           orientation='h', barmode='relative',
                           color_discrete_sequence=["#A2D2FF", "#FFCCAC"], # 급여:연파랑, 비급여:연주황
                           title="진료실별 매출 비중 (가로 누적)")
        fig_ratio.update_layout(xaxis_tickformat=',d', legend_title="항목")
        st.plotly_chart(fig_ratio, use_container_width=True)

        # --- [섹션 B: 리텐션 분석 - 절대 건들지 않은 기존 틀] ---
        st.write("---")
        st.markdown("### 👥 리텐션(30일 내 신규 재방문) 분석")
        top_room = df_final.loc[df_final['신환 재방문율(%)'].idxmax(), '진료실']
        st.info(f"💡 신규 환자의 30일 이내 재방문율이 가장 높은 진료실은 **{top_room}**입니다.")

        cols = st.columns(4)
        for i, room in enumerate(target_rooms):
            row = df_final[df_final['진료실'] == room].iloc[0]
            with cols[i]:
                st.metric(f"📍 {room}", f"{row['신환 재방문율(%)']}%", f"신규재방문: {row['신규재방문(명)']}명")

        st.write("---")
        c3, c4 = st.columns(2)
        with c3:
            st.write("#### 📈 내원 구성 (신규 vs 신규재방문)")
            st.bar_chart(df_final.set_index('진료실')[['신규환자(명)', '신규재방문(명)']], color=["#1e40af", "#7dd3fc"])
        with c4:
            st.write("#### 🎯 진료실별 전체 대비 기여도 (%)")
            st.bar_chart(df_final.set_index('진료실')['전체 대비 기여도(%)'], color="#0369a1")

        st.write("#### 📄 세부 지표 분석 데이터 (리텐션)")
        st.table(df_final[['진료실', '전체내원(건)', '신규환자(명)', '신규재방문(명)', '신환 재방문율(%)', '전체 대비 기여도(%)']].set_index('진료실').style.format({
            "전체내원(건)": "{:,}", "신규환자(명)": "{:,}", "신규재방문(명)": "{:,}",
            "신환 재방문율(%)": "{:.1f}%", "전체 대비 기여도(%)": "{:.1f}%"
        }))

    except Exception as e:
        st.error(f"⚠️ 데이터 처리 중 오류 발생: {e}")