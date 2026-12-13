from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT
# Build dependencies: Pillow, python-docx, and ReportLab.
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, PageBreak, Image as RLImage,
    Table as RLTable, TableStyle, KeepTogether, HRFlowable,
)

TITLE = "MaintAI: Agentic AI for Industrial Predictive Maintenance and Decision Intelligence"
SUBTITLE = "Academic Project Synopsis"
ACCENT = "176B87"
DARK = "17324D"
PALE = "EAF3F6"
MUTED = "586B7A"
CONTENT_W = 7.0 * inch


def font(size=24, bold=False):
    path = r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf"
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def draw_box(draw, xy, title, body="", fill="#EAF3F6", outline="#176B87", fnt=None, bodyfont=None):
    draw.rounded_rectangle(xy, radius=24, fill=fill, outline=outline, width=4)
    x1, y1, x2, y2 = xy
    fnt = fnt or font(26, True)
    bodyfont = bodyfont or font(21)
    draw.text(((x1+x2)//2, y1+25), title, fill="#17324D", font=fnt, anchor="ma", align="center")
    if body:
        lines = body.split("\n")
        y = y1 + 72
        for line in lines:
            draw.text(((x1+x2)//2, y), line, fill="#33495B", font=bodyfont, anchor="ma", align="center")
            y += 31


def arrow(draw, a, b, color="#176B87", width=5):
    draw.line((a, b), fill=color, width=width)
    ang = math.atan2(b[1]-a[1], b[0]-a[0])
    L, theta = 18, math.pi/6
    pts = [b,
           (b[0]-L*math.cos(ang-theta), b[1]-L*math.sin(ang-theta)),
           (b[0]-L*math.cos(ang+theta), b[1]-L*math.sin(ang+theta))]
    draw.polygon(pts, fill=color)


def save_architecture():
    im = Image.new("RGB", (1800, 1000), "white")
    d = ImageDraw.Draw(im)
    d.text((900, 55), "AS-IMPLEMENTED SYSTEM ARCHITECTURE", fill="#17324D", font=font(40, True), anchor="ma")
    draw_box(d, (70, 360, 370, 610), "User / browser", "Inputs and navigation\nRendered results")
    draw_box(d, (500, 300, 880, 690), "Streamlit application", "app.py\nPage navigation\nInput controls\nMetrics and charts", fill="#F2F7FB")
    draw_box(d, (1030, 110, 1440, 390), "CSV data source", "data/ai4i2020.csv\n10,000 records\nLoaded as a DataFrame")
    draw_box(d, (1030, 560, 1440, 840), "Model functions", "scikit-learn\nRandom Forest\nfit + predict_proba\nstratified holdout metrics")
    arrow(d, (370, 485), (500, 485))
    arrow(d, (1030, 270), (880, 400))
    arrow(d, (880, 580), (1030, 690))
    arrow(d, (1030, 690), (880, 580), color="#758797", width=3)
    arrow(d, (880, 485), (370, 535), color="#758797", width=3)
    d.text((900, 940), "No database, API, sensor gateway, RAG service, email service, or external LLM is implemented.", fill="#586B7A", font=font(21), anchor="ma")
    im.save(OUT / "System_Architecture.png")


def save_data_flow():
    im = Image.new("RGB", (1800, 1000), "white")
    d = ImageDraw.Draw(im)
    d.text((900, 55), "DATA FLOW DIAGRAM - CURRENT PROTOTYPE (LEVEL 0)", fill="#17324D", font=font(39, True), anchor="ma")
    draw_box(d, (100, 350, 470, 650), "External entity: user", "Select a workspace\nEnter five readings\nSet demo threshold")
    draw_box(d, (650, 300, 1150, 700), "P1: Streamlit application", "Validate and load CSV\nTrain and evaluate model\nPredict one observation\nRender tables and charts", fill="#F2F7FB")
    draw_box(d, (1330, 350, 1710, 650), "D1: Local CSV", "10,000 source records\nReadings and labels\nOnly persistent data source")
    arrow(d, (470, 440), (650, 440))
    arrow(d, (650, 630), (470, 630), color="#758797", width=3)
    arrow(d, (1330, 500), (1150, 500))
    d.text((900, 790), "User → application: navigation, readings, threshold", fill="#586B7A", font=font(22), anchor="ma")
    d.text((900, 835), "Application → user: failure score, dataset summary, model metrics, and charts", fill="#586B7A", font=font(22), anchor="ma")
    d.text((900, 940), "Prediction inputs and results remain in the running app; they are not written to a database.", fill="#586B7A", font=font(21), anchor="ma")
    im.save(OUT / "Data_Flow_Diagram.png")


def save_full_architecture():
    im = Image.new("RGB", (2100, 1160), "white")
    d = ImageDraw.Draw(im)
    d.text((1050, 45), "PROPOSED FULL-PLATFORM ARCHITECTURE", fill="#17324D", font=font(40, True), anchor="ma")
    stages = [
        (60,240,345,650,"1. Data sources","Configurable simulator\nIndependent sensor values\nField gateway later"),
        (405,240,690,650,"2. Ingestion","REST API + live stream\nValidate asset, point, unit\nand timestamps; flag stale"),
        (750,240,1035,650,"3. Telemetry + UI","Time-series and alarm history\nLive status and per-parameter\ngraphs; offline state"),
        (1095,240,1380,650,"4. Detection + forecast","Configured thresholds\nRolling trends and forecast\nrisk over a stated horizon"),
        (1440,240,1725,650,"5. Decision intelligence","Deduplicate / prioritize\nRAG manuals and SOPs\nLLM report and equipment Q&A"),
        (1785,240,2070,650,"6. Human + feedback","Review and approve\nEmail only after approval\nLog actions and outcomes"),
    ]
    for x1,y1,x2,y2,title,body in stages:
        draw_box(d,(x1,y1,x2,y2),title,body,fill="#F2F7FB",fnt=font(23,True),bodyfont=font(20))
    for left,right in [(345,405),(690,750),(1035,1095),(1380,1440),(1725,1785)]:
        arrow(d,(left,445),(right,445))
    # Approved equipment documents feed the RAG stage; verified outcomes support reviewed future training.
    draw_box(d,(900,790,1420,990),"Knowledge sources","Approved manuals, SOPs, service bulletins\nParsed, versioned, cited; index technology proposed",fill="#F6F4EB",outline="#9A7D21",fnt=font(24,True),bodyfont=font(20))
    arrow(d,(1160,790),(1580,650),color="#758797",width=3)
    draw_box(d,(1510,790,2010,990),"Verified outcome feedback","Maintenance action, failure/repair result,\nreviewed candidate labels; validate before retraining",fill="#F6F4EB",outline="#9A7D21",fnt=font(23,True),bodyfont=font(19))
    arrow(d,(1925,650),(1760,790),color="#758797",width=3)
    d.text((1050,1085),"Industry-agnostic design goal; configure and validate each asset profile. Only the offline AI4I classifier is implemented in the inspected code.",fill="#586B7A",font=font(20),anchor="ma")
    im.save(OUT / "Proposed_System_Architecture.png")


def save_operational_workflow_a():
    im=Image.new("RGB",(1800,1640),"white"); d=ImageDraw.Draw(im)
    d.text((900,45),"PROPOSED OPERATIONAL WORKFLOW — INGESTION AND DETECTION",fill="#17324D",font=font(34,True),anchor="ma")
    nodes=[
        (100,140,500,300,"Simulator or field sensor","Generate/measure timestamped values"),
        (700,140,1100,300,"Telemetry API","Receive asset + point + value + unit"),
        (1300,140,1700,300,"Valid and current?","Check schema, quality, timestamp"),
        (100,440,600,620,"Mark stale / invalid","Show connection warning; do not\nmake a fresh-data claim"),
        (1200,440,1700,620,"Store and display","Append reading; update live graph\nand equipment status"),
        (250,790,700,970,"Threshold checks","Use configured equipment limits"),
        (850,790,1300,970,"Rolling features + forecast","Trend, rate of change, risk horizon"),
        (650,1110,1150,1290,"Threshold or model risk high?","Combine signals with quality state"),
        (200,1390,650,1540,"No: keep monitoring","Continue stream"),
        (1150,1390,1700,1540,"Yes: prioritize + deduplicate","Create one alert for the event"),
    ]
    for x1,y1,x2,y2,t,b in nodes: draw_box(d,(x1,y1,x2,y2),t,b,fill="#F2F7FB",fnt=font(22,True),bodyfont=font(19))
    arrow(d,(500,220),(700,220)); arrow(d,(1100,220),(1300,220))
    arrow(d,(1380,300),(500,440),color="#758797",width=3)
    arrow(d,(1620,300),(1450,440))
    d.text((930,385),"No",fill="#17324D",font=font(20,True),anchor="ma")
    d.text((1605,385),"Yes",fill="#17324D",font=font(20,True),anchor="ma")
    arrow(d,(1320,620),(520,790),color="#758797",width=3)
    arrow(d,(1530,620),(1075,790),color="#758797",width=3)
    arrow(d,(520,970),(760,1110),color="#758797",width=3)
    arrow(d,(1075,970),(1050,1110),color="#758797",width=3)
    arrow(d,(760,1290),(500,1390),color="#758797",width=3)
    arrow(d,(1050,1290),(1425,1390))
    d.text((610,1340),"No",fill="#17324D",font=font(20,True),anchor="ma")
    d.text((1270,1340),"Yes",fill="#17324D",font=font(20,True),anchor="ma")
    d.text((900,1600),"Stale or malformed readings are surfaced as data-health issues, not treated as reliable current evidence.",fill="#586B7A",font=font(19),anchor="ma")
    im.save(OUT/"Proposed_Workflow_Ingestion.png")


def save_operational_workflow_b():
    im=Image.new("RGB",(1800,1120),"white"); d=ImageDraw.Draw(im)
    d.text((900,45),"PROPOSED OPERATIONAL WORKFLOW — PRESCRIPTION AND FEEDBACK",fill="#17324D",font=font(34,True),anchor="ma")
    nodes=[
        (60,180,430,370,"Prioritized alert","Recent trend, forecast, asset context"),
        (500,180,870,370,"Assemble evidence","Readings, history, asset metadata"),
        (940,180,1310,370,"Retrieve manual / SOP","Match approved passages and citations"),
        (1380,180,1750,370,"Bounded LLM","Draft report or answer condition Q&A"),
        (1270,500,1740,690,"Human review","Edit, approve, or reject"),
        (280,500,740,690,"Rejected draft","Log decision; do not send email"),
        (1150,850,1650,1010,"Approved report / email","Send only after human approval"),
        (600,850,1080,1010,"Action + outcome log","Repair, failure, or no-fault result"),
        (60,850,500,1010,"Verified candidate labels","Review before model update"),
    ]
    for x1,y1,x2,y2,t,b in nodes: draw_box(d,(x1,y1,x2,y2),t,b,fill="#F2F7FB",fnt=font(23,True),bodyfont=font(19))
    arrow(d,(430,275),(500,275)); arrow(d,(870,275),(940,275)); arrow(d,(1310,275),(1380,275))
    arrow(d,(1560,370),(1510,500))
    arrow(d,(1300,600),(740,600),color="#758797",width=3)
    arrow(d,(1500,690),(1400,850))
    arrow(d,(1250,690),(840,850),color="#758797",width=3)
    arrow(d,(600,930),(500,930))
    d.text((1490,770),"Yes",fill="#17324D",font=font(20,True),anchor="ma")
    d.text((1010,620),"No",fill="#17324D",font=font(20,True),anchor="ma")
    d.text((900,1060),"Verified outcomes are candidate labels; retraining and model release require separate validation and approval.",fill="#586B7A",font=font(18),anchor="ma")
    im.save(OUT/"Proposed_Workflow_Prescription.png")


def save_workflow():
    im = Image.new("RGB", (1600, 1250), "white")
    d = ImageDraw.Draw(im)
    d.text((800, 55), "APPLICATION ACTIVITY / WORKFLOW", fill="#17324D", font=font(40, True), anchor="ma")
    boxes = [
        (500, 130, 1100, 250, "Start Streamlit application"),
        (500, 300, 1100, 420, "Read CSV and validate required columns"),
        (500, 470, 1100, 590, "Train Random Forest and compute metrics"),
        (500, 640, 1100, 760, "Select Prediction or Dataset workspace"),
        (100, 900, 700, 1020, "Prediction: enter 5 readings and threshold"),
        (900, 900, 1500, 1020, "Overview: counts, importance, confusion matrix"),
        (500, 1100, 1100, 1210, "Review displayed output; confirm with qualified staff"),
    ]
    for i, (x1,y1,x2,y2,t) in enumerate(boxes):
        draw_box(d, (x1,y1,x2,y2), t, fill="#F2F7FB", fnt=font(20, True))
    for y in (250,420,590): arrow(d,(800,y),(800,y+50))
    arrow(d,(650,760),(400,900)); arrow(d,(950,760),(1200,900))
    arrow(d,(400,1020),(650,1100)); arrow(d,(1200,1020),(950,1100))
    im.save(OUT / "Workflow_Diagram.png")


def save_use_case():
    im = Image.new("RGB", (1500, 950), "white")
    d = ImageDraw.Draw(im)
    d.text((750, 50), "USE CASE VIEW - NO AUTHENTICATION ROLES IMPLEMENTED", fill="#17324D", font=font(36, True), anchor="ma")
    # actor
    d.ellipse((170, 290, 255, 375), outline="#17324D", width=5)
    d.line((212,375,212,560), fill="#17324D", width=5)
    d.line((110,435,315,435), fill="#17324D", width=5)
    d.line((212,560,125,680), fill="#17324D", width=5)
    d.line((212,560,300,680), fill="#17324D", width=5)
    d.text((212,720), "Application user", fill="#17324D", font=font(25, True), anchor="ma")
    cases = [(580,170,"View dataset summary"),(580,330,"Inspect model metrics"),(580,490,"Enter five readings"),(580,650,"Adjust alert threshold"),(580,810,"Review score and charts")]
    for x,y,label in cases:
        d.ellipse((x,y,x+700,y+100), fill="#EAF3F6", outline="#176B87", width=4)
        d.text((x+350,y+50), label, fill="#17324D", font=font(27,True), anchor="mm")
        d.line((315,470,x, y+50), fill="#758797", width=3)
    im.save(OUT / "Use_Case_Diagram.png")


def save_data_model():
    im = Image.new("RGB", (1800, 1120), "white")
    d = ImageDraw.Draw(im)
    d.text((900, 55), "CSV RECORD MODEL (NO RELATIONAL ERD)", fill="#17324D", font=font(39, True), anchor="ma")
    draw_box(d, (590, 130, 1210, 270), "One CSV row", "One synthetic equipment observation")
    draw_box(d, (60, 400, 440, 760), "Identifiers", "UDI\nProduct ID\nType")
    draw_box(d, (500, 400, 880, 760), "Operating inputs", "Air temperature [K]\nProcess temperature [K]\nRotational speed [rpm]\nTorque [Nm]\nTool wear [min]")
    draw_box(d, (940, 400, 1320, 760), "Main label", "Machine failure\n0 = no-failure label\n1 = failure label")
    draw_box(d, (1380, 400, 1740, 760), "Mode labels", "TWF\nHDF\nPWF\nOSF\nRNF", fill="#F6F4EB", outline="#9A7D21")
    for x in (250,690,1130,1560): arrow(d,(900,270),(x,400))
    d.text((900, 900), "14 columns in the supplied file; only five operating inputs and Machine failure are used by this app.", fill="#586B7A", font=font(22), anchor="ma")
    d.text((900, 950), "No database, primary keys, foreign keys, or entity relationships are defined in the repository.", fill="#586B7A", font=font(21), anchor="ma")
    im.save(OUT / "Data_Model.png")


save_architecture(); save_data_flow(); save_workflow(); save_use_case(); save_data_model()
save_full_architecture(); save_operational_workflow_a(); save_operational_workflow_b()

sections = [
    ("2. Abstract", [
        ("p", "This project is a local academic prototype that demonstrates supervised machine-failure classification using the AI4I 2020 predictive-maintenance dataset. It presents five operating readings—air temperature, process temperature, rotational speed, torque, and tool wear—to a Random Forest classifier. A user can adjust a single reading set in the Streamlit interface, view the classifier's failure score, and compare that score with a configurable demonstration threshold. A second workspace summarizes the dataset and model evaluation using failure counts, feature importance, and a confusion matrix. The application is implemented in Python with Streamlit, pandas, scikit-learn, and Matplotlib. It uses a bundled CSV file and has no database, live sensor stream, API, retrieval-augmented generation (RAG), large language model (LLM), email notification, or work-order workflow. The prototype provides a reproducible learning baseline for a future maintenance decision-support system; it is not an industrially validated predictor, a remaining-useful-life estimator, or a source of maintenance instructions."),
    ]),
    ("3. Introduction", [
        ("p", "Predictive maintenance applies data analysis and machine learning to operating information to identify patterns associated with equipment failure. For an academic prototype, a public labeled dataset offers a controlled way to learn the end-to-end classification workflow without connecting to plant sensors. The AI4I 2020 dataset is distributed by the UCI Machine Learning Repository and is described as synthetic; this project includes a local CSV copy and uses its operating-condition variables and machine-failure label [1]."),
        ("p", "The application is titled “AI4I Milling Machine · Maintenance Lab” in its user interface, but its README correctly notes that the dataset describes a generic synthetic manufacturing machine, not telemetry from a named milling machine. The title is therefore a demonstration label and should not be interpreted as machine-specific validation."),
        ("p", "The project’s purpose is to demonstrate the basics of a supervised classification pipeline: load and validate tabular data, separate features from a label, use a stratified train/holdout split, fit a classifier, evaluate it, and expose a single-record inference interface. This establishes a small, understandable baseline before a future project adds continuous data ingestion, fault context, maintenance knowledge retrieval, and human-reviewed recommendations."),
        ("p", "Motivation and importance. A classifier can help learners examine how equipment readings relate to historical failure labels and why class imbalance makes evaluation more nuanced than accuracy alone. In a real plant, however, sensor quality, equipment-specific manuals, operating context, maintenance history, and safety review are required before a model output can guide work."),
    ]),
    ("4. Problem Statement", [
        ("p", "Verified project problem: provide a small interactive environment for exploring whether five synthetic operating readings resemble examples labeled as machine failure in the AI4I dataset. The repository does not claim to integrate with an operating plant or diagnose a physical fault."),
        ("p", "General domain context: condition-based and predictive maintenance programs may need to reconcile sensor observations with historical failures and approved maintenance knowledge. Fixed inspection schedules may not capture every changing operating condition; conversely, a data-driven warning can be noisy or misleading when sensor, label, and equipment context are incomplete. These are general motivations for predictive maintenance and are not findings from an inspection of a particular existing plant system."),
        ("p", "The current prototype addresses only the offline classification-learning portion of that wider problem. It has no timestamped stream, temporal forecasting, failure-mode recommendation, equipment manual, RAG index, report generation, alert delivery, or approval workflow. Those omissions bound the conclusions that can be drawn from its score."),
    ]),
    ("5. Objectives", [
        ("list", [
            "Load the repository’s AI4I CSV and verify that the required feature and target columns exist.",
            "Train a Random Forest classifier using five operating variables and the Machine failure target.",
            "Use a deterministic, stratified holdout split and display accuracy, precision, recall, ROC AUC, and a confusion matrix.",
            "Provide controls for entering one observation and a demonstration threshold for examining the model score.",
            "Show dataset counts, feature importance, and class imbalance in an interactive browser interface.",
            "Clearly communicate that the data are synthetic and the output is not a confirmed fault or time-to-failure estimate.",
        ]),
    ]),
    ("6. Scope of the Project", [
        ("table", (["Area", "Implemented scope", "Boundary / future scope"], [
            ["Data", "Local AI4I 2020 CSV, 10,000 rows and 14 columns", "No field-sensor or simulator stream"],
            ["Equipment", "One generic synthetic manufacturing-machine dataset", "No asset registry or multi-equipment operations"],
            ["ML", "Binary supervised classifier with failure score", "No forecasting, RUL, anomaly detection, or model lifecycle service"],
            ["Interface", "Two Streamlit workspaces: prediction and dataset/model", "No separate receiver UI or mobile client"],
            ["Knowledge / action", "Caveat text and manual review advice", "No manuals, RAG, LLM report, email, or work-order approval"],
            ["Storage / access", "CSV packaged with source; in-memory cached objects", "No database, user accounts, or roles"],
        ])),
        ("p", "Intended users are students, data-science learners, and maintenance personnel reviewing a demonstration. These are intended audiences, not implemented user roles. The interface has no sign-in or authorization features."),
    ]),
    ("7. Existing System", [
        ("p", "The inspected repository is the reference system for this synopsis. It contains a static dataset and one Streamlit Python application. The application loads the CSV, computes a cached model and its holdout metrics, and provides two user-selected views. No separate legacy or commercial maintenance system was provided for comparison."),
        ("p", "In the wider maintenance domain, organizations may use inspections, scheduled servicing, condition monitoring, or machine-learning methods. Because this repository includes no evidence about a particular plant’s procedures or existing software, the synopsis does not assert that those methods are used at the user’s organization or quantify their limitations."),
    ]),
    ("8. Proposed System", [
        ("p", "The implemented proposed system is a local Streamlit maintenance-learning lab. At startup and on the first relevant app execution, it reads and validates the bundled CSV, makes a stratified 75/25 training and holdout split, fits a Random Forest model, and calculates classification metrics. The dataset and model are cached using Streamlit cache decorators. The user can then select a prediction workspace or a dataset/model workspace."),
        ("p", "In the prediction workspace, a user edits five numeric inputs. The trained model returns the class-1 value from predict_proba. The UI compares that score with a user-adjustable demonstration threshold and says whether the model flags the combination for review. The score is not calibrated to a physical asset’s risk. In the overview workspace, the application shows labeled failure counts, precision and recall, feature importance, and a holdout confusion matrix. If data loading or model training raises an exception, the application displays an error and stops rendering the remaining page."),
        ("p", "A future industrial maintenance platform could build on this baseline by adding a configurable data simulator or field-sensor API, live time-series views, forecasting, approved manuals and SOP retrieval, an LLM-assisted draft recommendation, and human-approved notifications or work orders. These are future-scope capabilities; none is implemented in the inspected code."),
    ]),
    ("9. Functional Requirements", [
        ("table", (["Module", "Requirement / behavior identified in code"], [
            ["Data loading", "Read data/ai4i2020.csv relative to app.py; check five required features and Machine failure; raise a readable error when unavailable or incomplete."],
            ["Model training", "Create a stratified 25% holdout split with random_state=42; fit a 250-tree RandomForestClassifier with min_samples_leaf=2 and balanced_subsample class weights."],
            ["Model evaluation", "Compute accuracy, precision, recall, ROC AUC, and retain labels/predictions for a confusion matrix."],
            ["Prediction interface", "Accept five numeric values within the configured input ranges; obtain the failure-class score; compare it to the adjustable 0.05–0.95 threshold."],
            ["Dataset and model view", "Show record and failure counts, holdout precision and recall, failure-label bars, feature-importance bars, and confusion matrix."],
            ["Disclosure", "Identify synthetic generic-machine data and explain that a flag is not a confirmed fault or calibrated risk; exclude identifier, target, and failure-mode columns from inputs."],
        ])),
    ]),
    ("10. Non-Functional Requirements", [
        ("table", (["Quality", "Verified implementation / design goal"], [
            ["Usability", "Verified: Streamlit page navigation, numeric input widgets, threshold slider, metric cards, charts, and explanatory text. Formal usability testing is not present."],
            ["Reliability", "Verified: required-column validation and UI error/stop path for load or train exceptions. No monitoring, retry, data freshness, or service recovery is implemented."],
            ["Performance", "Verified: data and model functions use Streamlit caches to avoid repeated loading/training on ordinary reruns. No measured latency or load test is available."],
            ["Security", "Verified: no authentication, authorization, secrets, or network endpoints are present in this prototype. This is not production security assurance."],
            ["Maintainability", "Design goal: one application file and explicit feature list make this demonstration easy to inspect; separation into services and automated tests would improve extension."],
            ["Scalability", "Not demonstrated. Single-process local app, CSV input, and in-process model are not evidence of multi-user or high-rate scaling."],
            ["Compatibility", "README documents Windows local setup. Requirements specify compatible dependency ranges; a specific deployed platform is not configured."],
        ])),
    ]),
    ("11. Software and Hardware Requirements", [
        ("table", (["Category", "Requirement"], [
            ["Language", "Python (the inspected source uses Python syntax)"],
            ["Libraries", "Streamlit, pandas, scikit-learn, Matplotlib; see requirements.txt for declared version ranges"],
            ["Runtime", "Python virtual environment; README describes Windows and `python -m streamlit run app.py`"],
            ["Operating system", "Windows is documented; another operating system may work with a compatible Python environment, but is not verified here"],
            ["Storage", "At least 1 MB for the 522,048-byte CSV plus Python environment; practical installation needs substantially more disk space"],
            ["Hardware estimate", "For a classroom demo: dual-core 64-bit CPU, 4 GB RAM, browser, and internet only for initial package installation. Estimate, not a repository requirement or benchmark."],
        ])),
        ("p", "The project does not specify a required CPU, memory, operating-system version, server specification, or deployment platform. The hardware values above are conservative development estimates, not tested limits."),
    ]),
    ("12. Technology Stack", [
        ("table", (["Technology", "Evidence and role"], [
            ["Python", "Application language for data loading, model fitting, inference, and UI logic in app.py."],
            ["Streamlit", "Python web-app framework; supplies page layout, sidebar navigation, controls, metrics, and cached function execution."],
            ["pandas", "Loads CSV into a DataFrame and constructs single-row model input and overview series."],
            ["scikit-learn", "RandomForestClassifier, train_test_split, classification metrics, and confusion matrix visualization helper."],
            ["Matplotlib", "Creates the holdout confusion-matrix figure displayed by the app."],
            ["CSV / UCI AI4I 2020", "Packaged tabular dataset used for training and demonstration; UCI lists it as CC BY 4.0 with a recommended citation [1]."],
            ["Development tools", "README documents Python virtual environments and command-line Streamlit execution. No CI/CD or container configuration is present in this project folder."],
        ])),
        ("p", "Declared package ranges in requirements.txt are Streamlit >=1.40,<2.0; pandas >=2.2,<3.0; scikit-learn >=1.5,<2.0; and Matplotlib >=3.8,<4.0. The inspected local environment reported Streamlit 1.68.0, pandas 2.3.3, scikit-learn 1.10.0, and Matplotlib 3.11.2. These are local environment observations, not pinned versions."),
    ]),
    ("13. System Architecture", [
        ("p", "The architecture is a single Streamlit application process. The browser presents UI widgets; app.py reads the bundled CSV through pandas, fits and caches a scikit-learn classifier, computes evaluation data, and sends rendered values and charts through Streamlit. The app does not call an external API or persist user input or prediction results."),
        ("figure", "System_Architecture.png", "Figure 1. As-implemented system architecture. The absence of a database, sensor gateway, service API, RAG component, and messaging service is explicit."),
    ]),
    ("14. Modules Description", [
        ("table", (["Module", "Inputs", "Outputs and relationships"], [
            ["CSV loader and validator", "Bundled CSV path and required column names", "Cached pandas DataFrame; raises an error if a required column is absent."],
            ["Training and evaluation", "Five feature columns and Machine failure target", "Cached Random Forest, holdout metrics, labels and predictions; depends on loader."],
            ["Single-condition predictor", "Five user-entered values and demo threshold", "Failure score and review/not-flag message; depends on cached model."],
            ["Dataset/model explorer", "Loaded CSV, model, holdout metrics", "Counts, label distribution, feature importance, confusion matrix."],
            ["Disclosure and error handling", "Data/training exceptions and model context", "Readable errors, caveats about synthetic data and interpretation."],
        ])),
        ("p", "These modules are logical sections in one app.py file; the repository does not define separate controllers, service classes, route modules, or backend processes."),
    ]),
    ("15. Database Design", [
        ("p", "No database technology, schema migration, ORM model, SQL table, or persistence service is present. The project stores its source data in a local CSV and caches the loaded DataFrame and trained model in the running Streamlit process. Input widget values and generated predictions are not written to durable storage."),
        ("p", "The file contains 10,000 records and 14 columns. The project uses only the following six columns for model fit and inference; identifiers and failure-mode labels are excluded from the input matrix."),
        ("table", (["Field", "Meaning in this application", "Use"], [
            ["UDI", "Unique data identifier in the source file", "Excluded from model"],
            ["Product ID", "Source dataset product identifier", "Excluded from model"],
            ["Type", "Source product type category", "Excluded from model"],
            ["Air temperature [K]", "Air temperature reading in kelvin", "Model feature"],
            ["Process temperature [K]", "Process temperature reading in kelvin", "Model feature"],
            ["Rotational speed [rpm]", "Rotational speed in revolutions per minute", "Model feature"],
            ["Torque [Nm]", "Torque reading in newton-metres", "Model feature"],
            ["Tool wear [min]", "Tool wear in minutes", "Model feature"],
            ["Machine failure", "Binary dataset target (0 or 1)", "Training target and evaluation label"],
            ["TWF, HDF, PWF, OSF, RNF", "Dataset failure-mode flags", "Not used by this app"],
        ])),
        ("figure", "Data_Model.png", "Figure 2. CSV record groups and model-use boundaries. This is a data model illustration, not an ER diagram."),
        ("p", "A relational ERD is not applicable to the inspected implementation because there are no entities, primary/foreign keys, or database relationships to model. The UCI dataset documentation should be consulted for authoritative definitions of all source columns and failure-mode abbreviations [1]."),
    ]),
    ("16. System Workflow", [
        ("list", [
            "Start the Streamlit application from the project directory.",
            "Resolve data/ai4i2020.csv relative to app.py, load it into pandas, and check for the five features and Machine failure target.",
            "Create a stratified 75% training / 25% holdout partition using random_state=42.",
            "Fit the configured 250-tree Random Forest on the training portion; calculate holdout predictions, positive-class scores, and metrics.",
            "Present the sidebar counts and the user's selected workspace.",
            "For prediction, collect five values, calculate the model score, compare it with the demo threshold, and display the result and caveat; for overview, display counts and evaluation plots.",
            "The user reviews results as educational decision support; the source advises human verification before any real maintenance action.",
        ]),
        ("figure", "Workflow_Diagram.png", "Figure 3. Application activity from startup to either user workspace."),
        ("figure", "Data_Flow_Diagram.png", "Figure 4. Data flow among the user, CSV, loader, training, and inference/display functions."),
    ]),
    ("17. Diagrams", [
        ("p", "Figure 1 presents the actual implemented architecture. Figures 2–4 show the file-based data model, application workflow, and data-flow paths. The use-case figure identifies available interactions without implying separate authenticated roles. A sequence diagram was not added because the app has no distributed services or multi-party call sequence; the activity and data-flow diagrams describe its single-process behavior more directly."),
        ("figure", "Use_Case_Diagram.png", "Figure 5. User interactions supported by the current application. There is one unauthenticated user actor; no role-based permissions exist."),
    ]),
    ("18. Testing Strategy", [
        ("p", "No automated tests or test directory were found in the inspected project folder. The following are recommended test cases with expected outcomes; they are not claims that a test suite was executed."),
        ("table", (["ID", "Test scenario", "Expected result", "Status"], [
            ["T01", "Start app with supplied CSV", "Prediction and overview workspaces render after data load and model fit.", "Proposed; not recorded as test execution"],
            ["T02", "CSV is missing", "Clear load error appears; app stops rather than presenting a misleading score.", "Proposed"],
            ["T03", "Required feature/target column is missing", "Loader names missing column(s) in an error.", "Proposed"],
            ["T04", "User enters values within widget limits", "A single model failure score and threshold comparison are displayed.", "Proposed"],
            ["T05", "Change demo threshold", "Flag state follows score >= selected threshold.", "Proposed"],
            ["T06", "Use dataset/model workspace", "Counts, precision, recall, label chart, importance chart, and matrix appear.", "Proposed"],
            ["T07", "Check evaluation with rare failures", "Precision, recall, and confusion matrix expose false positives/negatives; accuracy is not presented alone.", "Proposed"],
            ["T08", "Review output language", "UI retains synthetic-data, uncalibrated-score, no-RUL, and human-review caveats.", "Proposed"],
            ["T09", "Security / persistence review", "Confirm no endpoint, login, secret, or write path is introduced unintentionally.", "Proposed"],
        ])),
        ("p", "A deterministic metric reproduction using the current project recipe produced the values reported in Section 19. This analytical reproduction is not an automated test suite and does not establish industrial validity."),
    ]),
    ("19. Expected Outcomes", [
        ("p", "Observed dataset facts: 10,000 records; 339 failure-labeled rows (3.39%) and 9,661 rows labeled no failure. The held-out split contains 2,500 rows (2,415 no-failure and 85 failure). The class imbalance makes recall and precision material alongside accuracy."),
        ("table", (["Measure", "Observed holdout result", "Interpretation"], [
            ["Accuracy", "98.28%", "Most records are negative; accuracy alone masks missed failures."],
            ["Precision", "80.00%", "Of predicted failure rows, 80% are labeled failures in this holdout."],
            ["Recall", "65.88%", "The model identifies 56 of 85 failure-labeled holdout rows; 29 are missed."],
            ["ROC AUC", "0.9708", "Ranking discrimination on this random holdout; not a guarantee for future or plant data."],
            ["Confusion matrix", "TN 2,401; FP 14; FN 29; TP 56", "Threshold is the classifier's default 0.5 for these metrics."],
        ])),
        ("p", "These figures were reproduced from the deterministic split and estimator configuration in app.py using the included CSV. They depend on the dataset and software implementation and do not measure performance on independent equipment, future time periods, or field sensors. Expected educational outcome: users can explore the classifier’s response, class imbalance, and the difference between a demonstration score and a confirmed machine fault."),
    ]),
    ("20. Future Enhancements", [
        ("list", [
            "Build a separate configurable equipment simulator that continuously streams timestamped readings for multiple assets, with controls to vary each sensor independently.",
            "Define a documented receiver API and stream-health handling, with authentication, schema validation, timestamps, deduplication, and safe behavior when data stop arriving.",
            "Add a live time-series chart and durable telemetry/history storage, with an explicit unit, sampling cadence, and threshold configuration per equipment type.",
            "Develop time-series anomaly detection and forecasting or remaining-useful-life methods using temporally ordered, equipment-relevant data; evaluate with leakage-aware time splits and operationally meaningful metrics.",
            "Ingest approved manuals, SOPs, and maintenance records; index passages with source metadata for RAG; return source citations with retrieved evidence.",
            "Use a bounded LLM workflow to draft a prescriptive report from validated model outputs and retrieved passages, including uncertainty and human review requirements.",
            "Add operator-approved email/work-order creation, audit history, role-based access, and explicit controls preventing model-generated instructions from autonomously operating machinery.",
            "Collect machine-specific labeled data, validate with maintenance engineers, calibrate risk estimates, monitor drift and missing data, and establish model versioning and rollback." ,
            "Introduce automated unit, integration, API-contract, security, and model-validation tests plus containerized deployment and CI once the architecture is split into services." ,
        ]),
    ]),
    ("21. Conclusion", [
        ("p", "The inspected project is a compact Streamlit and scikit-learn classifier demonstration built around a synthetic manufacturing dataset. It provides CSV validation, a cached Random Forest model, a single-condition score, a user-selected demonstration threshold, dataset summaries, and holdout evaluation views. The reproduced holdout results show why precision, recall, and the confusion matrix matter when failure labels are rare."),
        ("p", "The prototype is a useful academic starting point for studying supervised predictive-maintenance classification, but it does not yet provide live equipment monitoring, forecasting, RAG, an LLM, prescriptions, notifications, or maintenance workflow integration. Those should be treated as separately designed and validated future capabilities. The current model output is educational evidence about a synthetic dataset, not a plant maintenance decision or safety control."),
    ]),
    ("22. References", [
        ("refs", [
            ("[1] UCI Machine Learning Repository. “AI4I 2020 Predictive Maintenance Dataset.” Dataset record 601. DOI: 10.24432/C5HS5C. License: CC BY 4.0. https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset", "https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset"),
            ("[2] Streamlit. “Caching and State.” Official documentation. https://docs.streamlit.io/develop/api-reference/caching-and-state", "https://docs.streamlit.io/develop/api-reference/caching-and-state"),
            ("[3] pandas. “pandas.read_csv.” Official API reference. https://pandas.pydata.org/docs/reference/api/pandas.read_csv.html", "https://pandas.pydata.org/docs/reference/api/pandas.read_csv.html"),
            ("[4] scikit-learn developers. “RandomForestClassifier.” Official API reference. https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestClassifier.html", "https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestClassifier.html"),
            ("[5] scikit-learn developers. “train_test_split.” Official API reference. https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.train_test_split.html", "https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.train_test_split.html"),
            ("[6] Matplotlib developers. “Plot types.” Official documentation. https://matplotlib.org/stable/plot_types/", "https://matplotlib.org/stable/plot_types/"),
            ("[7] Project repository. app.py, README.md, requirements.txt, and data/ai4i2020.csv. Local source evidence inspected for this synopsis; these files define the verified implementation scope.", None),
        ]),
        ("p", "Accessed 13 December 2026. UCI’s dataset record supplies the recommended dataset citation and license details. Project-specific implementation claims are based on local repository inspection."),
    ]),
]

# Reorganize the synopsis around the complete MaintAI platform concept. The
# supplied diagrams define proposed behavior; repository evidence remains a
# separate, explicitly labeled implementation baseline.
source_sections = dict(sections)
reference_rows = list(source_sections["22. References"][0][1])
reference_rows.extend([
    ("[8] React. ‘Quick Start.’ Official documentation. https://react.dev/learn", "https://react.dev/learn"),
    ("[9] FastAPI. ‘Tutorial - User Guide.’ Official documentation. https://fastapi.tiangolo.com/tutorial/", "https://fastapi.tiangolo.com/tutorial/"),
    ("[10] PostgreSQL Global Development Group. ‘PostgreSQL Documentation.’ https://www.postgresql.org/docs/current/", "https://www.postgresql.org/docs/current/"),
    ("[11] pgvector project. ‘Open-source vector similarity search for Postgres.’ Project documentation. https://github.com/pgvector/pgvector", "https://github.com/pgvector/pgvector"),
    ("[12] MDN contributors. ‘Using server-sent events.’ Web API documentation. https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events", "https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events"),
    ("[13] AWS. ‘Ingest data to AWS IoT SiteWise.’ Official documentation. https://docs.aws.amazon.com/iot-sitewise/latest/userguide/industrial-data-ingestion.html", "https://docs.aws.amazon.com/iot-sitewise/latest/userguide/industrial-data-ingestion.html"),
    ("[14] AWS IoT Core. ‘Creating AWS IoT rules to route device data to other services.’ Official documentation. https://docs.aws.amazon.com/iot/latest/developerguide/iot-rules-tutorial.html", "https://docs.aws.amazon.com/iot/latest/developerguide/iot-rules-tutorial.html"),
    ("[15] Amazon ECS. ‘AWS Fargate.’ Official documentation. https://docs.aws.amazon.com/AmazonECS/latest/developerguide/AWS_Fargate.html", "https://docs.aws.amazon.com/AmazonECS/latest/developerguide/AWS_Fargate.html"),
    ("[16] Amazon SageMaker AI. ‘Deploy models for inference.’ Official documentation. https://docs.aws.amazon.com/sagemaker/latest/dg/deploy-model.html", "https://docs.aws.amazon.com/sagemaker/latest/dg/deploy-model.html"),
    ("[17] GitHub. ‘Publishing Docker images.’ GitHub Actions documentation. https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images", "https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images"),
    ("[18] Docker. ‘Use Compose in production.’ Official documentation. https://docs.docker.com/compose/how-tos/production/", "https://docs.docker.com/compose/how-tos/production/"),
    ("[19] Jenkins. ‘Pipeline.’ Official documentation. https://www.jenkins.io/doc/book/pipeline/", "https://www.jenkins.io/doc/book/pipeline/"),
    ("[20] Render. ‘Web Services.’ Official documentation. https://render.com/docs/web-services", "https://render.com/docs/web-services"),
    ("[21] Render. ‘Background Workers.’ Official documentation. https://render.com/docs/background-workers", "https://render.com/docs/background-workers"),
])
source_sections["22. References"] = [("refs", reference_rows), source_sections["22. References"][1]]
abstract_blocks = [("p", "MaintAI is an industry-agnostic predictive-maintenance and decision-intelligence platform designed to connect simulated or field sensor readings with equipment health views, failure-risk forecasting, maintenance knowledge, and human-approved actions. A simulator produces timestamped readings for configurable industrial assets; a telemetry API validates and streams them to a monitoring website. The system checks data quality and freshness, updates live graphs and history, evaluates configured thresholds, calculates rolling trend features, and estimates failure risk over a stated forecast horizon. When a prioritized event is raised, the workflow assembles recent readings and asset context, retrieves relevant manual and SOP passages through retrieval-augmented generation (RAG), and uses a bounded large language model (LLM) to draft a cited prescription. A qualified human reviews, edits, approves, or rejects the draft; notifications are sent only after approval. Verified failure and maintenance outcomes are retained as candidate labels for controlled future model training. The supplied repository currently implements only an offline AI4I Random Forest classification baseline in Python and Streamlit. Live streaming, forecasting, RAG, LLM reporting, approval, and email are the full-project design scope and are not claimed as completed." )]

sections = [
    ("1. Introduction", [
        ("p", "Industrial assets such as motors, pumps, fans, and gearboxes generate operating measurements that can help maintenance teams identify developing problems. A complete predictive-maintenance workflow must do more than display readings: it must retain time-stamped history, distinguish a valid current signal from stale or missing data, combine configured engineering limits with model-based forecasts, and connect alerts to approved maintenance knowledge."),
        ("p", "MaintAI is designed as a reusable platform rather than a diagnosis for one named machine. Equipment profiles define points, units, thresholds, manuals, and context so the same software pattern can be configured for different assets and industrial sectors. Industry-wide applicability is a design goal; useful and safe deployment still requires asset-specific data, approved limits, local procedures, and validation by qualified personnel."),
        ("p", "This synopsis presents the complete target workflow from the user-provided architecture and process diagrams, then distinguishes it from the current code baseline: a single Streamlit app trained on a bundled synthetic AI4I dataset. The design is intended to evolve in stages, beginning with simulation and telemetry handling before adding validated forecasting and knowledge-grounded prescriptions."),
    ]),
    ("2. Problem Statement", [
        ("subheading", "2.1 Existing Problem"),
        ("p", "In many industrial settings, sensor monitoring, maintenance records, equipment manuals, and corrective-action reporting may be handled by separate tools or manual processes. This can make it difficult to review a reading alongside its trend, prior alarms, relevant procedures, and the outcome of earlier repairs. These are general domain challenges, not findings about a particular plant; no industrial site or legacy system was inspected for this synopsis."),
        ("p", "The inspected application is narrower than that end-to-end need. It loads a static CSV, trains a Random Forest classifier, and scores one user-entered observation. It has no live sensor/API ingestion, durable telemetry history, asset-specific threshold service, time-series forecast, manual/SOP index, LLM, notification service, or approval and work-order workflow."),
        ("subheading", "2.2 Proposed Solution"),
        ("p", "The proposed MaintAI platform accepts timestamped readings from either a configurable simulator or, in a later deployment, a field gateway using the same telemetry contract. After validation, current readings update an equipment-status view, per-parameter live graphs, and time-series/alarm history. A data-quality and freshness gate marks malformed, stale, or offline sources so they do not appear as trustworthy current evidence."),
        ("p", "For valid readings, configured thresholds and rolling features feed a detection and prediction layer. A forecast model estimates failure risk over an explicit horizon; a separate event manager combines threshold and model signals, deduplicates repeated samples, and prioritizes alerts. The platform gathers current values, trends, forecast signals, asset metadata, and maintenance context, retrieves relevant approved manuals/SOP passages, and asks an LLM to draft a cited report. A human reviewer controls whether the recommendation is approved and sent."),
        ("subheading", "2.3 Need for the System"),
        ("p", "The project aims to demonstrate a complete, explainable path from sensor-like data to a maintenance decision draft, including failure handling and data-quality states. The feedback path is important: confirmed failures, repairs, and no-fault findings can become reviewed labels for future model evaluation. This makes the concept more useful than a stand-alone classifier while preserving uncertainty and human responsibility."),
    ]),
    ("3. Objectives and Scope", [
        ("subheading", "3.1 Project Objectives"),
        ("list", [
            "Build an equipment simulator that continuously emits timestamped readings and lets users adjust sensor parameters independently; provide a compatible API contract for later field-sensor integration.",
            "Validate asset/point identity, units, timestamps, and data quality; detect missing or stale telemetry and show offline/connectivity warnings.",
            "Display current equipment status, per-asset/per-parameter live graphs, alarm history, and historical readings.",
            "Evaluate configurable thresholds and rolling time-window features, then produce a failure-risk forecast with an explicit horizon and model caveats.",
            "Prioritize and deduplicate abnormal events so repeated samples do not create a burst of duplicate reports.",
            "Retrieve evidence from approved manuals, SOPs, and service bulletins; generate source-cited prescription drafts and answer equipment-condition questions using current context.",
            "Require human review before sending an approved report or email; record review decisions, actions, and verified outcomes for audit and future training.",
            "Keep the design configurable across industrial sectors without claiming one threshold, model, or procedure is valid for every asset.",
        ]),
        ("subheading", "3.2 Scope of the Project"),
        ("table", (["Area", "Full-project scope", "Status in inspected repository"], [
            ["Assets / use cases", "Configurable motors, pumps, fans, gearboxes, and other instrumented equipment", "One generic synthetic AI4I machine dataset; no asset registry"],
            ["Telemetry", "Continuous simulator stream and API receiver; later field gateway", "Static local CSV only"],
            ["Monitoring", "Live status, per-parameter graphs, history, stale/offline state", "Single-record predictor and dataset/model dashboard"],
            ["Detection / forecast", "Thresholds, rolling trends, deduplicated events, risk over a defined horizon", "Random Forest classification of one observation; not temporal forecasting"],
            ["Knowledge / AI", "Manual/SOP retrieval, cited RAG responses, bounded report and condition Q&A", "No document corpus, vector retrieval, or LLM integration"],
            ["Action / learning", "Human approval, approved email, decision log, verified outcome labels", "No approval, email, work-order, or outcome workflow"],
        ])),
        ("subheading", "3.3 Industrial Use Cases"),
        ("table", (["Industrial area (illustrative)", "Example assets", "Example monitored signals / context"], [
            ["Steel and metals", "Process/cooling fans, pumps, gearboxes, motors", "Vibration, bearing temperature, speed, current, pressure/flow where instrumented; OEM manual and site SOP"],
            ["Water and wastewater", "Pumps and motors", "Vibration, temperature, pressure, flow, motor current, run hours"],
            ["Manufacturing and material handling", "Conveyors, motors, fans, gearboxes", "Vibration, speed, temperature, load/current, tool or operating cycle context"],
            ["Power and utilities", "Cooling-water pumps, ventilation fans, auxiliary motors", "Vibration, temperature, speed, pressure/flow, service and inspection history"],
        ])),
        ("p", "These are representative configuration examples, not deployments or validated diagnoses. Each installation must map its sensor tags, units, operating modes, approved thresholds, equipment model, document revisions, and data-retention rules. The design can be adapted across regions and sectors, but it is not a certification or a guarantee of universal acceptance."),
    ]),
    ("4. Requirement Analysis", [
        ("subheading", "4.1 Functional Requirements"),
        ("table", (["ID", "Requirement", "Status"], [
            ["FR-01", "Configure assets, sensor points, units, limits, and approved equipment documents.", "Proposed"],
            ["FR-02", "Simulate continuous readings with independent parameter behavior and controllable abnormal scenarios.", "Proposed; simulator is a separate planned component"],
            ["FR-03", "Accept timestamped telemetry through an API and expose a live stream to the monitoring UI.", "Proposed; REST + SSE appears in supplied architecture"],
            ["FR-04", "Validate schema, asset/point identity, units, timestamps, and data freshness; show stale/offline states.", "Proposed"],
            ["FR-05", "Store readings and alarm history and update live per-equipment/per-parameter graphs.", "Proposed; no persistent telemetry store in inspected code"],
            ["FR-06", "Evaluate approved threshold rules and compute rolling trends/rate-of-change features.", "Proposed; current app has a demo classifier threshold only"],
            ["FR-07", "Forecast failure risk over a configured horizon and display contributing signals and uncertainty.", "Proposed; current model is not a forecast model"],
            ["FR-08", "Prioritize events and deduplicate repeated samples for one active fault episode.", "Proposed"],
            ["FR-09", "Ingest approved manuals/SOPs, preserve source metadata, retrieve relevant passages, and cite them.", "Proposed RAG workflow"],
            ["FR-10", "Draft a structured prescription and answer equipment questions using validated telemetry and retrieved evidence.", "Proposed LLM/assistant workflow"],
            ["FR-11", "Allow a human to edit, approve, or reject; send email only after approval and record the decision.", "Proposed"],
            ["FR-12", "Record maintenance action and eventual failure/repair/no-fault outcome for reviewed model datasets.", "Proposed"],
            ["FR-13", "Load AI4I CSV, train/evaluate a Random Forest, and score one manually entered observation.", "Implemented baseline in app.py"],
        ])),
        ("subheading", "4.2 Non-Functional Requirements"),
        ("table", (["Quality", "Target requirement / current evidence"], [
            ["Reliability", "Detect stream silence and invalid/stale values, preserve last-known timestamp, reconnect or report failure, and avoid presenting stale data as live. Current code only validates required CSV columns and stops with a load/train error."],
            ["Safety and oversight", "AI output is advisory; no machinery control. Human approval gates email/work-order actions. Define escalation and fallback behavior with plant personnel before deployment."],
            ["Explainability", "Show raw reading, threshold, recent trend, forecast horizon/uncertainty, contributing signals, and retrieved document citations."],
            ["Security and privacy", "Authenticate users and services, protect secrets, restrict asset/document access, validate inputs, audit approvals, and apply organization-specific retention controls. Not present in current prototype."],
            ["Performance", "Set measurable ingestion-to-dashboard and alert latency targets after sampling rates and scale are known. No throughput/latency benchmark exists."],
            ["Maintainability", "Separate simulator, receiver, forecasting, retrieval, report, and notification functions behind documented contracts; test versioned configurations."],
            ["Portability", "Use asset profiles and unit-aware schemas to ease adaptation across equipment families; site-specific configuration and validation remain necessary."],
        ])),
        ("subheading", "4.3 Software Requirements and Proposed Stack"),
        ("table", (["Layer", "Technology / interface", "Evidence status"], [
            ["Monitoring and simulator UI", "React + TypeScript for separate simulator and MaintAI website", "Proposed full-platform stack; not in inspected Streamlit app"],
            ["API / live updates", "Python FastAPI; REST JSON ingestion and Server-Sent Events (SSE) stream", "REST + SSE specified in supplied architecture; framework is a proposed choice"],
            ["ML / data", "Python, pandas, scikit-learn; forecasting method chosen after temporal data assessment", "Python/pandas/scikit-learn verified for current AI4I classifier; forecast is future work"],
            ["Telemetry and event storage", "PostgreSQL for asset/event data; time-series schema to be sized and validated", "Proposed; no database schema in inspected app"],
            ["RAG knowledge retrieval", "pgvector with document parsing, versioned chunks, and citation metadata", "Proposed; no document index or vector store in inspected app"],
            ["LLM and mail", "Provider-neutral LLM API; SMTP or approved email service", "Proposed; provider and deployment configuration not selected"],
            ["Current UI / charts", "Streamlit and Matplotlib", "Verified in current prototype; deployed UI implementation TBD"],
            ["Packaging / CI", "Docker and GitHub Actions", "Not present in inspected AI4I project folder; deployment plan to confirm"],
            ["AWS industrial ingestion alternative", "AWS IoT SiteWise / SiteWise Edge for industrial OPC-UA or MQTT sources; AWS IoT Core rules for MQTT routing", "Optional cloud deployment alternative; not implemented or selected"],
            ["AWS stream / hosting alternative", "AWS IoT Core → Kinesis or IoT SiteWise → ECS on Fargate; RDS PostgreSQL with pgvector; S3 for document/raw archive", "Conceptual mapping; select after throughput, security, retention, and cost requirements are known"],
            ["AWS ML alternative", "Keep scikit-learn model served in FastAPI initially; Amazon SageMaker AI is an optional managed training/inference path", "Optional; no SageMaker resources or model pipeline exist"],
            ["Prototype hosting alternative", "Render web service for API/UI and managed Postgres; background worker for asynchronous report/email tasks", "Suitable candidate for demo or small pilot; not an industrial deployment commitment"],
            ["CI/CD alternative", "GitHub Actions (recommended for this GitHub-hosted project); Jenkins Pipeline for teams needing a self-hosted automation server", "Neither workflow is present in the inspected project folder"],
        ])),
        ("subheading", "4.4 Hardware Requirements"),
        ("p", "For the current local AI4I demonstration, the earlier synopsis gives a classroom estimate of a dual-core 64-bit CPU and 4 GB RAM; this is not a benchmark. The full streaming platform cannot be sized from the repository because asset count, sample frequency, retention period, concurrent users, model latency, and hosting topology are not specified. Production sizing should follow a measured pilot and the organization’s availability requirements."),
    ]),
    ("5. Design Documentation", [
        ("p", "The architecture and workflows in this chapter are proposed from the two diagrams supplied by the project owner. They describe the intended full MaintAI platform, not completed services. An as-implemented diagram is included separately to show the current code boundary."),
        ("subheading", "5.1 Proposed System Architecture"),
        ("figure", "Proposed_System_Architecture.png", "Figure 1. Proposed MaintAI architecture: simulator/field sources, API and quality gate, monitoring and forecasting, RAG/LLM, human approval, notification, and outcome feedback."),
        ("subheading", "5.2 Operational Workflow: Data Ingestion and Detection"),
        ("figure", "Proposed_Workflow_Ingestion.png", "Figure 2. Proposed ingestion and detection workflow, including stale/invalid telemetry handling and deduplicated alerts."),
        ("subheading", "5.3 Operational Workflow: Prescription and Feedback"),
        ("figure", "Proposed_Workflow_Prescription.png", "Figure 3. Proposed evidence retrieval, LLM draft, human approval, notification, and verified-outcome feedback workflow."),
        ("subheading", "5.4 Step-by-Step Technology Flow and Alternatives"),
        ("p", "The following is a proposed implementation path for the full MaintAI platform. The primary choices favor a small, understandable prototype that can later move to managed cloud services. Alternatives are options for evaluation, not implemented integrations or mandatory dependencies."),
        ("table", (["Step", "Proposed implementation and language / algorithm", "Alternatives and selection notes"], [
            ["1. Simulate or collect readings", "Prototype: Python simulator emits timestamped JSON for configured assets; each sensor changes independently. Future field path: gateway adapter using MQTT or OPC UA.", "Keep REST JSON for the simulator; use MQTT for device publish/subscribe, or an industrial gateway such as AWS IoT SiteWise Edge / Greengrass where plant protocols and edge buffering are needed."],
            ["2. Ingest telemetry", "Python FastAPI REST endpoint accepts asset_id, point_id, timestamp, value, unit, source, and quality. Use Pydantic schemas and authenticated service credentials.", "AWS path: AWS IoT Core MQTT broker and rules, or AWS IoT SiteWise ingestion for industrial assets. Alternatives include a managed MQTT broker or an existing plant historian gateway."],
            ["3. Validate and handle stream health", "FastAPI validation checks schema, units, asset/point mapping, timestamps, duplicates, and freshness; mark stale/offline data and preserve last-seen time.", "Validation can run at the edge, API, or stream processor. AWS IoT rules can filter/route messages; Kinesis/Lambda can support higher-volume event processing. Keep a clear source-of-truth quality state."],
            ["4. Store and stream to the UI", "PostgreSQL stores assets, telemetry, alarms, reports, and reviews; pgvector stores document embeddings. FastAPI serves history over REST and live updates over SSE; React/TypeScript charts each parameter.", "For a prototype use PostgreSQL/Timescale-compatible schema; for AWS consider RDS PostgreSQL with pgvector and S3 archive. For high event volume evaluate Kinesis plus a time-series store. SSE is simple one-way UI updates; WebSocket is an alternative for bidirectional interaction."],
            ["5. Detect abnormalities", "Start with engineer-approved per-asset thresholds and rule logic. Add rolling mean, standard deviation, slope/rate-of-change and vibration features in Python with pandas/NumPy.", "Isolation Forest or One-Class SVM may be evaluated for unlabeled anomaly detection; they must not replace configured safety limits. Select and validate per equipment and operating mode."],
            ["6. Forecast failure risk", "Current baseline is a scikit-learn RandomForestClassifier on static AI4I rows, not forecasting. Proposed model uses timestamped windows and verified outcome labels; compare simple baselines and tree models using chronological/asset-wise validation.", "Candidates: logistic regression as baseline; Random Forest / gradient-boosted trees over rolling features; sequence models only if sufficient time series exists. Amazon SageMaker AI is an optional managed training/inference service. Do not claim RUL without RUL labels and evaluation."],
            ["7. Create and prioritize alert", "Python event service combines threshold, forecast, data quality, severity, and deduplication key; stores one active event per fault episode and exposes status to the dashboard.", "For a small prototype keep event rules in FastAPI; for scale route through a queue/stream such as AWS Kinesis or SQS and process with a worker/Lambda. Human-defined escalation rules remain required."],
            ["8. Retrieve manuals (RAG)", "Parse approved PDF/manual/SOP sources, chunk with equipment/revision/page metadata, create embeddings, and retrieve top matching passages filtered by asset using pgvector.", "Alternatives include Amazon OpenSearch vector search or another managed vector database. Select based on corpus size, hybrid search needs, access control, operational skills, and cost."],
            ["9. Chat and draft prescription", "Python orchestration supplies validated current telemetry, alert/trend/forecast evidence, and retrieved citations to an LLM API; return a structured, cited draft or equipment Q&A response.", "Use an approved hosted LLM API or a governed self-hosted model. LLM provider is intentionally unspecified; require citations, missing-evidence behavior, output schema checks, and no direct equipment control."],
            ["10. Human approval and notification", "React review screen lets a maintenance professional edit, approve, or reject. Persist reviewer, decision, evidence, version, and time; send email only after approval.", "Email options: organization SMTP or an approved managed email service; on AWS, SES/SNS can be evaluated. Queue slow report/email tasks in a worker rather than blocking telemetry ingestion."],
            ["11. Package, deploy, and improve", "Docker images package simulator, API, worker, and UI; Docker Compose runs a local multi-service demo. GitHub Actions builds, checks, and publishes images; approved outcomes are curated for retraining.", "Render can host a demo API/web service, managed Postgres, and background worker. AWS production-style option: ECS/Fargate, RDS PostgreSQL, S3, IoT Core/SiteWise and optional SageMaker. Jenkins Pipeline is an alternative self-hosted CI/CD server; do not run both CI systems unless there is a clear need."],
        ])),
        ("p", "Recommended project progression: (a) Python simulator + FastAPI REST/SSE + PostgreSQL + React dashboard in Docker Compose; (b) threshold alerts, history, and failure/offline handling; (c) time-series model after suitable labeled data exists; (d) pgvector RAG and cited LLM drafts; (e) human approval and email; (f) GitHub Actions CI and a Render demo deployment; (g) evaluate AWS IoT and ECS/RDS/S3/SageMaker only when industrial connectivity, scale, security, availability, and operating-cost requirements are defined. Docker is the packaging/runtime format, GitHub Actions or Jenkins automates build/test/deploy, and Render or AWS hosts the running services: these tools serve different roles."),
        ("subheading", "5.5 Telemetry Contract and Data Quality"),
        ("p", "The simulator and later field gateway should use one documented contract so the monitoring and analytics path does not depend on the source of a reading. Each event should carry an asset identity, sensor/point identity, timestamp, numeric value, unit, quality state, source, and receive time. A stale or invalid event is retained or logged according to policy but must not be interpreted as a valid fresh observation."),
        ("table", (["Proposed field", "Purpose"], [
            ["asset_id / point_id", "Identify the equipment and sensor measurement point using a configured asset registry."],
            ["timestamp_utc / received_at", "Separate measurement time from API receipt time; detect out-of-order or delayed messages."],
            ["value / unit", "Store numeric measurement with an explicit engineering unit and conversion policy."],
            ["quality / source", "Mark valid, invalid, stale, simulated, or field-originated data and explain the state."],
            ["sequence or event_id", "Support deduplication and traceable processing of repeated samples."],
        ])),
        ("subheading", "5.6 Failure Forecasting and Training Data"),
        ("p", "The present AI4I Random Forest is a row-level binary classifier trained on a static synthetic dataset; it does not use timestamps or forecast when an asset will fail. A full predictive model needs time-ordered readings linked to verified failure, repair, and no-fault outcomes. Training examples should define the prediction horizon and label window, exclude information recorded after the prediction point, and use chronological or asset-wise validation to reduce leakage. The dashboard should display forecast horizon and uncertainty; a remaining-useful-life value should not be claimed unless suitable RUL labels and validation data exist."),
        ("p", "The simulator can generate normal operation continuously and introduce independently controlled sensor changes at different times to exercise ingestion, thresholds, and alert recovery. Simulated examples help demonstrate software behavior but do not replace labeled industrial data or validate generalization to a real machine."),
        ("subheading", "5.7 Manuals, RAG, LLM, and Equipment Q&A"),
        ("list", [
            "Ingest only approved OEM manuals, site SOPs, service bulletins, and verified maintenance records; retain equipment applicability, revision, section/page, and source metadata.",
            "Parse and chunk documents, index them for retrieval, and filter by asset/equipment context before retrieving passages for an alert or question.",
            "Provide the LLM with validated current readings, recent trends, forecast output and uncertainty, alarm details, and retrieved passages. Require it to cite evidence and identify missing information.",
            "Generate a structured draft with issue summary, evidence, possible causes, preventive/prescriptive actions, priority, uncertainty, and human-review status. If evidence is unavailable, say so instead of inventing a procedure.",
            "The equipment Q&A assistant uses current valid telemetry plus cited document evidence and tells the user when the stream is stale or the source material does not answer the question." ,
        ]),
        ("subheading", "5.8 Human Review, Notification, and Outcome Loop"),
        ("p", "The LLM produces a draft only. A qualified reviewer can edit, approve, or reject it. The email/report notification is triggered only after approval, and the system records the reviewer, timestamp, source evidence, model version, recommendation version, and delivery result. After maintenance, the action taken and verified result (failure confirmed, repair completed, no fault found, or pending) are stored as candidate training labels. Retraining and model release require a separate evaluation and approval step; the outcome loop must not silently change a model used for live decisions."),
        ("subheading", "5.9 Logical Data Model"),
        ("table", (["Proposed record group", "Core information"], [
            ["Asset / sensor profile", "Asset type/model, site, sensor points, units, operating modes, configured thresholds, and manuals."],
            ["Telemetry / alarm history", "Timestamped values, quality, source, event IDs, threshold results, and data-health events."],
            ["Forecast / alert", "Feature window, model/version, forecast horizon, risk score, contributing signals, severity, and deduplication key."],
            ["Knowledge document / chunk", "Document title, revision, equipment applicability, chunk text/embedding, section/page, and citation metadata."],
            ["Report / review / notification", "Draft and citations, reviewer edits, approve/reject decision, timestamps, recipient, and delivery status."],
            ["Maintenance outcome", "Work performed, failure/repair/no-fault result, confirmed dates, and reviewer verification for future labels."],
        ])),
        ("p", "These are proposed logical records, not a schema found in the current repository. The current implementation has no relational or time-series database; it reads the AI4I CSV and holds cached objects in the application process."),
        ("subheading", "5.10 Current Prototype Architecture"),
        source_sections["13. System Architecture"][0],
        ("figure", "System_Architecture.png", "Figure 4. As-implemented AI4I baseline. It is intentionally separate from the full proposed architecture in Figure 1."),
    ]),
    ("6. Prototype Implementation and Interfaces", [
        ("subheading", "6.1 Implemented Baseline"),
        ("p", "The available code is an academic proof of concept named AI4I Milling Machine Maintenance Lab. It loads the bundled 10,000-row AI4I 2020 synthetic dataset, validates five feature columns and the Machine failure target, makes a stratified 75/25 split, and fits a cached 250-tree RandomForestClassifier. Its two workspaces support a single manually entered condition and a dataset/model overview. It is useful for a first classification experiment but is not the complete MaintAI simulator, receiver, forecast, RAG, or prescription system."),
        ("table", (["Component", "Verified implementation"], [
            ["Data loading", "pandas reads data/ai4i2020.csv and checks required model columns."],
            ["Classifier", "scikit-learn RandomForestClassifier with five readings; Machine failure is the target."],
            ["Prediction", "One entered observation; predict_proba score compared with a user-selected demo threshold."],
            ["Overview", "Counts, holdout precision/recall, failure labels, feature importance, and confusion matrix."],
            ["Persistence/integration", "No database, streaming API, authentication, RAG, external LLM, email, or stored prediction results."],
        ])),
        ("subheading", "6.2 Implementation Platform / Technology Stack"),
        *source_sections["12. Technology Stack"],
        ("subheading", "6.3 User Interfaces and Screenshot Status"),
        ("p", "The current Streamlit prediction page accepts five bounded readings and a demo threshold. The dataset/model page shows summary counts, feature importance, and evaluation plots. The complete target website adds live status, graphs, alarm history, forecast, Q&A, and prescription review; these are proposed interfaces and are not implemented in the inspected code. No genuine screenshot is included because none was available in the source folder and the earlier local browser check could not reach the app."),
    ]),
    ("7. Testing Strategy and Baseline Evaluation", [
        ("subheading", "7.1 Full-Platform Test Scenarios"),
        ("p", "The following are proposed acceptance scenarios for the full system; they are not claims that implementation tests have been run."),
        ("table", (["ID", "Scenario", "Expected result"], [
            ["P01", "Run normal simulation for each configured asset; vary parameters independently.", "Timestamped values continue, stay within normal profiles, and the live graph advances."],
            ["P02", "Raise one sensor above its configured limit while others remain normal.", "Correct parameter/asset is identified and an alert is prioritized without simultaneous false elevation of unrelated readings."],
            ["P03", "Stop simulator or interrupt API stream.", "Last-reading time remains visible; asset becomes stale/offline after configured timeout; no fresh forecast/report is presented from missing data."],
            ["P04", "Send malformed, duplicate, out-of-order, or wrong-unit messages.", "Validation/quality state is visible; duplicates do not create duplicate active alerts; conversions/rejections follow the contract."],
            ["P05", "Test threshold crossing and elevated forecast risk independently and together.", "Each signal is traced; event logic creates one deduplicated prioritized alert with clear evidence."],
            ["P06", "Query an asset with matching manual/SOP and with no relevant document.", "Matching passage citations are shown; absent evidence is disclosed without invented instructions."],
            ["P07", "Review LLM report and equipment Q&A using current and stale data.", "Answers cite available evidence and label stale telemetry; uncertain or unsupported claims are withheld."],
            ["P08", "Reject a draft, then approve an edited draft.", "Rejected draft sends no email; approved version and reviewer are audited; notification follows approval only."],
            ["P09", "Record repair, confirmed failure, and no-fault outcomes.", "Outcome is linked to alert/time window, reviewed, and stored as a candidate label; model is not silently retrained."],
            ["P10", "Evaluate forecast on chronological and asset-separated holdouts.", "Report horizon-specific precision/recall and calibration/uncertainty as appropriate; prevent post-event leakage."],
            ["P11", "Use simulator and API with two or more asset profiles.", "Asset isolation, units, thresholds, graphs, and knowledge filters remain associated with the correct asset."],
        ])),
        ("subheading", "7.2 Existing AI4I Holdout Results"),
        *source_sections["19. Expected Outcomes"][0:2],
        ("p", "These baseline values describe a random holdout from the synthetic AI4I CSV. They do not demonstrate time-series forecasting, real-equipment performance, deployment reliability, or expected industrial savings. The full predictive model must be trained and evaluated with suitable time-stamped, machine-specific data."),
        ("subheading", "7.3 Verification Status and Safety Boundary"),
        ("p", "No automated test suite was found in the inspected prototype folder. The acceptance scenarios above are proposed. The maintained system must treat prediction and LLM output as decision support, make data freshness visible, retain supporting evidence, and leave operating actions to authorized personnel."),
    ]),
    ("8. Conclusion and Future Work", [
        ("subheading", "8.1 Conclusion"),
        ("p", "MaintAI is conceived as an industry-agnostic platform that connects simulated or field telemetry to live monitoring, threshold and model-based risk signals, maintenance knowledge, and human-approved recommendations. Its reusable design can be configured for industrial motors, pumps, fans, gearboxes, and other assets by mapping sensor points, engineering units, approved limits, equipment manuals, and operating context."),
        ("p", "The current repository supplies an offline AI4I classification baseline only. The proposed full platform adds data streaming and health checks, history and forecasting, RAG-based document retrieval, LLM-assisted cited reports and Q&A, human review, approved email, and verified outcome capture. Those proposed capabilities require implementation and field-specific validation before use in maintenance operations."),
        ("subheading", "8.2 Future Work"),
        ("list", [
            "Complete the independent simulator with configurable equipment profiles, independent sensor controls, normal continuous operation, and controlled fault scenarios.",
            "Build the receiver API and live event feed, then exercise stale, invalid, duplicate, and recovery behavior before using live field gateways.",
            "Select and implement persistent telemetry, alarm, document, and outcome storage; define retention, access control, and audit requirements.",
            "Collect representative time-series data and verified failure/repair labels; select and validate horizon-based forecasting methods with leakage-aware time splits.",
            "Index approved manuals and SOPs with equipment and revision metadata; measure retrieval quality and citation correctness.",
            "Add bounded LLM report drafting and equipment Q&A, human approval, email delivery, outcome logging, model monitoring, and controlled retraining.",
            "Pilot each equipment profile with maintenance engineers and applicable site requirements. The system is not certified or universally validated by this academic prototype." ,
        ]),
    ]),
    ("9. References and Bibliography", source_sections["22. References"]),
]

FRONTMATTER = [
    ("Candidate's Declaration", "Template — complete and sign only after verification. I/We, [STUDENT NAME(S)], declare that this synopsis accurately represents the project work I/we completed and complies with the institution's academic-integrity requirements.\n\nStudent Name(s): [ENTER NAME(S)]\nPRN / Enrollment Number(s): [ENTER NUMBER(S)]\nSignature(s): ____________________________________\nPlace: __________________________    Date: __________________________"),
    ("Acknowledgement", "Replace this sample text with accurate acknowledgements; remove any statement that does not apply. I/We thank [PROJECT GUIDE NAME(S)] for guidance and [INSTITUTION / TEAM / OTHER CONTRIBUTORS] for support during this project.\n\nStudent Name(s): [ENTER NAME(S)]"),
    ("Certificate", "Template for authorized guide/institution use only. After reviewing the submitted work, [AUTHORIZED GUIDE NAME / DESIGNATION] may complete and sign the institution's required certification. No approval or certification is asserted in this draft.\n\nProject Guide: [ENTER NAME]\nSignature: ____________________________________\nInstitution: [ENTER INSTITUTION]\nDate: __________________________"),
]

FRONT = [
    "Student Name: [ENTER NAME]",
    "PRN / Enrollment Number: [ENTER NUMBER]",
    "Department: [ENTER DEPARTMENT]",
    "College / Institution: [ENTER COLLEGE]",
    "University: [ENTER UNIVERSITY]",
    "Project Guide: [ENTER GUIDE NAME]",
    "Academic Year: [ENTER ACADEMIC YEAR]",
]


def shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd"); shd.set(qn("w:fill"), fill); tcpr.append(shd)


def set_repeat_table_header(row):
    trpr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader"); tbl_header.set(qn("w:val"), "true"); trpr.append(tbl_header)


def set_cell_margins(cell, top=80, start=90, bottom=80, end=90):
    tc = cell._tc; tcPr = tc.get_or_add_tcPr(); tcMar = tcPr.first_child_found_in("w:tcMar")
    if tcMar is None:
        tcMar = OxmlElement("w:tcMar"); tcPr.append(tcMar)
    for m, v in (("top",top),("start",start),("bottom",bottom),("end",end)):
        node = tcMar.find(qn(f"w:{m}"))
        if node is None: node = OxmlElement(f"w:{m}"); tcMar.append(node)
        node.set(qn("w:w"), str(v)); node.set(qn("w:type"), "dxa")


def add_page_field(paragraph):
    r = paragraph.add_run()
    fldChar1 = OxmlElement("w:fldChar"); fldChar1.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText"); instrText.set(qn("xml:space"), "preserve"); instrText.text = " PAGE "
    fldChar2 = OxmlElement("w:fldChar"); fldChar2.set(qn("w:fldCharType"), "end")
    r._r.extend([fldChar1, instrText, fldChar2])


def hyperlink(paragraph, text, url):
    part = paragraph.part
    rid = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    h = OxmlElement("w:hyperlink"); h.set(qn("r:id"), rid)
    r = OxmlElement("w:r"); pr = OxmlElement("w:rPr")
    c = OxmlElement("w:color"); c.set(qn("w:val"), ACCENT); pr.append(c)
    u = OxmlElement("w:u"); u.set(qn("w:val"), "single"); pr.append(u)
    r.append(pr); t = OxmlElement("w:t"); t.text = text; r.append(t); h.append(r); paragraph._p.append(h)


def build_docx(path):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Inches(8.27); sec.page_height = Inches(11.69)
    sec.top_margin = Inches(.78); sec.bottom_margin = Inches(.72); sec.left_margin = Inches(.82); sec.right_margin = Inches(.82)
    styles = doc.styles
    for nm in ("Normal", "Title", "Subtitle", "Heading 1", "Heading 2", "Caption"):
        st = styles[nm]; st.font.name = "Times New Roman"; st._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal = styles["Normal"]; normal.font.size = Pt(11); normal.paragraph_format.line_spacing = 1.08; normal.paragraph_format.space_after = Pt(5)
    styles["Title"].font.size = Pt(21); styles["Title"].font.bold = True; styles["Title"].font.color.rgb = RGBColor(23,50,77)
    styles["Subtitle"].font.size = Pt(15); styles["Subtitle"].font.color.rgb = RGBColor(23,107,135)
    styles["Heading 1"].font.size = Pt(15); styles["Heading 1"].font.bold = True; styles["Heading 1"].font.color.rgb = RGBColor(23,50,77)
    styles["Heading 1"].paragraph_format.space_before = Pt(12); styles["Heading 1"].paragraph_format.space_after = Pt(6); styles["Heading 1"].paragraph_format.keep_with_next = True
    styles["Heading 2"].font.size = Pt(12); styles["Heading 2"].font.bold = True; styles["Heading 2"].font.color.rgb = RGBColor(23,107,135)
    styles["Caption"].font.size = Pt(9); styles["Caption"].font.italic = True; styles["Caption"].font.color.rgb = RGBColor(70,85,97)
    header = sec.header.paragraphs[0]; header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = header.add_run("AGENTIC AI PREDICTIVE MAINTENANCE PLATFORM"); run.font.name="Times New Roman"; run.font.size=Pt(8); run.font.color.rgb=RGBColor(88,107,122)
    footer = sec.footer.paragraphs[0]; footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rr = footer.add_run("Academic Project Synopsis  |  "); rr.font.name="Times New Roman"; rr.font.size=Pt(8)
    add_page_field(footer)

    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_before=Pt(95)
    r=p.add_run("A PROJECT SYNOPSIS ON"); r.bold=True; r.font.name="Times New Roman"; r.font.size=Pt(15); r.font.color.rgb=RGBColor(23,107,135)
    p=doc.add_paragraph(style="Title"); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_before=Pt(30); p.paragraph_format.space_after=Pt(15); p.add_run(TITLE)
    p=doc.add_paragraph(style="Subtitle"); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.add_run("Simulation-to-Prescription Prototype")
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_before=Pt(30)
    p.add_run("Proposed end-to-end system with a verified implementation baseline\n\n").bold=True
    p.add_run("Submitted in partial fulfillment of the requirements for\n[PROGRAM / DEGREE NAME]")
    p=doc.add_paragraph(); p.paragraph_format.space_before=Pt(42); p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    for line in FRONT:
        x=p.add_run(line+"\n"); x.font.name="Times New Roman"; x.font.size=Pt(11)
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_before=Pt(25)
    p.add_run("Prepared from the inspected project source and bundled dataset\n13 December 2026").italic=True
    doc.add_page_break()

    for title, text in FRONTMATTER:
        doc.add_heading(title, level=1)
        doc.add_paragraph(text)
        doc.add_page_break()

    doc.add_heading("Abstract", level=1)
    for kind, data, *extra in abstract_blocks:
        if kind == "p": doc.add_paragraph(data)
    doc.add_page_break()

    doc.add_heading("Contents", level=1)
    for title, _text in FRONTMATTER:
        p=doc.add_paragraph(title); p.paragraph_format.left_indent=Inches(.15); p.paragraph_format.space_after=Pt(2)
    p=doc.add_paragraph("Abstract"); p.paragraph_format.left_indent=Inches(.15); p.paragraph_format.space_after=Pt(2)
    for title, _ in sections:
        p=doc.add_paragraph(title); p.paragraph_format.left_indent=Inches(.15); p.paragraph_format.space_after=Pt(2)
        for kind, data, *extra in _:
            if kind == "subheading":
                p=doc.add_paragraph(data); p.paragraph_format.left_indent=Inches(.38); p.paragraph_format.space_after=Pt(1)
    doc.add_page_break()

    for title, blocks in sections:
        doc.add_heading(title, level=1)
        for kind, data, *extra in blocks:
            if kind == "subheading": doc.add_heading(data, level=2)
            elif kind == "p": doc.add_paragraph(data)
            elif kind == "list":
                for item in data: doc.add_paragraph(item, style="List Bullet")
            elif kind == "table":
                heads, rows = data
                table = doc.add_table(rows=1, cols=len(heads)); table.alignment=WD_TABLE_ALIGNMENT.CENTER; table.style="Table Grid"
                set_repeat_table_header(table.rows[0])
                for i,h in enumerate(heads):
                    cell=table.rows[0].cells[i]; cell.text=h; shade(cell,DARK); cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER; set_cell_margins(cell)
                    for r in cell.paragraphs[0].runs: r.font.name="Times New Roman"; r.font.size=Pt(9); r.font.bold=True; r.font.color.rgb=RGBColor(255,255,255)
                for ri,row in enumerate(rows):
                    cells=table.add_row().cells
                    for ci,val in enumerate(row):
                        cells[ci].text=str(val); cells[ci].vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.TOP; set_cell_margins(cells[ci])
                        if ri%2==1: shade(cells[ci],"F2F6F8")
                        for para in cells[ci].paragraphs:
                            para.paragraph_format.space_after=Pt(1)
                            for run in para.runs: run.font.name="Times New Roman"; run.font.size=Pt(8.5)
                doc.add_paragraph().paragraph_format.space_after=Pt(0)
            elif kind == "figure":
                filename, caption = data, extra[0]
                p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.keep_with_next=True
                p.add_run().add_picture(str(OUT/filename), width=Inches(6.45))
                p=doc.add_paragraph(caption, style="Caption"); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.keep_together=True
            elif kind == "refs":
                for label,url in data:
                    p=doc.add_paragraph(); p.paragraph_format.left_indent=Inches(.25); p.paragraph_format.first_line_indent=Inches(-.25)
                    if url:
                        desc, link=url, url
                        prefix=label.split(" https://")[0]
                        p.add_run(prefix+" "); hyperlink(p,link,link)
                    else: p.add_run(label)
    doc.core_properties.title=TITLE; doc.core_properties.subject="Evidence-based academic project synopsis"; doc.core_properties.author="[ENTER NAME]"
    doc.save(path)


def pdf_fonts():
    normal=r"C:\Windows\Fonts\times.ttf"; bold=r"C:\Windows\Fonts\timesbd.ttf"; italic=r"C:\Windows\Fonts\timesi.ttf"
    if all(Path(x).exists() for x in (normal,bold,italic)):
        pdfmetrics.registerFont(TTFont("TNR",normal)); pdfmetrics.registerFont(TTFont("TNR-Bold",bold)); pdfmetrics.registerFont(TTFont("TNR-Italic",italic))
        return "TNR","TNR-Bold","TNR-Italic"
    return "Times-Roman","Times-Bold","Times-Italic"


def build_pdf(path):
    normal,bold,italic=pdf_fonts()
    ss=getSampleStyleSheet()
    body=ParagraphStyle("Body",fontName=normal,fontSize=10.5,leading=13.4,spaceAfter=6,alignment=TA_LEFT)
    h1=ParagraphStyle("H1",fontName=bold,fontSize=14.5,leading=17,textColor=colors.HexColor("#17324D"),spaceBefore=10,spaceAfter=7,keepWithNext=True)
    h2=ParagraphStyle("H2",fontName=bold,fontSize=11.5,leading=14,textColor=colors.HexColor("#176B87"),spaceBefore=7,spaceAfter=4,keepWithNext=True)
    cover=ParagraphStyle("Cover",fontName=bold,fontSize=21,leading=26,textColor=colors.HexColor("#17324D"),alignment=TA_CENTER,spaceAfter=12)
    sub=ParagraphStyle("Sub",fontName=normal,fontSize=15,leading=19,textColor=colors.HexColor("#176B87"),alignment=TA_CENTER)
    small=ParagraphStyle("Small",fontName=normal,fontSize=8.2,leading=10)
    caption=ParagraphStyle("Caption",fontName=italic,fontSize=8.5,leading=10.5,textColor=colors.HexColor("#465561"),alignment=TA_CENTER,spaceAfter=8,keepTogether=True)
    refstyle=ParagraphStyle("Ref",fontName=normal,fontSize=9.2,leading=12,spaceAfter=7,leftIndent=18,firstLineIndent=-18,wordWrap="CJK")
    story=[]
    story += [Spacer(1,1.15*inch),Paragraph("A PROJECT SYNOPSIS ON",ParagraphStyle("Tag",fontName=bold,fontSize=14,textColor=colors.HexColor("#176B87"),alignment=TA_CENTER,spaceAfter=20)),Paragraph(TITLE,cover),Paragraph("Simulation-to-Prescription Prototype",sub),Spacer(1,.3*inch),Paragraph("Proposed end-to-end system with a verified implementation baseline",ParagraphStyle("CoverBody",fontName=normal,fontSize=11,leading=16,alignment=TA_CENTER)),Spacer(1,.2*inch),Paragraph("Submitted in partial fulfillment of the requirements for<br/>[PROGRAM / DEGREE NAME]",ParagraphStyle("CoverBody2",fontName=normal,fontSize=11,leading=16,alignment=TA_CENTER)),Spacer(1,.42*inch)]
    for line in FRONT: story.append(Paragraph(line,ParagraphStyle("Personal",fontName=normal,fontSize=10.5,leading=16,alignment=TA_CENTER)))
    story += [Spacer(1,.25*inch),Paragraph("Prepared from the inspected project source and bundled dataset<br/>13 December 2026",ParagraphStyle("Date",fontName=italic,fontSize=9.5,leading=13,alignment=TA_CENTER)),PageBreak()]
    for title,text in FRONTMATTER:
        story += [Paragraph(title,h1),Paragraph(text.replace("\n","<br/>"),body),PageBreak()]
    story += [Paragraph("Abstract",h1)]
    for kind,data,*extra in abstract_blocks:
        if kind=="p": story.append(Paragraph(data.replace("&","&amp;"),body))
    story += [PageBreak(),Paragraph("Contents",h1)]
    for title,_text in FRONTMATTER: story.append(Paragraph(title,body))
    story.append(Paragraph("Abstract",body))
    for title,blocks in sections:
        story.append(Paragraph(title,body))
        for kind,data,*extra in blocks:
            if kind=="subheading": story.append(Paragraph(data,small))
    story.append(PageBreak())
    for title,blocks in sections:
        story.append(Paragraph(title,h1))
        for kind,data,*extra in blocks:
            if kind=="subheading": story.append(Paragraph(data,h2))
            elif kind=="p": story.append(Paragraph(data.replace("&","&amp;"),body))
            elif kind=="list":
                for item in data: story.append(Paragraph("&#8226;&nbsp; "+item.replace("&","&amp;"),body))
            elif kind=="table":
                heads,rows=data
                cells=[[Paragraph(str(v).replace("&","&amp;"),small) for v in row] for row in [heads]+rows]
                n=len(heads)
                widths={2:[1.35*inch,3.2*inch,2.25*inch],3:[1.35*inch,2.55*inch,2.9*inch],4:[.45*inch,1.55*inch,3.4*inch,1.4*inch]}.get(n,[CONTENT_W/n]*n)
                tbl=RLTable(cells,colWidths=widths,repeatRows=1,hAlign="LEFT")
                tbl.setStyle(TableStyle([
                    ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#17324D")),("TEXTCOLOR",(0,0),(-1,0),colors.white),
                    ("FONTNAME",(0,0),(-1,0),bold),("VALIGN",(0,0),(-1,-1),"TOP"),
                    ("GRID",(0,0),(-1,-1),.4,colors.HexColor("#C8D2D9")),("LEFTPADDING",(0,0),(-1,-1),5),
                    ("RIGHTPADDING",(0,0),(-1,-1),5),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
                    ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F2F6F8")]),
                ]))
                story += [tbl,Spacer(1,8)]
            elif kind=="figure":
                filename,cap=data,extra[0]; img=Image.open(OUT/filename); w,h=img.size
                maxw=CONTENT_W; maxh=6.6*inch; scale=min(maxw/w,maxh/h)
                story.append(RLImage(str(OUT/filename),width=w*scale,height=h*scale)); story.append(Paragraph(cap,caption))
            elif kind=="refs":
                for label,url in data:
                    if url:
                        prefix=label.split(" https://")[0]
                        text=prefix+" <link href=\""+url+"\" color=\"#176B87\">"+url+"</link>"
                    else: text=label
                    story.append(Paragraph(text,refstyle))
    class NumberedDoc(BaseDocTemplate):
        def __init__(self,filename,**kw):
            super().__init__(filename,**kw)
            frame=Frame(.82*inch,.72*inch,A4[0]-1.64*inch,A4[1]-1.5*inch,id="normal",leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)
            self.addPageTemplates([PageTemplate(id="main",frames=[frame],onPage=self.footer)])
        def footer(self,canvas,doc):
            if doc.page>1:
                canvas.saveState(); canvas.setFont(normal,8); canvas.setFillColor(colors.HexColor("#586B7A"))
                canvas.drawCentredString(A4[0]/2,.42*inch,f"Academic Project Synopsis  |  {doc.page}"); canvas.restoreState()
    NumberedDoc(str(path),pagesize=A4,title=TITLE,author="[ENTER NAME]").build(story)


def write_analysis():
    text = '''# Project Analysis and Evidence Inventory\n\n## Project reviewed\n\n**Repository folder:** `outputs/ai4i-milling-maintenance/`  \n**Target project name:** MaintAI: Agentic AI for Industrial Predictive Maintenance and Decision Intelligence.  \n**Target scope:** Industry-agnostic simulator/field telemetry, live monitoring, forecasting, RAG/LLM recommendations, human approval, notification, and outcome feedback as described in the supplied diagrams. These are proposed capabilities.  \n**Verified repository baseline:** Local Streamlit application for binary supervised classification on the UCI AI4I 2020 synthetic manufacturing dataset; the complete target platform is not implemented in this folder.\n\n## Files inspected\n\n| File | Evidence / purpose |\n| --- | --- |\n| `app.py` | Complete UI, dataset loader, validation, model configuration, split, metrics, prediction, thresholding, charts, and exception path. |\n| `README.md` | Project purpose, dataset attribution, local Windows run instructions, target/features, and stated limitations. |\n| `requirements.txt` | Declared library ranges: Streamlit, pandas, scikit-learn, Matplotlib. |\n| `.gitignore` | Excludes virtual environment, Python cache, Streamlit local settings, and serialized model artifacts. |\n| `data/ai4i2020.csv` | Bundled dataset (522,048 bytes, 10,000 rows, 14 columns). |\n\nThe project-local `.venv` is an installed environment, not application source, and was excluded from the source inventory. No other app folders were present beyond the bundled `data` directory. No tests, backend, database schema, migrations, API routes, authentication, RAG/manual corpus, email integration, container configuration, or CI workflow were found in this project folder.\n\n## Application trace\n\n1. Streamlit starts `app.py`, sets a wide page layout, and resolves the data path relative to the application file.\n2. `load_data()` reads the CSV with pandas, checks for five model features plus `Machine failure`, and is decorated with `st.cache_data`.\n3. `train_model()` makes a stratified 75%/25% train/holdout split (`random_state=42`), trains a 250-tree Random Forest (`min_samples_leaf=2`, `class_weight="balanced_subsample"`, `random_state=42`, `n_jobs=-1`), and is decorated with `st.cache_resource`.\n4. Holdout accuracy, precision, recall, ROC AUC, and labels/predictions for the confusion matrix are computed.\n5. The sidebar gives counts and selects either “Predict a condition” or “Dataset & model.”\n6. Prediction view accepts five operating readings through bounded numeric widgets, calls `predict_proba`, compares the positive-class score with a selectable 0.05–0.95 threshold, and displays a review flag or no-flag result. It does not store the entered observation or prediction.\n7. Overview view shows counts, failure fraction, precision and recall, failure labels, feature importance, and confusion matrix.\n8. On any loading/training exception, the application reports the exception and stops.\n\n## Data inventory\n\nThe CSV fields are `UDI`, `Product ID`, `Type`, `Air temperature [K]`, `Process temperature [K]`, `Rotational speed [rpm]`, `Torque [Nm]`, `Tool wear [min]`, `Machine failure`, `TWF`, `HDF`, `PWF`, `OSF`, `RNF`. The app uses only the five readings as model features and `Machine failure` as the binary target. The IDs and five failure-mode flags are omitted from the model inputs. There is no persistent database: the CSV is the source and Streamlit caches are in-process.\n\nThe observed target count is 9,661 negative records (96.61%) and 339 positive failure-labeled records (3.39%). Observed reading ranges/medians are: air temperature 295.3–304.5 K / 300.1 K; process temperature 305.7–313.8 K / 310.1 K; speed 1,168–2,886 rpm / 1,503 rpm; torque 3.8–76.6 Nm / 40.1 Nm; tool wear 0–253 min / 108 min. Failure-mode counts in the CSV: TWF 46, HDF 115, PWF 95, OSF 98, RNF 19. Refer to UCI metadata for complete field semantics and the dataset citation.\n\n## Reproduced evaluation\n\nThe deterministic recipe in `app.py` was reproduced with the project CSV: holdout 2,500 rows, 2,415 negative and 85 positive. Accuracy 0.9828; precision 0.8000; recall 0.6588; ROC AUC 0.9708367; confusion matrix `[[2401, 14], [29, 56]]` with labels ordered negative then positive. This is an analysis reproduction, not an automated test run. Scores are for a random holdout from synthetic data and do not establish generalization to future operation or physical equipment. The model score is explicitly not calibrated and is not a remaining-useful-life estimate.\n\n## Technology and runtime evidence\n\n- `requirements.txt`: `streamlit>=1.40,<2.0`; `pandas>=2.2,<3.0`; `scikit-learn>=1.5,<2.0`; `matplotlib>=3.8,<4.0`.\n- Local project environment observed: Streamlit 1.68.0, pandas 2.3.3, scikit-learn 1.10.0, Matplotlib 3.11.2. These are observed installed versions, not lockfile pins.\n- README describes a Windows Python virtual environment and `python -m streamlit run app.py`, normally at `http://localhost:8501`.\n- No deployment, CI, container, or platform service configuration was found.\n\n## Security, roles, storage, integrations\n\nNo authentication, authorization, secret management, database, external API client, network endpoint, telemetry receiver, durable prediction storage, RAG/vector index, LLM integration, email sender, or work-order workflow appears in inspected files. The intended audience is a learner or reviewer; no user roles are implemented. Data are local and synthetic. The README advises verification with qualified staff and the exact machine manual before real actions.\n\n## Implemented versus planned\n\n**Implemented:** CSV-based training, cached Random Forest, one-observation score, adjustable demo threshold, model/dataset overview, feature-importance chart, confusion matrix, synthetic-data and interpretation caveats.\n\n**Not implemented (future roadmap):** continuous simulation or live sensor API; separate receiving application; streaming graph/history; multiple asset registry; temporal failure forecast or RUL; abnormal-event management; manuals/SOP ingestion; vector search/RAG; evidence-cited LLM prescriptive report; automatic mail; work order; human approval; production security and deployment.\n\n## Verification limits\n\nA local Streamlit process was started, but the connected browser tool could not reach `http://localhost:8501` (connection refused and later timeout); therefore no genuine screenshot is included and browser presentation was not visually verified. Source code, CSV, README, and dependency manifest were inspected. The repository has no automated test suite, and no tests are claimed as passed.\n\n## Official references\n\n1. UCI AI4I dataset record: https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset\n2. Streamlit caching API: https://docs.streamlit.io/develop/api-reference/caching-and-state\n3. pandas CSV reader: https://pandas.pydata.org/docs/reference/api/pandas.read_csv.html\n4. scikit-learn Random Forest: https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestClassifier.html\n5. scikit-learn train/test split: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.train_test_split.html\n6. Matplotlib plot types: https://matplotlib.org/stable/plot_types/\n'''
    (OUT / "Project_Analysis.md").write_text(text, encoding="utf-8")


write_analysis()
docx_path=OUT/"Project_Synopsis.docx"
pdf_path=OUT/"Project_Synopsis.pdf"
build_docx(docx_path)
build_pdf(pdf_path)
print(f"Created {docx_path}")
print(f"Created {pdf_path}")
print(f"Created {OUT/'Project_Analysis.md'}")
