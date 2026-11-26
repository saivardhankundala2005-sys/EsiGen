import os
import sys
import re
import json
import ssl
import time
import urllib.request
import urllib.error
import urllib.parse
from bs4 import BeautifulSoup
from pypdf import PdfReader
from dotenv import load_dotenv

load_dotenv()

# Setup paths
DATA_DIR = os.path.abspath("data/emerson_midstream")
RAW_HTML_DIR = os.path.join(DATA_DIR, "raw_html")
MARKDOWN_DIR = os.path.join(DATA_DIR, "markdown_pages")
PDFS_DIR = os.path.join(DATA_DIR, "downloaded_pdfs")
CHUNKS_JSONL = os.path.join(DATA_DIR, "chunks.jsonl")

# Knowledge base mirror
KB_BASE = os.path.abspath("emerson_products_knowledge_base/midstream_software_solutions")
KB_DETAILS = os.path.join(KB_BASE, "product_details")
KB_BROCHURES = os.path.join(KB_BASE, "brochures_and_datasheets")

for d in [DATA_DIR, RAW_HTML_DIR, MARKDOWN_DIR, PDFS_DIR, KB_DETAILS, KB_BROCHURES]:
    os.makedirs(d, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9"
}

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

# ---------------------------------------------------------------------------
# TARGET SOURCES SPECIFICATION
# ---------------------------------------------------------------------------
SOURCES_SPEC = [
    # 1. Operations Management & PipelineManager
    {
        "domain_tab": "operations-management",
        "product_suite": "Operations Management for Pipelines & Terminals",
        "sub_module": "Hub & Core Capabilities",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/operations-management",
        "known_pdfs": [
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/documents/product-data-sheets/d352555x012-product-data-sheet.pdf",
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/scada-mfg-energy/brochures-and-flyers/D352416X012.pdf"
        ]
    },
    {
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "RTTM",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/operations-management/pipelinemanager-software-for-rttm",
        "known_pdfs": [
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/documents/product-data-sheets/d352555x012-product-data-sheet.pdf"
        ]
    },
    {
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "Leak Detection",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/operations-management/pipelinemanager-software-for-analytical-leak-detection",
        "known_pdfs": [
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/documents/product-data-sheets/d352555x012-product-data-sheet.pdf"
        ]
    },
    {
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "Rupture Detection",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/operations-management/pipelinemanager-software-for-rupture-detection",
        "known_pdfs": [
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/documents/product-data-sheets/d352555x012-product-data-sheet.pdf"
        ]
    },
    {
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "Optimization",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/operations-management/pipelinemanager-software-for-optimization",
        "known_pdfs": [
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/documents/product-data-sheets/d352891x012-product-data-sheet.pdf"
        ]
    },
    {
        "domain_tab": "batch-tracking",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "Batch Tracking",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/operations-management/pipelinemanager-software-for-batch-tracking",
        "known_pdfs": [
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/documents/product-data-sheets/d352896x012-product-data-sheet.pdf"
        ]
    },
    {
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineStudio",
        "sub_module": "Hydraulic Simulation",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/operations-management/pipelinestudio-software",
        "known_pdfs": [
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/documents/product-data-sheets/d352895x012-product-data-sheet.pdf"
        ]
    },
    {
        "domain_tab": "operations-management",
        "product_suite": "DeltaV TerminalManager",
        "sub_module": "Terminals",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/oil-and-gas/terminal-management-system-terminal-manager",
        "known_pdfs": [
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/scada-mfg-energy/brochures-and-flyers/D352416X012.pdf"
        ]
    },
    {
        "domain_tab": "operations-management",
        "product_suite": "DeltaV TerminalManager",
        "sub_module": "Terminal Operations",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/operations-management/terminalmanager-software",
        "known_pdfs": [
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/scada-mfg-energy/brochures-and-flyers/D352416X012.pdf"
        ]
    },

    # 2. Schedule Management
    {
        "domain_tab": "schedule-management",
        "product_suite": "DeltaV SchedulingManager",
        "sub_module": "Hub & Overview",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/schedule-management",
        "known_pdfs": [
            "https://www.emerson.com/is/content/emerson/es/systems-and-software/documents/D352558X012.pdf",
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/documents/product-data-sheets/d352893x012-product-data-sheet.pdf"
        ]
    },
    {
        "domain_tab": "schedule-management",
        "product_suite": "DeltaV SchedulingManager",
        "sub_module": "Terminals",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/schedule-management/schedulingmanager-for-terminals",
        "known_pdfs": [
            "https://www.emerson.com/is/content/emerson/es/systems-and-software/documents/D352558X012.pdf"
        ]
    },
    {
        "domain_tab": "schedule-management",
        "product_suite": "DeltaV SchedulingManager",
        "sub_module": "Liquids Pipelines",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/schedule-management/schedulingmanager-for-liquids-pipelines",
        "known_pdfs": [
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/documents/product-data-sheets/d352893x012-product-data-sheet.pdf"
        ]
    },

    # 3. Order-to-Cash (O2C) Software
    {
        "domain_tab": "order-to-cash-software",
        "product_suite": "DeltaV O2CManager",
        "sub_module": "Hub & Overview",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/order-to-cash-software",
        "known_pdfs": [
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/documents/product-data-sheets/d352900x012-product-data-sheet.pdf",
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/documents/product-data-sheets/d352902x012-product-data-sheet.pdf",
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/documents/product-data-sheets/d352892x012-product-data-sheet.pdf",
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/deltav-scada-systems/product-data-sheets/documents/d352894x012-o2cmanager-software.pdf"
        ]
    },
    {
        "domain_tab": "order-to-cash-software",
        "product_suite": "DeltaV O2CManager",
        "sub_module": "Liquids Terminals",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/order-to-cash-software/o2cmanager-software-for-liquids-terminals",
        "known_pdfs": [
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/documents/product-data-sheets/d352900x012-product-data-sheet.pdf"
        ]
    },
    {
        "domain_tab": "order-to-cash-software",
        "product_suite": "DeltaV O2CManager",
        "sub_module": "Liquids Pipelines",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/order-to-cash-software/o2cmanager-software-for-liquids-pipelines",
        "known_pdfs": [
            "https://www.emerson.com/is/content/emerson/en/systems-and-software/documents/product-data-sheets/d352902x012-product-data-sheet.pdf"
        ]
    }
]

def fetch_url(url, retries=3, timeout=20):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, context=CTX, timeout=timeout) as resp:
                data = resp.read()
                content_type = resp.headers.get("Content-Type", "")
                return data, content_type
        except urllib.error.HTTPError as e:
            if attempt == retries - 1:
                print(f"  [HTTP {e.code}] Error fetching {url}")
                return None, None
            time.sleep(1)
        except Exception as e:
            if attempt == retries - 1:
                print(f"  [Error] {e} on {url}")
                return None, None
            time.sleep(1)
    return None, None

def extract_doc_id(text_or_url):
    m = re.search(r'(D\d{6}X\d{3})', text_or_url, re.IGNORECASE)
    if m:
        return m.group(1).upper()
    return "webpage"

def clean_html_to_markdown(html_bytes, url, title_hint=""):
    soup = BeautifulSoup(html_bytes, "html.parser")
    
    # Remove script, style, nav, footer, noscript
    for tag in soup(["script", "style", "nav", "footer", "noscript", "iframe", "svg"]):
        tag.decompose()
        
    title = title_hint
    h1 = soup.find("h1")
    if h1 and h1.text.strip():
        title = h1.text.strip()
    elif soup.title and soup.title.text.strip():
        title = soup.title.text.strip().split("|")[0].strip()

    sections = []
    
    # Extract main content areas
    main = soup.find("main") or soup.find("article") or soup.find("div", class_=re.compile(r"content|body|container", re.I)) or soup.body
    if not main:
        return title, soup.get_text(separator="\n", strip=True), []

    # Find all headings, paragraphs, lists
    markdown_lines = [f"# {title}", f"\nSource URL: {url}\n"]
    
    # Discover PDF links
    discovered_pdfs = set()
    for a in main.find_all("a", href=True):
        href = a["href"].strip()
        if href.lower().endswith(".pdf") or "/content/emerson/" in href or "documents/product-data-sheets" in href:
            full_pdf_url = urllib.parse.urljoin(url, href)
            discovered_pdfs.add(full_pdf_url)

    for elem in main.find_all(["h2", "h3", "h4", "p", "ul", "ol", "table"]):
        if elem.name in ["h2", "h3", "h4"]:
            level = "#" * int(elem.name[1])
            t = elem.get_text(strip=True)
            if t and len(t) > 2:
                markdown_lines.append(f"\n{level} {t}\n")
        elif elem.name == "p":
            text = elem.get_text(" ", strip=True)
            if text and len(text) > 15:
                markdown_lines.append(f"{text}\n")
        elif elem.name in ["ul", "ol"]:
            for li in elem.find_all("li"):
                li_text = li.get_text(" ", strip=True)
                if li_text:
                    markdown_lines.append(f"- {li_text}")
            markdown_lines.append("")
        elif elem.name == "table":
            rows = elem.find_all("tr")
            for r in rows:
                cols = [c.get_text(" ", strip=True) for c in r.find_all(["th", "td"])]
                if cols and any(cols):
                    markdown_lines.append("| " + " | ".join(cols) + " |")
            markdown_lines.append("")

    full_md = "\n".join(markdown_lines)
    # Deduplicate excessive newlines
    full_md = re.sub(r'\n{3,}', '\n\n', full_md).strip()
    return title, full_md, list(discovered_pdfs)

def extract_pdf_layout_text(pdf_path):
    pages_text = []
    try:
        reader = PdfReader(pdf_path)
        for idx, page in enumerate(reader.pages):
            try:
                t = page.extract_text(extraction_mode="layout")
            except Exception:
                t = page.extract_text()
            if t and len(t.strip()) > 30:
                pages_text.append((idx + 1, t.strip()))
    except Exception as e:
        print(f"    [PDF Parse Error] {e} on {pdf_path}")
    return pages_text

print("=" * 80)
print("EMERSON MIDSTREAM & ENERGY TRANSPORTATION INGESTION PIPELINE")
print("=" * 80)

# STEP 1: CRAWL & SCRAPE WEB PAGES + DISCOVER PDFS
all_scraped_pages = []
discovered_pdf_tasks = {} # url -> meta

for idx, spec in enumerate(SOURCES_SPEC, 1):
    url = spec["url"]
    print(f"\n[{idx}/{len(SOURCES_SPEC)}] Fetching Web Page: {spec['product_suite']} ({spec['sub_module']})")
    print(f"  URL: {url}")
    
    html_data, content_type = fetch_url(url)
    if not html_data:
        print("  -> Skipped (Failed to fetch)")
        continue
        
    slug = url.rstrip("/").split("/")[-1]
    raw_html_path = os.path.join(RAW_HTML_DIR, f"{slug}.html")
    with open(raw_html_path, "wb") as f:
        f.write(html_data)
        
    title, md_content, found_pdfs = clean_html_to_markdown(html_data, url, title_hint=f"{spec['product_suite']} - {spec['sub_module']}")
    
    md_filename = f"{slug}.md"
    md_path = os.path.join(MARKDOWN_DIR, md_filename)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_content)
        
    # Also save to knowledge base details
    kb_md_path = os.path.join(KB_DETAILS, md_filename)
    with open(kb_md_path, "w", encoding="utf-8") as f:
        f.write(md_content)
        
    all_scraped_pages.append({
        "spec": spec,
        "title": title,
        "url": url,
        "md_path": md_path,
        "md_content": md_content
    })
    print(f"  -> Extracted {len(md_content)} characters. Found {len(found_pdfs)} PDF links.")
    
    # Merge known PDFs & discovered PDFs
    all_pdfs_for_spec = list(spec.get("known_pdfs", [])) + found_pdfs
    for pdf_url in all_pdfs_for_spec:
        if pdf_url not in discovered_pdf_tasks:
            discovered_pdf_tasks[pdf_url] = {
                "domain_tab": spec["domain_tab"],
                "product_suite": spec["product_suite"],
                "sub_module": spec["sub_module"],
                "parent_url": url
            }

# STEP 2: DOWNLOAD ALL TARGET & DISCOVERED PDFS
print(f"\nDiscovered {len(discovered_pdf_tasks)} unique PDF documents to download & ingest.")
all_downloaded_pdfs = []

for idx, (pdf_url, meta) in enumerate(discovered_pdf_tasks.items(), 1):
    pdf_filename = pdf_url.split("/")[-1].split("?")[0]
    if not pdf_filename.lower().endswith(".pdf"):
        pdf_filename += ".pdf"
        
    local_pdf_path = os.path.join(PDFS_DIR, pdf_filename)
    kb_pdf_path = os.path.join(KB_BROCHURES, pdf_filename)
    
    print(f"[{idx}/{len(discovered_pdf_tasks)}] Downloading PDF: {pdf_filename}")
    if os.path.exists(local_pdf_path) and os.path.getsize(local_pdf_path) > 1000:
        print(f"  -> Already exists ({os.path.getsize(local_pdf_path)} bytes)")
    else:
        pdf_bytes, _ = fetch_url(pdf_url)
        if pdf_bytes and len(pdf_bytes) > 1000 and b"%PDF" in pdf_bytes[:20]:
            with open(local_pdf_path, "wb") as f:
                f.write(pdf_bytes)
            with open(kb_pdf_path, "wb") as f:
                f.write(pdf_bytes)
            print(f"  -> Saved {len(pdf_bytes)} bytes.")
        else:
            print(f"  -> [Warning] Failed to download or not valid PDF: {pdf_url}")
            continue
            
    all_downloaded_pdfs.append({
        "url": pdf_url,
        "filename": pdf_filename,
        "local_path": local_pdf_path,
        "meta": meta
    })

# STEP 3: SEMANTIC & SECTION-AWARE CHUNKING
print("\n" + "=" * 80)
print("PHASE 2: Parsing Layout & Generating Semantic Chunks (Schema-Compliant)")
print("=" * 80)

chunks = []
chunk_seq = 1

# A. Chunking Markdown Pages
for page in all_scraped_pages:
    spec = page["spec"]
    md = page["md_content"]
    title = page["title"]
    url = page["url"]
    
    # Split by section headers
    sections = re.split(r'\n(?=##?\s+)', md)
    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue
        header_m = re.match(r'##?\s+([^\n]+)', sec)
        heading = header_m.group(1).strip() if header_m else "Overview"
        
        # Sub-divide if section is large
        if len(sec) > 1400:
            paragraphs = sec.split("\n\n")
            curr_text = ""
            for p in paragraphs:
                if len(curr_text) + len(p) < 1100:
                    curr_text += "\n\n" + p
                else:
                    if curr_text.strip():
                        chunks.append({
                            "chunk_id": f"chunk_{chunk_seq:04d}",
                            "source_url": url,
                            "pdf_filename": None,
                            "doc_id": "webpage",
                            "domain_tab": spec["domain_tab"],
                            "product_suite": spec["product_suite"],
                            "sub_module": spec["sub_module"],
                            "section_heading": heading,
                            "text": f"Product: {spec['product_suite']}\nModule: {spec['sub_module']}\nSection: {heading}\nSource: {url}\n\n{curr_text.strip()}"
                        })
                        chunk_seq += 1
                    curr_text = p
            if curr_text.strip():
                chunks.append({
                    "chunk_id": f"chunk_{chunk_seq:04d}",
                    "source_url": url,
                    "pdf_filename": None,
                    "doc_id": "webpage",
                    "domain_tab": spec["domain_tab"],
                    "product_suite": spec["product_suite"],
                    "sub_module": spec["sub_module"],
                    "section_heading": heading,
                    "text": f"Product: {spec['product_suite']}\nModule: {spec['sub_module']}\nSection: {heading}\nSource: {url}\n\n{curr_text.strip()}"
                })
                chunk_seq += 1
        else:
            chunks.append({
                "chunk_id": f"chunk_{chunk_seq:04d}",
                "source_url": url,
                "pdf_filename": None,
                "doc_id": "webpage",
                "domain_tab": spec["domain_tab"],
                "product_suite": spec["product_suite"],
                "sub_module": spec["sub_module"],
                "section_heading": heading,
                "text": f"Product: {spec['product_suite']}\nModule: {spec['sub_module']}\nSection: {heading}\nSource: {url}\n\n{sec}"
            })
            chunk_seq += 1

print(f"Generated {len(chunks)} chunks from Web Pages.")

# B. Chunking Downloaded PDFs using Layout Extraction
pdf_chunk_count = 0
for pdf in all_downloaded_pdfs:
    local_path = pdf["local_path"]
    filename = pdf["filename"]
    meta = pdf["meta"]
    doc_id = extract_doc_id(filename)
    
    pages = extract_pdf_layout_text(local_path)
    for p_num, p_text in pages:
        # Clean multiple spaces while preserving layout lines
        lines = [line.strip() for line in p_text.split("\n") if line.strip()]
        if not lines:
            continue
            
        doc_title = lines[0] if len(lines[0]) < 80 else filename.replace(".pdf", "").replace("-", " ").title()
        
        # Split page into 700-1000 char blocks
        block_text = "\n".join(lines)
        if len(block_text) > 1200:
            parts = [block_text[i:i+950] for i in range(0, len(block_text), 800)]
            for part_idx, part in enumerate(parts, 1):
                chunks.append({
                    "chunk_id": f"chunk_{chunk_seq:04d}",
                    "source_url": pdf["url"],
                    "pdf_filename": filename,
                    "doc_id": doc_id,
                    "domain_tab": meta["domain_tab"],
                    "product_suite": meta["product_suite"],
                    "sub_module": meta["sub_module"],
                    "section_heading": f"Page {p_num} Section {part_idx}",
                    "text": f"Document: {doc_title} (Doc ID: {doc_id})\nProduct Suite: {meta['product_suite']}\nSub-Module: {meta['sub_module']}\nPage: {p_num}\n\n{part}"
                })
                chunk_seq += 1
                pdf_chunk_count += 1
        else:
            chunks.append({
                "chunk_id": f"chunk_{chunk_seq:04d}",
                "source_url": pdf["url"],
                "pdf_filename": filename,
                "doc_id": doc_id,
                "domain_tab": meta["domain_tab"],
                "product_suite": meta["product_suite"],
                "sub_module": meta["sub_module"],
                "section_heading": f"Page {p_num}",
                "text": f"Document: {doc_title} (Doc ID: {doc_id})\nProduct Suite: {meta['product_suite']}\nSub-Module: {meta['sub_module']}\nPage: {p_num}\n\n{block_text}"
            })
            chunk_seq += 1
            pdf_chunk_count += 1

print(f"Generated {pdf_chunk_count} chunks from Downloaded PDFs.")
print(f"Total Combined Pipeline Chunks: {len(chunks)}")

# Write to chunks.jsonl
with open(CHUNKS_JSONL, "w", encoding="utf-8") as f:
    for c in chunks:
        f.write(json.dumps(c, ensure_ascii=False) + "\n")

print(f"\nSaved all {len(chunks)} chunks to {CHUNKS_JSONL}")

# STEP 4: PRINT SUMMARY REPORT PER DOMAIN TAB
print("\n" + "=" * 80)
print("STAGE 1 & 2 PIPELINE SUMMARY BY DOMAIN TAB")
print("=" * 80)

domain_stats = {}
for c in chunks:
    d = c["domain_tab"]
    domain_stats.setdefault(d, {"chunks": 0, "suites": set(), "sub_modules": set(), "docs": set()})
    domain_stats[d]["chunks"] += 1
    domain_stats[d]["suites"].add(c["product_suite"])
    domain_stats[d]["sub_modules"].add(c["sub_module"])
    domain_stats[d]["docs"].add(c["doc_id"])

print(f"{'DOMAIN TAB':<28} | {'CHUNKS':<8} | {'SUITES':<25} | {'DOCUMENTS'}")
print("-" * 80)
for d, s in domain_stats.items():
    suites_str = ", ".join(list(s["suites"])[:2])
    print(f"{d:<28} | {s['chunks']:<8} | {suites_str:<25} | {len(s['docs'])} docs")

print("\nIngestion and extraction phase complete! Ready for vector embedding generation.")

