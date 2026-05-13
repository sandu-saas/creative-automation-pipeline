"""
compliance_checker.py
---------------------
Runs brand and legal compliance checks on generated creatives.

Brand checks:
  • Verifies brand primary color is present in the output image (within tolerance)
  • Verifies logo is present in the output image (pixel region comparison)

Legal checks:
  • Scans campaign message for prohibited/flagged words defined in the brief
  • Case-insensitive, partial-word matching

Design decision: These checks run AFTER generation so the pipeline always
produces output — failures are reported as warnings, not blockers.
In production, a failed compliance check would trigger a human review queue.
"""

from PIL import Image
import numpy as np
from pathlib import Path


def run_compliance_checks(
    product: dict,
    brief: dict,
    output_paths: dict,
    log_callback=None,
) -> dict:
    """
    Run all compliance checks for a product's generated creatives.

    Args:
        product:      Product dict from the parsed brief.
        brief:        Full parsed brief.
        output_paths: Dict of ratio_key → output image path.
        log_callback: Optional callable(str) for UI streaming.

    Returns:
        Compliance report dict with pass/fail for each check.
    """
    def log(msg):
        if log_callback:
            log_callback(msg)

    brand = brief.get("brand", {})
    campaign = brief.get("campaign", {})
    product_name = product["name"]

    report = {
        "product_id": product["id"],
        "product_name": product_name,
        "legal": {},
        "brand": {},
        "overall_pass": True,
    }

    log(f"\nRunning compliance checks for [{product_name}]...")

    # ── Legal Check: Prohibited Words ────────────────────────────────────────
    prohibited_words = brand.get("prohibited_words", [])
    campaign_message = campaign.get("campaign_message", "")
    legal_result = _check_prohibited_words(campaign_message, prohibited_words)
    report["legal"] = legal_result

    if legal_result["pass"]:
        log("   ✅ Legal check: PASSED — no prohibited words found")
    else:
        flagged = legal_result["flagged_words"]
        log(f"   ⚠️  Legal check: FAILED — flagged words: {flagged}")
        report["overall_pass"] = False

    # ── Brand Checks on each output image ───────────────────────────────────
    primary_color_hex = brand.get("primary_color", "")
    logo_path = brand.get("logo_path", "")

    brand_results = {}
    for ratio_key, img_path in output_paths.items():
        if not Path(img_path).exists():
            continue

        ratio_report = {}

        # Color check
        if primary_color_hex:
            color_pass = _check_brand_color(img_path, primary_color_hex)
            ratio_report["brand_color_present"] = color_pass
            status = "✅" if color_pass else "⚠️ "
            log(f"   {status} [{ratio_key}] Brand color check: {'PASSED' if color_pass else 'FAILED'}")
            if not color_pass:
                report["overall_pass"] = False

        # Logo check
        if logo_path and Path(logo_path).exists():
            logo_pass = _check_logo_presence(img_path, logo_path)
            ratio_report["logo_present"] = logo_pass
            status = "✅" if logo_pass else "⚠️ "
            log(f"   {status} [{ratio_key}] Logo presence check: {'PASSED' if logo_pass else 'FAILED'}")
            if not logo_pass:
                report["overall_pass"] = False
        else:
            ratio_report["logo_present"] = None  # Not checked — no logo provided

        brand_results[ratio_key] = ratio_report

    report["brand"] = brand_results

    overall = "ALL CHECKS PASSED" if report["overall_pass"] else "SOME CHECKS FAILED — review required"
    log(f"   Compliance result: {overall}")

    return report


# ---------------------------------------------------------------------------
# Internal check functions
# ---------------------------------------------------------------------------

def _check_prohibited_words(text: str, prohibited_words: list) -> dict:
    """
    Scan text for any prohibited words (case-insensitive).
    """
    text_lower = text.lower()
    flagged = [w for w in prohibited_words if w.lower() in text_lower]
    return {
        "pass": len(flagged) == 0,
        "checked_text": text,
        "prohibited_words_list": prohibited_words,
        "flagged_words": flagged,
    }


def _check_brand_color(image_path: str, hex_color: str, tolerance: int = 40) -> bool:
    """
    Check if the brand's primary color appears in the image.
    Uses a pixel-sampling approach with color tolerance.

    Args:
        image_path: Path to the output image.
        hex_color:  Brand primary color as '#RRGGBB'.
        tolerance:  Acceptable deviation per channel (0–255).

    Returns:
        True if brand color found in at least 1% of sampled pixels.
    """
    try:
        target_r, target_g, target_b = _hex_to_rgb(hex_color)
        img = Image.open(image_path).convert("RGB")

        # Sample every 10th pixel for performance
        pixels = np.array(img)
        sampled = pixels[::10, ::10]

        r, g, b = sampled[:, :, 0], sampled[:, :, 1], sampled[:, :, 2]
        matches = (
            (np.abs(r.astype(int) - target_r) <= tolerance) &
            (np.abs(g.astype(int) - target_g) <= tolerance) &
            (np.abs(b.astype(int) - target_b) <= tolerance)
        )

        match_ratio = matches.sum() / matches.size
        return match_ratio >= 0.01  # At least 1% of pixels match

    except Exception:
        return False


def _check_logo_presence(image_path: str, logo_path: str, threshold: float = 0.70) -> bool:
    """
    Check if the logo appears in the image using template matching simulation.
    Uses a simplified approach: compare a downscaled logo patch against
    the top-right corner region of the output image.

    Args:
        image_path:  Path to the generated creative.
        logo_path:   Path to the brand logo PNG.
        threshold:   Similarity threshold (0–1). Default: 0.70.

    Returns:
        True if a logo-like region is detected.
    """
    try:
        creative = Image.open(image_path).convert("RGB")
        logo = Image.open(logo_path).convert("RGB")

        cw, ch = creative.size

        # Check top-right corner region (where we place the logo)
        margin = int(cw * 0.03)
        logo_w = int(cw * 0.12)
        logo_h = int(logo.height * (logo_w / logo.width))

        region_x = cw - logo_w - margin
        region_y = margin
        region = creative.crop((region_x, region_y, region_x + logo_w, region_y + logo_h))

        # Resize logo to match expected placement size
        logo_resized = logo.resize((logo_w, logo_h), Image.LANCZOS)

        # Compare pixel arrays (normalized correlation)
        region_arr = np.array(region).astype(float)
        logo_arr = np.array(logo_resized).astype(float)

        if region_arr.shape != logo_arr.shape:
            return False

        # Normalized cross-correlation
        region_norm = region_arr - region_arr.mean()
        logo_norm = logo_arr - logo_arr.mean()

        numerator = (region_norm * logo_norm).sum()
        denominator = (
            np.sqrt((region_norm ** 2).sum()) *
            np.sqrt((logo_norm ** 2).sum())
        )

        similarity = numerator / denominator if denominator != 0 else 0
        return similarity >= threshold

    except Exception:
        return False


def _hex_to_rgb(hex_color: str) -> tuple:
    """Convert '#RRGGBB' to (R, G, B) tuple."""
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
