"""
Generate the 5-minute professional speaker script for TEDMind
in both DOCX format and Markdown format.
"""

import os
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DOCS_DIR = os.path.join(REPO_ROOT, "docs")
OUTPUT_DIR = os.path.join(DOCS_DIR, "presentation")

DOCX_PATH = os.path.join(OUTPUT_DIR, "TEDMind_5_Minute_Speaker_Script.docx")
MD_PATH = os.path.join(OUTPUT_DIR, "TEDMind_5_Minute_Speaker_Script.md")

SCRIPT_DATA = [
    {
        "slide_num": 1,
        "title": "Title Slide — Welcome & Project Overview",
        "time": "0:00 – 0:30 (30 seconds)",
        "script": (
            "Good morning, respected mentors. I am S Koushick, presenting TEDMind: an AI-powered personalized TED Talks recommendation "
            "and goal-oriented learning platform for Infosys Springboard Internship 7.0.\n\n"
            "Our philosophy is 'Discover. Focus. Learn. Grow.' TEDMind transforms passive video browsing into structured learning pathways "
            "by uniting lexical search, dense neural transformers, and diversity re-ranking across 2,550 presentations from the global TED catalog."
        ),
        "transition": "Let us examine the fundamental real-world challenge that motivated this system."
    },
    {
        "slide_num": 2,
        "title": "Problem Statement — Friction in Self-Directed Learning",
        "time": "0:30 – 1:00 (30 seconds)",
        "script": (
            "Self-directed learners face three critical bottlenecks in large catalogs. "
            "First is choice paralysis across 2,550 interdisciplinary talks without pedagogical structure.\n\n"
            "Second is vocabulary mismatch, where traditional keyword queries miss semantically relevant presentations phrased with alternative words. "
            "Third is filter bubbles, where conventional content recommenders repeat near-identical topics without progressing from foundational to advanced concepts."
        ),
        "transition": "This motivated us to build TEDMind as a multi-signal, goal-oriented solution."
    },
    {
        "slide_num": 3,
        "title": "Project Objectives & Solution Overview",
        "time": "1:00 – 1:30 (30 seconds)",
        "script": (
            "TEDMind supports students, researchers, and lifelong learners through three core innovations. "
            "First, multi-signal hybrid retrieval blending exact lexical matching with dense semantic embeddings. "
            "Second, diversity optimization through Maximal Marginal Relevance to prevent recommendation monotony. "
            "Third, transparent Explainable AI badges, ensuring learners clearly understand why each talk was recommended for their learning goal."
        ),
        "transition": "To achieve this, we began with rigorous data collection and preprocessing in Modules 1 and 2."
    },
    {
        "slide_num": 4,
        "title": "Dataset & Preprocessing (Modules 1 & 2)",
        "time": "1:30 – 2:00 (30 seconds)",
        "script": (
            "Our foundation is 2,550 curated TED presentations from 2006 to 2020 combining metadata and transcripts. "
            "In Module 1, we validated catalog integrity and pruned broken cross-references.\n\n"
            "In Module 2, we sanitized text by stripping stage cues and normalizing Unicode. For talks lacking transcripts, "
            "we synthesized high-density content soups combining titles, speakers, tags, and descriptions, ensuring zero catalog talks were discarded."
        ),
        "transition": "With a pristine text corpus, we architected our dual-space vector representation in Module 3."
    },
    {
        "slide_num": 5,
        "title": "Feature Engineering & Vectorization (Module 3)",
        "time": "2:00 – 2:30 (30 seconds)",
        "script": (
            "In Module 3, we engineered a dual-space representation to balance precision and semantic depth.\n\n"
            "In the sparse lexical space, a sublinear TF-IDF vectorizer extracts 44,613 unigram and bigram features, "
            "ensuring exact precision on technical terms, acronyms, and proper speaker names. "
            "In parallel, in the dense semantic space, a 384-dimensional Sentence-BERT transformer captures "
            "thematic synonyms and conceptual paraphrasing that keyword search misses completely."
        ),
        "transition": "These two spaces feed directly into our multi-signal recommendation engine in Module 4."
    },
    {
        "slide_num": 6,
        "title": "Recommendation Engine & Diversification (Module 4)",
        "time": "2:30 – 3:15 (45 seconds)",
        "script": (
            "Module 4 combines multi-field TF-IDF, dense Sentence-BERT similarity, runtime collaborative interaction signals when present, "
            "and additive topic interest boosts—automatically normalizing to equal 50-50 lexical-semantic weights during cold start.\n\n"
            "To solve filter bubbles, we apply Maximal Marginal Relevance with a tuned lambda of 0.70, "
            "penalizing candidate talks that are overly similar to presentations already selected. "
            "This achieves a 20.6% boost in intra-list diversity while keeping query latency under 80 milliseconds."
        ),
        "transition": "Let us examine our empirical benchmark results evaluated in Module 5."
    },
    {
        "slide_num": 7,
        "title": "Empirical Evaluation & Results (Module 5)",
        "time": "3:15 – 3:45 (30 seconds)",
        "script": (
            "In Module 5, we benchmarked models across 100 standardized evaluation queries. "
            "Our Hybrid model achieved the highest ranking accuracy with an NDCG@10 of 0.0076 and MAP@10 of 0.0035, outperforming standalone baselines.\n\n"
            "Introducing MMR expanded Intra-List Diversity by 20.6% to 0.6953 and catalog coverage to 54.16%. "
            "For scientific transparency, offline ground truth uses TED's editorial related_talks proxy, and 200 static relevance grades come from a single internal reviewer alongside our live study interface."
        ),
        "transition": "Now, let us view how this intelligence works in our redesigned Module 6 web application."
    },
    {
        "slide_num": 8,
        "title": "Web Application Architecture & UI Showcase (Module 6)",
        "time": "3:45 – 4:15 (30 seconds)",
        "script": (
            "Module 6 delivers a full-stack Django 5.2 application with Bootstrap 5.3, a dark navy sidebar, and persistent Light and Dark themes, "
            "shown here through fresh authenticated captures from our running server.\n\n"
            "Learners can explore all 2,550 talks with sorting and topic filters, watch TED Talks inside the preserved in-app player, inspect Key Takeaways, "
            "and manage watched or to-watch libraries backed directly by Django ORM models."
        ),
        "transition": "Next, let us review Module 8 goal-oriented learning pathways and our engineering boundaries."
    },
    {
        "slide_num": 9,
        "title": "Module 8 Learning Paths & Scientific Boundaries",
        "time": "4:15 – 4:45 (30 seconds)",
        "script": (
            "In Module 8, calibrated complexity thresholds at 0.35 and 0.48 organize the 2,550 talks into 664 Foundational, "
            "1,543 Intermediate, and 343 Specialized lessons, backed by DB dashboard analytics, idempotent heartbeats, and safe progress merging.\n\n"
            "We also remain transparent on boundaries: the public catalog snapshot stops at 2020 with no external user IDs for offline collaborative benchmarking, "
            "making database-driven runtime interactions essential before multi-node scaling."
        ),
        "transition": "To summarize our validation and practical impact in Module 7."
    },
    {
        "slide_num": 10,
        "title": "Conclusion & System Validation (Module 7)",
        "time": "4:45 – 5:15 (30 seconds)",
        "script": (
            "In conclusion, TEDMind delivers a unified platform verified across 178 passing automated tests—47 core ML, 35 evaluation, and 96 Django full-stack checks—with zero browser console errors and responsive mobile layouts.\n\n"
            "Everything across the application, technical report, presentation, and live screenshots reflects one consistent system. Thank you to our Infosys Springboard mentors, and I welcome your questions."
        ),
        "transition": "End of Presentation — Q&A Session."
    }
]

def build_docx():
    doc = Document()
    
    # Page Setup
    sections = doc.sections
    for section in sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)
        
    # Title
    title = doc.add_paragraph()
    r_title = title.add_run("TEDMind: 5-Minute Master Speaker Script")
    r_title.bold = True
    r_title.font.name = "Segoe UI"
    r_title.font.size = Pt(22)
    r_title.font.color.rgb = RGBColor(230, 43, 30)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(4)
    
    # Subtitle
    sub = doc.add_paragraph()
    r_sub = sub.add_run("Infosys Springboard Internship 7.0 — Final Project Review Presentation Script\nAuthor: S Koushick  |  Pacing: ~135 WPM  |  Total Speaking Time: 5:15 minutes")
    r_sub.font.name = "Segoe UI"
    r_sub.font.size = Pt(11)
    r_sub.font.color.rgb = RGBColor(71, 85, 105)
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.paragraph_format.space_after = Pt(20)
    
    # Speaker Instructions Box
    tip = doc.add_paragraph()
    r_tip = tip.add_run("Presentation Delivery Guidelines:\n• Speak in a natural, conversational, confident tone.\n• Total word count is approximately 680 words, comfortably fitting a 5-minute speaking slot.\n• Use the slide transition cues to seamlessly advance your slides.\n• Keep eye contact with the evaluation panel.")
    r_tip.italic = True
    r_tip.font.name = "Segoe UI"
    r_tip.font.size = Pt(10)
    r_tip.font.color.rgb = RGBColor(30, 41, 59)
    tip.paragraph_format.space_after = Pt(24)
    
    for item in SCRIPT_DATA:
        # Heading
        h = doc.add_paragraph()
        r_h = h.add_run(f"Slide {item['slide_num']}: {item['title']}")
        r_h.bold = True
        r_h.font.name = "Segoe UI"
        r_h.font.size = Pt(14)
        r_h.font.color.rgb = RGBColor(15, 23, 42)
        h.paragraph_format.space_after = Pt(2)
        
        # Timing Badge
        t = doc.add_paragraph()
        r_t = t.add_run(f"Allocated Timing: {item['time']}")
        r_t.bold = True
        r_t.font.name = "Segoe UI"
        r_t.font.size = Pt(10)
        r_t.font.color.rgb = RGBColor(37, 99, 235)
        t.paragraph_format.space_after = Pt(6)
        
        # Script Body
        p = doc.add_paragraph()
        r_p = p.add_run(item['script'])
        r_p.font.name = "Segoe UI"
        r_p.font.size = Pt(11)
        r_p.font.color.rgb = RGBColor(51, 65, 85)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.line_spacing = 1.15
        
        # Transition Cue
        tr = doc.add_paragraph()
        r_tr_lbl = tr.add_run("[Slide Transition Cue]: ")
        r_tr_lbl.bold = True
        r_tr_lbl.font.name = "Segoe UI"
        r_tr_lbl.font.size = Pt(10)
        r_tr_lbl.font.color.rgb = RGBColor(230, 43, 30)
        
        r_tr = tr.add_run(item['transition'])
        r_tr.italic = True
        r_tr.font.name = "Segoe UI"
        r_tr.font.size = Pt(10)
        r_tr.font.color.rgb = RGBColor(71, 85, 105)
        tr.paragraph_format.space_after = Pt(18)
        
    doc.save(DOCX_PATH)
    print(f"Speaker script DOCX saved to: {DOCX_PATH}")

def build_markdown():
    lines = [
        "# TEDMind: 5-Minute Master Speaker Script",
        "### Infosys Springboard Internship 7.0 — Final Project Review Presentation",
        "",
        "**Author:** S Koushick  ",
        "**Platform:** TEDMind (*Discover. Focus. Learn. Grow.*)  ",
        "**Total Pacing:** ~135 Words Per Minute  ",
        "**Total Duration:** 5 Minutes 15 Seconds  ",
        "",
        "---",
        "",
        "> [!TIP]",
        "> **Speaker Delivery Advice:** Speak at a steady, natural cadence. Emphasize transition sentences as verbal bridges before advancing each slide.",
        "",
        "---",
        ""
    ]
    
    for item in SCRIPT_DATA:
        lines.append(f"## Slide {item['slide_num']}: {item['title']}")
        lines.append(f"**Target Timing:** `{item['time']}`  ")
        lines.append("")
        lines.append(item['script'])
        lines.append("")
        lines.append(f"> **[Slide Transition Cue]:** *{item['transition']}*")
        lines.append("")
        lines.append("---")
        lines.append("")
        
    with open(MD_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Speaker script Markdown saved to: {MD_PATH}")

if __name__ == "__main__":
    build_docx()
    build_markdown()
