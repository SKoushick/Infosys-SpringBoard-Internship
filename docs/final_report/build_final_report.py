"""
Master Build Script for the Comprehensive TEDMind Application Execution & Evaluation Report.
Generates: docs/final_report/TEDMind_Complete_Application_Execution_and_Evaluation_Report.pdf

Academic Final Report for Infosys Springboard Internship 7.0
Author: S Koushick
Platform: TEDMind (Discover. Focus. Learn. Grow.)
"""

import os
import sys
from datetime import datetime
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, KeepTogether, PageBreak, HRFlowable, Flowable
)
from reportlab.pdfgen import canvas

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
OUTPUT_DIR = Path(__file__).resolve().parent
PDF_PATH = OUTPUT_DIR / "TEDMind_Complete_Application_Execution_and_Evaluation_Report.pdf"

# Design Palette
CLR_PRIMARY = colors.HexColor("#0D1B2A")      # Navy
CLR_TED_RED = colors.HexColor("#E62B1E")      # TED Red
CLR_TEXT = colors.HexColor("#1E293B")         # Slate 800
CLR_MUTED = colors.HexColor("#64748B")        # Slate 500
CLR_BG_CARD = colors.HexColor("#F8FAFC")      # Slate 50
CLR_BORDER = colors.HexColor("#E2E8F0")       # Slate 200
CLR_GREEN = colors.HexColor("#10B981")        # Emerald 500
CLR_GOLD = colors.HexColor("#F59E0B")         # Amber 500
CLR_BLUE = colors.HexColor("#2563EB")         # Blue 600

CHAPTER_PAGES = {}

class PageTracker(Flowable):
    """Zero-dimension flowable that captures the canvas page number when rendered."""
    def __init__(self, key):
        super().__init__()
        self.key = key
        self.width = 0
        self.height = 0

    def draw(self):
        CHAPTER_PAGES[self.key] = self.canv.getPageNumber()


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas to dynamically compute and draw total page count and headers/footers."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        if self._pageNumber == 1:
            return  # Suppress headers and footers on the cover page

        self.saveState()
        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(CLR_MUTED)

        # Running Header
        self.drawString(40, 805, "TEDMIND: APPLICATION EXECUTION, EVALUATION & SYSTEM SPECIFICATION")
        self.setFont("Helvetica", 8)
        self.drawRightString(555, 805, "Infosys Springboard Internship 7.0 | Master Report")
        self.setStrokeColor(CLR_BORDER)
        self.setLineWidth(0.75)
        self.line(40, 798, 555, 798)

        # Running Footer
        self.line(40, 42, 555, 42)
        self.setFont("Helvetica", 8)
        self.drawString(40, 30, "Author: S Koushick | Recommender Systems & Pedagogical Pathways")
        self.drawRightString(555, 30, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


def get_styles():
    """Build typography hierarchy for the academic report."""
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="CoverTitle",
        fontName="Helvetica-Bold",
        fontSize=28,
        leading=34,
        textColor=CLR_PRIMARY,
        alignment=0,
        spaceAfter=12,
    ))

    styles.add(ParagraphStyle(
        name="CoverSubtitle",
        fontName="Helvetica",
        fontSize=13,
        leading=18,
        textColor=CLR_TED_RED,
        alignment=0,
        spaceAfter=24,
    ))

    styles.add(ParagraphStyle(
        name="CoverMeta",
        fontName="Helvetica",
        fontSize=10,
        leading=16,
        textColor=CLR_TEXT,
    ))

    styles.add(ParagraphStyle(
        name="ChapterHeading",
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=CLR_PRIMARY,
        spaceBefore=18,
        spaceAfter=10,
        keepWithNext=True,
    ))

    styles.add(ParagraphStyle(
        name="SectionHeading",
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=CLR_TED_RED,
        spaceBefore=14,
        spaceAfter=6,
        keepWithNext=True,
    ))

    styles.add(ParagraphStyle(
        name="SubSectionHeading",
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=CLR_PRIMARY,
        spaceBefore=10,
        spaceAfter=4,
        keepWithNext=True,
    ))

    styles.add(ParagraphStyle(
        name="ReportBody",
        fontName="Helvetica",
        fontSize=9.5,
        leading=13.5,
        textColor=CLR_TEXT,
        spaceAfter=6,
    ))

    styles.add(ParagraphStyle(
        name="ReportBullet",
        fontName="Helvetica",
        fontSize=9.5,
        leading=13.5,
        textColor=CLR_TEXT,
        leftIndent=15,
        firstLineIndent=-10,
        spaceAfter=3,
    ))

    styles.add(ParagraphStyle(
        name="CodeBlock",
        fontName="Courier",
        fontSize=8,
        leading=10.5,
        textColor=CLR_PRIMARY,
        backColor=CLR_BG_CARD,
        borderColor=CLR_BORDER,
        borderWidth=0.5,
        borderPadding=6,
        spaceBefore=4,
        spaceAfter=6,
    ))

    styles.add(ParagraphStyle(
        name="FormulaBlock",
        fontName="Courier-Bold",
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#065F46"),
        backColor=colors.HexColor("#ECFDF5"),
        borderColor=colors.HexColor("#A7F3D0"),
        borderWidth=0.5,
        borderPadding=6,
        spaceBefore=4,
        spaceAfter=6,
    ))

    styles.add(ParagraphStyle(
        name="TableHead",
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=colors.white,
        alignment=1,
    ))

    styles.add(ParagraphStyle(
        name="TableCell",
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=CLR_TEXT,
    ))

    styles.add(ParagraphStyle(
        name="TableCellBold",
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=11,
        textColor=CLR_TEXT,
    ))

    styles.add(ParagraphStyle(
        name="TableCellCenter",
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=CLR_TEXT,
        alignment=1,
    ))

    styles.add(ParagraphStyle(
        name="ImageCaption",
        fontName="Helvetica-Oblique",
        fontSize=8,
        leading=11,
        textColor=CLR_MUTED,
        alignment=1,
        spaceAfter=8,
    ))

    styles.add(ParagraphStyle(
        name="CalloutText",
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=CLR_TEXT,
    ))

    return styles


def build_story(styles, chapter_pages):
    story = []

    # ==========================================
    # COVER PAGE
    # ==========================================
    story.append(Spacer(1, 30))
    story.append(Paragraph("INFOSYS SPRINGBOARD INTERNSHIP 7.0", ParagraphStyle('SubSub', fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=CLR_TED_RED)))
    story.append(Spacer(1, 10))
    story.append(Paragraph("TEDMind: Personalized TED Talks Recommendation System Using Machine Learning", styles["CoverTitle"]))
    story.append(Paragraph("End-to-End Application Execution, Multi-Model Empirical Evaluation, and System Architecture Specification", styles["CoverSubtitle"]))
    
    # Decorative rule
    story.append(HRFlowable(width="100%", thickness=4, color=CLR_TED_RED, spaceAfter=25, spaceBefore=0))

    cover_meta = [
        [Paragraph("<b>Candidate Name:</b>", styles["CoverMeta"]), Paragraph("S Koushick", styles["CoverMeta"])],
        [Paragraph("<b>Internship Program:</b>", styles["CoverMeta"]), Paragraph("Infosys Springboard Internship 7.0", styles["CoverMeta"])],
        [Paragraph("<b>Domain Track:</b>", styles["CoverMeta"]), Paragraph("Artificial Intelligence & Machine Learning / Full-Stack Data Engineering", styles["CoverMeta"])],
        [Paragraph("<b>Repository:</b>", styles["CoverMeta"]), Paragraph("https://github.com/SKoushick/Infosys-SpringBoard-Internship", styles["CoverMeta"])],
        [Paragraph("<b>Development Branch:</b>", styles["CoverMeta"]), Paragraph("<code>feature/phase2-learning-platform</code>", styles["CoverMeta"])],
        [Paragraph("<b>Verification Status:</b>", styles["CoverMeta"]), Paragraph("<b>100% Verified (178 / 178 Automated Tests Passing)</b>", styles["CoverMeta"])],
        [Paragraph("<b>Execution Environment:</b>", styles["CoverMeta"]), Paragraph("Python 3.11.7 | Django 5.2.19 | PyTorch 2.15.0 | Scikit-Learn 1.9.1 | Sentence-Transformers 6.2.0", styles["CoverMeta"])],
        [Paragraph("<b>Date of Submission:</b>", styles["CoverMeta"]), Paragraph(f"{datetime.now().strftime('%B %d, %Y')}", styles["CoverMeta"])],
    ]
    t_cover = Table(cover_meta, colWidths=[150, 365])
    t_cover.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), CLR_BG_CARD),
        ('BOX', (0,0), (-1,-1), 1, CLR_BORDER),
        ('INNERGRID', (0,0), (-1,-1), 0.5, CLR_BORDER),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
    ]))
    story.append(t_cover)
    story.append(Spacer(1, 35))

    # Abstract Box
    abstract_text = (
        "<b>Executive Summary & Abstract:</b><br/>"
        "TEDMind is an AI-powered personalized recommendation platform and pedagogical curriculum sequencer "
        "developed for 2,550 curated TED presentations (published 2006–2017). Addressing choice paralysis and the "
        "'rabbit-hole' effect, TEDMind unifies Multi-Field TF-IDF lexical matching (44,613 sparse features), Sentence-BERT "
        "(<code>all-MiniLM-L6-v2</code>, 384-d embeddings), Maximal Marginal Relevance (MMR, &lambda;=0.70) diversification, "
        "and runtime Item-Item / TruncatedSVD collaborative filtering over in-app user interactions (with dynamic 50/50 "
        "lexical-semantic fallback in cold-start). Module 8 introduces Goal-Oriented Learning Pathways structuring talks into "
        "Foundational (&lt;0.35, 664 talks), Intermediate (0.35–0.48, 1,543 talks), and Specialized (&ge;0.48, 343 talks) "
        "stages. The December 3, 2026 platform delivers an 8-screen dark-sidebar Django interface (Light/Dark themes), "
        "preserved in-app TED video playback and catalog imagery, reproducible artifact checks (fingerprint "
        "<code>4f3dafa046320710</code>), a 4-dimension human evaluation harness, and <b>178 automated tests passing at 100%</b>."
    )
    t_abs = Table([[Paragraph(abstract_text, styles["CalloutText"])]], colWidths=[515])
    t_abs.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#EFF6FF")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#BFDBFE")),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
        ('LEFTPADDING', (0,0), (-1,-1), 12),
        ('RIGHTPADDING', (0,0), (-1,-1), 12),
    ]))
    story.append(t_abs)

    story.append(PageBreak())

    # ==========================================
    # TABLE OF CONTENTS
    # ==========================================
    story.append(Paragraph("TABLE OF CONTENTS", styles["ChapterHeading"]))
    story.append(HRFlowable(width="100%", thickness=1.5, color=CLR_PRIMARY, spaceAfter=15, spaceBefore=0))

    toc_items = [
        ("Chapter 1: Project Overview & Objectives", str(chapter_pages.get("ch1", "3"))),
        ("Chapter 2: System Architecture & Data Engineering", str(chapter_pages.get("ch2", "4"))),
        ("Chapter 3: Full Technology Stack Specification", str(chapter_pages.get("ch3", "5"))),
        ("Chapter 4: Local Application Execution Guide (Windows PowerShell)", str(chapter_pages.get("ch4", "6"))),
        ("Chapter 5: Application Features & User Interface Walkthrough", str(chapter_pages.get("ch5", "7"))),
        ("Chapter 6: Machine Learning Recommendation Engine & Formulas", str(chapter_pages.get("ch6", "11"))),
        ("Chapter 7: Evaluation Methodology (Proxy vs. Human Relevance)", str(chapter_pages.get("ch7", "12"))),
        ("Chapter 8: Benchmark Evaluation Results & Model Comparison", str(chapter_pages.get("ch8", "13"))),
        ("Chapter 9: Human Evaluation Methodology, Internal Review & Multi-Rater Plan", str(chapter_pages.get("ch9", "16"))),
        ("Chapter 10: Software Testing Suite & Quality Assurance (178 Tests)", str(chapter_pages.get("ch10", "17"))),
        ("Chapter 11: System Limitations & Future Research Roadmap", str(chapter_pages.get("ch11", "18"))),
        ("Chapter 12: Requirement Traceability Matrix (Module 1 to 8)", str(chapter_pages.get("ch12", "19"))),
        ("Chapter 13: Project Conclusion & Academic Sign-off", str(chapter_pages.get("ch13", "20"))),
    ]
    t_toc_data = [[Paragraph(f"<b>{title}</b>", styles["TableCellBold"]), Paragraph(page, styles["TableCellCenter"])] for title, page in toc_items]
    t_toc = Table(t_toc_data, colWidths=[460, 55])
    t_toc.setStyle(TableStyle([
        ('INNERGRID', (0,0), (-1,-1), 0.5, CLR_BORDER),
        ('BOX', (0,0), (-1,-1), 1, CLR_BORDER),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('BACKGROUND', (0,0), (-1,-1), CLR_BG_CARD),
    ]))
    story.append(t_toc)
    story.append(Spacer(1, 20))

    # Traceability Summary Card
    trace_card = (
        "<b>Notice to Mentor and Reviewers:</b><br/>"
        "This document is an evidence-backed final execution report. All metrics, latency numbers, test counts, "
        "and complexity distributions documented herein were obtained directly from executions of the actual test suites, "
        "benchmarking pipelines, and live running Django web application. Zero synthetic metrics or fabricated results "
        "have been introduced."
    )
    t_note = Table([[Paragraph(trace_card, styles["CalloutText"])]], colWidths=[515])
    t_note.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#FEF3C7")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#FCD34D")),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
    ]))
    story.append(t_note)

    story.append(PageBreak())

    # ==========================================
    # CHAPTER 1: PROJECT OVERVIEW
    # ==========================================
    story.append(PageTracker("ch1"))
    story.append(Paragraph("Chapter 1 — Project Overview", styles["ChapterHeading"]))
    story.append(HRFlowable(width="100%", thickness=1, color=CLR_TED_RED, spaceAfter=12, spaceBefore=0))

    story.append(Paragraph("1.1 Project Title & Identity", styles["SectionHeading"]))
    story.append(Paragraph(
        "<b>Title:</b> Personalized TED Talks Recommendation System Using Machine Learning<br/>"
        "<b>Application Codename:</b> TEDMind<br/>"
        "<b>Tagline:</b> <i>Discover. Focus. Learn. Grow.</i><br/>"
        "<b>Sponsorship:</b> Infosys Springboard Internship Program 7.0",
        styles["ReportBody"]
    ))

    story.append(Paragraph("1.2 The Problem Statement", styles["SectionHeading"]))
    story.append(Paragraph(
        "TED Conferences has published thousands of talks spanning science, technology, humanities, education, "
        "and global issues. However, modern users face severe discovery friction:<br/>"
        "1. <b>The Paradox of Choice & Serendipity Loss:</b> Users are overwhelmed by thousands of talks and default "
        "to repetitive high-view mainstream talks, missing nuanced talks.<br/>"
        "2. <b>The Clickbait & Filter-Bubble Dilemma:</b> Commercial recommendation platforms optimize for dwell time and "
        "immediate click-through rate (CTR), creating sensationalist rabbit holes without pedagogical depth.<br/>"
        "3. <b>Absence of Guided Curriculum Progression:</b> A student seeking to understand 'Quantum Computing' or 'Cognitive Science' "
        "is presented with isolated talks without scaffolding or pedagogical sequencing (e.g., throwing a listener into technical "
        "computational physics before basic quantum superposition principles).",
        styles["ReportBody"]
    ))

    story.append(Paragraph("1.3 Solution & Practical Value", styles["SectionHeading"]))
    story.append(Paragraph(
        "TEDMind transforms passive media streaming into an active, goal-oriented learning journey. "
        "The system delivers value across three core dimensions:<br/>"
        "• <b>Tri-Signal Hybrid Recommendation:</b> Unifies multi-field lexical TF-IDF (capturing domain jargon), Sentence-BERT "
        "transformer embeddings (capturing conceptual semantics), tag overlap (categorical alignment), and collaborative signals "
        "to provide mathematically grounded, transparent talk suggestions.<br/>"
        "• <b>Maximal Marginal Relevance (MMR) Diversification:</b> Mathematically penalizes information redundancy, "
        "yielding a +20.6% boost in intra-list diversity over raw similarity rankings.<br/>"
        "• <b>Goal-Oriented Learning Pathways (Module 8 Innovation):</b> Automatically orders retrieved recommendations into "
        "a pedagogical sequence across Foundational, Intermediate, and Specialized stages using a multi-feature "
        "cognitive complexity estimator.",
        styles["ReportBody"]
    ))

    story.append(Paragraph("1.4 Target Users & Stakeholders", styles["SectionHeading"]))
    story.append(Paragraph(
        "• <b>Independent Lifelong Learners:</b> Professionals seeking focused intellectual growth without distractions.<br/>"
        "• <b>Educators & Curriculum Designers:</b> Instructors curating structured video syllabi for academic courses.<br/>"
        "• <b>Students & Researchers:</b> Individuals transitioning into new multidisciplinary domains requiring foundational grounding.",
        styles["ReportBody"]
    ))

    story.append(PageBreak())

    # ==========================================
    # CHAPTER 2: SYSTEM ARCHITECTURE
    # ==========================================
    story.append(PageTracker("ch2"))
    story.append(Paragraph("Chapter 2 — System Architecture", styles["ChapterHeading"]))
    story.append(HRFlowable(width="100%", thickness=1, color=CLR_TED_RED, spaceAfter=12, spaceBefore=0))

    story.append(Paragraph("2.1 High-Level Architecture", styles["SectionHeading"]))
    story.append(Paragraph(
        "TEDMind is architected as a modular, three-tier decoupled platform consisting of an offline ML feature engineering & "
        "vectorization pipeline, an in-memory thread-safe inference engine, and a full-stack Django web application.",
        styles["ReportBody"]
    ))

    arch_diagram_code = (
        "+-------------------------------------------------------------------------------------------+\n"
        "|                              TEDMIND SYSTEM ARCHITECTURE                                  |\n"
        "|                                                                                           |\n"
        "|  [DATA & REPRODUCIBILITY TIER]                                                            |\n"
        "|  Kaggle CSVs (2,550 Talks, 2006-2017) -> Cleaned Transcripts -> Fingerprint 4f3dafa046320710|\n"
        "|                                                                                           |\n"
        "|  [ML CORE & INFERENCE TIER]                                                               |\n"
        "|  +------------------------------------+   +-------------------------------------------+   |\n"
        "|  | Multi-Field TF-IDF (44,613 dims)   |   | Sentence-BERT all-MiniLM-L6-v2            |   |\n"
        "|  | Title .20 Desc .25 Tags .30 Tr .25 |   | (384-d L2-normalized dense embeddings)    |   |\n"
        "|  +------------------------------------+   +-------------------------------------------+   |\n"
        "|                     |                                         |                           |\n"
        "|                     +--------------------+--------------------+                           |\n"
        "|                                          v                                                |\n"
        "|      Hybrid Fusion (0.40 TF-IDF + 0.40 S-BERT + 0.20 CF -> 0.50/0.50 cold + Tag Boost)    |\n"
        "|                                          |                                                |\n"
        "|                                          v                                                |\n"
        "|                   Maximal Marginal Relevance (MMR) Diversification (lambda = 0.70)        |\n"
        "|                                          |                                                |\n"
        "|                                          v                                                |\n"
        "|                   Pedagogical Complexity Profiler (<0.35, 0.35-0.48, >=0.48)              |\n"
        "|                                                                                           |\n"
        "|  [APPLICATION, SECURITY & TELEMETRY TIER]                                                 |\n"
        "|  Django 5.2 MVC + REST API + CSRF/Migration 0007 -> SQLite (dev) / PostgreSQL (container) |\n"
        "|  8-Screen Dark-Sidebar UI (Light/Dark) | Protected TED Player | Explorer | Saved | Paths  |\n"
        "+-------------------------------------------------------------------------------------------+"
    )
    story.append(Paragraph(arch_diagram_code.replace('\n', '<br/>').replace(' ', '&nbsp;'), styles["CodeBlock"]))

    story.append(Paragraph("2.2 Data Flow & Artifact Reproducibility Pipeline", styles["SectionHeading"]))
    story.append(Paragraph(
        "1. <b>Ingestion (Module 1):</b> Ingests 2,550 talks (2006–2017) with metadata (title, speaker, description, tags, transcript, views, ratings).<br/>"
        "2. <b>Preprocessing (Module 2):</b> Strips acoustic cues, normalizes unicode, handles missing transcripts via fallback content soups, extracts durations.<br/>"
        "3. <b>Reproducible Vectorization (Module 3):</b> Generates sparse TF-IDF matrices (44,613 dims), 384-dim S-BERT embeddings, <code>talk_ids_manifest.npy</code>, and <code>vectorization_manifest.json</code> (checked via <code>scripts/verify_artifacts.py</code> and <code>manage.py check_artifacts</code>).<br/>"
        "4. <b>Matching &amp; Fusion (Module 4):</b> Computes cosine similarities across lexical and semantic spaces, adding additive topic boosts and runtime SVD collaborative filtering once DB interactions accumulate.<br/>"
        "5. <b>Evaluation (Module 5):</b> Runs 100-query automated benchmarks against editorial proxies plus 4-dimension human rubric collection (200-record single-annotator internal review and live participant study).<br/>"
        "6. <b>Serving (Module 6 &amp; 8):</b> Serves responses via thread-safe Django singleton (<code>RecommenderService</code>) within interactive local latency (&lt;80ms mean benchmark loop).",
        styles["ReportBody"]
    ))

    story.append(Paragraph("2.3 Database Architecture, Security &amp; Concurrency Safeguards", styles["SectionHeading"]))
    story.append(Paragraph(
        "The relational schema is managed via Django ORM using SQLite locally and fail-loud PostgreSQL (<code>dj-database-url</code>) for production:<br/>"
        "• <b>Relational Integrity (Migration 0007):</b> Conditional <code>UniqueConstraint</code>s prevent duplicate user/session <code>SavedTalk</code> and <code>UserInteraction</code> rows; <code>CheckConstraint</code>s enforce progress status/percent invariants.<br/>"
        "• <b>Idempotent Telemetry &amp; Rate Limits:</b> Client UUIDs deduplicate heartbeat dwell increments (<code>1–300s</code> bounds, <code>GoalPathItem</code> membership, burst rate limits).<br/>"
        "• <b>Safe Progress Merging &amp; Retry Logic:</b> Deleting a learning path merges dwell time and ratings into general progress; exponential backoff with jitter retries transient SQLite lock contention.<br/>"
        "• <b>Security Hardening:</b> <code>DJANGO_DEBUG</code> defaults fail-closed to <code>False</code>; <code>@require_POST</code> + CSRF protect mutations; evaluator PII is restricted to staff.",
        styles["ReportBody"]
    ))

    story.append(PageBreak())

    # ==========================================
    # CHAPTER 3: TECHNOLOGY STACK
    # ==========================================
    story.append(PageTracker("ch3"))
    story.append(Paragraph("Chapter 3 — Technology Stack Specification", styles["ChapterHeading"]))
    story.append(HRFlowable(width="100%", thickness=1, color=CLR_TED_RED, spaceAfter=12, spaceBefore=0))

    tech_table = [
        [Paragraph("Technology", styles["TableHead"]), Paragraph("Category", styles["TableHead"]), Paragraph("Why Used & Project Location", styles["TableHead"])],
        [Paragraph("Python 3.11.7", styles["TableCellBold"]), Paragraph("Core Runtime", styles["TableCell"]), Paragraph("Primary programming language; provides robust scientific libraries and typing support.", styles["TableCell"])],
        [Paragraph("Django 5.2.19", styles["TableCellBold"]), Paragraph("Web Framework", styles["TableCell"]), Paragraph("Provides robust MVC architecture, ORM, CSRF protection, and admin dashboard in <code>Module_6_Django_Application</code>.", styles["TableCell"])],
        [Paragraph("Scikit-Learn 1.9.1", styles["TableCellBold"]), Paragraph("Machine Learning", styles["TableCell"]), Paragraph("Powers <code>TfidfVectorizer</code>, cosine distance, and <code>TruncatedSVD</code> collaborative matrix decomposition.", styles["TableCell"])],
        [Paragraph("Sentence-Transformers", styles["TableCellBold"]), Paragraph("Deep NLP", styles["TableCell"]), Paragraph("Implements <code>all-MiniLM-L6-v2</code> transformer model for dense 384-dim semantic embeddings.", styles["TableCell"])],
        [Paragraph("PyTorch 2.15.0", styles["TableCellBold"]), Paragraph("Deep Learning", styles["TableCell"]), Paragraph("Underlying neural tensor computation backend for transformer embedding inference.", styles["TableCell"])],
        [Paragraph("Pandas 3.0.6 & NumPy", styles["TableCellBold"]), Paragraph("Data Engineering", styles["TableCell"]), Paragraph("High-performance dataframe manipulation, feature extraction, and matrix vector algebra.", styles["TableCell"])],
        [Paragraph("SciPy 1.17.1", styles["TableCellBold"]), Paragraph("Sparse Math", styles["TableCell"]), Paragraph("Constructs memory-efficient <code>scipy.sparse.csr_matrix</code> for user-item interaction tracking.", styles["TableCell"])],
        [Paragraph("Matplotlib & Seaborn", styles["TableCellBold"]), Paragraph("Data Visualization", styles["TableCell"]), Paragraph("Renders publication-quality benchmark plots and accuracy-diversity frontiers in Module 5.", styles["TableCell"])],
        [Paragraph("ReportLab 5.1.2", styles["TableCellBold"]), Paragraph("PDF Generation", styles["TableCell"]), Paragraph("Generates dynamic, academic-grade PDF reports with running headers, footers, and tables.", styles["TableCell"])],
        [Paragraph("Bootstrap 5.3 &amp; Vanilla JS", styles["TableCellBold"]), Paragraph("Frontend UI", styles["TableCell"]), Paragraph("Responsive dark-navy sidebar, Light/Dark themes (<code>tedmind.css</code>, <code>tedmind.js</code>), and preserved TED player modals.", styles["TableCell"])],
        [Paragraph("Pytest 9.2.0 &amp; Django Runner", styles["TableCellBold"]), Paragraph("Testing Harness", styles["TableCell"]), Paragraph("Executes 178 verified tests across Core ML/Reproducibility (47), Evaluation (35), and Django/UI/Security (96).", styles["TableCell"])],
    ]
    t_tech = Table(tech_table, colWidths=[115, 100, 300])
    t_tech.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), CLR_PRIMARY),
        ('BOX', (0,0), (-1,-1), 1, CLR_BORDER),
        ('INNERGRID', (0,0), (-1,-1), 0.5, CLR_BORDER),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [CLR_BG_CARD, colors.white]),
    ]))
    story.append(t_tech)
    story.append(Spacer(1, 15))

    story.append(Paragraph("3.2 Architectural Invariants & Offline Execution", styles["SectionHeading"]))
    story.append(Paragraph(
        "To ensure total execution reliability in enterprise and offline environments, TEDMind enforces strict offline operation:<br/>"
        "• <b>Local Embedding &amp; Matrix Cache:</b> Precomputed and serialized into <code>ted_semantic_embeddings.npy</code> (~3.7 MB), <code>combined_tfidf_matrix.npz</code> (~7.4 MB), <code>talk_ids_manifest.npy</code>, and <code>vectorization_manifest.json</code> (dataset fingerprint <code>4f3dafa046320710</code>).<br/>"
        "• <b>Offline Environment Flags:</b> Enforces <code>HF_HUB_OFFLINE=1</code> and <code>TRANSFORMERS_OFFLINE=1</code>. The application starts instantly without querying Hugging Face servers or failing due to network proxy barriers.",
        styles["ReportBody"]
    ))

    story.append(PageBreak())

    # ==========================================
    # CHAPTER 4: COMPLETE APPLICATION EXECUTION
    # ==========================================
    story.append(PageTracker("ch4"))
    story.append(Paragraph("Chapter 4 — Complete Application Execution Guide", styles["ChapterHeading"]))
    story.append(HRFlowable(width="100%", thickness=1, color=CLR_TED_RED, spaceAfter=12, spaceBefore=0))

    story.append(Paragraph("4.1 Step-by-Step PowerShell Setup Guide", styles["SectionHeading"]))
    story.append(Paragraph(
        "Follow these exact commands verified on Windows PowerShell to configure, initialize, and launch TEDMind:",
        styles["ReportBody"]
    ))

    setup_code = (
        "# 1. Navigate to Project Root\n"
        "cd C:\\Users\\DELL\\Desktop\\INTERNSHIPS\\Infosys_SpringBoard\\Ted_Talk_Recommendation\n\n"
        "# 2. Activate Virtual Environment (Python 3.11.7)\n"
        ".\\venv\\Scripts\\Activate.ps1\n\n"
        "# 3. Prepare & Verify Reproducible ML Artifacts (First-Time / Clean Clone)\n"
        ".\\venv\\Scripts\\python.exe scripts\\prepare_artifacts.py\n"
        ".\\venv\\Scripts\\python.exe scripts\\verify_artifacts.py\n\n"
        "# 4. Configure Local .env (sets DJANGO_DEBUG=True locally; defaults False fail-closed)\n"
        "Copy-Item Module_6_Django_Application\\.env.example Module_6_Django_Application\\.env -ErrorAction SilentlyContinue\n\n"
        "# 5. Apply Database Migrations & Verify Readiness\n"
        "cd Module_6_Django_Application\n"
        "..\\venv\\Scripts\\python.exe manage.py migrate\n"
        "..\\venv\\Scripts\\python.exe manage.py check\n"
        "..\\venv\\Scripts\\python.exe manage.py check_artifacts\n"
        "..\\venv\\Scripts\\python.exe manage.py collectstatic --noinput\n\n"
        "# 6. Start the Development Web Server\n"
        "..\\venv\\Scripts\\python.exe manage.py runserver 127.0.0.1:8000\n"
    )
    story.append(Paragraph(setup_code.replace('\n', '<br/>').replace(' ', '&nbsp;'), styles["CodeBlock"]))

    story.append(Paragraph("4.2 Accessing the Live Web Interfaces", styles["SectionHeading"]))
    story.append(Paragraph(
        "Once the local server starts, navigate to:<br/>"
        "• <b>Home Discovery:</b> <code>http://127.0.0.1:8000/</code><br/>"
        "• <b>Explore Talks Catalog:</b> <code>http://127.0.0.1:8000/explore/</code><br/>"
        "• <b>Talk Detail &amp; TED Player:</b> <code>http://127.0.0.1:8000/talks/1/</code><br/>"
        "• <b>Recommendation Studio &amp; Results:</b> <code>http://127.0.0.1:8000/recommendations/</code><br/>"
        "• <b>Saved Talks &amp; Collections:</b> <code>http://127.0.0.1:8000/saved/</code><br/>"
        "• <b>Learning Paths &amp; Dashboard:</b> <code>http://127.0.0.1:8000/learning/</code><br/>"
        "• <b>Profile Settings:</b> <code>http://127.0.0.1:8000/accounts/profile/</code><br/>"
        "• <b>Human Evaluation Form &amp; Dashboard:</b> <code>/recommendations/evaluate/?talk_id=66</code> &amp; <code>/recommendations/evaluation-dashboard/</code><br/>"
        "• <b>Django Admin Console:</b> <code>http://127.0.0.1:8000/admin/</code>",
        styles["ReportBody"]
    ))

    story.append(Paragraph("4.3 Troubleshooting Common Execution Issues", styles["SectionHeading"]))
    story.append(Paragraph(
        "• <b>Missing Artifacts Fail-Loudly:</b> If TF-IDF, S-BERT embeddings, or <code>talk_ids_manifest.npy</code> are missing or misaligned, <code>RecommenderService</code> surfaces explicit initialization diagnostics via <code>manage.py check_artifacts</code>.<br/>"
        "• <b>SQLite Database Locked:</b> Exponential backoff with jitter retries transient lock contention in <code>apps/talks/services.py</code>.<br/>"
        "• <b>Model Loading Delay on Startup:</b> Offline matrix loading completes in ~0.88s profiling overhead (~6s full Django init); local benchmarked query inference runs under 80ms.",
        styles["ReportBody"]
    ))

    story.append(PageBreak())

    # ==========================================
    # CHAPTER 5: APPLICATION FEATURES
    # ==========================================
    story.append(PageTracker("ch5"))
    story.append(Paragraph("Chapter 5 — Application Features &amp; UI Walkthrough (December 3, 2026)", styles["ChapterHeading"]))
    story.append(HRFlowable(width="100%", thickness=1, color=CLR_TED_RED, spaceAfter=12, spaceBefore=0))

    story.append(Paragraph("5.1 Home Discovery (<code>/</code>) &amp; Light/Dark Mode Toggle", styles["SectionHeading"]))
    story.append(Paragraph(
        "The redesigned dark-navy sidebar shell pairs a responsive workspace with interactive <b>Light and Dark themes</b> "
        "(persisted in browser <code>localStorage</code> via pre-paint <code>tedmind-theme</code> initialization). The Home page "
        "presents <i>Discover. Learn. Grow.</i>, the live spotlight seed with the protected TED Play trigger, personalized "
        "topic recommendations, Continue Watching (from <code>TalkProgress</code>), Recommended Learning Paths, and Topic-Based Discovery.",
        styles["ReportBody"]
    ))

    img_home = str(PROJECT_ROOT / "docs" / "screenshots" / "01_home.png")
    if os.path.exists(img_home):
        story.append(KeepTogether([
            Image(img_home, width=390, height=260),
            Paragraph("Figure 5.1: Authenticated Home Discovery View (Light Mode) with Dark Navy Sidebar &amp; Live Spotlight Player.", styles["ImageCaption"]),
        ]))

    img_dark = str(PROJECT_ROOT / "docs" / "screenshots" / "13_dark_mode.png")
    if os.path.exists(img_dark):
        story.append(KeepTogether([
            Image(img_dark, width=390, height=260),
            Paragraph("Figure 5.2: Interactive Dark Mode ([data-theme='dark']) Preserving Contrast and Spotlight Media.", styles["ImageCaption"]),
        ]))

    story.append(PageBreak())

    story.append(Paragraph("5.2 Explore Talks Catalog (<code>/explore/</code>)", styles["SectionHeading"]))
    story.append(Paragraph(
        "Searches across talk titles, descriptions, speakers, tags, and transcripts across all 2,550 presentations, pairing "
        "a left <b>Topic Filters</b> sidebar (with live catalog counts), speaker search, <b>Sort By</b> selector "
        "(<code>relevance</code>, <code>views</code>, <code>newest</code>, <code>duration</code>), CSRF bookmarking, and pagination.",
        styles["ReportBody"]
    ))

    img_explore = str(PROJECT_ROOT / "docs" / "screenshots" / "02_explore.png")
    if os.path.exists(img_explore):
        story.append(KeepTogether([
            Image(img_explore, width=390, height=260),
            Paragraph("Figure 5.3: Explore Talks Catalog with Sorting, Topic Sidebar Counts, and Talk Thumbnails.", styles["ImageCaption"]),
        ]))

    story.append(Paragraph("5.3 Talk Details &amp; Preserved In-App TED Video Player (<code>/talks/&lt;id&gt;/</code>)", styles["SectionHeading"]))
    story.append(Paragraph(
        "Retains the protected embedded TED video player (<code>#tedDetailPlayerSection</code> / <code>#tedDetailEmbedIframe</code>) "
        "alongside catalog-derived <b>Key Takeaways</b>, one-click <b>Share</b> (Clipboard / Web Share API), full transcript, "
        "1–5 star ratings, Like/Dislike toggles, Mark Watched state, and companion recommendations.",
        styles["ReportBody"]
    ))

    img_detail = str(PROJECT_ROOT / "docs" / "screenshots" / "03_talk_detail.png")
    if os.path.exists(img_detail):
        story.append(KeepTogether([
            Image(img_detail, width=390, height=260),
            Paragraph("Figure 5.4: Talk Detail View Showing Protected In-App TED Embed Player, Share Action &amp; Metadata.", styles["ImageCaption"]),
        ]))

    story.append(PageBreak())

    story.append(Paragraph("5.4 Recommendation Studio &amp; Hybrid Results (<code>/recommendations/</code>)", styles["SectionHeading"]))
    story.append(Paragraph(
        "Lets learners combine Method A (Seed Talk), Method B (Topic Themes), Method C (Curiosity Prompt), and Saved Library "
        "profile bias across TF-IDF, Semantic S-BERT, and Hybrid models with adjustable MMR diversification (&lambda;=0.1 to 1.0) "
        "and transparent score breakdown badges.",
        styles["ReportBody"]
    ))

    img_studio = str(PROJECT_ROOT / "docs" / "screenshots" / "14_recommendation_studio.png")
    if os.path.exists(img_studio):
        story.append(KeepTogether([
            Image(img_studio, width=390, height=260),
            Paragraph("Figure 5.5: Recommendation Studio with Multi-Signal Input Tabs and Library Personalization Switch.", styles["ImageCaption"]),
        ]))

    img_rec = str(PROJECT_ROOT / "docs" / "screenshots" / "04_recommendations.png")
    if os.path.exists(img_rec):
        story.append(KeepTogether([
            Image(img_rec, width=390, height=260),
            Paragraph("Figure 5.6: Hybrid + MMR (&lambda;=0.70) Recommendation Results with Score Breakdowns &amp; Inline Player.", styles["ImageCaption"]),
        ]))

    story.append(PageBreak())

    story.append(Paragraph("5.5 Saved Talks (<code>/saved/</code>) &amp; Collections (<code>/collections/&lt;id&gt;/</code>)", styles["SectionHeading"]))
    story.append(Paragraph(
        "Authenticated and guest users bookmark talks under database uniqueness constraints (Migration 0007). Saved Talks adds "
        "database-backed <b>All / To Watch / Watched</b> status filters (via <code>ViewingHistory</code> + completed "
        "<code>TalkProgress</code>), Watch/Rewatch CTAs, CSRF Remove buttons, and custom curated study Collections.",
        styles["ReportBody"]
    ))

    img_saved = str(PROJECT_ROOT / "docs" / "screenshots" / "05_library.png")
    if os.path.exists(img_saved):
        story.append(KeepTogether([
            Image(img_saved, width=390, height=260),
            Paragraph("Figure 5.7: Authenticated Saved Talks Library with All / To Watch / Watched Filters &amp; Thumbnails.", styles["ImageCaption"]),
        ]))

    img_col = str(PROJECT_ROOT / "docs" / "screenshots" / "06_collections.png")
    if os.path.exists(img_col):
        story.append(KeepTogether([
            Image(img_col, width=390, height=260),
            Paragraph("Figure 5.8: Authenticated Custom Study Collection View with Talk Notes.", styles["ImageCaption"]),
        ]))

    story.append(PageBreak())

    story.append(Paragraph("5.6 Learning Paths, Dashboard Analytics (<code>/learning/</code>) &amp; Roadmaps", styles["SectionHeading"]))
    story.append(Paragraph(
        "The Learning Dashboard combines DB-computed analytics cards (<b>Talks Watched</b>, <b>Saved Talks</b>, "
        "<b>Completed Paths</b>, <b>Tracked Learning Time</b>), Topic Interests, Recent Activity, and a 3-stage "
        "calibration legend (664 Foundational, 1,543 Intermediate, 343 Specialized). Pathway Roadmaps support +15s UUID "
        "heartbeats, completion progression, adaptive Next Best Talk selection, and safe deletion merges.",
        styles["ReportBody"]
    ))

    img_learn = str(PROJECT_ROOT / "docs" / "screenshots" / "11_learning_dashboard.png")
    if os.path.exists(img_learn):
        story.append(KeepTogether([
            Image(img_learn, width=390, height=260),
            Paragraph("Figure 5.9: Learning Dashboard with DB Metrics, Stage Calibration Legend &amp; Active Pathways.", styles["ImageCaption"]),
        ]))

    img_path = str(PROJECT_ROOT / "docs" / "screenshots" / "12_learning_path_detail.png")
    if os.path.exists(img_path):
        story.append(KeepTogether([
            Image(img_path, width=390, height=260),
            Paragraph("Figure 5.10: Interactive Learning Path Roadmap with Complexity Estimates &amp; Progress Triggers.", styles["ImageCaption"]),
        ]))

    story.append(PageBreak())

    story.append(Paragraph("5.7 Profile Settings (<code>/accounts/profile/</code>), Evaluation Dashboard &amp; Human Eval", styles["SectionHeading"]))
    story.append(Paragraph(
        "Profile Settings edits user First/Last Name, Email, Bio, Topic Interests, and algorithmic personalization opt-out. "
        "Module 5 routes provide a 4-dimension participant Human Evaluation form and a side-by-side Evaluation Dashboard "
        "(staff-only evaluator PII controls).",
        styles["ReportBody"]
    ))

    img_prof = str(PROJECT_ROOT / "docs" / "screenshots" / "07_profile.png")
    if os.path.exists(img_prof):
        story.append(KeepTogether([
            Image(img_prof, width=390, height=260),
            Paragraph("Figure 5.11: Authenticated User Profile &amp; Algorithmic Personalization Settings.", styles["ImageCaption"]),
        ]))

    img_dash = str(PROJECT_ROOT / "docs" / "screenshots" / "09_evaluation_dashboard.png")
    if os.path.exists(img_dash):
        story.append(KeepTogether([
            Image(img_dash, width=390, height=260),
            Paragraph("Figure 5.12: Live Evaluation Dashboard Comparing Offline Benchmarks vs. Live Submissions.", styles["ImageCaption"]),
        ]))

    story.append(PageBreak())

    img_eval = str(PROJECT_ROOT / "docs" / "screenshots" / "10_human_evaluation.png")
    if os.path.exists(img_eval):
        story.append(KeepTogether([
            Image(img_eval, width=390, height=260),
            Paragraph("Figure 5.13: Human Evaluation Form with 4-Dimension Graded Relevance Rubric.", styles["ImageCaption"]),
        ]))

    img_admin = str(PROJECT_ROOT / "docs" / "screenshots" / "08_admin.png")
    if os.path.exists(img_admin):
        story.append(KeepTogether([
            Image(img_admin, width=390, height=260),
            Paragraph("Figure 5.14: Authenticated Django Admin Console with Protected Learning Path Safeguards.", styles["ImageCaption"]),
        ]))

    story.append(PageBreak())

    # ==========================================
    # CHAPTER 6: RECOMMENDATION ENGINE
    # ==========================================
    story.append(PageTracker("ch6"))
    story.append(Paragraph("Chapter 6 — Recommendation Engine &amp; Formulas", styles["ChapterHeading"]))
    story.append(HRFlowable(width="100%", thickness=1, color=CLR_TED_RED, spaceAfter=12, spaceBefore=0))

    story.append(Paragraph("6.1 Multi-Signal Hybrid Mathematical Formulation", styles["SectionHeading"]))
    story.append(Paragraph(
        "TEDMind combines lexical TF-IDF similarity, dense Sentence-BERT similarity, incremental collaborative filtering "
        "(when database user interactions exist), and bounded additive topic boosts. Given a target query <i>q</i> and candidate talk <i>d</i>:",
        styles["ReportBody"]
    ))

    formula_hybrid = (
        "S_hybrid(q, d) = w_tfidf * S_tfidf(q, d) + w_sem * S_sem(q, d) + w_cf * S_cf(q, d) + Boost_tags(d, interests)\n"
        "Configured Defaults (RecommenderConfig): w_tfidf = 0.40, w_sem = 0.40, w_cf = 0.20 (+ <= 0.30 additive tag boost)\n"
        "Dynamic Cold-Start Re-normalization (when CF interactions absent): w_cf -> 0.0; w_tfidf = 0.50, w_sem = 0.50"
    )
    story.append(Paragraph(formula_hybrid.replace('\n', '<br/>').replace(' ', '&nbsp;'), styles["FormulaBlock"]))

    story.append(Paragraph("6.2 Component Signal Formulations", styles["SubSectionHeading"]))
    story.append(Paragraph(
        "1. <b>Multi-Field TF-IDF Lexical Similarity (<i>S</i><sub>tfidf</sub>):</b><br/>"
        "Constructs a 44,613-dimensional L2-normalized sparse feature space concatenating field vectorizers parameterized by "
        "<code>FieldWeights</code> (title 0.20, description 0.25, tags 0.30, transcript 0.25).<br/>"
        "2. <b>Sentence-BERT Dense Semantic Similarity (<i>S</i><sub>sem</sub>):</b><br/>"
        "Uses 384-dimensional unit-normalized embeddings from <code>all-MiniLM-L6-v2</code>: "
        "<code>S_sem(q, d) = e_q · e_d</code>.<br/>"
        "3. <b>Topical Interest Boost (<code>Boost_tags</code>):</b><br/>"
        "Adds <code>min(0.30, 0.10 * matched_tags)</code> when user topic preferences match talk tags.<br/>"
        "4. <b>Item-Item &amp; TruncatedSVD Collaborative Filtering (<i>S</i><sub>cf</sub>):</b><br/>"
        "Public Kaggle TED files omit external user IDs (<code>UNSUPPORTED_DATA_ABSENT</code>), so offline benchmarks do not evaluate CF. "
        "In the runtime web app, <code>CollaborativeRecommender</code> builds a sparse CSR user-item matrix over genuine in-app "
        "<code>UserInteraction</code> events (like +1.0, bookmark +0.8, watched +0.5, dislike -1.0, star ratings [-1, 1]) and safely "
        "falls back to cold-start mode (<i>w</i><sub>cf</sub>=0.0) until sufficient user feedback is logged.",
        styles["ReportBody"]
    ))

    story.append(Paragraph("6.3 Maximal Marginal Relevance (MMR) Diversification", styles["SectionHeading"]))
    story.append(Paragraph(
        "Pure similarity search frequently returns talks covering nearly identical angles. TEDMind applies sparse incremental MMR "
        "diversification to trade redundant similarity for topical breadth:",
        styles["ReportBody"]
    ))

    formula_mmr = (
        "d_next = argmax_{d in C \\ R} [ lambda * S_hybrid(q, d) - (1 - lambda) * max_{d_j in R} cos(e_d, e_dj) ]\n"
        "Tuned Hyperparameter: lambda = 0.70 (70% relevance vs. 30% redundancy penalty across candidate pool)"
    )
    story.append(Paragraph(formula_mmr.replace('\n', '<br/>').replace(' ', '&nbsp;'), styles["FormulaBlock"]))

    story.append(Paragraph("6.4 Pedagogical Complexity Estimator Formulation", styles["SectionHeading"]))
    story.append(Paragraph(
        "To sequence talks into progressive learning stages, the complexity score <i>C</i>(<i>d</i>) &isin; [0, 1] is computed as:",
        styles["ReportBody"]
    ))

    formula_comp = (
        "C(d) = 0.35 * LexicalSophistication(d) + 0.25 * InformationPacing(d) + 0.20 * DomainLexicon(d) + 0.20 * DurationLoad(d)\n"
        "Empirical Quantile Calibration Boundaries (N = 2,550 talks):\n"
        "• Foundational Stage: C(d) &lt; 0.35        ---&gt; 664 talks (26.0%)\n"
        "• Intermediate Stage: 0.35 &lt;= C(d) &lt; 0.48 ---&gt; 1,543 talks (60.5%)\n"
        "• Specialized Stage:  C(d) &gt;= 0.48       ---&gt; 343 talks (13.5%)"
    )
    story.append(Paragraph(formula_comp.replace('\n', '<br/>').replace(' ', '&nbsp;'), styles["FormulaBlock"]))

    story.append(PageBreak())

    # ==========================================
    # CHAPTER 7: EVALUATION METHODOLOGY
    # ==========================================
    story.append(PageTracker("ch7"))
    story.append(Paragraph("Chapter 7 — Evaluation Methodology", styles["ChapterHeading"]))
    story.append(HRFlowable(width="100%", thickness=1, color=CLR_TED_RED, spaceAfter=12, spaceBefore=0))

    story.append(Paragraph("7.1 Offline Proxy, Internal Single-Annotator Review &amp; Crowdsourced Human Study", styles["SectionHeading"]))
    story.append(Paragraph(
        "Scientific integrity requires strictly separating <b>offline editorial proxy benchmarks</b>, "
        "<b>internal single-annotator qualitative grading</b>, and <b>independent multi-rater crowdsourced evaluation</b>:",
        styles["ReportBody"]
    ))

    comp_table = [
        [Paragraph("Dimension", styles["TableHead"]), Paragraph("Offline Editorial Proxy (<code>related_talks</code>)", styles["TableHead"]), Paragraph("Internal Single-Rater &amp; Live Web Study", styles["TableHead"])],
        [Paragraph("Source", styles["TableCellBold"]), Paragraph("TED.com editorial curators (static catalog metadata)", styles["TableCell"]), Paragraph("1 internal reviewer (CSV 200/200) + live web form (/evaluate/)", styles["TableCell"])],
        [Paragraph("Sample Size", styles["TableCellBold"]), Paragraph("100 deterministic queries over 2,550-talk catalog", styles["TableCell"]), Paragraph("200 template records / 200 graded by expert_evaluator_1", styles["TableCell"])],
        [Paragraph("Granularity", styles["TableCellBold"]), Paragraph("Binary membership in curated companion talk slots", styles["TableCell"]), Paragraph("4-metric scale (Relevance 0–3, Usefulness 1–5, Novelty 1–5, Intent)", styles["TableCell"])],
        [Paragraph("Scientific Validity", styles["TableCellBold"]), Paragraph("Editorial companion proxy, not live clickstreams", styles["TableCell"]), Paragraph("Single-rater internal signal; multi-rater crowd validation pending", styles["TableCell"])],
        [Paragraph("Status in Repo", styles["TableCellBold"]), Paragraph("<b>EXECUTED &amp; BENCHMARKED (100/100)</b>", styles["TableCellBold"]), Paragraph("<b>200/200 INTERNAL REVIEW; MULTI-RATER PENDING</b>", styles["TableCellBold"])],
    ]
    t_comp = Table(comp_table, colWidths=[105, 205, 205])
    t_comp.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), CLR_PRIMARY),
        ('BOX', (0,0), (-1,-1), 1, CLR_BORDER),
        ('INNERGRID', (0,0), (-1,-1), 0.5, CLR_BORDER),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [CLR_BG_CARD, colors.white]),
    ]))
    story.append(t_comp)
    story.append(Spacer(1, 15))

    story.append(Paragraph("7.2 Mathematical Definitions of Evaluated Metrics", styles["SectionHeading"]))
    story.append(Paragraph(
        "• <b>NDCG@K (Normalized Discounted Cumulative Gain):</b> <code>DCG@K = sum_{i=1}^K (2^{rel_i} - 1) / log_2(i + 1)</code> normalized by ideal <code>IDCG@K</code>.<br/>"
        "• <b>MAP@K (Mean Average Precision):</b> <code>MAP@K = (1 / |Q|) sum_{q} (1 / min(K, |Rel_q|)) sum_{k=1}^K Precision(k) * rel(k)</code>.<br/>"
        "• <b>Intra-List Diversity (ILD@K):</b> <code>ILD@K = (2 / (K * (K - 1))) sum_{i &lt; j} (1 - cos(e_i, e_j))</code> over result embeddings.<br/>"
        "• <b>Catalogue Coverage Ratio:</b> <code>Coverage = |union_{q in Q} Rec_{q,K}| / |Catalogue| * 100%</code>.<br/>"
        "• <b>Information-Theoretic Novelty:</b> <code>Novelty = (1 / K) sum_{i=1}^K -log_2(views_i / sum views)</code> (in self-information bits).",
        styles["ReportBody"]
    ))

    story.append(PageBreak())

    # ==========================================
    # CHAPTER 8: EVALUATION RESULTS
    # ==========================================
    story.append(PageTracker("ch8"))
    story.append(Paragraph("Chapter 8 — Benchmark Evaluation Results", styles["ChapterHeading"]))
    story.append(HRFlowable(width="100%", thickness=1, color=CLR_TED_RED, spaceAfter=12, spaceBefore=0))

    story.append(Paragraph("8.1 Official Benchmark Scorecard (Executed on 100 Queries)", styles["SectionHeading"]))
    story.append(Paragraph(
        "The evaluation pipeline was executed using a deterministic sample of 100 evaluation queries (<code>random_seed=42</code>) "
        "under identical exclusion and catalog constraints (<code>benchmark_summary_table.csv</code>):",
        styles["ReportBody"]
    ))

    bench_table = [
        [Paragraph("Model", styles["TableHead"]), Paragraph("NDCG@10", styles["TableHead"]), Paragraph("MAP@10", styles["TableHead"]), Paragraph("Prec@10", styles["TableHead"]), Paragraph("Recall@10", styles["TableHead"]), Paragraph("ILD@10", styles["TableHead"]), Paragraph("Coverage", styles["TableHead"]), Paragraph("Novelty", styles["TableHead"]), Paragraph("Latency", styles["TableHead"])],
        [Paragraph("TF-IDF Content", styles["TableCellBold"]), Paragraph("0.0063", styles["TableCellCenter"]), Paragraph("0.0026", styles["TableCellCenter"]), Paragraph("0.0040", styles["TableCellCenter"]), Paragraph("0.0077", styles["TableCellCenter"]), Paragraph("0.6851", styles["TableCellCenter"]), Paragraph("51.88%", styles["TableCellCenter"]), Paragraph("11.85 b", styles["TableCellCenter"]), Paragraph("68.84 ms", styles["TableCellCenter"])],
        [Paragraph("Sentence-BERT", styles["TableCellBold"]), Paragraph("0.0053", styles["TableCellCenter"]), Paragraph("0.0018", styles["TableCellCenter"]), Paragraph("0.0040", styles["TableCellCenter"]), Paragraph("0.0073", styles["TableCellCenter"]), Paragraph("0.5597", styles["TableCellCenter"]), Paragraph("48.98%", styles["TableCellCenter"]), Paragraph("11.85 b", styles["TableCellCenter"]), Paragraph("42.37 ms", styles["TableCellCenter"])],
        [Paragraph("Hybrid (No MMR)", styles["TableCellBold"]), Paragraph("<b>0.0076</b>", styles["TableCellCenter"]), Paragraph("<b>0.0035</b>", styles["TableCellCenter"]), Paragraph("0.0040", styles["TableCellCenter"]), Paragraph("0.0073", styles["TableCellCenter"]), Paragraph("0.5763", styles["TableCellCenter"]), Paragraph("50.59%", styles["TableCellCenter"]), Paragraph("11.84 b", styles["TableCellCenter"]), Paragraph("51.38 ms", styles["TableCellCenter"])],
        [Paragraph("Hybrid + MMR", styles["TableCellBold"]), Paragraph("0.0074", styles["TableCellCenter"]), Paragraph("0.0033", styles["TableCellCenter"]), Paragraph("0.0040", styles["TableCellCenter"]), Paragraph("0.0073", styles["TableCellCenter"]), Paragraph("<b>0.6953</b>", styles["TableCellCenter"]), Paragraph("<b>54.16%</b>", styles["TableCellCenter"]), Paragraph("11.85 b", styles["TableCellCenter"]), Paragraph("76.51 ms", styles["TableCellCenter"])],
    ]
    t_bench = Table(bench_table, colWidths=[85, 56, 50, 52, 56, 50, 54, 52, 60])
    t_bench.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), CLR_PRIMARY),
        ('BOX', (0,0), (-1,-1), 1, CLR_BORDER),
        ('INNERGRID', (0,0), (-1,-1), 0.5, CLR_BORDER),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [CLR_BG_CARD, colors.white]),
    ]))
    story.append(t_bench)
    story.append(Spacer(1, 10))

    story.append(Paragraph("8.2 Analytical Interpretation of Results &amp; Trade-offs", styles["SectionHeading"]))
    story.append(Paragraph(
        "1. <b>Hybrid Superiority:</b> The Hybrid model achieves the highest NDCG@10 (0.0076) and MAP@10 (0.0035), combining "
        "lexical precision with dense semantic conceptual similarity.<br/>"
        "2. <b>Explicit MMR Relevance–Diversity Trade-off (&lambda;=0.70):</b> Enabling MMR raises ILD@10 by <b>+20.6%</b> "
        "(0.5763 &rarr; 0.6953) and expands catalog coverage by +3.57 pp (50.59% &rarr; 54.16%), while trading a modest "
        "editorial-proxy relevance drop of -0.0002 (-2.6% relative) on NDCG@10 (0.0076 &rarr; 0.0074) and -0.0002 (-5.7% relative) "
        "on MAP@10 (0.0035 &rarr; 0.0033), plus +25.13 ms benchmark overhead for iterative pairwise candidate similarity checks.<br/>"
        "3. <b>Catalogue Reach:</b> Hybrid + MMR exposes 1,381 of 2,550 talks across 100 queries, mitigating popularity concentration.<br/>"
        "4. <b>Local Host Benchmark Latency (Not Production SLA):</b> On the local Windows evaluation host, warmed isolated profiling "
        "(<code>performance_report.json</code>, 0.875s load, +25.44 MB RAM) averages 30.95 ms (SBERT), 33.60 ms (TF-IDF), 36.34 ms "
        "(Hybrid), and 50.01 ms (Hybrid+MMR), while full 100-query benchmark loops measure 42.37–76.51 ms.",
        styles["ReportBody"]
    ))

    # Embed Plots
    p_ndcg = str(PROJECT_ROOT / "Module_5_Evaluation_Metrics" / "results" / "plots" / "01_ndcg_comparison.png")
    if os.path.exists(p_ndcg):
        story.append(Image(p_ndcg, width=480, height=240))
        story.append(Paragraph("Figure 8.1: NDCG Across Evaluation Cutoffs (K=5, 10, 20).", styles["ImageCaption"]))

    story.append(PageBreak())

    p_trade = str(PROJECT_ROOT / "Module_5_Evaluation_Metrics" / "results" / "plots" / "07_accuracy_diversity_tradeoff.png")
    if os.path.exists(p_trade):
        story.append(Image(p_trade, width=480, height=240))
        story.append(Paragraph("Figure 8.2: Accuracy (NDCG@10) vs. Diversity (ILD@10) Pareto Frontier.", styles["ImageCaption"]))

    p_lat = str(PROJECT_ROOT / "Module_5_Evaluation_Metrics" / "results" / "plots" / "06_latency_comparison.png")
    if os.path.exists(p_lat):
        story.append(Image(p_lat, width=480, height=240))
        story.append(Paragraph("Figure 8.3: Online Latency Comparison (Mean vs. P95 milliseconds).", styles["ImageCaption"]))

    story.append(PageBreak())

    # ==========================================
    # CHAPTER 9: HUMAN EVALUATION
    # ==========================================
    story.append(PageTracker("ch9"))
    story.append(Paragraph("Chapter 9 — Human Evaluation Methodology, Internal Review &amp; Multi-Rater Plan", styles["ChapterHeading"]))
    story.append(HRFlowable(width="100%", thickness=1, color=CLR_TED_RED, spaceAfter=12, spaceBefore=0))

    story.append(Paragraph("9.1 Scientific Need &amp; 4-Dimension Rubric Specification", styles["SectionHeading"]))
    story.append(Paragraph(
        "Because offline editorial companion links reflect historical human curation rather than broad learner utility, "
        "TEDMind implements a standardized 4-dimension human evaluation rubric:",
        styles["ReportBody"]
    ))

    rubric_table = [
        [Paragraph("Dimension", styles["TableHead"]), Paragraph("Scale", styles["TableHead"]), Paragraph("Scoring Criteria &amp; Anchor Definitions", styles["TableHead"])],
        [Paragraph("Graded Relevance", styles["TableCellBold"]), Paragraph("0 to 3", styles["TableCellCenter"]), Paragraph("<b>0:</b> Completely unrelated | <b>1:</b> Tangential context | <b>2:</b> Relevant theme | <b>3:</b> Highly relevant companion talk", styles["TableCell"])],
        [Paragraph("Learning Usefulness", styles["TableCellBold"]), Paragraph("1 to 5", styles["TableCellCenter"]), Paragraph("Practical utility of the talk in expanding understanding of the core concept or subject domain.", styles["TableCell"])],
        [Paragraph("Content Novelty", styles["TableCellBold"]), Paragraph("1 to 5", styles["TableCellCenter"]), Paragraph("Degree of serendipity; whether the recommendation introduced a fresh, unexpected perspective.", styles["TableCell"])],
        [Paragraph("Willingness to Watch", styles["TableCellBold"]), Paragraph("Binary (0/1)", styles["TableCellCenter"]), Paragraph("Would the participant genuinely invest 15–20 minutes to watch this talk based on the recommendation?", styles["TableCell"])],
    ]
    t_rub = Table(rubric_table, colWidths=[110, 65, 340])
    t_rub.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), CLR_PRIMARY),
        ('BOX', (0,0), (-1,-1), 1, CLR_BORDER),
        ('INNERGRID', (0,0), (-1,-1), 0.5, CLR_BORDER),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [CLR_BG_CARD, colors.white]),
    ]))
    story.append(t_rub)
    story.append(Spacer(1, 15))

    story.append(Paragraph("9.2 Provenance Distinction: Template vs. Single-Annotator Internal Review vs. Crowd Validation", styles["SectionHeading"]))
    story.append(Paragraph(
        "<b>Strict Scientific Integrity Disclosure:</b> Every evaluation artifact in <code>Module_5_Evaluation_Metrics/results/reports/</code> "
        "is strictly categorized below so internal work is never conflated with independent multi-rater consensus:<br/>"
        "• <b>1. Prepared Annotation Template (<code>human_relevance_annotation_template.csv</code>):</b> 200 unlabeled query-candidate records across 10 seed queries &times; 4 models (top 5 each) prepared for human grading.<br/>"
        "• <b>2. Submitted Internal Annotations (<code>human_relevance_annotations.csv</code> &amp; <code>human_evaluation_status.json</code>):</b> "
        "Contains <b>200 / 200 labeled records</b> (status <code>COMPLETED_HUMAN_EVALUATION</code>; distribution: Grade 0 = 31, Grade 1 = 78, Grade 2 = 87, Grade 3 = 4; "
        "<code>graded_ndcg_at_5</code>: Hybrid 1.0000, Semantic 0.9969, Hybrid_MMR 0.9958, TF-IDF 0.9847).<br/>"
        "• <b>3. Single-Annotator Internal Evaluation Boundary:</b> All 200 static grades were assigned by <b>one internal evaluator</b> "
        "(<code>unique_annotators_count = 1</code>, <code>annotator_ids = ['expert_evaluator_1']</code>, <code>is_single_annotator = true</code>). "
        "<b>This is NOT an independent crowdsourced evaluation</b>.<br/>"
        "• <b>4. Live Participant Web Interface (<code>/recommendations/evaluate/</code>):</b> Deployed with duplicate-prevention constraints to collect genuine external ratings in <code>HumanEvaluation</code> (preliminary submissions visible on the dashboard).",
        styles["ReportBody"]
    ))

    story.append(Paragraph("9.3 Inter-Annotator Reliability Plan (Not Yet Computable for n=1)", styles["SectionHeading"]))
    story.append(Paragraph(
        "Because the static CSV contains only one unique annotator (<i>n</i> = 1), <b>Cohen's &kappa; and Fleiss' &kappa; inter-rater reliability "
        "have NOT been computed and are not claimed</b>. Multi-rater validation requires:<br/>"
        "1. <b>Independent Cohort:</b> At least 15 external participants grading common seed queries via <code>/recommendations/evaluate/</code>.<br/>"
        "2. <b>Overlap Design:</b> 150 unique recommendation pairs graded with 3-fold rater overlap (450 total submissions).<br/>"
        "3. <b>Agreement Target:</b> Compute pairwise Cohen's &kappa; and multi-rater Fleiss' &kappa; targeting substantial agreement (&kappa; &gt; 0.60).",
        styles["ReportBody"]
    ))

    story.append(PageBreak())

    # ==========================================
    # CHAPTER 10: SOFTWARE TESTING
    # ==========================================
    story.append(PageTracker("ch10"))
    story.append(Paragraph("Chapter 10 — Software Testing &amp; Quality Assurance", styles["ChapterHeading"]))
    story.append(HRFlowable(width="100%", thickness=1, color=CLR_TED_RED, spaceAfter=12, spaceBefore=0))

    story.append(Paragraph("10.1 Verified Test Execution Summary (178 / 178 Passing)", styles["SectionHeading"]))
    story.append(Paragraph(
        "All 178 automated tests across 25 active test modules were executed cleanly with 0 failures and 0 skipped assertions "
        "(note: historical <code>main</code> <code>f94201b</code> contained 110 test methods; non-existent files <code>test_models.py</code> "
        "and <code>test_recommendation_services.py</code> are absent from this repository):",
        styles["ReportBody"]
    ))

    test_table = [
        [Paragraph("Test Suite Module &amp; Active Files", styles["TableHead"]), Paragraph("Command Executed", styles["TableHead"]), Paragraph("Passed", styles["TableHead"]), Paragraph("Time", styles["TableHead"]), Paragraph("Status", styles["TableHead"])],
        [Paragraph("<b>Core ML, CF, Learning &amp; Reproducibility (7 files)</b><br/><code>test_data</code>(6), <code>test_vectorization</code>(3), <code>test_recommender</code>(8), <code>test_evaluation</code>(3), <code>test_learning</code>(18), <code>test_collaborative</code>(7), <code>test_artifact_reproducibility</code>(2)", styles["TableCell"]), Paragraph(".\\venv\\Scripts\\python.exe -m pytest tests -q", styles["TableCell"]), Paragraph("47 / 47", styles["TableCellCenter"]), Paragraph("142.01s", styles["TableCellCenter"]), Paragraph("<font color='#10B981'><b>100% PASS</b></font>", styles["TableCellCenter"])],
        [Paragraph("<b>Module 5 Evaluation Suite (8 files)</b><br/><code>test_ranking_metrics</code>(10), <code>test_diversity_metrics</code>(5), <code>test_coverage_metrics</code>(3), <code>test_benchmark</code>(3), <code>test_evaluation_dataset</code>(3), <code>test_human_evaluation</code>(7), <code>test_interactive_human_eval</code>(3), <code>test_robustness</code>(1)", styles["TableCell"]), Paragraph(".\\venv\\Scripts\\python.exe -m pytest Module_5_Evaluation_Metrics/tests -q", styles["TableCell"]), Paragraph("35 / 35", styles["TableCellCenter"]), Paragraph("39.40s", styles["TableCellCenter"]), Paragraph("<font color='#10B981'><b>100% PASS</b></font>", styles["TableCellCenter"])],
        [Paragraph("<b>Django Web, API, Security &amp; UI (10 files)</b><br/><code>test_views</code>(9), <code>test_accounts</code>(7), <code>test_api</code>(10), <code>test_interactions</code>(6), <code>test_search</code>(13), <code>test_learning_services</code>(20), <code>test_learning_admin</code>(7), <code>test_module8_e2e_verification</code>(3), <code>test_security_and_fixes</code>(12), <code>test_ui_integration</code>(9)", styles["TableCell"]), Paragraph("cd Module_6_Django_Application<br/>..\\venv\\Scripts\\python.exe manage.py test tests --verbosity=2", styles["TableCell"]), Paragraph("96 / 96", styles["TableCellCenter"]), Paragraph("369.80s", styles["TableCellCenter"]), Paragraph("<font color='#10B981'><b>100% PASS</b></font>", styles["TableCellCenter"])],
        [Paragraph("<b>TOTAL AUTOMATED TEST MATRIX</b>", styles["TableCellBold"]), Paragraph("All 25 Active Test Files Verified", styles["TableCellBold"]), Paragraph("<b>178 / 178</b>", styles["TableCellCenter"]), Paragraph("<b>551.21s</b>", styles["TableCellCenter"]), Paragraph("<font color='#10B981'><b>100% PASS</b></font>", styles["TableCellCenter"])],
    ]
    t_test = Table(test_table, colWidths=[190, 155, 55, 50, 65])
    t_test.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), CLR_PRIMARY),
        ('BOX', (0,0), (-1,-1), 1, CLR_BORDER),
        ('INNERGRID', (0,0), (-1,-1), 0.5, CLR_BORDER),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('ROWBACKGROUNDS', (0,1), (-1,-2), [CLR_BG_CARD, colors.white]),
        ('BACKGROUND', (0,-1), (-1,-1), colors.HexColor("#EFF6FF")),
    ]))
    story.append(t_test)
    story.append(Spacer(1, 15))

    story.append(Paragraph("10.2 Robustness &amp; Boundary Stress Testing (12 / 12 Checks Passed)", styles["SectionHeading"]))
    story.append(Paragraph(
        "The automated stress harness (<code>evaluation/robustness.py</code>) validates system behavior under extreme conditions:<br/>"
        "• <b>Empty Query Input:</b> Returns graceful empty list without raising uncaught exceptions.<br/>"
        "• <b>Out-of-Vocabulary &amp; Long Text:</b> Handled cleanly across sparse and dense transforms.<br/>"
        "• <b>Extreme K Values (K=1, K=50000):</b> Safely bounded to available catalog size (2,549 excluding seed).<br/>"
        "• <b>Cold Start Items &amp; Cold Users:</b> Dynamic weight re-normalization (0.50 TF-IDF, 0.50 S-BERT).<br/>"
        "• <b>Duplicate &amp; Disliked Exclusions:</b> Strictly excludes seed talk and disliked talks.",
        styles["ReportBody"]
    ))

    story.append(Paragraph("10.3 Django Integrity, Artifact &amp; Headless Chrome UI Checks", styles["SectionHeading"]))
    story.append(Paragraph(
        "• <b>System &amp; Schema Hygiene:</b> <code>manage.py check</code> (0 issues), <code>makemigrations --check --dry-run</code> (No changes detected), "
        "<code>migrate --plan</code> (No planned migration operations), and <code>git diff --check</code> (exit 0).<br/>"
        "• <b>ML Artifact Readiness:</b> <code>manage.py check_artifacts</code> reports <code>ready: true</code> (2,550 records, fingerprint <code>4f3dafa046320710</code>, "
        "TF-IDF <code>[2550, 44613]</code>, embeddings <code>[2550, 384]</code>).<br/>"
        "• <b>Browser CDP Verification:</b> Automated Chrome headless inspection across desktop (1440&times;960) and mobile (390&times;844) views "
        "confirmed <b>0 console errors</b>, <b>0 JS exceptions</b>, dark mode DOM switching (<code>data-theme='dark'</code>), and zero mobile horizontal overflow.",
        styles["ReportBody"]
    ))

    story.append(PageBreak())

    # ==========================================
    # CHAPTER 11: LIMITATIONS & FUTURE ROADMAP
    # ==========================================
    story.append(PageTracker("ch11"))
    story.append(Paragraph("Chapter 11 — System Limitations &amp; Future Roadmap", styles["ChapterHeading"]))
    story.append(HRFlowable(width="100%", thickness=1, color=CLR_TED_RED, spaceAfter=12, spaceBefore=0))

    story.append(Paragraph("11.1 Documented System Limitations", styles["SectionHeading"]))
    story.append(Paragraph(
        "1. <b>Static Catalog Snapshot (2006–2017):</b> Observed dataset timestamps span <code>published_year</code> 2006–2017 across 2,550 talks; post-2017 talks are absent.<br/>"
        "2. <b>Collaborative Filtering Data Constraint:</b> Public Kaggle TED files contain only aggregate counters without user IDs. While runtime <code>UserInteraction</code> tracking and TruncatedSVD/Item-Item CF exist in code, live personalization starts in cold-start mode until user interactions grow.<br/>"
        "3. <b>Single-Annotator Offline Human Evaluation:</b> The 200/200 static grades come from one internal reviewer (<code>expert_evaluator_1</code>); independent multi-rater evaluation and inter-annotator &kappa; remain pending live cohort collection.<br/>"
        "4. <b>Local Host Execution &amp; Unverified Docker Runtime:</b> PostgreSQL fail-loud configuration, Gunicorn, WhiteNoise, and Dockerfiles are present in the repo, but Docker CLI is absent on this Windows host, so containerized startup and remote cloud deployment remain unexecuted.<br/>"
        "5. <b>Video Streaming Licensing:</b> Uses cached official TED oEmbed thumbnails and embedded iframes rather than redistributing video binaries.",
        styles["ReportBody"]
    ))

    story.append(Paragraph("11.2 Future Research &amp; Engineering Roadmap", styles["SectionHeading"]))
    story.append(Paragraph(
        "• <b>Production Container &amp; PostgreSQL + pgvector Hosting:</b> Deploy the validated <code>docker-compose.yml</code> stack on Linux cloud infrastructure for row-level locking and ANN vector indexing.<br/>"
        "• <b>Multi-Rater External Participant Study:</b> Collect 15+ independent evaluator cohorts via <code>/recommendations/evaluate/</code> to compute Cohen's &kappa; / Fleiss' &kappa;.<br/>"
        "• <b>Stage-Boundary Comprehension Quizzes:</b> Extend Module 8 pathways (whose staging, completion, heartbeats, and safe merge are already built) with optional active-recall quiz checks.",
        styles["ReportBody"]
    ))

    story.append(PageBreak())

    # ==========================================
    # CHAPTER 12: REQUIREMENT TRACEABILITY MATRIX
    # ==========================================
    story.append(PageTracker("ch12"))
    story.append(Paragraph("Chapter 12 — Requirement Traceability Matrix", styles["ChapterHeading"]))
    story.append(HRFlowable(width="100%", thickness=1, color=CLR_TED_RED, spaceAfter=12, spaceBefore=0))

    trace_data = [
        [Paragraph("Module", styles["TableHead"]), Paragraph("Requirement Specification", styles["TableHead"]), Paragraph("Implementation File", styles["TableHead"]), Paragraph("Verification Evidence", styles["TableHead"]), Paragraph("Status", styles["TableHead"])],
        [Paragraph("Module 1–2", styles["TableCellBold"]), Paragraph("Ingestion &amp; Text Preprocessing", styles["TableCell"]), Paragraph("<code>src/ted_recommender/data.py</code>", styles["TableCell"]), Paragraph("2,550 talks (2006–2017); 6 tests", styles["TableCell"]), Paragraph("<font color='#10B981'><b>VERIFIED</b></font>", styles["TableCellCenter"])],
        [Paragraph("Module 3", styles["TableCellBold"]), Paragraph("Reproducible TF-IDF &amp; S-BERT Assets", styles["TableCell"]), Paragraph("<code>src/ted_recommender/features.py</code><br/><code>scripts/verify_artifacts.py</code>", styles["TableCell"]), Paragraph("44,613 TF-IDF; 384-d S-BERT; fingerprint <code>4f3dafa046320710</code>", styles["TableCell"]), Paragraph("<font color='#10B981'><b>VERIFIED</b></font>", styles["TableCellCenter"])],
        [Paragraph("Module 4", styles["TableCellBold"]), Paragraph("Hybrid Fusion &amp; MMR Diversification", styles["TableCell"]), Paragraph("<code>src/ted_recommender/recommender.py</code>", styles["TableCell"]), Paragraph("NDCG@10=0.0076; +20.6% ILD@10; 10 tests", styles["TableCell"]), Paragraph("<font color='#10B981'><b>VERIFIED</b></font>", styles["TableCellCenter"])],
        [Paragraph("Module 4", styles["TableCellBold"]), Paragraph("Runtime Item-Item / SVD CF (Cold Fallback)", styles["TableCell"]), Paragraph("<code>src/ted_recommender/collaborative.py</code>", styles["TableCell"]), Paragraph("7 tests in <code>test_collaborative.py</code>; offline data gap noted", styles["TableCell"]), Paragraph("<font color='#10B981'><b>VERIFIED</b></font>", styles["TableCellCenter"])],
        [Paragraph("Module 5", styles["TableCellBold"]), Paragraph("Benchmark, Stress &amp; Evaluation Pipeline", styles["TableCell"]), Paragraph("<code>Module_5_Evaluation_Metrics/</code>", styles["TableCell"]), Paragraph("100 queries; 12/12 stress; 35 pytest passing", styles["TableCell"]), Paragraph("<font color='#10B981'><b>VERIFIED</b></font>", styles["TableCellCenter"])],
        [Paragraph("Module 5", styles["TableCellBold"]), Paragraph("Internal Single-Annotator Review", styles["TableCell"]), Paragraph("<code>human_relevance_annotations.csv</code>", styles["TableCell"]), Paragraph("200/200 graded by 1 reviewer (<code>expert_evaluator_1</code>)", styles["TableCell"]), Paragraph("<font color='#F59E0B'><b>SINGLE-RATER</b></font>", styles["TableCellCenter"])],
        [Paragraph("Module 5", styles["TableCellBold"]), Paragraph("External Multi-Rater Crowd Study", styles["TableCell"]), Paragraph("<code>/recommendations/evaluate/</code>", styles["TableCell"]), Paragraph("UI live; multi-rater &kappa; cohort pending", styles["TableCell"]), Paragraph("<font color='#F59E0B'><b>PENDING CROWD</b></font>", styles["TableCellCenter"])],
        [Paragraph("Module 6", styles["TableCellBold"]), Paragraph("Protected TED Media &amp; In-App Player", styles["TableCell"]), Paragraph("<code>apps/talks/media.py</code><br/><code>templates/includes/_talk_banner.html</code>", styles["TableCell"]), Paragraph("0 diff lines on protected files; verified in UI tests", styles["TableCell"]), Paragraph("<font color='#10B981'><b>PROTECTED</b></font>", styles["TableCellCenter"])],
        [Paragraph("Module 6", styles["TableCellBold"]), Paragraph("8-Screen UI Showcase, Dark Mode &amp; API", styles["TableCell"]), Paragraph("<code>Module_6_Django_Application/</code>", styles["TableCell"]), Paragraph("96 Django tests + 15 live screenshots (0 console err)", styles["TableCell"]), Paragraph("<font color='#10B981'><b>VERIFIED</b></font>", styles["TableCellCenter"])],
        [Paragraph("Security", styles["TableCellBold"]), Paragraph("Migration 0007, CSRF, DEBUG=False Default", styles["TableCell"]), Paragraph("<code>config/settings.py</code>, <code>apps/api/views.py</code>", styles["TableCell"]), Paragraph("12 security tests + conditional unique constraints", styles["TableCell"]), Paragraph("<font color='#10B981'><b>VERIFIED</b></font>", styles["TableCellCenter"])],
        [Paragraph("Module 7", styles["TableCellBold"]), Paragraph("Reports, Docs, PPTX/PDF &amp; Script Sync", styles["TableCell"]), Paragraph("<code>docs/</code>, <code>docs/presentation/</code>, <code>docs/final_report/</code>", styles["TableCell"]), Paragraph("10 slides, script, audit &amp; A4 PDF synchronized", styles["TableCell"]), Paragraph("<font color='#10B981'><b>VERIFIED</b></font>", styles["TableCellCenter"])],
        [Paragraph("Module 8", styles["TableCellBold"]), Paragraph("Learning Pathways, Completion &amp; Heartbeats", styles["TableCell"]), Paragraph("<code>src/ted_recommender/learning.py</code><br/><code>apps/talks/services.py</code>", styles["TableCell"]), Paragraph("664 / 1,543 / 343 calibration; 45 learning tests", styles["TableCell"]), Paragraph("<font color='#10B981'><b>VERIFIED</b></font>", styles["TableCellCenter"])],
    ]
    t_tr = Table(trace_data, colWidths=[56, 134, 140, 113, 72])
    t_tr.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), CLR_PRIMARY),
        ('BOX', (0,0), (-1,-1), 1, CLR_BORDER),
        ('INNERGRID', (0,0), (-1,-1), 0.5, CLR_BORDER),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [CLR_BG_CARD, colors.white]),
    ]))
    story.append(t_tr)

    story.append(PageBreak())

    # ==========================================
    # CHAPTER 13: CONCLUSION
    # ==========================================
    story.append(PageTracker("ch13"))
    story.append(Paragraph("Chapter 13 — Conclusion &amp; Final Academic Sign-Off", styles["ChapterHeading"]))
    story.append(HRFlowable(width="100%", thickness=1, color=CLR_TED_RED, spaceAfter=12, spaceBefore=0))

    story.append(Paragraph("13.1 Summary of Verified Engineering Achievements", styles["SectionHeading"]))
    story.append(Paragraph(
        "The December 3, 2026 TEDMind platform fulfills the Infosys Springboard Internship 7.0 engineering objectives with consistent "
        "alignment between codebase, UI screenshots, documentation, and verification artifacts:<br/>"
        "• <b>Hybrid ML Engine &amp; Reproducibility:</b> Unifies 44,613-d TF-IDF, 384-d Sentence-BERT, additive topic boosts, and runtime "
        "Item-Item/SVD CF with cold-start normalization (NDCG@10 = 0.0076), verified against dataset fingerprint <code>4f3dafa046320710</code>.<br/>"
        "• <b>Empirical MMR Trade-off Transparency:</b> MMR (&lambda;=0.70) delivers +20.6% ILD@10 (0.5763 &rarr; 0.6953) and +3.57 pp coverage "
        "(50.59% &rarr; 54.16%) with a documented -2.6% relative proxy NDCG@10 trade-off.<br/>"
        "• <b>Goal-Oriented Learning &amp; Protected Showcase UI:</b> Integrates the 8-screen dark-sidebar Light/Dark interface, DB-backed "
        "Dashboard/Saved filters, preserved media &amp; embedded TED player, and Module 8 pathways (664 / 1,543 / 343 talks).<br/>"
        "• <b>Verification Rigor:</b> <b>178 / 178 automated tests</b> pass across all suites (47 core, 35 evaluation, 96 Django) plus "
        "zero Chrome console errors across desktop and mobile viewports.",
        styles["ReportBody"]
    ))

    story.append(Paragraph("13.2 Final Readiness &amp; Scope Declaration", styles["SectionHeading"]))
    story.append(Paragraph(
        "TEDMind is ready for local academic demonstration and technical review on branch <code>feature/phase2-learning-platform</code>. "
        "Multi-node containerized cloud deployment (Docker/Postgres) and independent multi-rater participant validation are cleanly scoped "
        "beyond the local verification environment.",
        styles["ReportBody"]
    ))
    story.append(Spacer(1, 20))

    # Sign-off box
    signoff = [
        [Paragraph("<b>Submitted By:</b>", styles["TableCellBold"]), Paragraph("S Koushick (Intern / Final-Year Student)", styles["TableCell"])],
        [Paragraph("<b>Program:</b>", styles["TableCellBold"]), Paragraph("Infosys Springboard Internship 7.0", styles["TableCell"])],
        [Paragraph("<b>Project:</b>", styles["TableCellBold"]), Paragraph("Personalized TED Talks Recommendation System Using Machine Learning", styles["TableCell"])],
        [Paragraph("<b>Final Verification:</b>", styles["TableCellBold"]), Paragraph("178 / 178 Automated Tests Passing (47 Core + 35 Eval + 96 Django)", styles["TableCell"])],
        [Paragraph("<b>Recommendation Engine:</b>", styles["TableCellBold"]), Paragraph("Hybrid Multi-Signal + MMR (&lambda;=0.70) + Cold-Start Runtime CF", styles["TableCell"])],
        [Paragraph("<b>Submission Date:</b>", styles["TableCellBold"]), Paragraph(f"{datetime.now().strftime('%B %d, %Y')}", styles["TableCell"])],
    ]
    t_sign = Table(signoff, colWidths=[140, 375])
    t_sign.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), CLR_BG_CARD),
        ('BOX', (0,0), (-1,-1), 1, CLR_PRIMARY),
        ('INNERGRID', (0,0), (-1,-1), 0.5, CLR_BORDER),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
    ]))
    story.append(t_sign)

    return story


def build_pdf():
    styles = get_styles()

    # Pass 1: Build draft to discover exact chapter pages
    print("Pass 1: Discovering exact chapter page numbers...")
    doc_draft = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=A4,
        leftMargin=40,
        rightMargin=40,
        topMargin=50,
        bottomMargin=50,
    )
    story_draft = build_story(styles, chapter_pages={})
    doc_draft.build(story_draft, canvasmaker=NumberedCanvas)
    print(f"Discovered chapter pages: {CHAPTER_PAGES}")

    # Pass 2: Build final document with exact discovered pages in TOC
    print("Pass 2: Compiling final PDF with accurate Table of Contents...")
    doc_final = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=A4,
        leftMargin=40,
        rightMargin=40,
        topMargin=50,
        bottomMargin=50,
    )
    story_final = build_story(styles, chapter_pages=CHAPTER_PAGES)
    doc_final.build(story_final, canvasmaker=NumberedCanvas)
    print(f"Final PDF build successful: {PDF_PATH}")


if __name__ == "__main__":
    build_pdf()
