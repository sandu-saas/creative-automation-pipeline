"""
app.py
------
Streamlit web UI for the Creative Automation Pipeline.

Run with:
    streamlit run app.py
"""

import streamlit as st
import tempfile
from datetime import datetime
from pathlib import Path

from pipeline.brief_parser import load_brief, get_summary, BriefValidationError
from pipeline.asset_manager import resolve_asset
from pipeline.compositor import compose_creatives
from pipeline.compliance_checker import run_compliance_checks
from pipeline.logger import create_run_report, format_report_for_display

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Creative Automation Pipeline",
    page_icon=None,
    layout="wide",
)

# ── Constants ────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
ASSETS_ROOT = str(BASE_DIR / "assets")
OUTPUTS_ROOT = str(BASE_DIR / "outputs")
LOGS_ROOT = str(BASE_DIR / "logs")

RATIO_LABELS = {
    "1x1":  "1:1 — Square (Instagram/Facebook Feed)",
    "9x16": "9:16 — Vertical (Stories / Reels / TikTok)",
    "16x9": "16:9 — Horizontal (YouTube / Display / LinkedIn)",
}


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("Configuration")

    st.markdown("### OpenAI API Key")
    api_key = st.text_input(
        "Enter your OpenAI API key",
        type="password",
        placeholder="sk-...",
        help="Used for OpenAI image generation when local assets are unavailable.",
    )

    st.markdown("---")
    st.markdown("### Campaign Brief")
    brief_file = st.file_uploader(
        "Upload your YAML brief",
        type=["yaml", "yml"],
        help="Upload a campaign brief in YAML format. See the sample brief in the briefs/ folder.",
    )

    st.markdown("---")
    st.markdown("### Product Assets (Optional)")
    st.caption("If not uploaded, OpenAI image generation will create them automatically.")
    uploaded_assets = st.file_uploader(
        "Upload product images",
        type=["png", "jpg", "jpeg", "webp"],
        accept_multiple_files=True,
        help="Name files as {product_id}.png to match your brief.",
    )

    st.markdown("---")
    st.markdown("### Brand Logo (Optional)")
    logo_file = st.file_uploader(
        "Upload brand logo (PNG)",
        type=["png"],
        help="Will be placed in the top-right corner of each creative.",
    )


# ── Main content ──────────────────────────────────────────────────────────────
st.title("Creative Automation Pipeline")
st.caption("Automated social ad creative generation for localized campaigns · Powered by OpenAI GPT-Image")

st.markdown("""
This pipeline takes a **campaign brief**, reuses existing brand assets where available,
generates new product images via **OpenAI image generation** when needed, and produces brand-compliant
creatives in **three aspect ratios** — ready for Instagram, Stories, TikTok, YouTube, and more.
""")

# ── Brief preview ─────────────────────────────────────────────────────────────
if brief_file:
    st.markdown("---")
    st.subheader("Brief Preview")

    # Save uploaded brief to a temp file so we can parse it
    with tempfile.NamedTemporaryFile(delete=False, suffix=".yaml", mode="wb") as tmp:
        tmp.write(brief_file.read())
        tmp_brief_path = tmp.name

    try:
        brief = load_brief(tmp_brief_path)
        summary = get_summary(brief)

        col1, col2 = st.columns([1, 1])
        with col1:
            st.success("✅ Brief validated successfully")
            st.text(summary)
        with col2:
            st.markdown("**Products in this brief:**")
            for p in brief["products"]:
                has_asset = p.get("image") and Path(str(p.get("image", ""))).exists()
                source = "Reusing existing asset" if has_asset else "Will generate via OpenAI image generation"
                st.markdown(f"- **{p['name']}** — _{p.get('description', '')[:60]}_ ({source})")

    except BriefValidationError as e:
        st.error(f"❌ Brief validation failed: {e}")
        brief = None
    except Exception as e:
        st.error(f"❌ Unexpected error reading brief: {e}")
        brief = None
else:
    brief = None
    st.info("👈 Upload a campaign brief YAML file in the sidebar to get started.")

    # Show sample brief
    with st.expander("View sample brief format"):
        st.code("""
campaign:
  target_region: "Southeast Asia"
  target_market: "Singapore, Malaysia"
  target_audience: "Urban millennials aged 25-35"
  campaign_message: "Fresh taste, every morning."
  language: "en"

products:
  - id: product_a
    name: "Morning Blend Coffee"
    description: "A smooth, rich coffee blend for the modern professional"
    image: null   # leave null to generate via OpenAI image generation

  - id: product_b
    name: "Green Tea Elixir"
    description: "Refreshing green tea with a hint of jasmine"
    image: null

brand:
  primary_color: "#1A3C5E"
  logo_path: "assets/brand/logo.png"
  prohibited_words: ["free", "guaranteed", "best in the world"]
""", language="yaml")


# ── Run button ────────────────────────────────────────────────────────────────
st.markdown("---")

can_run = brief is not None and api_key.strip() != ""
if not can_run:
    if brief is None and not api_key:
        st.warning("Upload a brief and enter your OpenAI API key to run the pipeline.")
    elif brief is None:
        st.warning("Upload a campaign brief to run the pipeline.")
    elif not api_key:
        st.warning("Enter your OpenAI API key in the sidebar to run the pipeline.")

run_btn = st.button(
    "🚀 Run Pipeline",
    disabled=not can_run,
    use_container_width=True,
    type="primary",
)

if run_btn and can_run:
    start_time = datetime.now()
    product_results = []

    # Save any uploaded assets to the assets folder
    if uploaded_assets:
        for uploaded_file in uploaded_assets:
            stem = Path(uploaded_file.name).stem
            product_asset_dir = Path(ASSETS_ROOT) / stem
            product_asset_dir.mkdir(parents=True, exist_ok=True)
            save_path = product_asset_dir / uploaded_file.name
            with open(save_path, "wb") as f:
                f.write(uploaded_file.read())

    # Save logo
    logo_path = None
    if logo_file:
        logo_save = Path(ASSETS_ROOT) / "brand" / "logo.png"
        logo_save.parent.mkdir(parents=True, exist_ok=True)
        with open(logo_save, "wb") as f:
            f.write(logo_file.read())
        logo_path = str(logo_save)
    else:
        # Use existing logo if present
        default_logo = Path(ASSETS_ROOT) / "brand" / "logo.png"
        if default_logo.exists():
            logo_path = str(default_logo)

    st.markdown("---")
    st.subheader("Pipeline Running...")
    log_container = st.empty()
    log_lines = []

    def stream_log(msg: str):
        log_lines.append(msg)
        log_container.code("\n".join(log_lines), language="bash")

    stream_log(f"Pipeline started at {start_time.strftime('%H:%M:%S')}")
    stream_log(f"Processing {len(brief['products'])} products...")

    all_output_paths = {}

    for product in brief["products"]:
        product_id = product["id"]
        stream_log(f"\n{'─'*50}")
        stream_log(f"Product: {product['name']} (id: {product_id})")

        asset_reused = False

        # Resolve asset
        try:
            # Check if we'll reuse or generate
            brief_img = product.get("image")
            product_dir = Path(ASSETS_ROOT) / product_id
            will_reuse = (
                (brief_img and Path(str(brief_img)).exists()) or
                (product_dir.exists() and any(product_dir.glob("*.*")))
            )
            asset_reused = will_reuse

            image_path = resolve_asset(
                product=product,
                assets_root=ASSETS_ROOT,
                openai_api_key=api_key,
                log_callback=stream_log,
            )
        except Exception as e:
            stream_log(f"   ERROR: Asset resolution failed: {e}")
            product_results.append({
                "product_id": product_id,
                "product_name": product["name"],
                "error": str(e),
                "asset_reused": False,
                "output_paths": {},
                "compliance": {"overall_pass": False},
            })
            continue

        # Compose creatives
        try:
            output_paths = compose_creatives(
                product=product,
                image_path=image_path,
                brief=brief,
                outputs_root=OUTPUTS_ROOT,
                logo_path=logo_path,
                log_callback=stream_log,
            )
            all_output_paths[product_id] = output_paths
        except Exception as e:
            stream_log(f"   ERROR: Compositing failed: {e}")
            product_results.append({
                "product_id": product_id,
                "product_name": product["name"],
                "error": str(e),
                "asset_reused": asset_reused,
                "output_paths": {},
                "compliance": {"overall_pass": False},
            })
            continue

        # Compliance checks
        compliance_report = run_compliance_checks(
            product=product,
            brief=brief,
            output_paths=output_paths,
            log_callback=stream_log,
        )

        product_results.append({
            "product_id": product_id,
            "product_name": product["name"],
            "asset_reused": asset_reused,
            "image_source": image_path,
            "output_paths": output_paths,
            "compliance": compliance_report,
        })

    # Generate run report
    end_time = datetime.now()
    report = create_run_report(
        brief=brief,
        product_results=product_results,
        start_time=start_time,
        end_time=end_time,
        logs_root=LOGS_ROOT,
    )

    stream_log(f"\n{'─'*50}")
    stream_log(f"Pipeline completed in {report['duration_seconds']}s")
    stream_log(f"Report saved to logs/run_{report['run_id']}.json")

    # ── Results display ───────────────────────────────────────────────────────
    st.markdown("---")
    st.subheader("Run Report")
    st.markdown(format_report_for_display(report))

    # ── Show generated creatives ──────────────────────────────────────────────
    st.markdown("---")
    st.subheader("Generated Creatives")

    for product in brief["products"]:
        product_id = product["id"]
        if product_id not in all_output_paths:
            continue

        st.markdown(f"#### {product['name']}")
        cols = st.columns(3)
        ratio_keys = ["1x1", "9x16", "16x9"]

        for col, ratio_key in zip(cols, ratio_keys):
            img_path = all_output_paths[product_id].get(ratio_key)
            if img_path and Path(img_path).exists():
                with col:
                    st.image(img_path, caption=RATIO_LABELS[ratio_key], use_container_width=True)

    # ── Compliance summary ────────────────────────────────────────────────────
    st.markdown("---")
    st.subheader("Compliance Report")
    for result in product_results:
        compliance = result.get("compliance", {})
        overall = compliance.get("overall_pass", False)
        icon = "✅" if overall else "⚠️"

        with st.expander(f"{icon} {result['product_name']}"):
            legal = compliance.get("legal", {})
            if legal:
                st.markdown(f"**Legal check:** {'✅ PASSED' if legal.get('pass') else '⚠️ FAILED'}")
                if not legal.get("pass"):
                    st.warning(f"Flagged words: {legal.get('flagged_words', [])}")

            brand_checks = compliance.get("brand", {})
            for ratio, checks in brand_checks.items():
                if isinstance(checks, dict):
                    color_ok = checks.get("brand_color_present")
                    logo_ok = checks.get("logo_present")
                    st.markdown(f"**{ratio}** — Color: {'✅' if color_ok else '⚠️'}  Logo: {'✅' if logo_ok else ('⚠️' if logo_ok is False else '—')}")

    # Download section
    st.markdown("---")
    st.subheader("Download Outputs")
    st.info(f"All creatives saved to: `{OUTPUTS_ROOT}`\nRun log saved to: `{LOGS_ROOT}`")


# ── Footer ────────────────────────────────────────────────────────────────────
st.markdown("---")
st.caption("Creative Automation Pipeline · Built for scalable social ad campaign production · Powered by OpenAI GPT-Image & Streamlit")
