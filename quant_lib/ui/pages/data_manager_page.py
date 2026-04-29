"""数据管理页面：拉取指数成分股、同步日线数据、查看数据库状态."""

import datetime

import streamlit as st

from data.downloader import DataDownloader
from quant_lib.config import DB_PATH
from quant_lib.data.data_manager import DataManager

INDEX_OPTIONS = {
    "沪深300": "000300",
    "中证500": "000905",
}


def render_data_manager_page() -> None:
    """渲染数据管理页面."""
    st.header("数据管理")

    downloader = DataDownloader()
    dm = DataManager(DB_PATH)

    # Status section
    st.subheader("数据库状态")
    status = downloader.get_db_status(dm)
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("总数据条数", f"{status['total_bars']:,}")
    with col2:
        st.metric("股票数量", f"{status['total_symbols']:,}")
    with col3:
        st.metric("最新日期", status["latest_date"])

    st.divider()

    # Download section
    st.subheader("同步数据")
    index_name = st.selectbox("选择指数", list(INDEX_OPTIONS.keys()))
    index_code = INDEX_OPTIONS[index_name]

    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input(
            "开始日期",
            value=datetime.date(2024, 1, 1),
        )
    with col2:
        end_date = st.date_input(
            "结束日期",
            value=datetime.date.today(),
        )

    if st.button("同步数据", type="primary"):
        with st.spinner(f"获取 {index_name} 成分股列表..."):
            constituents = downloader.download_index_constituents(index_code)

        if constituents.empty:
            st.error("未能获取成分股列表，请检查网络连接。")
            return

        symbols = constituents["symbol"].tolist()
        st.info(f"获取到 {len(symbols)} 只成分股，正在下载日线数据...")

        progress_bar = st.progress(0)
        status_text = st.empty()

        batch_size = 10
        all_bars = []
        for i in range(0, len(symbols), batch_size):
            batch = symbols[i:i + batch_size]
            progress = min(i / len(symbols), 1.0)
            progress_bar.progress(progress)
            status_text.text(f"下载中... {i + 1}/{len(symbols)} (当前: {', '.join(batch[:3])})")

            df = downloader.download_daily_bars(
                batch,
                start_date=str(start_date),
                end_date=str(end_date),
            )
            if not df.empty:
                all_bars.append(df)

        progress_bar.progress(1.0)

        if not all_bars:
            status_text.text("下载完成，但未获取到任何数据。")
            st.warning("未下载到任何数据，请检查日期范围或网络连接。")
            return

        import pandas as pd
        combined = pd.concat(all_bars, ignore_index=True)
        status_text.text(f"正在写入数据库...")
        new_rows = downloader.sync_to_duckdb(combined, dm)

        progress_bar.empty()
        status_text.empty()

        st.success(f"同步完成！新增 {new_rows} 条记录 ({len(combined)} 条下载, {len(symbols)} 只股票)")

        st.rerun()


if __name__ == "__main__":
    render_data_manager_page()
