"""
asset_manager.py
----------------
Resolves product images by checking local assets first,
then falling back to OpenAI image generation if nothing is found.

Design decision: Local-first lookup avoids unnecessary API calls,
reducing cost and latency — critical for a pipeline running hundreds
of campaigns per month.
"""

import base64
from pathlib import Path
from openai import OpenAI


SUPPORTED_EXTENSIONS = [".jpg", ".jpeg", ".png", ".webp"]


def resolve_asset(
    product: dict,
    assets_root: str,
    openai_api_key: str,
    log_callback=None,
) -> str:
    """
    Resolve the hero image for a product.

    Strategy:
      1. If the product brief specifies an image path and it exists → reuse it.
      2. If a matching file exists in assets/{product_id}/ folder → reuse it.
      3. Otherwise → generate a new image via OpenAI image generation and save it.

    Args:
        product:        Product dict from the parsed brief.
        assets_root:    Absolute path to the top-level assets/ folder.
        openai_api_key: OpenAI API key.
        log_callback:   Optional callable(str) for streaming log messages to the UI.

    Returns:
        Absolute path to the resolved image file.
    """
    def log(msg):
        if log_callback:
            log_callback(msg)

    product_id = product["id"]
    product_name = product["name"]
    product_desc = product.get("description", product_name)

    # ── Step 1: Check explicit image path in brief ───────────────────────────
    brief_image_path = product.get("image")
    if brief_image_path and Path(brief_image_path).exists():
        log(f"[{product_name}] Reusing existing asset: {brief_image_path}")
        return str(Path(brief_image_path).resolve())

    # ── Step 2: Scan the product's assets sub-folder ─────────────────────────
    product_asset_dir = Path(assets_root) / product_id
    if product_asset_dir.exists():
        for ext in SUPPORTED_EXTENSIONS:
            candidates = list(product_asset_dir.glob(f"*{ext}"))
            if candidates:
                chosen = str(candidates[0].resolve())
                log(f"[{product_name}] Found asset in folder: {chosen}")
                return chosen

    # ── Step 3: Generate via OpenAI image generation ─────────────────────────
    log(f"[{product_name}] No existing asset found — generating via OpenAI image generation...")
    image_path = _generate_image(
        product_id=product_id,
        product_name=product_name,
        product_desc=product_desc,
        assets_root=assets_root,
        openai_api_key=openai_api_key,
        log=log,
    )
    return image_path


def _generate_image(
    product_id: str,
    product_name: str,
    product_desc: str,
    assets_root: str,
    openai_api_key: str,
    log,
) -> str:
    """
    Generate a product hero image using OpenAI's image generation API and save it locally.
    Uses gpt-image-1-mini (fast) with gpt-image-2 as fallback.
    Response is returned as base64 and decoded directly to file.
    """
    client = OpenAI(api_key=openai_api_key)

    prompt = (
        f"Professional commercial product photography of a branded retail package of '{product_name}'. "
        f"{product_desc}. "
        "Show the product in its retail packaging — bottle, jar, can, box, or pouch as appropriate. "
        "Clean white background, studio lighting, sharp focus, high resolution, "
        "photorealistic, suitable for social media advertising. "
        "No text overlays, no watermarks, no hands."
    )

    log(f"   Prompt: \"{prompt[:80]}...\"")

    # Use current OpenAI image generation models.
    # gpt-image-1-mini is faster and cost-efficient; gpt-image-2 is the high-quality fallback.
    response = None
    models = ["gpt-image-1-mini", "gpt-image-2"]
    for i, model in enumerate(models):
        try:
            response = client.images.generate(
                model=model,
                prompt=prompt,
                size="1024x1024",
                n=1,
            )
            log(f"   Model used: {model}")
            break
        except Exception as e:
            if i < len(models) - 1:
                log(f"   {model} unavailable, trying fallback model...")
                continue
            raise

    log(f"   Image generated. Saving...")

    # New OpenAI image models return base64 — decode directly to file
    image_base64 = response.data[0].b64_json
    image_bytes = base64.b64decode(image_base64)

    # Save to assets/{product_id}/generated.png
    save_dir = Path(assets_root) / product_id
    save_dir.mkdir(parents=True, exist_ok=True)
    save_path = save_dir / "generated.png"

    with open(save_path, "wb") as f:
        f.write(image_bytes)

    log(f"   Saved generated image to: {save_path}")
    return str(save_path.resolve())
