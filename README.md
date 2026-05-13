# Creative Automation Pipeline

A proof-of-concept pipeline that automates creative asset generation for localized social ad campaigns using GenAI. Built for a global consumer goods company launching hundreds of campaigns monthly.

---

## Quick Start

### 1. Clone the repo

```bash
git clone https://github.com/sandu-saas/creative-automation-pipeline.git
cd creative-automation-pipeline
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the app

```bash
streamlit run app.py
```

The app will open in your browser at `http://localhost:8501`.

---

## How to Use

1. Enter your **OpenAI API key** in the sidebar (used for OpenAI GPT-Image image generation).
2. Upload a **campaign brief** in YAML format — see the `briefs/` folder for examples.
3. Optionally upload **product images** to reuse instead of generating new ones.
4. Optionally upload a **brand logo** (PNG) for placement on each creative.
5. Click **Run Pipeline** and watch it execute in real time.
6. View the generated creatives and compliance report in the results section.

---

## Project Structure

```
creative-automation/
├── app.py                            # Streamlit web UI (main entry point)
├── pipeline/
│   ├── brief_parser.py               # Reads and validates YAML campaign briefs
│   ├── asset_manager.py              # Local-first asset resolution + OpenAI GPT-Image fallback
│   ├── compositor.py                 # Image resizing, cropping, and text overlay (Pillow)
│   ├── compliance_checker.py         # Brand color, logo presence, and prohibited word checks
│   └── logger.py                     # Run report generation (JSON + CSV)
├── briefs/
│   ├── campaign_southeast_asia.yaml  # Example brief: Southeast Asia market
│   └── campaign_europe.yaml          # Example brief: European market
├── assets/
│   ├── brand/logo.png                # Brand logo used in compliance checks and overlay
│   ├── product_a/                    # Pre-existing product images (optional)
│   └── product_b/
├── outputs/                          # Generated creatives, organized by product and ratio
│   └── {product_id}/
│       ├── 1x1/creative.png
│       ├── 9x16/creative.png
│       └── 16x9/creative.png
├── logs/                             # Run reports
│   ├── run_YYYY-MM-DD_HH-MM-SS.json
│   └── runs_summary.csv
├── requirements.txt
└── .gitignore
```

---

## Example Input

### Campaign Brief (YAML)

```yaml
campaign:
  target_region: "Southeast Asia"
  target_market: "Singapore, Malaysia"
  target_audience: "Urban millennials aged 25-35"
  campaign_message: "Fresh taste, every morning."
  language: "en"

products:
  - id: product_a
    name: "Morning Blend Coffee"
    description: "A smooth, rich arabica coffee blend for the modern professional"
    image: null   # null = generate via OpenAI GPT-Image

  - id: product_b
    name: "Green Tea Elixir"
    description: "Premium matcha green tea with a hint of jasmine blossom"
    image: null

brand:
  primary_color: "#1A3C5E"
  logo_path: "assets/brand/logo.png"
  prohibited_words: ["free", "guaranteed", "miracle"]
```

---

## Example Output

For each product, the pipeline produces three creatives:

| Format | Dimensions | Platform |
|---|---|---|
| 1:1 Square | 1080 x 1080 px | Instagram Feed, Facebook Feed |
| 9:16 Vertical | 1080 x 1920 px | Instagram Stories, Reels, TikTok |
| 16:9 Horizontal | 1920 x 1080 px | YouTube, Display Ads, LinkedIn |

Output folder structure:

```
outputs/
└── product_a/
    ├── 1x1/creative.png
    ├── 9x16/creative.png
    └── 16x9/creative.png
```

---

## Key Design Decisions

**1. Local-First Asset Resolution**
Before calling OpenAI GPT-Image, the pipeline checks if a matching image already exists in the `assets/` folder. This avoids unnecessary API calls — critical for cost efficiency when running hundreds of campaigns monthly.

**2. YAML for Campaign Briefs**
YAML is more human-readable than JSON, making it accessible to non-technical marketing team members who may need to author or review briefs. It also supports inline comments for documentation.

**3. Streamlit for the UI**
Streamlit provides a clean, interactive experience with minimal boilerplate. The real-time log panel shows exactly what the pipeline is doing, making it easy for non-technical stakeholders to follow along during a review.

**4. Pillow for Image Compositing**
A lightweight library with no external service dependency for resizing, cropping, and text overlay. In production, this could be replaced with a cloud-based image processing service for higher throughput.

**5. Compliance as a Non-Blocking Check**
Compliance failures are reported as warnings rather than pipeline blockers. The creative is still produced but flagged for human review. In production, this would trigger a review queue rather than stopping the pipeline.

**6. Dual Logging (JSON + CSV)**
JSON logs contain the full structured report, queryable by downstream tools or dashboards. CSV provides a rolling summary for trend analysis — directly addressing the business goal of gaining actionable insights at scale.

---

## Assumptions and Limitations

- **Image quality:** OpenAI GPT-Image generates photorealistic product images, but real campaigns would typically use approved brand photography. The pipeline is designed to prioritize real assets when available.
- **Text rendering:** Campaign messages are overlaid using system fonts. In production, brand-approved typefaces would be embedded.
- **Localization:** The pipeline supports English by default. Multi-language support via a translation API (DeepL or Google Translate) is the natural next step.
- **Logo compliance check:** Uses normalized pixel correlation, which works well for exact logo placement but may not detect partial or rotated logos. A vision model such as GPT-4o would be more robust in production.
- **Scale:** This proof of concept runs sequentially. For hundreds of campaigns, the pipeline would be parallelized and orchestrated using Celery, Airflow, or AWS Step Functions.
- **Storage:** Outputs are saved locally. Production deployment would use Azure Blob Storage, AWS S3, or Dropbox per the client's infrastructure.

---

## Production Roadmap

| Feature | Description |
|---|---|
| Cloud storage | Connect to Azure Blob, AWS S3, or Dropbox |
| Multi-language | Auto-translate campaign message via DeepL or Google Translate API |
| Bulk processing | Accept multiple briefs and run in parallel |
| REST API | Expose the pipeline as an API for integration with DAM or CMS systems |
| A/B variants | Generate multiple message variants per creative |
| Vision compliance | Use GPT-4o for more robust brand compliance checking |
| Analytics dashboard | Track campaign performance metrics and creative insights over time |

---

## Tech Stack

| Component | Technology |
|---|---|
| UI | Streamlit |
| Image generation | OpenAI OpenAI GPT-Image |
| Image processing | Pillow (PIL) |
| Brief format | YAML |
| Language | Python 3.10+ |
| Logging | JSON + CSV |

---

## License

MIT License
