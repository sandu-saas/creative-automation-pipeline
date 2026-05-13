"""
brief_parser.py
---------------
Reads and validates the YAML campaign brief.
Returns a clean, structured Python dict for the rest of the pipeline.
"""

import yaml
from pathlib import Path


REQUIRED_BRIEF_FIELDS = ["campaign", "products", "brand"]
REQUIRED_CAMPAIGN_FIELDS = ["target_region", "target_audience", "campaign_message"]
REQUIRED_PRODUCT_FIELDS = ["id", "name", "description"]
REQUIRED_BRAND_FIELDS = ["primary_color", "logo_path"]


class BriefValidationError(Exception):
    """Raised when the campaign brief is missing required fields."""
    pass


def load_brief(brief_path: str) -> dict:
    """
    Load and validate a YAML campaign brief.

    Args:
        brief_path: Path to the .yaml brief file.

    Returns:
        Validated brief dictionary.

    Raises:
        BriefValidationError: If required fields are missing or brief is malformed.
        FileNotFoundError: If the brief file does not exist.
    """
    path = Path(brief_path)

    if not path.exists():
        raise FileNotFoundError(f"Brief file not found: {brief_path}")

    if path.suffix not in [".yaml", ".yml"]:
        raise BriefValidationError(f"Brief must be a YAML file (.yaml / .yml). Got: {path.suffix}")

    with open(path, "r", encoding="utf-8") as f:
        try:
            brief = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise BriefValidationError(f"Failed to parse YAML brief: {e}")

    if not isinstance(brief, dict):
        raise BriefValidationError("Brief must be a YAML mapping (dictionary) at the top level.")

    _validate_top_level(brief)
    _validate_campaign(brief["campaign"])
    _validate_products(brief["products"])
    _validate_brand(brief["brand"])

    return brief


# ---------------------------------------------------------------------------
# Internal validation helpers
# ---------------------------------------------------------------------------

def _validate_top_level(brief: dict):
    missing = [f for f in REQUIRED_BRIEF_FIELDS if f not in brief]
    if missing:
        raise BriefValidationError(
            f"Brief is missing top-level sections: {missing}. "
            f"Required: {REQUIRED_BRIEF_FIELDS}"
        )


def _validate_campaign(campaign: dict):
    missing = [f for f in REQUIRED_CAMPAIGN_FIELDS if f not in campaign]
    if missing:
        raise BriefValidationError(
            f"'campaign' section is missing fields: {missing}. "
            f"Required: {REQUIRED_CAMPAIGN_FIELDS}"
        )


def _validate_products(products):
    if not isinstance(products, list):
        raise BriefValidationError("'products' must be a list.")
    if len(products) < 2:
        raise BriefValidationError(
            f"At least 2 products are required. Found: {len(products)}"
        )
    for i, product in enumerate(products):
        missing = [f for f in REQUIRED_PRODUCT_FIELDS if f not in product]
        if missing:
            raise BriefValidationError(
                f"Product at index {i} is missing fields: {missing}. "
                f"Required: {REQUIRED_PRODUCT_FIELDS}"
            )


def _validate_brand(brand: dict):
    missing = [f for f in REQUIRED_BRAND_FIELDS if f not in brand]
    if missing:
        raise BriefValidationError(
            f"'brand' section is missing fields: {missing}. "
            f"Required: {REQUIRED_BRAND_FIELDS}"
        )


def get_summary(brief: dict) -> str:
    """Return a human-readable summary of the brief for display in the UI."""
    campaign = brief["campaign"]
    products = brief["products"]
    return (
        f"📍 Region: {campaign.get('target_region', 'N/A')}\n"
        f"👥 Audience: {campaign.get('target_audience', 'N/A')}\n"
        f"💬 Message: \"{campaign.get('campaign_message', 'N/A')}\"\n"
        f"🛍️ Products: {', '.join(p['name'] for p in products)}\n"
        f"🌐 Language: {campaign.get('language', 'en')}"
    )
