"""因子构建器页面：选择模板、查看代码、保存因子."""

import streamlit as st

from quant_lib.config import FACTORS_DIR
from quant_lib.factors.registry import FactorRegistry
from quant_lib.factors.templates import FACTOR_TEMPLATES


def render_factor_builder() -> None:
    """渲染因子构建器页面."""
    st.header("因子构建器")

    registry = FactorRegistry(FACTORS_DIR)

    template_names = ["-- 选择因子类型 --"] + [t.name for t in FACTOR_TEMPLATES]
    selected_name = st.selectbox("因子类型", template_names)

    if selected_name == "-- 选择因子类型 --":
        st.info("请从上方选择一个因子类型，然后配置参数并保存。")
        return

    selected = next(t for t in FACTOR_TEMPLATES if t.name == selected_name)

    st.markdown(f"**描述**: {selected.description}")
    st.markdown(f"**分类**: `{selected.category}`")

    st.subheader("因子代码预览")
    code = selected.build_code()
    st.code(code, language="python")

    st.subheader("保存因子")
    factor_name = st.text_input(
        "因子名称（英文，如 my_momentum）",
        value=selected.category,
        help="保存后将在因子回测页面中可选。",
    )

    col1, col2 = st.columns([1, 3])
    with col1:
        if st.button("保存因子", type="primary"):
            if not factor_name.strip():
                st.error("请输入因子名称。")
                return

            safe_name = factor_name.strip().replace(" ", "_")
            existing = registry.discover()

            if safe_name in existing:
                st.warning(f"因子 `{safe_name}` 已存在，将覆盖。")

            try:
                registry.inject_factor(safe_name, code)
                st.success(f"因子 `{safe_name}` 已保存到 `factors/{safe_name}.py`")
            except Exception as e:
                st.error(f"保存失败: {e}")

    # List existing factors
    st.divider()
    st.subheader("已有因子")
    factors = registry.discover()
    if factors:
        for f in factors:
            st.markdown(f"- `{f}`")
    else:
        st.info("暂无已保存的因子。")


if __name__ == "__main__":
    render_factor_builder()
