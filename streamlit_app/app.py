"""
streamlit_app/app.py
====================
Interactive Global Financial Inclusion Dashboard

Run:
    streamlit run streamlit_app/app.py

Reads from data/countries_clean.csv and data/findex_clean.csv
(generate these first by running: python python/01_clean_raw_data.py)
"""

import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from pathlib import Path

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Global Financial Inclusion",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

# ── Data loading (cached so it only runs once) ─────────────────────────────────
@st.cache_data
def load_data():
    countries  = pd.read_csv(DATA / "countries_clean.csv")
    indicators = pd.read_csv(DATA / "findex_clean.csv")
    df = indicators.merge(countries, on="country_code", how="left")
    df["gender_gap"] = df["account_male_pct"] - df["account_female_pct"]
    df["log_gdp"] = np.log1p(df["gdp_per_capita_usd"])
    return df

try:
    df = load_data()
    data_loaded = True
except FileNotFoundError:
    data_loaded = False

# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🌍 Financial Inclusion")
    st.markdown("**World Bank Global Findex**  \n2011 – 2021")
    st.divider()

    page = st.radio(
        "Navigate",
        ["Global Overview", "Key Drivers", "Mobile Money Story", "Gender Gap"],
        label_visibility="collapsed",
    )

    if data_loaded:
        st.divider()
        year_filter = st.selectbox("Survey Wave", [2021, 2017, 2014, 2011], index=0)
        region_options = ["All Regions"] + sorted(df["region"].dropna().unique().tolist())
        region_filter = st.selectbox("Region", region_options)

        df_page = df[df["survey_year"] == year_filter].copy()
        if region_filter != "All Regions":
            df_page = df_page[df_page["region"] == region_filter]

        st.divider()
        st.caption("Data: World Bank Findex Database  \nBuilt with Python + Streamlit")

# ── Data not ready guard ───────────────────────────────────────────────────────
if not data_loaded:
    st.error("Data files not found. Run `python python/01_clean_raw_data.py` first.")
    st.code("python python/01_clean_raw_data.py")
    st.stop()

df21 = df[df["survey_year"] == 2021].copy()

# ══════════════════════════════════════════════════════════════════════════════
# PAGE 1 — GLOBAL OVERVIEW
# ══════════════════════════════════════════════════════════════════════════════
if page == "Global Overview":
    st.title("Global Financial Inclusion Overview")
    st.caption(f"Survey wave: {year_filter}  ·  {len(df_page.dropna(subset=['account_ownership_pct']))} countries")

    # KPI row
    col1, col2, col3, col4 = st.columns(4)
    kpi_df = df_page.dropna(subset=["account_ownership_pct"])
    with col1:
        st.metric("Global Avg Account Ownership",
                  f"{kpi_df['account_ownership_pct'].mean():.1f}%")
    with col2:
        high = (kpi_df["account_ownership_pct"] >= 80).sum()
        st.metric("Countries ≥ 80% Inclusion", str(high))
    with col3:
        low = (kpi_df["account_ownership_pct"] < 40).sum()
        st.metric("Countries < 40% Inclusion", str(low))
    with col4:
        gap_df = kpi_df.dropna(subset=["gender_gap"])
        st.metric("Avg Gender Gap", f"{gap_df['gender_gap'].mean():.1f} ppt")

    st.divider()

    # World map
    map_df = df_page.dropna(subset=["account_ownership_pct"])
    fig_map = px.choropleth(
        map_df,
        locations="country_code",
        color="account_ownership_pct",
        hover_name="country_name",
        hover_data={"account_ownership_pct": ":.1f", "income_group": True, "country_code": False},
        color_continuous_scale="RdYlGn",
        range_color=[0, 100],
        labels={"account_ownership_pct": "Account Ownership (%)"},
        title=f"Account Ownership by Country ({year_filter})",
    )
    fig_map.update_layout(margin=dict(l=0, r=0, t=40, b=0), height=420)
    st.plotly_chart(fig_map, use_container_width=True)

    # Income group bar + data table side by side
    col_left, col_right = st.columns([3, 2])

    with col_left:
        income_order = ["Low", "Lower-middle", "Upper-middle", "High"]
        income_df = (
            df_page.dropna(subset=["account_ownership_pct"])
            .groupby("income_group", as_index=False)["account_ownership_pct"]
            .agg(["mean", "min", "max", "count"])
            .rename(columns={"mean": "avg", "count": "countries"})
        )
        income_df["income_group"] = pd.Categorical(income_df["income_group"],
                                                    categories=income_order, ordered=True)
        income_df = income_df.sort_values("income_group")

        fig_bar = px.bar(
            income_df, x="income_group", y="avg",
            error_y=income_df["max"] - income_df["avg"],
            error_y_minus=income_df["avg"] - income_df["min"],
            color="avg", color_continuous_scale="Blues",
            labels={"avg": "Avg Account Ownership (%)", "income_group": "Income Group"},
            title="Account Ownership by Income Group",
            text=income_df["avg"].round(1).astype(str) + "%",
        )
        fig_bar.update_traces(textposition="outside")
        fig_bar.update_layout(showlegend=False, coloraxis_showscale=False, height=360)
        st.plotly_chart(fig_bar, use_container_width=True)

    with col_right:
        st.markdown("**Top & Bottom 10 Countries**")
        ranked = df_page.dropna(subset=["account_ownership_pct"]).sort_values(
            "account_ownership_pct", ascending=False
        )
        top10    = ranked.head(10)[["country_name", "account_ownership_pct"]].assign(Cohort="Top 10")
        bottom10 = ranked.tail(10)[["country_name", "account_ownership_pct"]].assign(Cohort="Bottom 10")
        combined = pd.concat([top10, bottom10])
        combined.columns = ["Country", "Ownership %", "Cohort"]
        combined["Ownership %"] = combined["Ownership %"].round(1)
        st.dataframe(
            combined.style.background_gradient(subset=["Ownership %"], cmap="RdYlGn"),
            use_container_width=True, hide_index=True, height=340,
        )


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 2 — KEY DRIVERS
# ══════════════════════════════════════════════════════════════════════════════
elif page == "Key Drivers":
    st.title("Key Drivers of Financial Inclusion")
    st.markdown("Which macroeconomic factors best predict whether a country's population has access to financial services?")

    scatter_df = df_page.dropna(subset=["account_ownership_pct"])

    tab1, tab2, tab3 = st.tabs(["GDP per Capita", "Internet Usage", "All Features"])

    with tab1:
        gdp_df = scatter_df.dropna(subset=["gdp_per_capita_usd"])
        fig = px.scatter(
            gdp_df, x="gdp_per_capita_usd", y="account_ownership_pct",
            color="region", size_max=18, hover_name="country_name",
            trendline="ols", log_x=True,
            labels={"gdp_per_capita_usd": "GDP per Capita (USD, log scale)",
                    "account_ownership_pct": "Account Ownership (%)"},
            title="GDP per Capita vs Account Ownership",
        )
        fig.update_layout(height=500)
        st.plotly_chart(fig, use_container_width=True)
        spearman = gdp_df[["gdp_per_capita_usd", "account_ownership_pct"]].corr(method="spearman").iloc[0, 1]
        st.info(f"Spearman correlation: **{spearman:.3f}**  — GDP is a strong but non-linear predictor. Log transformation linearises the relationship.")

    with tab2:
        int_df = scatter_df.dropna(subset=["internet_usage_pct"])
        fig = px.scatter(
            int_df, x="internet_usage_pct", y="account_ownership_pct",
            color="region", size_max=18, hover_name="country_name",
            trendline="ols",
            labels={"internet_usage_pct": "Internet Usage (%)",
                    "account_ownership_pct": "Account Ownership (%)"},
            title="Internet Usage vs Account Ownership",
        )
        fig.update_layout(height=500)
        st.plotly_chart(fig, use_container_width=True)
        spearman = int_df[["internet_usage_pct", "account_ownership_pct"]].corr(method="spearman").iloc[0, 1]
        st.info(f"Spearman correlation: **{spearman:.3f}**  — Internet penetration shows a near-linear relationship with inclusion.")

    with tab3:
        feature_cols = {
            "gdp_per_capita_usd"      : "GDP per Capita",
            "internet_usage_pct"      : "Internet Usage %",
            "secondary_enrollment_pct": "Secondary Enrollment %",
            "mobile_money_pct"        : "Mobile Money %",
            "digital_payments_pct"    : "Digital Payments %",
            "borrowed_fin_inst_pct"   : "Borrowed from FI %",
        }
        corr_data = {}
        for col, label in feature_cols.items():
            if col in scatter_df.columns:
                sub = scatter_df[["account_ownership_pct", col]].dropna()
                if len(sub) > 10:
                    r = sub.corr(method="spearman").iloc[0, 1]
                    corr_data[label] = r

        corr_series = pd.Series(corr_data).sort_values()
        fig = go.Figure(go.Bar(
            x=corr_series.values, y=corr_series.index,
            orientation="h",
            marker_color=["#e74c3c" if v < 0 else "#2ecc71" for v in corr_series.values],
        ))
        fig.add_vline(x=0, line_width=1, line_color="black")
        fig.update_layout(
            title="Spearman Correlation with Account Ownership",
            xaxis_title="Spearman r", height=380,
        )
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Spearman correlation is used instead of Pearson because GDP is heavily right-skewed. Spearman ranks values first, making it robust to outliers.")


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 3 — MOBILE MONEY STORY
# ══════════════════════════════════════════════════════════════════════════════
elif page == "Mobile Money Story":
    st.title("The Mobile Money Leapfrog")
    st.markdown(
        "Sub-Saharan Africa bypassed traditional bank infrastructure entirely. "
        "Mobile money — led by M-Pesa in Kenya — now exceeds conventional account ownership in several countries."
    )

    col1, col2 = st.columns(2)

    # SSA time series
    with col1:
        ssa_regions = ["Sub-Saharan Africa"]
        ssa_df = df[df["region"].isin(ssa_regions)].groupby("survey_year", as_index=False).agg(
            avg_account=("account_ownership_pct", "mean"),
            avg_mobile=("mobile_money_pct", "mean"),
        ).dropna()

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=ssa_df["survey_year"], y=ssa_df["avg_account"],
            mode="lines+markers+text", name="Any Account",
            line=dict(color="#3498db", width=3),
            text=ssa_df["avg_account"].round(1).astype(str) + "%",
            textposition="top center",
        ))
        fig.add_trace(go.Scatter(
            x=ssa_df["survey_year"], y=ssa_df["avg_mobile"],
            mode="lines+markers+text", name="Mobile Money",
            line=dict(color="#e67e22", width=3, dash="dash"),
            text=ssa_df["avg_mobile"].round(1).astype(str) + "%",
            textposition="bottom center",
        ))
        fig.update_layout(
            title="Sub-Saharan Africa: Account vs Mobile Money (2011–2021)",
            xaxis=dict(tickvals=[2011, 2014, 2017, 2021]),
            yaxis_title="% of Adults", height=380,
        )
        st.plotly_chart(fig, use_container_width=True)

    # Top mobile money countries
    with col2:
        mob_df = df21.dropna(subset=["mobile_money_pct"]).nlargest(12, "mobile_money_pct")
        fig = px.bar(
            mob_df, x="mobile_money_pct", y="country_name",
            orientation="h", color="mobile_money_pct",
            color_continuous_scale="Oranges",
            labels={"mobile_money_pct": "Mobile Money (%)", "country_name": ""},
            title="Top 12 Countries by Mobile Money Usage (2021)",
            text=mob_df["mobile_money_pct"].round(1).astype(str) + "%",
        )
        fig.update_traces(textposition="outside")
        fig.update_layout(
            yaxis=dict(autorange="reversed"),
            coloraxis_showscale=False, height=380,
        )
        st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # Leapfrog economies table
    st.subheader("Leapfrog Economies")
    st.caption("Countries where mobile money penetration exceeds traditional account ownership")

    leap_df = (
        df21
        .dropna(subset=["mobile_money_pct", "account_ownership_pct"])
        .query("mobile_money_pct > account_ownership_pct")
        .assign(leapfrog_gap=lambda x: (x["mobile_money_pct"] - x["account_ownership_pct"]).round(1))
        .sort_values("leapfrog_gap", ascending=False)
        [["country_name", "region", "account_ownership_pct", "mobile_money_pct", "leapfrog_gap"]]
    )
    leap_df.columns = ["Country", "Region", "Any Account %", "Mobile Money %", "Leapfrog Gap (ppt)"]
    st.dataframe(
        leap_df.style.background_gradient(subset=["Leapfrog Gap (ppt)"], cmap="Oranges"),
        use_container_width=True, hide_index=True,
    )


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 4 — GENDER GAP
# ══════════════════════════════════════════════════════════════════════════════
elif page == "Gender Gap":
    st.title("Gender Gap in Financial Inclusion")
    st.markdown(
        "Women are systematically excluded from financial services in specific regions. "
        "This is the clearest product opportunity for gender-lens fintechs."
    )

    gap_df = df_page.dropna(subset=["account_male_pct", "account_female_pct"]).copy()
    gap_df["gender_gap"] = gap_df["account_male_pct"] - gap_df["account_female_pct"]

    # KPI row
    c1, c2, c3 = st.columns(3)
    c1.metric("Avg Gender Gap (selected)", f"{gap_df['gender_gap'].mean():.1f} ppt")
    c2.metric("Max Gender Gap", f"{gap_df['gender_gap'].max():.1f} ppt — {gap_df.loc[gap_df['gender_gap'].idxmax(), 'country_name']}")
    c3.metric("Countries with Gap > 15 ppt", str((gap_df["gender_gap"] > 15).sum()))

    st.divider()

    col1, col2 = st.columns(2)

    with col1:
        top_gap = gap_df.nlargest(20, "gender_gap")
        fig = px.bar(
            top_gap, x="gender_gap", y="country_name",
            orientation="h", color="region",
            labels={"gender_gap": "Gender Gap (Male − Female, ppt)", "country_name": ""},
            title="Top 20 Countries by Gender Gap in Account Ownership",
        )
        fig.update_layout(yaxis=dict(autorange="reversed"), height=550, legend=dict(orientation="h", y=-0.2))
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        # Scatter: female vs male — equality line
        fig = px.scatter(
            gap_df, x="account_male_pct", y="account_female_pct",
            color="region", hover_name="country_name",
            labels={"account_male_pct": "Male Account Ownership (%)",
                    "account_female_pct": "Female Account Ownership (%)"},
            title="Male vs Female Account Ownership",
        )
        # 45° equality line
        max_val = max(gap_df["account_male_pct"].max(), gap_df["account_female_pct"].max())
        fig.add_shape(type="line", x0=0, y0=0, x1=max_val, y1=max_val,
                      line=dict(dash="dash", color="grey", width=1))
        fig.add_annotation(x=80, y=75, text="← Gap  |  No gap →",
                           showarrow=False, font=dict(size=10, color="grey"))
        fig.update_layout(height=550)
        st.plotly_chart(fig, use_container_width=True)

    # Gender gap map
    fig_map = px.choropleth(
        gap_df, locations="country_code", color="gender_gap",
        hover_name="country_name",
        color_continuous_scale="RdYlGn_r",
        range_color=[0, 35],
        labels={"gender_gap": "Gender Gap (ppt)"},
        title=f"Gender Gap in Account Ownership ({year_filter})",
    )
    fig_map.update_layout(margin=dict(l=0, r=0, t=40, b=0), height=380)
    st.plotly_chart(fig_map, use_container_width=True)
