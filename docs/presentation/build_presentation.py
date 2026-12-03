"""
Script to generate the master 10-slide PowerPoint presentation, PDF export,
and 5-minute speaker script for TEDMind (Infosys Springboard 7.0).
"""

import os
import sys
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE

# Paths
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DOCS_DIR = os.path.join(REPO_ROOT, "docs")
SCREENSHOTS_DIR = os.path.join(DOCS_DIR, "screenshots")
PLOTS_DIR = os.path.join(REPO_ROOT, "Module_5_Evaluation_Metrics", "results", "plots")
OUTPUT_DIR = os.path.join(DOCS_DIR, "presentation")

PPTX_PATH = os.path.join(OUTPUT_DIR, "TEDMind_Final_Presentation.pptx")
PDF_PATH = os.path.join(OUTPUT_DIR, "TEDMind_Final_Presentation.pdf")
DOCX_PATH = os.path.join(OUTPUT_DIR, "TEDMind_5_Minute_Speaker_Script.docx")
MD_PATH = os.path.join(OUTPUT_DIR, "TEDMind_5_Minute_Speaker_Script.md")

# Brand Colors
CLR_DARK_BG = RGBColor(15, 23, 42)      # Slate 900
CLR_DARK_CARD = RGBColor(30, 41, 59)    # Slate 800
CLR_LIGHT_BG = RGBColor(248, 250, 252)  # Slate 50
CLR_WHITE = RGBColor(255, 255, 255)
CLR_TED_RED = RGBColor(230, 43, 30)     # TED Primary Red
CLR_TEXT_DARK = RGBColor(15, 23, 42)    # Slate 900
CLR_TEXT_MUTED = RGBColor(71, 85, 105)  # Slate 600
CLR_BORDER = RGBColor(226, 232, 240)    # Slate 200
CLR_CARD_BG = RGBColor(255, 255, 255)   # White
CLR_ACCENT_BLUE = RGBColor(37, 99, 235) # Blue 600
CLR_ACCENT_GREEN = RGBColor(5, 150, 105)# Emerald 600
CLR_ACCENT_PURPLE = RGBColor(124, 58, 237) # Violet 600

def set_slide_background(slide, color):
    background = slide.background
    fill = background.fill
    fill.solid()
    fill.fore_color.rgb = color

def add_header(slide, module_tag, title_text, subtitle_text):
    # Header container
    tb = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(11.7), Inches(1.1))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
    
    # Tag / Pill
    p0 = tf.paragraphs[0]
    p0.text = module_tag.upper()
    p0.font.name = "Segoe UI"
    p0.font.size = Pt(10)
    p0.font.bold = True
    p0.font.color.rgb = CLR_TED_RED
    p0.space_after = Pt(2)
    
    # Title
    p1 = tf.add_paragraph()
    p1.text = title_text
    p1.font.name = "Segoe UI"
    p1.font.size = Pt(22)
    p1.font.bold = True
    p1.font.color.rgb = CLR_TEXT_DARK
    p1.space_after = Pt(3)
    
    # Subtitle
    p2 = tf.add_paragraph()
    p2.text = subtitle_text
    p2.font.name = "Segoe UI"
    p2.font.size = Pt(12)
    p2.font.color.rgb = CLR_TEXT_MUTED

def add_card(slide, left, top, width, height, bg_color=CLR_CARD_BG, border_color=CLR_BORDER):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = bg_color
    if border_color:
        shape.line.color.rgb = border_color
        shape.line.width = Pt(1.5)
    else:
        shape.line.fill.background()
    return shape

def build_presentation():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]
    
    # =========================================================================
    # SLIDE 1: Title Slide (Dark Slate Theme)
    # =========================================================================
    s1 = prs.slides.add_slide(blank_layout)
    set_slide_background(s1, CLR_DARK_BG)
    
    # Accent top border line
    top_line = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.12))
    top_line.fill.solid()
    top_line.fill.fore_color.rgb = CLR_TED_RED
    top_line.line.fill.background()
    
    # Main Title Box
    t_box = s1.shapes.add_textbox(Inches(1.0), Inches(1.5), Inches(11.333), Inches(3.2))
    tf1 = t_box.text_frame
    tf1.word_wrap = True
    
    p = tf1.paragraphs[0]
    p.text = "TEDMind"
    p.font.name = "Segoe UI"
    p.font.size = Pt(44)
    p.font.bold = True
    p.font.color.rgb = CLR_TED_RED
    
    p = tf1.add_paragraph()
    p.text = "Personalized TED Talks Recommendation System Using Machine Learning"
    p.font.name = "Segoe UI"
    p.font.size = Pt(28)
    p.font.bold = True
    p.font.color.rgb = CLR_WHITE
    p.space_after = Pt(12)
    
    p = tf1.add_paragraph()
    p.text = "Discover. Focus. Learn. Grow."
    p.font.name = "Segoe UI"
    p.font.size = Pt(18)
    p.font.italic = True
    p.font.color.rgb = RGBColor(148, 163, 184)
    p.space_after = Pt(16)
    
    p = tf1.add_paragraph()
    p.text = "A multi-signal AI discovery & pedagogical progression engine harmonizing lexical TF-IDF, dense contextual Sentence-BERT embeddings, and Maximal Marginal Relevance diversity re-ranking."
    p.font.name = "Segoe UI"
    p.font.size = Pt(13)
    p.font.color.rgb = RGBColor(203, 213, 225)
    
    # Bottom Metadata Card
    add_card(s1, Inches(1.0), Inches(5.1), Inches(11.333), Inches(1.6), bg_color=CLR_DARK_CARD, border_color=RGBColor(51, 65, 85))
    mb = s1.shapes.add_textbox(Inches(1.3), Inches(5.3), Inches(10.7), Inches(1.2))
    mtf = mb.text_frame
    mtf.word_wrap = True
    
    p = mtf.paragraphs[0]
    p.text = "INFOSYS SPRINGBOARD INTERNSHIP 7.0 — FINAL PROJECT PRESENTATION"
    p.font.name = "Segoe UI"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = CLR_TED_RED
    p.space_after = Pt(6)
    
    p = mtf.add_paragraph()
    p.text = "Author / Student Intern: S Koushick        |        Target Evaluation: November 2026        |        Domain: AI & Recommender Systems"
    p.font.name = "Segoe UI"
    p.font.size = Pt(13)
    p.font.color.rgb = CLR_WHITE
    p.space_after = Pt(4)
    
    p = mtf.add_paragraph()
    p.text = "Status: Modules 1–8 Audited & UI Showcase Integrated    •    178 / 178 Automated Tests Passing (100% Pass Rate)"
    p.font.name = "Segoe UI"
    p.font.size = Pt(11)
    p.font.color.rgb = RGBColor(52, 211, 153)
    
    # =========================================================================
    # SLIDE 2: Problem Statement
    # =========================================================================
    s2 = prs.slides.add_slide(blank_layout)
    set_slide_background(s2, CLR_LIGHT_BG)
    add_header(s2, "Context & Motivation", "The Information Discovery Challenge in Educational Streaming",
               "Why standard video discovery engines fail purposeful, goal-oriented learners.")
    
    # 3 Cards for Problems
    problems = [
        ("Catalog Choice Paralysis",
         "The TED catalog contains 2,550+ multi-disciplinary presentations spanning science, design, global issues, and technology. Viewers experience severe cognitive overload trying to identify coherent study tracks.",
         "Friction: Overwhelming catalog size, scattered topics, and unfocused browsing.", CLR_TED_RED),
        ("Vocabulary Mismatch & Drift",
         "Keyword search retrieves only literal word matches, missing conceptually related talks that use alternative vocabularies, academic phrasing, or synonymous terminology.",
         "Friction: Keyword queries miss up to 50% of thematically relevant talks.", CLR_ACCENT_BLUE),
        ("Filter Bubbles & Lack of Progression",
         "Traditional content recommenders over-recommend identical topics, creating echo chambers without diversity. Furthermore, videos are treated as isolated items without evaluating cognitive complexity.",
         "Friction: Redundant recommendations with zero pedagogical roadmap.", CLR_ACCENT_PURPLE),
    ]
    
    for i, (title, desc, friction, clr) in enumerate(problems):
        c_left = Inches(0.8 + i * 4.0)
        c_top = Inches(1.8)
        c_w = Inches(3.7)
        c_h = Inches(4.9)
        add_card(s2, c_left, c_top, c_w, c_h)
        
        # Color accent strip on top of card
        strip = s2.shapes.add_shape(MSO_SHAPE.RECTANGLE, c_left + Inches(0.2), c_top, c_w - Inches(0.4), Inches(0.08))
        strip.fill.solid()
        strip.fill.fore_color.rgb = clr
        strip.line.fill.background()
        
        tb = s2.shapes.add_textbox(c_left + Inches(0.3), c_top + Inches(0.3), c_w - Inches(0.6), c_h - Inches(0.6))
        tf = tb.text_frame
        tf.word_wrap = True
        
        p = tf.paragraphs[0]
        p.text = f"0{i+1}. {title}"
        p.font.name = "Segoe UI"
        p.font.size = Pt(17)
        p.font.bold = True
        p.font.color.rgb = CLR_TEXT_DARK
        p.space_after = Pt(14)
        
        p = tf.add_paragraph()
        p.text = desc
        p.font.name = "Segoe UI"
        p.font.size = Pt(12)
        p.font.color.rgb = CLR_TEXT_MUTED
        p.space_after = Pt(16)
        
        p = tf.add_paragraph()
        p.text = friction
        p.font.name = "Segoe UI"
        p.font.size = Pt(11)
        p.font.bold = True
        p.font.color.rgb = clr

    # =========================================================================
    # SLIDE 3: Objectives & High-Level Solution
    # =========================================================================
    s3 = prs.slides.add_slide(blank_layout)
    set_slide_background(s3, CLR_LIGHT_BG)
    add_header(s3, "System Vision & Core Objectives", "TEDMind: An Intelligent, Goal-Oriented Learning Platform",
               "Transforming passive video consumption into an intentional, explainable educational trajectory.")
    
    # Left Card: Solution Overview
    add_card(s3, Inches(0.8), Inches(1.8), Inches(5.6), Inches(5.0))
    tb_l = s3.shapes.add_textbox(Inches(1.1), Inches(2.0), Inches(5.0), Inches(4.5))
    tf_l = tb_l.text_frame
    tf_l.word_wrap = True
    
    p = tf_l.paragraphs[0]
    p.text = "The TEDMind Solution"
    p.font.name = "Segoe UI"
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = CLR_TED_RED
    p.space_after = Pt(12)
    
    points_l = [
        ("Multi-Signal Hybrid Blending", "Harmonizes exact lexical keyword matching (TF-IDF) with dense contextual semantic embeddings (Sentence-BERT)."),
        ("Maximal Marginal Relevance (MMR)", "Algorithmic diversification ensuring broad, interdisciplinary learning slates without topic monotony."),
        ("Explainable AI (XAI) Rationales", "Transparent justifications for every suggested talk (shared themes, speaker affinity, cosine affinity scores)."),
        ("Pedagogical Progression", "Classifies presentations into foundational, intermediate, and specialized stages to structure coherent study paths."),
    ]
    for h, b in points_l:
        p = tf_l.add_paragraph()
        p.text = f"• {h}: "
        p.font.bold = True
        p.font.size = Pt(12)
        p.font.color.rgb = CLR_TEXT_DARK
        run = p.add_run()
        run.text = b
        run.font.bold = False
        run.font.color.rgb = CLR_TEXT_MUTED
        p.space_after = Pt(8)
        
    # Right Card: Target Users & Workflow
    add_card(s3, Inches(6.8), Inches(1.8), Inches(5.7), Inches(5.0))
    tb_r = s3.shapes.add_textbox(Inches(7.1), Inches(2.0), Inches(5.1), Inches(4.5))
    tf_r = tb_r.text_frame
    tf_r.word_wrap = True
    
    p = tf_r.paragraphs[0]
    p.text = "Target Users & Core Workflow"
    p.font.name = "Segoe UI"
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = CLR_ACCENT_BLUE
    p.space_after = Pt(12)
    
    workflow_steps = [
        ("1. Input Flexibility", "Learners specify curiosity prompts, select seed talks, or define topic interest profiles."),
        ("2. Real-Time Retrieval", "Sub-60ms vector similarity ranking across 2,550 talks with negative feedback filtering."),
        ("3. Diversified Slates", "MMR re-ranks the candidate pool, expanding interdisciplinary perspective (+20.6% diversity)."),
        ("4. Track & Progress", "Dwell-time heartbeat telemetry, custom playlists, and zero-loss progress synchronization."),
    ]
    for h, b in workflow_steps:
        p = tf_r.add_paragraph()
        p.text = f"{h}: "
        p.font.bold = True
        p.font.size = Pt(12)
        p.font.color.rgb = CLR_TEXT_DARK
        run = p.add_run()
        run.text = b
        run.font.bold = False
        run.font.color.rgb = CLR_TEXT_MUTED
        p.space_after = Pt(10)

    # =========================================================================
    # SLIDE 4: Dataset & Data Collection (Modules 1 & 2)
    # =========================================================================
    s4 = prs.slides.add_slide(blank_layout)
    set_slide_background(s4, CLR_LIGHT_BG)
    add_header(s4, "Modules 1 & 2: Data Collection & Preprocessing", "Curated Dataset Architecture & Robust Text Sanitization",
               "Building a clean, noise-free foundation across 2,550 verified TED presentations.")
    
    # Left Card: Dataset Breakdown
    add_card(s4, Inches(0.8), Inches(1.8), Inches(5.6), Inches(5.0))
    tb_d = s4.shapes.add_textbox(Inches(1.1), Inches(2.0), Inches(5.0), Inches(4.5))
    tf_d = tb_d.text_frame
    tf_d.word_wrap = True
    
    p = tf_d.paragraphs[0]
    p.text = "Dataset Characteristics"
    p.font.name = "Segoe UI"
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = CLR_TEXT_DARK
    p.space_after = Pt(10)
    
    d_points = [
        ("Total Presentations", "2,550 curated presentations published between 2006 and 2020."),
        ("Source Files", "Raw metadata in ted_main.csv merged with complete speech transcripts in transcripts.csv."),
        ("Key Attributes Ingested", "talk_id, title, speaker_1, description, tags, duration, views, published_date, related_talks, transcript."),
        ("Catalog Integrity", "All 2,550 talks validated with 0 missing IDs; related_talks cleaned of out-of-catalog IDs and self-references."),
        ("Viewing Metrics", "Mean duration: 824.7s (~13.7 min) | Mean views: 1.69M views per presentation."),
    ]
    for h, b in d_points:
        p = tf_d.add_paragraph()
        p.text = f"• {h}: "
        p.font.bold = True
        p.font.size = Pt(12)
        p.font.color.rgb = CLR_TEXT_DARK
        run = p.add_run()
        run.text = b
        run.font.bold = False
        run.font.color.rgb = CLR_TEXT_MUTED
        p.space_after = Pt(6)
        
    # Right Card: Preprocessing & Noise Sanitization
    add_card(s4, Inches(6.8), Inches(1.8), Inches(5.7), Inches(5.0))
    tb_p = s4.shapes.add_textbox(Inches(7.1), Inches(2.0), Inches(5.1), Inches(4.5))
    tf_p = tb_p.text_frame
    tf_p.word_wrap = True
    
    p = tf_p.paragraphs[0]
    p.text = "Text Sanitization & Content Soup"
    p.font.name = "Segoe UI"
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = CLR_ACCENT_GREEN
    p.space_after = Pt(10)
    
    p_points = [
        ("Audio/Stage Cue Stripping", "Regular expressions systematically removed non-linguistic audience noise from transcripts: (Laughter), (Applause), (Cheering), (Music)."),
        ("Unicode & HTML Entity Normalization", "Converted typographic quotes, em-dashes, and decoded unescaped HTML entities (&amp;, &quot;) into clean standard UTF-8."),
        ("Missing Transcript Handling", "83 talks lacked verbatim speech transcripts. Rather than dropping valid talks, a high-density fallback content soup was generated."),
        ("Weighted Content Soup Formulation", "Formulated a specialized composite string maximizing feature density:\nSoup = Title × 2 + Speaker + Tags × 3 + Description × 2 + Transcript"),
    ]
    for h, b in p_points:
        p = tf_p.add_paragraph()
        p.text = f"✔ {h}: "
        p.font.bold = True
        p.font.size = Pt(12)
        p.font.color.rgb = CLR_TEXT_DARK
        run = p.add_run()
        run.text = b
        run.font.bold = False
        run.font.color.rgb = CLR_TEXT_MUTED
        p.space_after = Pt(6)

    # =========================================================================
    # SLIDE 5: Feature Engineering & Vectorization (Module 3)
    # =========================================================================
    s5 = prs.slides.add_slide(blank_layout)
    set_slide_background(s5, CLR_LIGHT_BG)
    add_header(s5, "Module 3: Feature Engineering & Vectorization", "Dual-Space Representation: Lexical TF-IDF & Dense Semantic S-BERT",
               "Capturing both exact technical keywords and deep contextual concept affinity.")
    
    # 2 Comparison Columns
    # Left: Lexical TF-IDF
    add_card(s5, Inches(0.8), Inches(1.8), Inches(5.6), Inches(5.0))
    tb_v1 = s5.shapes.add_textbox(Inches(1.1), Inches(2.0), Inches(5.0), Inches(4.5))
    tf_v1 = tb_v1.text_frame
    tf_v1.word_wrap = True
    
    p = tf_v1.paragraphs[0]
    p.text = "Sparse Lexical Space (TF-IDF)"
    p.font.name = "Segoe UI"
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = CLR_ACCENT_BLUE
    p.space_after = Pt(10)
    
    v1_points = [
        ("Dimensionality", "44,613 sparse n-gram features (unigrams & bigrams)."),
        ("Weighting Scheme", "Sublinear term frequency (1 + log(tf)) with smooth inverse document frequency."),
        ("Primary Advantage", "Exceptional precision on exact terminology, specialized medical/scientific jargon, speaker names, and direct keyword queries."),
        ("L2 Normalization", "Unit-normalized feature vectors; cosine similarity computes in <30ms via sparse inner dot product."),
        ("Storage Artifact", "Serialized as data/tfidf_matrix.npz (SciPy Compressed Sparse Row matrix)."),
    ]
    for h, b in v1_points:
        p = tf_v1.add_paragraph()
        p.text = f"• {h}: "
        p.font.bold = True
        p.font.size = Pt(12)
        p.font.color.rgb = CLR_TEXT_DARK
        run = p.add_run()
        run.text = b
        run.font.bold = False
        run.font.color.rgb = CLR_TEXT_MUTED
        p.space_after = Pt(6)
        
    # Right: Dense Semantic S-BERT
    add_card(s5, Inches(6.8), Inches(1.8), Inches(5.7), Inches(5.0))
    tb_v2 = s5.shapes.add_textbox(Inches(7.1), Inches(2.0), Inches(5.1), Inches(4.5))
    tf_v2 = tb_v2.text_frame
    tf_v2.word_wrap = True
    
    p = tf_v2.paragraphs[0]
    p.text = "Dense Semantic Space (Sentence-BERT)"
    p.font.name = "Segoe UI"
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = CLR_ACCENT_PURPLE
    p.space_after = Pt(10)
    
    v2_points = [
        ("Underlying Transformer", "Pretrained sentence-transformers/all-MiniLM-L6-v2 model."),
        ("Dimensionality", "384 dense continuous semantic dimensions."),
        ("Primary Advantage", "Solves vocabulary mismatch. Understands conceptual synonyms, abstract philosophical themes, and semantic paraphrasing."),
        ("L2 Normalization", "Unit-normalized embedding matrix; dense dot product evaluates similarity in <25ms."),
        ("Storage Artifact", "Precomputed and serialized in data/sbert_embeddings.npy (NumPy float32 matrix)."),
    ]
    for h, b in v2_points:
        p = tf_v2.add_paragraph()
        p.text = f"• {h}: "
        p.font.bold = True
        p.font.size = Pt(12)
        p.font.color.rgb = CLR_TEXT_DARK
        run = p.add_run()
        run.text = b
        run.font.bold = False
        run.font.color.rgb = CLR_TEXT_MUTED
        p.space_after = Pt(6)

    # =========================================================================
    # SLIDE 6: Recommendation Engine & Diversification (Module 4)
    # =========================================================================
    s6 = prs.slides.add_slide(blank_layout)
    set_slide_background(s6, CLR_LIGHT_BG)
    add_header(s6, "Module 4: Recommendation Engine", "Multi-Signal Hybrid Blending & MMR Diversity Re-Ranking",
               "Uniting sparse precision, dense semantics, and algorithmic diversity optimization.")
    
    # Left Card: Hybrid Fusion Formula
    add_card(s6, Inches(0.8), Inches(1.8), Inches(5.6), Inches(5.0))
    tb_h = s6.shapes.add_textbox(Inches(1.1), Inches(2.0), Inches(5.0), Inches(4.5))
    tf_h = tb_h.text_frame
    tf_h.word_wrap = True
    
    p = tf_h.paragraphs[0]
    p.text = "Multi-Signal Score Fusion"
    p.font.name = "Segoe UI"
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = CLR_TED_RED
    p.space_after = Pt(8)
    
    p = tf_h.add_paragraph()
    p.text = "S_hybrid = 0.40·S_tfidf + 0.40·S_sbert + 0.20·S_cf + Boost_tags"
    p.font.name = "Consolas"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = CLR_TEXT_DARK
    p.space_after = Pt(12)
    
    h_points = [
        ("TF-IDF Weight (0.40 / 0.50 cold)", "Anchors recommendations on explicit keyword and terminology agreement."),
        ("S-BERT Weight (0.40 / 0.50 cold)", "Drives thematic, conceptual, and philosophical continuity via MiniLM."),
        ("CF Fallback & Sync (0.20)", "Auto-normalizes to 0.50 TF-IDF + 0.50 S-BERT until DB interactions grow."),
        ("Topical Interest Boost (<=0.30)", "Additive tag bonus for explicit user topic preferences & onboarding."),
        ("Negative Feedback Exclusion", "Dynamically filters out presentations marked as disliked by the user."),
    ]
    for h, b in h_points:
        p = tf_h.add_paragraph()
        p.text = f"• {h}: "
        p.font.bold = True
        p.font.size = Pt(12)
        p.font.color.rgb = CLR_TEXT_DARK
        run = p.add_run()
        run.text = b
        run.font.bold = False
        run.font.color.rgb = CLR_TEXT_MUTED
        p.space_after = Pt(5)
        
    # Right Card: MMR Diversification
    add_card(s6, Inches(6.8), Inches(1.8), Inches(5.7), Inches(5.0))
    tb_m = s6.shapes.add_textbox(Inches(7.1), Inches(2.0), Inches(5.1), Inches(4.5))
    tf_m = tb_m.text_frame
    tf_m.word_wrap = True
    
    p = tf_m.paragraphs[0]
    p.text = "Maximal Marginal Relevance (MMR)"
    p.font.name = "Segoe UI"
    p.font.size = Pt(18)
    p.font.bold = True
    p.font.color.rgb = CLR_ACCENT_GREEN
    p.space_after = Pt(8)
    
    p = tf_m.add_paragraph()
    p.text = "MMR = argmax [ λ·Rel(d_i, q) - (1-λ)·max Sim(d_i, d_j) ]"
    p.font.name = "Consolas"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = CLR_TEXT_DARK
    p.space_after = Pt(12)
    
    m_points = [
        ("The Diversity Dilemma", "Standard cosine ranking repeatedly recommends identical subtopics (e.g., 5 identical AI talks), causing viewer fatigue."),
        ("Carbonell-Goldstein MMR", "Iteratively selects candidates maximizing relevance while penalizing similarity to already selected presentations."),
        ("Tuned Lambda (λ = 0.70)", "Empirically established optimal balance yielding +20.6% Intra-List Diversity without sacrificing ranking precision."),
        ("Explainable AI Badges", "Every recommendation slate delivers transparent badges: 'Shared Topics', 'Speaker Affinity', and 'Relevance Match %'."),
    ]
    for h, b in m_points:
        p = tf_m.add_paragraph()
        p.text = f"✔ {h}: "
        p.font.bold = True
        p.font.size = Pt(12)
        p.font.color.rgb = CLR_TEXT_DARK
        run = p.add_run()
        run.text = b
        run.font.bold = False
        run.font.color.rgb = CLR_TEXT_MUTED
        p.space_after = Pt(5)

    # =========================================================================
    # SLIDE 7: Evaluation & Benchmark Scorecard (Module 5)
    # =========================================================================
    s7 = prs.slides.add_slide(blank_layout)
    set_slide_background(s7, CLR_LIGHT_BG)
    add_header(s7, "Module 5: Evaluation Metrics", "Empirical Evaluation & Reproducible Benchmark Scorecard",
               "100 stratified queries evaluated under identical cutoffs against companion talk proxy ground truth.")
    
    # Table Card (Full Width Upper Half)
    add_card(s7, Inches(0.8), Inches(1.8), Inches(11.7), Inches(2.8))
    tb_t = s7.shapes.add_textbox(Inches(1.0), Inches(1.9), Inches(11.3), Inches(2.6))
    tf_t = tb_t.text_frame
    tf_t.word_wrap = True
    
    p = tf_t.paragraphs[0]
    p.text = "Benchmark Model Comparison Scorecard (Inspected from benchmark_summary_table.csv, K=10)"
    p.font.name = "Segoe UI"
    p.font.size = Pt(13)
    p.font.bold = True
    p.font.color.rgb = CLR_TED_RED
    p.space_after = Pt(6)
    
    table_shape = s7.shapes.add_table(5, 7, Inches(1.0), Inches(2.3), Inches(11.3), Inches(2.1))
    table = table_shape.table
    table.columns[0].width = Inches(3.2)
    table.columns[1].width = Inches(1.3)
    table.columns[2].width = Inches(1.3)
    table.columns[3].width = Inches(1.3)
    table.columns[4].width = Inches(1.5)
    table.columns[5].width = Inches(1.4)
    table.columns[6].width = Inches(1.3)
    
    headers = ["Model / Strategy", "NDCG@10", "MAP@10", "Precision@10", "ILD@10 (Diversity)", "Coverage (%)", "Mean Latency"]
    for col_idx, h in enumerate(headers):
        cell = table.cell(0, col_idx)
        cell.text = h
        cell.fill.solid()
        cell.fill.fore_color.rgb = CLR_DARK_BG
        for cp in cell.text_frame.paragraphs:
            cp.font.name = "Segoe UI"
            cp.font.size = Pt(11)
            cp.font.bold = True
            cp.font.color.rgb = CLR_WHITE
            cp.alignment = PP_ALIGN.CENTER
    table.cell(0, 0).text_frame.paragraphs[0].alignment = PP_ALIGN.LEFT
    
    rows_data = [
        ["TF-IDF Content-Based", "0.0063", "0.0026", "0.0040", "0.6851", "51.88%", "68.84 ms"],
        ["Sentence-BERT Semantic", "0.0053", "0.0018", "0.0040", "0.5597", "48.98%", "42.37 ms"],
        ["Hybrid Multi-Signal (No MMR)", "0.0076", "0.0035", "0.0040", "0.5763", "50.59%", "51.38 ms"],
        ["Hybrid Multi-Signal + MMR", "0.0074", "0.0033", "0.0040", "0.6953 (+20.6%)", "54.16%", "76.51 ms"],
    ]
    for row_idx, r_data in enumerate(rows_data):
        for col_idx, val in enumerate(r_data):
            cell = table.cell(row_idx + 1, col_idx)
            cell.text = val
            cell.fill.solid()
            cell.fill.fore_color.rgb = CLR_WHITE if row_idx % 2 == 0 else RGBColor(241, 245, 249)
            for cp in cell.text_frame.paragraphs:
                cp.font.name = "Segoe UI"
                cp.font.size = Pt(11)
                cp.font.color.rgb = CLR_TEXT_DARK
                cp.alignment = PP_ALIGN.CENTER
                if "Hybrid" in r_data[0] and col_idx in [1, 2, 4, 5]:
                    cp.font.bold = True
                    if "+20.6%" in val:
                        cp.font.color.rgb = CLR_ACCENT_GREEN
        table.cell(row_idx + 1, 0).text_frame.paragraphs[0].alignment = PP_ALIGN.LEFT
        
    # Lower Analysis Cards (2 Columns)
    add_card(s7, Inches(0.8), Inches(4.8), Inches(5.6), Inches(2.3))
    tb_eval1 = s7.shapes.add_textbox(Inches(1.0), Inches(4.9), Inches(5.2), Inches(2.1))
    tf_e1 = tb_eval1.text_frame
    tf_e1.word_wrap = True
    
    p = tf_e1.paragraphs[0]
    p.text = "Key Empirical Takeaways"
    p.font.name = "Segoe UI"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = CLR_TEXT_DARK
    p.space_after = Pt(4)
    
    e1_points = [
        "Hybrid Superiority: Blending lexical and semantic signals achieves highest ranking accuracy (NDCG@10 = 0.0076, MAP@10 = 0.0035).",
        "MMR Relevance–Diversity Trade-off: λ=0.70 boosts ILD@10 +20.6% (0.5763->0.6953) & coverage to 54.16%, trading -2.6% rel. NDCG@10 (-0.0002) & +25.1ms overhead.",
        "Interactive Latency: Warmed profiler means 30.95–50.01 ms (full benchmark loop 42.37–76.51 ms across 2,550 talks).",
    ]
    for pt in e1_points:
        p = tf_e1.add_paragraph()
        p.text = f"• {pt}"
        p.font.size = Pt(10)
        p.font.color.rgb = CLR_TEXT_MUTED
        p.space_after = Pt(3)
        
    add_card(s7, Inches(6.8), Inches(4.8), Inches(5.7), Inches(2.3))
    tb_eval2 = s7.shapes.add_textbox(Inches(7.0), Inches(4.9), Inches(5.3), Inches(2.1))
    tf_e2 = tb_eval2.text_frame
    tf_e2.word_wrap = True
    
    p = tf_e2.paragraphs[0]
    p.text = "Strict Scientific Integrity Disclosures"
    p.font.name = "Segoe UI"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = CLR_TED_RED
    p.space_after = Pt(4)
    
    e2_points = [
        "Proxy Ground Truth: Calculated using TED.com editorial related_talks links as an automated companion proxy, not live user clickstreams.",
        "Human Evaluation: 200/200 records scored in offline single-annotator internal review (expert_evaluator_1); live study active at /recommendations/evaluate/.",
        "Cosine Interpretability: Scores represent geometric cosine distance in feature space, not calibrated probabilities of user satisfaction.",
    ]
    for pt in e2_points:
        p = tf_e2.add_paragraph()
        p.text = f"✔ {pt}"
        p.font.size = Pt(10)
        p.font.color.rgb = CLR_TEXT_MUTED
        p.space_after = Pt(3)

    # =========================================================================
    # SLIDE 8: Web Application Architecture & UI (Module 6)
    # =========================================================================
    s8 = prs.slides.add_slide(blank_layout)
    set_slide_background(s8, CLR_LIGHT_BG)
    add_header(s8, "Module 6: Web Application & UI Showcase", "Redesigned Dark-Sidebar Interface & Genuine Live Captures",
               "Django 5.2 + Bootstrap 5.3 + Vanilla JS with persistent Light/Dark themes and protected in-app TED playback.")
    
    # 6 Genuine Fresh Screenshots Grid (3 columns x 2 rows)
    screenshots = [
        ("01_home.png", "Home Discovery (/)", "Hero, Spotlight player, Continue Watching & Paths."),
        ("02_explore.png", "Explore Talks (/explore/)", "Search, topic sidebar filters, speaker & sort controls."),
        ("03_talk_detail.png", "Talk Detail & Player (/talks/1/)", "Protected TED player, Key Takeaways & Share."),
        ("04_recommendations.png", "Recommendation Results", "Hybrid + MMR explanations & latency readout."),
        ("05_library.png", "Saved Talks (/saved/)", "All / To Watch / Watched filters & collections."),
        ("13_dark_mode.png", "Dark Mode Theme", "Persistent [data-theme='dark'] UI across pages."),
    ]
    
    grid_coords = [
        (Inches(0.8), Inches(1.75)),
        (Inches(4.8), Inches(1.75)),
        (Inches(8.8), Inches(1.75)),
        (Inches(0.8), Inches(4.5)),
        (Inches(4.8), Inches(4.5)),
        (Inches(8.8), Inches(4.5)),
    ]
    
    for (img_name, label, sublabel), (c_left, c_top) in zip(screenshots, grid_coords):
        card_w = Inches(3.75)
        card_h = Inches(2.6)
        add_card(s8, c_left, c_top, card_w, card_h)
        
        img_path = os.path.join(SCREENSHOTS_DIR, img_name)
        if os.path.exists(img_path):
            s8.shapes.add_picture(img_path, c_left + Inches(0.12), c_top + Inches(0.1), width=Inches(3.51), height=Inches(1.85))
        
        tb = s8.shapes.add_textbox(c_left + Inches(0.15), c_top + Inches(1.98), Inches(3.45), Inches(0.55))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
        
        p = tf.paragraphs[0]
        p.text = label
        p.font.name = "Segoe UI"
        p.font.size = Pt(11)
        p.font.bold = True
        p.font.color.rgb = CLR_TEXT_DARK
        p.space_after = Pt(1)
        
        p = tf.add_paragraph()
        p.text = sublabel
        p.font.name = "Segoe UI"
        p.font.size = Pt(9)
        p.font.color.rgb = CLR_TEXT_MUTED

    # =========================================================================
    # SLIDE 9: Limitations, Scientific Integrity & Phase 2 Learning Paths
    # =========================================================================
    s9 = prs.slides.add_slide(blank_layout)
    set_slide_background(s9, CLR_LIGHT_BG)
    add_header(s9, "Module 8 & Scientific Integrity", "Goal-Oriented Learning Paths, Dashboard & Boundary Disclosures",
               "Genuine Module 8 learning views alongside transparent engineering and dataset limitations.")
    
    # Left Card: Module 8 Dashboard + Path Screenshots & Calibration
    add_card(s9, Inches(0.8), Inches(1.75), Inches(6.2), Inches(5.15))
    tb_p2 = s9.shapes.add_textbox(Inches(1.0), Inches(1.88), Inches(5.8), Inches(1.5))
    tf_p2 = tb_p2.text_frame
    tf_p2.word_wrap = True
    
    p = tf_p2.paragraphs[0]
    p.text = "Module 8: Learning Paths & Analytics Dashboard"
    p.font.name = "Segoe UI"
    p.font.size = Pt(15)
    p.font.bold = True
    p.font.color.rgb = CLR_ACCENT_PURPLE
    p.space_after = Pt(4)
    
    p2_points = [
        ("3-Stage Calibration", "Foundational (<0.35: 664), Intermediate (0.35–0.48: 1,543), Specialized (>=0.48: 343 talks)."),
        ("DB-Backed Metrics", "Real watch counts, saved talks, dwell time, completion triggers & safe merge on path delete."),
    ]
    for h, b in p2_points:
        p = tf_p2.add_paragraph()
        p.text = f"✔ {h}: "
        p.font.bold = True
        p.font.size = Pt(10)
        p.font.color.rgb = CLR_TEXT_DARK
        run = p.add_run()
        run.text = b
        run.font.bold = False
        run.font.color.rgb = CLR_TEXT_MUTED
        p.space_after = Pt(2)

    dash_img = os.path.join(SCREENSHOTS_DIR, "11_learning_dashboard.png")
    path_img = os.path.join(SCREENSHOTS_DIR, "12_learning_path_detail.png")
    if os.path.exists(dash_img):
        s9.shapes.add_picture(dash_img, Inches(1.0), Inches(3.25), width=Inches(2.85), height=Inches(1.9))
    if os.path.exists(path_img):
        s9.shapes.add_picture(path_img, Inches(3.98), Inches(3.25), width=Inches(2.85), height=Inches(1.9))

    tb_cap = s9.shapes.add_textbox(Inches(1.0), Inches(5.25), Inches(5.8), Inches(1.5))
    tf_cap = tb_cap.text_frame
    tf_cap.word_wrap = True
    p = tf_cap.paragraphs[0]
    p.text = "Left: Authenticated Learning Dashboard (/learning/) with DB metrics & stage legend. Right: Interactive Goal Path Roadmap (/learning/paths/<id>/)."
    p.font.name = "Segoe UI"
    p.font.size = Pt(9.5)
    p.font.color.rgb = CLR_TEXT_MUTED
    p.space_after = Pt(6)
    p = tf_cap.add_paragraph()
    p.text = "All timestamps, completion states, and progress bars come directly from GoalPath, LearningGoal, and TalkProgress ORM records."
    p.font.name = "Segoe UI"
    p.font.size = Pt(9.5)
    p.font.bold = True
    p.font.color.rgb = CLR_ACCENT_GREEN
        
    # Right Card: Limitations & Boundary Disclosures
    add_card(s9, Inches(7.2), Inches(1.75), Inches(5.3), Inches(5.15))
    tb_lim = s9.shapes.add_textbox(Inches(7.45), Inches(1.92), Inches(4.85), Inches(4.8))
    tf_lim = tb_lim.text_frame
    tf_lim.word_wrap = True
    
    p = tf_lim.paragraphs[0]
    p.text = "Limitations & Scientific Boundaries"
    p.font.name = "Segoe UI"
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = CLR_TED_RED
    p.space_after = Pt(8)
    
    lim_points = [
        ("Static Catalog Snapshot", "2,550 curated talks published through 2020 without automated live scraping."),
        ("Collaborative Filtering Scope", "Public Kaggle TED dataset lacks external user IDs, so offline CF cannot be benchmarked; runtime Item-Item + SVD CF relies on in-app UserInteraction logs with cold-start fallback."),
        ("Proxy & Offline Human Eval", "Offline benchmarks rely on editorial related_talks; 200/200 offline grades were scored by one internal evaluator (live participant study at /recommendations/evaluate/)."),
        ("Single-Node SQLite", "SQLite WAL + retry handles local traffic cleanly; Postgres + Gunicorn Docker config requires cloud rollout for multi-node concurrency."),
    ]
    for h, b in lim_points:
        p = tf_lim.add_paragraph()
        p.text = f"• {h}: "
        p.font.bold = True
        p.font.size = Pt(10.5)
        p.font.color.rgb = CLR_TEXT_DARK
        run = p.add_run()
        run.text = b
        run.font.bold = False
        run.font.color.rgb = CLR_TEXT_MUTED
        p.space_after = Pt(7)

    # =========================================================================
    # SLIDE 10: Conclusion & Practical Impact (Module 7)
    # =========================================================================
    s10 = prs.slides.add_slide(blank_layout)
    set_slide_background(s10, CLR_DARK_BG)
    
    # Accent top border line
    top_line10 = s10.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.12))
    top_line10.fill.solid()
    top_line10.fill.fore_color.rgb = CLR_TED_RED
    top_line10.line.fill.background()
    
    tb_c = s10.shapes.add_textbox(Inches(1.0), Inches(0.8), Inches(11.333), Inches(1.2))
    tf_c = tb_c.text_frame
    tf_c.word_wrap = True
    
    p = tf_c.paragraphs[0]
    p.text = "CONCLUSION & SYSTEM VALIDATION"
    p.font.name = "Segoe UI"
    p.font.size = Pt(11)
    p.font.bold = True
    p.font.color.rgb = CLR_TED_RED
    p.space_after = Pt(4)
    
    p = tf_c.add_paragraph()
    p.text = "TEDMind: Verified Across ML, Web UI & Academic Documentation"
    p.font.name = "Segoe UI"
    p.font.size = Pt(24)
    p.font.bold = True
    p.font.color.rgb = CLR_WHITE
    
    # 3 Summary Cards
    conclusions = [
        ("178/178 Tests & Checks Passing",
         "Verified across 47 core ML/reproducibility pytest, 35 Module 5 evaluation pytest, and 96 Django full-stack web, security, API, and UI integration tests.\n\nZero console/JS exceptions; mobile 390px layout verified.",
         CLR_ACCENT_GREEN),
        ("Unified UI + Protected Player",
         "Upgraded dark-navy sidebar UI, Light/Dark themes, Home Continue Watching & Paths, Explore sorting, Key Takeaways, and Dashboard analytics while preserving protected thumbnails & TED embed playback.",
         CLR_ACCENT_BLUE),
        ("Practical Impact & Next Work",
         "Transforms 2,550 TED talks from passive streaming into explainable goal-oriented learning journeys; next horizon includes Postgres multi-user deployment and expanded participant evaluation studies.",
         CLR_ACCENT_PURPLE),
    ]
    
    for i, (title, body, clr) in enumerate(conclusions):
        c_left = Inches(1.0 + i * 3.85)
        c_top = Inches(2.2)
        c_w = Inches(3.6)
        c_h = Inches(3.5)
        add_card(s10, c_left, c_top, c_w, c_h, bg_color=CLR_DARK_CARD, border_color=RGBColor(51, 65, 85))
        
        # Color strip
        strip = s10.shapes.add_shape(MSO_SHAPE.RECTANGLE, c_left + Inches(0.2), c_top, c_w - Inches(0.4), Inches(0.08))
        strip.fill.solid()
        strip.fill.fore_color.rgb = clr
        strip.line.fill.background()
        
        tb = s10.shapes.add_textbox(c_left + Inches(0.3), c_top + Inches(0.3), c_w - Inches(0.6), c_h - Inches(0.6))
        tf = tb.text_frame
        tf.word_wrap = True
        
        p = tf.paragraphs[0]
        p.text = title
        p.font.name = "Segoe UI"
        p.font.size = Pt(16)
        p.font.bold = True
        p.font.color.rgb = CLR_WHITE
        p.space_after = Pt(12)
        
        p = tf.add_paragraph()
        p.text = body
        p.font.name = "Segoe UI"
        p.font.size = Pt(11)
        p.font.color.rgb = RGBColor(203, 213, 225)
        
    # Closing Banner
    add_card(s10, Inches(1.0), Inches(5.9), Inches(11.333), Inches(1.1), bg_color=CLR_DARK_CARD, border_color=CLR_TED_RED)
    tb_b = s10.shapes.add_textbox(Inches(1.2), Inches(6.0), Inches(10.9), Inches(0.9))
    tf_b = tb_b.text_frame
    tf_b.word_wrap = True
    
    p = tf_b.paragraphs[0]
    p.text = "TEDMind: Discover. Focus. Learn. Grow."
    p.font.name = "Segoe UI"
    p.font.size = Pt(15)
    p.font.bold = True
    p.font.color.rgb = CLR_TED_RED
    
    p = tf_b.add_paragraph()
    p.text = "Thank you to the Infosys Springboard mentorship team. Ready for questions and discussion."
    p.font.name = "Segoe UI"
    p.font.size = Pt(12)
    p.font.color.rgb = CLR_WHITE

    # Save PPTX
    prs.save(PPTX_PATH)
    print(f"Presentation saved successfully to: {PPTX_PATH}")

if __name__ == "__main__":
    build_presentation()
