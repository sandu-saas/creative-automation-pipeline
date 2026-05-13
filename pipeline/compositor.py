"""
compositor.py
-------------
Takes a resolved product image and produces campaign creatives
in three aspect ratios with the campaign message overlaid.

Aspect Ratios:
  • 1:1   → 1080×1080px  (Instagram/Facebook Feed)
  • 9:16  → 1080×1920px  (Stories, Reels, TikTok)
  • 16:9  → 1920×1080px  (YouTube, Display Ads, LinkedIn)
"""

from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import textwrap


# Canvas sizes per aspect ratio
ASPECT_RATIOS = {
    "1x1":  (1080, 1080),
    "9x16": (1080, 1920),
    "16x9": (1920, 1080),
}

# Social media labels (shown in logs / UI)
RATIO_LABELS = {
    "1x1":  "Square (Instagram/Facebook Feed)",
    "9x16": "Vertical (Stories / Reels / TikTok)",
    "16x9": "Horizontal (YouTube / Display / LinkedIn)",
}


def compose_creatives(
    product: dict,
    image_path: str,
    brief: dict,
    outputs_root: str,
    logo_path: str = None,
    log_callback=None,
) -> dict:
    """
    Generate all aspect-ratio variants for a product.

    Args:
        product:      Product dict from brief.
        image_path:   Path to the resolved hero image.
        brief:        Full parsed brief (for campaign message, brand colors).
        outputs_root: Root outputs/ folder.
        logo_path:    Optional path to brand logo PNG.
        log_callback: Optional callable(str) for UI streaming logs.

    Returns:
        Dict mapping ratio key → output file path.
    """
    def log(msg):
        if log_callback:
            log_callback(msg)

    product_id = product["id"]
    product_name = product["name"]
    campaign = brief["campaign"]
    brand = brief.get("brand", {})

    message = campaign.get("campaign_message", "")
    brand_color_hex = brand.get("primary_color", "#1A3C5E")
    brand_color_rgb = _hex_to_rgb(brand_color_hex)

    output_paths = {}

    for ratio_key, (canvas_w, canvas_h) in ASPECT_RATIOS.items():
        log(f"   Composing {ratio_key} ({RATIO_LABELS[ratio_key]})...")

        # ── Load and fit the hero image ──────────────────────────────────────
        hero = Image.open(image_path).convert("RGBA")
        hero = _smart_crop(hero, canvas_w, canvas_h)

        # ── Create canvas ────────────────────────────────────────────────────
        canvas = Image.new("RGBA", (canvas_w, canvas_h), (255, 255, 255, 255))
        canvas.paste(hero, (0, 0))

        # ── Add gradient overlay for text readability ─────────────────────────
        canvas = _add_gradient_overlay(canvas, canvas_w, canvas_h, brand_color_rgb)

        # ── Overlay product name and campaign message ─────────────────────────
        canvas = _overlay_text(canvas, product_name, message, canvas_w, canvas_h)

        # ── Overlay logo (if available) ───────────────────────────────────────
        if logo_path and Path(logo_path).exists():
            canvas = _overlay_logo(canvas, logo_path, canvas_w, canvas_h)

        # ── Save output ───────────────────────────────────────────────────────
        out_dir = Path(outputs_root) / product_id / ratio_key
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "creative.png"

        canvas = canvas.convert("RGB")
        canvas.save(str(out_path), "PNG", quality=95)
        output_paths[ratio_key] = str(out_path)
        log(f"      Saved: {out_path}")

    return output_paths


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _smart_crop(image: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """
    Resize and center-crop an image to fill the target canvas exactly.
    Preserves aspect ratio — no stretching.
    """
    orig_w, orig_h = image.size
    scale = max(target_w / orig_w, target_h / orig_h)
    new_w = int(orig_w * scale)
    new_h = int(orig_h * scale)
    image = image.resize((new_w, new_h), Image.LANCZOS)

    # Center crop
    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    image = image.crop((left, top, left + target_w, top + target_h))
    return image


def _add_gradient_overlay(
    canvas: Image.Image, w: int, h: int, brand_rgb: tuple
) -> Image.Image:
    """
    Add a semi-transparent gradient at the bottom of the canvas
    so white text is readable on any background.
    """
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    gradient_height = int(h * 0.45)  # bottom 45%
    r, g, b = brand_rgb

    for y in range(gradient_height):
        alpha = int(210 * (y / gradient_height))
        draw.line(
            [(0, h - gradient_height + y), (w, h - gradient_height + y)],
            fill=(r, g, b, alpha),
        )

    return Image.alpha_composite(canvas, overlay)


def _overlay_text(
    canvas: Image.Image, product_name: str, message: str, w: int, h: int
) -> Image.Image:
    """
    Draw the product name and campaign message on the canvas.
    Product name appears above the campaign message at the bottom of the creative.
    """
    draw = ImageDraw.Draw(canvas)

    # Font sizes relative to canvas width
    name_font_size = max(48, w // 14)
    msg_font_size  = max(36, w // 20)

    name_font = _load_font(name_font_size)
    msg_font  = _load_font(msg_font_size)

    # Wrap campaign message
    max_chars = max(20, w // (msg_font_size // 2))
    wrapped_msg = textwrap.fill(message, width=max_chars)
    msg_lines = wrapped_msg.split("\n")

    name_line_h = name_font_size + 10
    msg_line_h  = msg_font_size + 10

    total_text_h = name_line_h + (len(msg_lines) * msg_line_h) + 16

    # Position: bottom center, above the 8% margin
    margin_bottom = int(h * 0.08)
    start_y = h - margin_bottom - total_text_h

    def draw_line(text, font, y):
        bbox = draw.textbbox((0, 0), text, font=font)
        text_w = bbox[2] - bbox[0]
        x = (w - text_w) // 2
        # Drop shadow
        draw.text((x + 3, y + 3), text, font=font, fill=(0, 0, 0, 200))
        # White text
        draw.text((x, y), text, font=font, fill=(255, 255, 255, 255))

    # Draw product name
    draw_line(product_name, name_font, start_y)

    # Draw campaign message lines below
    for i, line in enumerate(msg_lines):
        draw_line(line, msg_font, start_y + name_line_h + 16 + i * msg_line_h)

    return canvas


def _overlay_logo(
    canvas: Image.Image, logo_path: str, canvas_w: int, canvas_h: int
) -> Image.Image:
    """
    Place the brand logo in the top-right corner of the creative.
    """
    logo = Image.open(logo_path).convert("RGBA")

    # Scale logo to ~12% of canvas width
    logo_w = int(canvas_w * 0.12)
    ratio = logo_w / logo.width
    logo_h = int(logo.height * ratio)
    logo = logo.resize((logo_w, logo_h), Image.LANCZOS)

    margin = int(canvas_w * 0.03)
    x = canvas_w - logo_w - margin
    y = margin

    canvas.paste(logo, (x, y), logo)
    return canvas


def _load_font(size: int) -> ImageFont.ImageFont:
    """
    Try to load a bold system font across Mac, Linux, and Windows.
    Falls back to Pillow's default only as a last resort.
    """
    font_candidates = [
        # Mac
        "/System/Library/Fonts/Helvetica.ttc",
        "/Library/Fonts/Arial Bold.ttf",
        "/Library/Fonts/Arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        # Linux
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        # Windows
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    for path in font_candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    # Last resort — Pillow default (small but always available)
    return ImageFont.load_default()


def _hex_to_rgb(hex_color: str) -> tuple:
    """Convert '#RRGGBB' to (R, G, B) tuple."""
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
