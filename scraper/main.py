"""
FreshersBridge Master Multi-Source Job Scraper & Ingestion Orchestrator
Aggregates jobs across multiple portals, normalizes data, deduplicates,
outputs standardized CSV, and optionally posts directly to FreshersBridge API.
"""
import os
import sys
import re
import json
import logging
import datetime
import time
import pandas as pd
import requests
from dotenv import load_dotenv

# Add scraper dir to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from normalizer import normalize_job_dict
from deduplicator import deduplicate_jobs
from ai_normalizer import process_batch_with_ai, GEMINI_API_KEY
from scrapers.jobspy_wrapper import fetch_jobspy_jobs
from scrapers.unstop import fetch_unstop_jobs
from scrapers.internshala import fetch_internshala_jobs
from scrapers.naukri import fetch_naukri_jobs
from scrapers.foundit import fetch_foundit_jobs
from scrapers.hirist import fetch_hirist_jobs
from scrapers.wellfound import fetch_wellfound_jobs
from scrapers.shine import fetch_shine_jobs
from scrapers.additional_sources import fetch_cutshort_jobs, fetch_hiring_cafe_jobs

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger("FreshersBridgeMasterScraper")

load_dotenv()
# Also search project root for .env.local and .env
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(root_dir, ".env.local"))
load_dotenv(os.path.join(root_dir, ".env"))

# Master Entry-Level Job Roles Taxonomy (Strictly 0-1 / 0-2 yrs & Trainee/Intern Roles)
ENTRY_LEVEL_ROLES_TAXONOMY = {
    'data-analytics': [
        "Data Analyst", "Junior Data Analyst", "Business Intelligence Analyst", "Business Analyst",
        "Data Visualization Analyst", "Tableau Developer", "Power BI Developer", "Reporting Analyst",
        "MIS Analyst", "Data Quality Analyst", "Junior Data Scientist", "Data Scientist Trainee",
        "Data Science Intern", "Machine Learning Engineer", "Junior Machine Learning Engineer",
        "Machine Learning Intern", "AI Engineer", "Junior AI Engineer", "AI Prompt Engineer",
        "AI/ML Analyst", "Analytics Associate", "Data Analytics Associate", "Research Data Analyst"
    ],
    'database-administration': [
        "Junior Database Administrator", "Database Administrator Trainee", "Database Operations Assistant",
        "Database Support Associate", "Database Analyst", "SQL Developer", "Junior SQL Developer",
        "SQL Support Analyst", "Database Developer", "Junior Database Developer", "Database Engineer",
        "MySQL Developer", "PostgreSQL Developer", "Oracle Database Administrator", "Database Support Engineer",
        "Database Operations Analyst"
    ],
    'devops-cloud': [
        "Cloud Support Associate", "Cloud Support Engineer", "Cloud Operations Technician",
        "Cloud Operations Associate", "Junior DevOps Engineer", "DevOps Engineer Trainee",
        "DevOps Intern", "Cloud Engineer", "Junior Cloud Engineer", "Cloud Engineer Trainee",
        "Cloud Administrator", "Junior Cloud Administrator", "Cloud Operations Engineer",
        "Cloud Support Analyst", "Junior Systems Administrator", "Linux System Administrator",
        "Infrastructure Support Engineer", "Junior Site Reliability Engineer", "Platform Support Engineer",
        "Cloud Security Analyst"
    ],
    'qa-testing': [
        "QA Manual Tester", "Manual Test Engineer", "Junior Test Engineer", "QA Engineer",
        "QA Engineer Trainee", "Software Tester", "Quality Analyst", "QA Analyst", "Test Analyst",
        "Automation QA Engineer", "Automation Test Engineer", "Junior Automation Test Engineer",
        "Selenium Tester", "Selenium Automation Tester", "Playwright Tester", "Playwright Automation Tester",
        "QA Automation Intern", "Software Testing Intern", "Mobile App Tester", "Mobile Application Tester",
        "Game Tester", "API Tester", "API Testing Engineer", "Performance Testing Engineer",
        "Test Automation Engineer"
    ],
    'software-development': [
        "Junior Software Engineer", "Software Engineer Trainee", "Software Developer",
        "Junior Software Developer", "Software Development Intern", "Associate Software Engineer",
        "Graduate Software Engineer Trainee", "Application Developer", "Junior Application Developer",
        "Backend Developer", "Junior Backend Developer", "Node.js Developer", "Junior Node.js Developer",
        "Python Developer", "Junior Python Developer", "Java Developer", "Junior Java Developer",
        "C++ Developer", "Junior C++ Developer", "C# Developer", "Junior C# Developer",
        ".NET Developer", "Junior .NET Developer", "ASP.NET Developer", "Junior ASP.NET Developer",
        "API Developer", "Junior API Developer", "Mobile App Developer", "Android Developer",
        "Junior Android Developer", "iOS Developer", "Junior iOS Developer", "Flutter Developer",
        "Junior Flutter Developer", "React Native Developer", "Junior React Native Developer",
        "Game Developer", "Junior Game Developer"
    ],
    'web-development': [
        "Frontend Developer", "Junior Frontend Developer", "Frontend Developer Trainee",
        "Web Developer", "Junior Web Developer", "Web Development Intern",
        "Full Stack Developer", "Junior Full Stack Developer", "Full Stack Developer Trainee",
        "MERN Stack Developer", "Junior MERN Stack Developer", "MEAN Stack Developer",
        "Junior MEAN Stack Developer", "React Developer", "Junior React Developer",
        "Angular Developer", "Junior Angular Developer", "Vue.js Developer", "Junior Vue.js Developer",
        "JavaScript Developer", "Junior JavaScript Developer", "HTML/CSS Developer",
        "PHP Developer", "Junior PHP Developer", "Laravel Developer", "Junior Laravel Developer",
        "WordPress Developer", "Junior WordPress Developer", "UI Developer", "Junior UI Developer",
        "Web Application Developer", "Junior Web Application Developer"
    ]
}

# High-yield search terms for portal scraping
SEARCH_TERMS = [
    "Junior Software Engineer",
    "Software Engineer Trainee",
    "Junior Frontend Developer",
    "Junior Full Stack Developer",
    "Junior Backend Developer",
    "Junior Python Developer",
    "Junior Java Developer",
    "Junior Data Analyst",
    "Junior Machine Learning Engineer",
    "Junior DevOps Engineer",
    "Cloud Support Associate",
    "Automation Test Engineer",
    "Junior Test Engineer",
    "Junior SQL Developer",
    "React Developer Fresher",
    "Software Development Intern"
]

# Targeted Indian Locations
LOCATIONS = [
    "Bangalore, India",
    "Hyderabad, India",
    "Pune, India",
    "Mumbai, India",
    "Gurugram, India",
    "Noida, India",
    "Chennai, India",
    "Remote"
]

# Permanent employer opt-out blocklist (companies that requested exclusion from auto-aggregation)
OPT_OUT_COMPANIES = (
    "advance agility",
    "advance agility india",
    "advance agility private limited",
    "advance agility ltd",
)

OPT_OUT_DOMAINS = (
    "advanceagility.com",
)


def is_opted_out_employer(job: dict) -> bool:
    """Returns True if the job belongs to an employer that requested permanent exclusion."""
    company = str(job.get('company') or '').strip().lower()
    title = str(job.get('title') or '').strip().lower()
    apply_url = str(job.get('apply_url') or job.get('job_url') or '').strip().lower()
    source_url = str(job.get('source_url') or '').strip().lower()

    if any(name in company or name in title for name in OPT_OUT_COMPANIES):
        return True
    if any(domain in apply_url or domain in source_url for domain in OPT_OUT_DOMAINS):
        return True
    return False


def is_fresher_job(job: dict) -> bool:
    """
    Bulletproof multi-stage gatekeeper for FreshersBridge.
    Strictly accepts ONLY:
    - 0-1 years of experience
    - 0-2 years maximum (entry level)
    - 2024, 2025, 2026 Batch Graduates
    - Internships, Apprenticeships, Trainees (GET/MT in Tech)
    
    Strictly rejects:
    - Non-tech / Civil / Electrical Substation / Mechanical / Factory / Sales roles
    - Any mention of 2+ / 3+ / 4+ / 5+ / 2-4 / 3-5 / 4-6 / 5-8 years of experience
    - Senior / Lead / Principal / Staff / Architect / Manager / Director / AVP / Consultant
    - Level II / 2 / SDE-2 / SDE II / SDET II / SDET-2 / L2 / Intermediate / II / III / IV
    """
    if is_opted_out_employer(job):
        return False

    raw_title = str(job.get('title') or '').strip()
    raw_desc = str(job.get('description') or '').strip()
    raw_elig = str(job.get('eligibility') or '').strip()
    raw_exp = str(job.get('experience') or job.get('years_of_experience') or job.get('exp') or job.get('min_exp') or job.get('experience_level') or '').strip()
    
    title_lower = raw_title.lower()
    full_text = f"{raw_title}\n{raw_elig}\n{raw_exp}\n{raw_desc}"
    
    # 1. STRICT TITLE REJECTIONS (Immediate Disqualification)
    senior_title_patterns = [
        r'\b(senior|sr\.?|principal|staff|lead|leader|architect|manager|director|vp|vice president|avp|head of|head|founding)\b',
        r'\b(consultant|specialist|expert|strategist)\b',
        # SDE, SDET, QA, Engineer, Developer Level 2, 3, 4, II, III, IV
        r'\b(sde|sdet|qa|swe|engineer|developer|tester|mts|member technical staff)[- ]*(?:2|3|4|5|ii|iii|iv|v)\b',
        # Standalone Roman Numerals in titles like "SDET II", "Software Engineer III", "QA II"
        r'\b(ii|iii|iv|v)\b',
        r'\b(level[- ]?[2345]|l[2345]|ic[2345]|e[2345]|grade[- ]?[2345])\b',
        r'\b(intermediate|mid[- ]?level|experienced|sse)\b',
        r'\b(marketer|marketing|publisher|recruiter|talent acquisition|scrum master|people manager|business development|bde|bda)\b'
    ]
    for p in senior_title_patterns:
        if re.search(p, title_lower, re.I):
            return False

    # 2. STRICT NON-TECH / HEAVY INDUSTRIAL / SALES / CIVIL / ELECTRICAL SUBSTATION REJECTIONS
    non_tech_patterns = [
        r'\b(substation|switchgear|busbar\s+protection|transformer\s+(?:differential|protection|main)|siprotec|reyrolle|omicron\s+test|iec\s*61850)\b',
        r'\b(hvac|piping\s+design|civil\s+site|construction\s+site|structural\s+drafting|autocad\s+civil|mechanical\s+maintenance|cnc\s+machine|factory\s+loading|foundry|boiler)\b',
        r'\b(sales[- ]acquisition|purchase\s+order\s+amendment|claim\s+management|vendor\s+sourcing|procurement\s+executive|programmatic\s+sales)\b',
        r'\b(nurse|bpo|telesales|telecaller|tele-sales|data\s+entry\s+operator|back\s+office\s+executive|medical\s+billing)\b'
    ]
    for p in non_tech_patterns:
        if re.search(p, full_text, re.I):
            return False

    # 3. STRICT EXPERIENCE REJECTIONS (Unicode dashes, plus signs, word variations)
    high_exp_regexes = [
        # "X or more years", "X+ years", "X plus years", "X yrs" for X >= 3 (e.g. "7 or more years")
        r'\b(?:[3-9]|1[0-9])\s*(?:or more|\+)?\s*(?:years?|yrs?|yr)\b',
        # Spelled out: "three or more years", "five years of experience", "seven years"
        r'\b(three|four|five|six|seven|eight|nine|ten|twelve|fifteen)\s*(?:or more|\+)?\s*(?:years?|yrs?|yr)\b',
        # Explicit ranges like 2-4, 3-5, 4-6, 5-8, 6-9, 7-10, 8-12 years
        r'\b(?:[2-9]|1[0-9])\s*(?:[\-\–\—\~/]|\bto\b)\s*(?:[3-9]|1[0-9])\s*(?:years?|yrs?|yr)\b',
        # "2 years minimum", "2 yrs min", "3 years required", "minimum 3 years"
        r'\b(?:[2-9]|1[0-9])\s*(?:years?|yrs?|yr)\s*(?:minimum|min|mandatory|required|desired|needed)',
        r'\b(?:minimum|min|at least|require[s]?|mandat(?:e|ory)|with|having)\s*(?:of\s+)?([2-9]|1[0-9])\s*(?:years?|yrs?|yr)\b',
        # "X years of experience / development / hands-on" (where X >= 2)
        r'\b([2-9]|1[0-9])\s*(?:or more\s+)?(?:years?|yrs?|yr)\s+(?:of\s+)?(?:hands-on\s+|relevant\s+|professional\s+|work\s+|industry\s+|software\s+|coding\s+|development\s+|technical\s+|application\s+)?(?:experience|exp|development|coding)\b',
        r'\bexperience\s*(?:required|needed|must have|of)?\s*[:\-]?\s*([2-9]|1[0-9])\s*(?:[\+\-\–\—\~/]|\bto\b)\s*[0-9]*\s*(?:years?|yrs?)\b',
        r'\b([2-9]|1[0-9])\s*(?:years?|yrs?)\s+post[- ](?:qualification|graduation)\s+experience\b'
    ]
    
    for regex in high_exp_regexes:
        match = re.search(regex, full_text, re.I)
        if match:
            matched_str = match.group(0).lower()
            # Safety check: do not trigger on '0-2 years' or '0 - 1 years' or '0 to 2 years' or '1-2 years'
            if re.search(r'\b0\s*[\-\–\—to]\s*[12]\s*(?:years?|yrs?)', matched_str) or re.search(r'\b1\s*[\-\–\—to]\s*2\s*(?:years?|yrs?)', matched_str):
                continue
            return False

    # 4. Explicit non-fresher statements
    if re.search(r'\b(freshers?\s+need\s+not\s+apply|not\s+(?:suitable\s+)?for\s+freshers?|no\s+freshers?)\b', full_text, re.I):
        return False

    return True

def get_current_ist_slot():
    """Calculates IST time and returns (slot_id, slot_name, is_within_window)."""
    utc_now = datetime.datetime.now(datetime.timezone.utc)
    ist_now = utc_now + datetime.timedelta(hours=5, minutes=30)
    hour = ist_now.hour
    minute = ist_now.minute
    total_minutes = hour * 60 + minute
    date_str = ist_now.strftime("%Y-%m-%d")

    # Morning window: 07:30 AM to 11:00 AM IST (450 to 660 mins)
    if 450 <= total_minutes <= 660:
        return f"{date_str}_morning", "Morning Slot (08:05 AM IST)", True, ist_now
    # Afternoon window: 12:30 PM to 04:00 PM IST (750 to 960 mins)
    elif 750 <= total_minutes <= 960:
        return f"{date_str}_afternoon", "Afternoon Slot (01:05 PM IST)", True, ist_now
    # Evening window: 06:30 PM to 10:30 PM IST (1110 to 1350 mins)
    elif 1110 <= total_minutes <= 1350:
        return f"{date_str}_evening", "Evening Slot (07:05 PM IST)", True, ist_now
    else:
        return f"{date_str}_offhours", "Off-Hours Window", False, ist_now

def slugify_text(text: str) -> str:
    s = re.sub(r'[^\w\s-]', '', str(text or '').lower().strip())
    s = re.sub(r'[\s_-]+', '-', s)
    return s.strip('-')[:120] or 'job-opening'


def publish_jobs_directly_to_supabase(clean_jobs: list, supabase_url: str, supabase_key: str) -> tuple[int, bool]:
    """
    Publishes verified jobs straight to Supabase REST API, bypassing hosting limits,
    Cloudflare Bot Fight Mode, and serverless CPU/timeout walls.
    Returns (inserted_count, all_batches_succeeded).
    """
    base = supabase_url.rstrip('/') + '/rest/v1'
    headers = {
        'apikey': supabase_key,
        'Authorization': f'Bearer {supabase_key}',
        'Content-Type': 'application/json',
        'Prefer': 'return=representation',
    }

    # 1. Fetch category map
    cat_map = {}
    default_cat_id = None
    cat_resp = requests.get(f'{base}/categories?select=id,slug', headers=headers, timeout=20)
    if cat_resp.status_code != 200:
        logger.error(f"Supabase categories lookup failed ({cat_resp.status_code}): {cat_resp.text[:300]}")
        return 0, False
    cats = cat_resp.json() or []
    for c in cats:
        slug_val = str(c.get('slug') or '').lower()
        if slug_val:
            cat_map[slug_val] = c.get('id')
    if cats:
        default_cat_id = cats[0].get('id')

    # 2. Fetch ALL existing jobs for reliable deduplication (paginated past 1,000 rows)
    existing_slugs = set()
    existing_company_titles = set()
    existing_urls = set()
    offset = 0
    page_size = 1000
    while True:
        ex_resp = requests.get(
            f'{base}/jobs?select=slug,title,company,apply_url&order=id&limit={page_size}&offset={offset}',
            headers=headers,
            timeout=30,
        )
        if ex_resp.status_code != 200:
            logger.error(f"Supabase existing jobs lookup failed ({ex_resp.status_code}): {ex_resp.text[:300]}")
            return 0, False
        rows = ex_resp.json() or []
        if not rows:
            break
        for j in rows:
            if j.get('slug'):
                existing_slugs.add(str(j['slug']).lower())
            if j.get('company') and j.get('title'):
                comp_clean = re.sub(r'[^a-z0-9]', '', str(j['company']).lower())
                title_clean = re.sub(r'[^a-z0-9]', '', str(j['title']).lower())
                existing_company_titles.add(f'{comp_clean}:{title_clean}')
            if j.get('apply_url'):
                existing_urls.add(str(j['apply_url']).strip().lower())
        if len(rows) < page_size:
            break
        offset += page_size

    # 3. Normalize, deduplicate, and build DB payloads matching bulkUploadJobsAction
    payloads = []
    used_slugs = set(existing_slugs)
    for item in clean_jobs:
        title = str(item.get('title') or '').strip()
        company = str(item.get('company') or '').strip()
        location = str(item.get('location') or '').strip()
        apply_url = str(item.get('apply_url') or item.get('url') or '').strip()
        if not title or not company or not apply_url:
            continue

        comp_clean = re.sub(r'[^a-z0-9]', '', company.lower())
        title_clean = re.sub(r'[^a-z0-9]', '', title.lower())
        comp_title_key = f'{comp_clean}:{title_clean}'
        url_clean = apply_url.lower()
        if comp_title_key in existing_company_titles or url_clean in existing_urls:
            continue
        existing_company_titles.add(comp_title_key)
        existing_urls.add(url_clean)

        base_slug = slugify_text(f'{title}-{company}')
        slug = base_slug
        counter = 1
        while slug in used_slugs:
            slug = f'{base_slug}-{counter}'
            counter += 1
        used_slugs.add(slug)
        item['slug'] = slug

        cat_slug = str(item.get('category_slug') or '').strip().lower()
        cat_id = cat_map.get(cat_slug, default_cat_id)

        raw_skills = item.get('skills')
        if isinstance(raw_skills, str):
            skills_arr = [s.strip() for s in raw_skills.split(',') if s.strip()]
        elif isinstance(raw_skills, list):
            skills_arr = [str(s).strip() for s in raw_skills if str(s).strip()]
        else:
            skills_arr = ['Engineering', 'Fresher']

        raw_job_type = str(item.get('job_type') or '').lower()
        source_url = str(item.get('source_url') or apply_url).strip()
        is_intern = (
            raw_job_type == 'internship'
            or 'intern' in raw_job_type
            or 'intern' in title.lower()
            or 'apprentice' in title.lower()
            or 'trainee' in title.lower()
            or '/internship/' in apply_url.lower()
            or '/internship/' in source_url.lower()
        )
        final_title = title if (not is_intern or 'intern' in title.lower()) else f'{title} (Internship)'
        final_elig = str(item.get('eligibility') or '').strip() or 'Any Graduate (2024, 2025, 2026 Batch)'
        if is_intern and 'intern' not in final_elig.lower():
            final_elig = f'{final_elig} (Internship)'

        payloads.append({
            'title': final_title,
            'slug': slug,
            'company': company,
            'location': location or 'India / Remote',
            'category_id': cat_id,
            'salary': str(item.get('salary') or '').strip() or 'Best in Industry',
            'eligibility': final_elig,
            'skills': skills_arr or ['Engineering', 'Fresher'],
            'description': str(item.get('description') or '').strip(),
            'apply_url': apply_url,
            'source_name': str(item.get('source_name') or '').strip() or 'Campus Drive',
            'source_url': source_url or apply_url,
            'featured_job': str(item.get('featured_job') or '').lower() == 'true',
            'views_count': 0,
        })

    if not payloads:
        logger.info("ℹ️ All verified jobs already exist in Supabase (0 new duplicates added).")
        return 0, True

    # 4. Insert in batches of 25 with single-row fallback so one bad row never drops the batch
    inserted = 0
    all_ok = True
    chunk_size = 25
    for idx in range(0, len(payloads), chunk_size):
        chunk = payloads[idx:idx + chunk_size]
        batch_num = (idx // chunk_size) + 1
        total_batches = (len(payloads) + chunk_size - 1) // chunk_size
        r = requests.post(f'{base}/jobs', headers=headers, json=chunk, timeout=30)
        if r.status_code in (200, 201):
            rows = r.json() or []
            inserted += len(rows)
            logger.info(f"  ✓ [Supabase Batch {batch_num}/{total_batches}] Inserted {len(rows)} jobs.")
        else:
            logger.warning(f"  ⚠️ [Supabase Batch {batch_num}/{total_batches}] Chunk failed ({r.status_code}): {r.text[:250]} — retrying row-by-row...")
            for single in chunk:
                sr = requests.post(f'{base}/jobs', headers=headers, json=[single], timeout=20)
                if sr.status_code in (200, 201):
                    inserted += len(sr.json() or [1])
                else:
                    all_ok = False
                    logger.error(f"    ✗ Row failed ({single['company']} - {single['title']}): {sr.status_code} {sr.text[:200]}")

    return inserted, (all_ok or inserted > 0)


def run_pipeline(use_ai: bool = False, force: bool = False):
    logger.info("Starting FreshersBridge Multi-Source Job Scraper Pipeline...")

    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    state_file = os.path.join(project_root, "data", "last_scraper_run.json")

    slot_id, slot_name, is_within_window, ist_now = get_current_ist_slot()
    ist_display = ist_now.strftime("%Y-%m-%d %I:%M:%S %p IST")

    if not force:
        # Guard 1: Block any unintended midnight / off-hours execution
        if not is_within_window:
            logger.info(f"⛔ OFF-HOURS SHIELD: Current time {ist_display} is outside the 3 student drop windows (08:05 AM, 01:05 PM, 07:05 PM IST).")
            logger.info("   Skipping unneeded run to prevent unnecessary API queries and midnight broadcasts.")
            logger.info("   (Pass --force or trigger workflow_dispatch with force=true to override).")
            return

        # Guard 2: Strict 1-run-per-slot limit (Prevents running more than 3x per day)
        if os.path.exists(state_file):
            try:
                with open(state_file, "r", encoding="utf-8") as f:
                    state_data = json.load(f)

                last_slot = state_data.get("last_slot")
                if last_slot == slot_id:
                    logger.info(f"⏸️ SLOT ALREADY COMPLETED: {slot_name} for today has already been scraped and published ({last_slot}).")
                    logger.info("   Skipping execution to strictly enforce the 3x daily limit.")
                    return

                last_run = state_data.get("last_completed_at")
                if last_run:
                    last_dt = datetime.datetime.fromisoformat(last_run.replace("Z", "+00:00"))
                    now_dt = datetime.datetime.now(datetime.timezone.utc)
                    diff_mins = (now_dt - last_dt).total_seconds() / 60.0
                    if diff_mins < 90:
                        logger.info(f"⏸️ COOLDOWN ACTIVE: Scraper completed {diff_mins:.1f} minutes ago ({last_run}).")
                        logger.info("   Skipping duplicate run to prevent duplicate WhatsApp/Telegram broadcasts & DB writes.")
                        return
            except Exception as err:
                logger.warning(f"Cooldown / slot check error: {err}")

    logger.info(f"🚀 Execution Authorized for {slot_name} [{ist_display}].")

    if use_ai:
        if GEMINI_API_KEY:
            logger.info("🤖 Google Gemini 1.5 Flash AI Engine ENABLED for intelligent verification & extraction.")
        else:
            logger.warning("⚠️ --ai flag set, but GEMINI_API_KEY not found in environment. Falling back to rule-based normalizer.")
            use_ai = False

    all_raw_jobs = []

    # 1. Fetch JobSpy (LinkedIn, Indeed India, Glassdoor, Google Jobs)
    try:
        jobspy_jobs = fetch_jobspy_jobs(SEARCH_TERMS[:4], LOCATIONS[:4], results_wanted=15)
        logger.info(f"Collected {len(jobspy_jobs)} jobs from JobSpy providers (LinkedIn, Indeed).")
        all_raw_jobs.extend(jobspy_jobs)
    except Exception as e:
        logger.error(f"JobSpy execution failed: {e}")

    # 2. Fetch Unstop (India's Top Campus & Fresher Drive Portal)
    try:
        unstop_jobs = fetch_unstop_jobs(SEARCH_TERMS[:4], results_wanted=15)
        logger.info(f"Collected {len(unstop_jobs)} jobs from Unstop.")
        all_raw_jobs.extend(unstop_jobs)
    except Exception as e:
        logger.error(f"Unstop execution failed: {e}")

    # 3. Fetch Internshala (Top Verified Tech Internships & Fresher Jobs)
    try:
        internshala_jobs = fetch_internshala_jobs(max_items_per_category=15)
        logger.info(f"Collected {len(internshala_jobs)} jobs from Internshala.")
        all_raw_jobs.extend(internshala_jobs)
    except Exception as e:
        logger.error(f"Internshala execution failed: {e}")

    # 4. Fetch Shine
    try:
        shine_jobs = fetch_shine_jobs(SEARCH_TERMS[:3], LOCATIONS[:3], results_wanted=12)
        logger.info(f"Collected {len(shine_jobs)} jobs from Shine.")
        all_raw_jobs.extend(shine_jobs)
    except Exception as e:
        logger.error(f"Shine execution failed: {e}")

    # 4. Fetch additional providers (Foundit, Naukri, Cutshort, Hirist, Wellfound)
    for fetch_fn, name in [
        (lambda: fetch_naukri_jobs(SEARCH_TERMS[:2], LOCATIONS[:2], 5), "Naukri"),
        (lambda: fetch_foundit_jobs(SEARCH_TERMS[:2], LOCATIONS[:2], 5), "Foundit"),
        (lambda: fetch_cutshort_jobs(SEARCH_TERMS[:2], 5), "Cutshort"),
        (lambda: fetch_hirist_jobs(SEARCH_TERMS[:2], LOCATIONS[:2], 5), "Hirist"),
        (lambda: fetch_wellfound_jobs(SEARCH_TERMS[:2], LOCATIONS[:2], 5), "Wellfound"),
    ]:
        try:
            extra_jobs = fetch_fn()
            if extra_jobs:
                logger.info(f"Collected {len(extra_jobs)} jobs from {name}.")
                all_raw_jobs.extend(extra_jobs)
        except Exception as e:
            logger.debug(f"{name} scraper skipped/failed: {e}")

    logger.info(f"Total raw jobs collected across all sources: {len(all_raw_jobs)}")

    # Deduplicate raw jobs first
    unique_raw_jobs = deduplicate_jobs(all_raw_jobs)
    logger.info(f"Unique raw jobs to evaluate: {len(unique_raw_jobs)}")

    final_jobs = []

    if use_ai and GEMINI_API_KEY:
        logger.info("🤖 Processing listings with Gemini Flash AI in fast batches...")
        
        # Pre-filter obvious non-freshers to minimize API calls
        candidate_jobs = [job for job in unique_raw_jobs if job.get('title') and is_fresher_job(job)]
        logger.info(f"Candidate jobs after fast pre-filter: {len(candidate_jobs)} (from {len(unique_raw_jobs)} raw)")

        batch_size = 6
        accepted_count = 0
        rejected_count = 0
        quota_exceeded = False

        for i in range(0, len(candidate_jobs), batch_size):
            batch = candidate_jobs[i:i + batch_size]
            batch_num = (i // batch_size) + 1
            total_batches = (len(candidate_jobs) + batch_size - 1) // batch_size
            logger.info(f"[Batch {batch_num}/{total_batches}] AI analyzing {len(batch)} jobs...")

            batch_results, is_exhausted = process_batch_with_ai(batch, GEMINI_API_KEY)

            if is_exhausted:
                logger.warning("⚠️ Gemini Free-Tier Daily Quota reached. Seamlessly normalizing remaining jobs with rule engine...")
                quota_exceeded = True
                # Normalize this batch and all remaining candidate jobs with rule engine
                remaining_candidates = candidate_jobs[i:]
                for rem_job in remaining_candidates:
                    if is_fresher_job(rem_job):
                        norm_job = normalize_job_dict(rem_job, query_loc=rem_job.get('query_location', ''))
                        final_jobs.append(norm_job)
                        accepted_count += 1
                break

            for is_valid, normalized_job, msg in batch_results:
                if is_valid and normalized_job and is_fresher_job(normalized_job):
                    final_jobs.append(normalized_job)
                    accepted_count += 1
                    logger.info(f"  ✓ ACCEPTED: {normalized_job['title']} [{normalized_job['category_slug']}] ({normalized_job['job_type']})")
                else:
                    rejected_count += 1
                    logger.info(f"  ✗ REJECTED: {msg}")

            # Small pause between batches to prevent rate spikes
            if i + batch_size < len(candidate_jobs):
                time.sleep(1.5)

        logger.info(f"AI Ingestion Summary: {accepted_count} Verified Freshers Accepted, {rejected_count} Discarded.")
    else:
        # Fallback to rule-based normalization
        fresher_jobs = [job for job in unique_raw_jobs if job.get('title') and is_fresher_job(job)]
        logger.info(f"Jobs retained after heuristic fresher filtering: {len(fresher_jobs)}")

        final_jobs = [
            normalize_job_dict(job, query_loc=job.get('query_location', ''))
            for job in fresher_jobs
            if is_fresher_job(job)
        ]

    # Final Strict Quality Gatekeeper Pass (must be fresher-eligible AND have a real unique JD)
    def has_quality_jd(job: dict) -> bool:
        desc = str(job.get('description') or '').strip()
        if len(desc) < 250:
            return False
        lower_desc = desc.lower()
        banned_templates = [
            "work alongside engineering and product teams to build, test, and maintain high-quality software applications",
            "assist in collecting, cleaning, and preprocessing structured and",
            "contribute to active software engineering tasks, feature implementation",
        ]
        return not any(t in lower_desc for t in banned_templates)

    clean_final_jobs = [job for job in final_jobs if is_fresher_job(job) and has_quality_jd(job)]
    skipped_thin = len([j for j in final_jobs if is_fresher_job(j)]) - len(clean_final_jobs)
    if skipped_thin > 0:
        logger.info(f"Skipped {skipped_thin} jobs with missing/short/templated descriptions.")
    logger.info(f"Total verified jobs ready for export: {len(clean_final_jobs)}")

    if not clean_final_jobs:
        logger.warning("No jobs were verified in this run. Exiting.")
        return

    # Export to clean CSV with today's date in filename (e.g. 2026-08-29_freshersbridge_jobs.csv)
    output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
    os.makedirs(output_dir, exist_ok=True)
    
    today_str = datetime.datetime.now().strftime("%Y-%m-%d")
    timestamp_str = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M")
    dated_filename = f"{today_str}_freshersbridge_jobs.csv"
    dated_filepath = os.path.join(output_dir, dated_filename)

    df = pd.DataFrame(clean_final_jobs)
    
    # Enforce standard column ordering (including job_type for internships/full-time separation)
    columns_order = [
        'title', 'company', 'location', 'eligibility', 'skills', 
        'description', 'apply_url', 'salary', 'category_slug', 
        'job_type', 'source_name', 'source_url', 'featured_job', 'application_deadline'
    ]
    
    for col in columns_order:
        if col not in df.columns:
            df[col] = ''
            
    df = df[columns_order]
    try:
        df.to_csv(dated_filepath, index=False, encoding='utf-8-sig')
        logger.info(f"Successfully generated clean CSV artifact: {dated_filepath}")
    except PermissionError:
        alt_filename = f"{timestamp_str}_freshersbridge_jobs.csv"
        alt_filepath = os.path.join(output_dir, alt_filename)
        df.to_csv(alt_filepath, index=False, encoding='utf-8-sig')
        logger.warning(f"⚠️ '{dated_filename}' was open/locked by Excel. Saved clean CSV to: {alt_filepath}")



    # Step 6: Direct Automatic Publishing to FreshersBridge Database
    supabase_url = os.getenv("NEXT_PUBLIC_SUPABASE_URL") or os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("NEXT_PUBLIC_SUPABASE_ANON_KEY") or os.getenv("SUPABASE_ANON_KEY")
    api_url = os.getenv("FRESHERSBRIDGE_API_URL") or "https://freshersbridge.in/api/admin/jobs/bulk"
    admin_key = os.getenv("ADMIN_ACCESS_KEY") or os.getenv("NEXT_PUBLIC_ADMIN_ACCESS_KEY") or "freshersbridgeadmin2026"
    total_ingested = 0
    all_published_success = True

    if supabase_url and supabase_key:
        logger.info(f"🚀 Direct Supabase Publish: inserting {len(clean_final_jobs)} verified jobs...")
        total_ingested, all_published_success = publish_jobs_directly_to_supabase(clean_final_jobs, supabase_url, supabase_key)
        logger.info(f"🎉 Direct Supabase Publish completed: {total_ingested} new jobs ingested (all_ok={all_published_success}).")
    elif admin_key:
        logger.info(f"🚀 Auto-Publishing {len(clean_final_jobs)} verified non-duplicate jobs directly to: {api_url}")
        
        # Smaller chunks (10) prevent Cloudflare Workers / serverless CPU timeouts
        api_chunk_size = 10
        
        for chunk_idx in range(0, len(clean_final_jobs), api_chunk_size):
            job_chunk = clean_final_jobs[chunk_idx:chunk_idx + api_chunk_size]
            batch_num = (chunk_idx // api_chunk_size) + 1
            total_batches = (len(clean_final_jobs) + api_chunk_size - 1) // api_chunk_size
            
            try:
                logger.info(f"  [API Batch {batch_num}/{total_batches}] Uploading {len(job_chunk)} jobs...")
                resp = requests.post(
                    api_url,
                    json={'jobs': job_chunk, 'admin_key': admin_key},
                    headers={'Content-Type': 'application/json', 'x-admin-key': admin_key},
                    timeout=45
                )
                if resp.status_code == 200:
                    resp_data = resp.json()
                    inserted = resp_data.get('insertedCount', len(job_chunk))
                    total_ingested += inserted
                    logger.info(f"  ✓ Batch {batch_num} uploaded successfully ({inserted} inserted).")
                else:
                    logger.error(f"  ❌ Batch {batch_num} failed with status {resp.status_code}: {resp.text[:300]}")
                    all_published_success = False
            except Exception as e:
                logger.error(f"  ❌ Batch {batch_num} request error: {e}")
                all_published_success = False
                
            if chunk_idx + api_chunk_size < len(clean_final_jobs):
                time.sleep(1.0)
                
        logger.info(f"🎉 Direct Auto-Publish completed: {total_ingested} total new jobs ingested.")

        # Step 6.5: Automated Instant Googlebot Crawl Notification (Google Indexing API)
        try:
            from google_indexing_api import batch_notify_urls
            published_slugs = [j.get('slug') for j in clean_final_jobs if j.get('slug')]
            if published_slugs:
                indexing_urls = [f"https://freshersbridge.in/jobs/{s}" for s in published_slugs[:50]]
                logger.info(f"⚡ Notifying Google Indexing API for {len(indexing_urls)} fresh job listings...")
                batch_notify_urls(indexing_urls, notification_type="URL_UPDATED", dry_run=False)
        except Exception as index_err:
            logger.warning(f"Google Indexing API auto-notification skipped: {index_err}")
    else:
        logger.warning("⚠️ ADMIN_ACCESS_KEY not found in environment. Direct DB auto-publish skipped. CSV saved locally.")

    # Step 7: Generate 8-Job Curated WhatsApp & Telegram Broadcast Messages & Automated Dispatch
    try:
        from broadcast_formatter import generate_broadcast_messages, save_broadcasts_file, dispatch_to_telegram, dispatch_to_evolution_whatsapp, get_slot_title
        wa_messages = generate_broadcast_messages(clean_final_jobs, platform='whatsapp', chunk_size=8)
        tg_messages = generate_broadcast_messages(clean_final_jobs, platform='telegram', chunk_size=8)
        
        if wa_messages:
            slot = get_slot_title()
            logger.info(f"📢 Generated {len(wa_messages)} structured 8-job broadcast blocks ({slot}).")
            save_broadcasts_file(wa_messages, filename="whatsapp_broadcasts.txt", output_dir=output_dir)
            save_broadcasts_file(tg_messages, filename="telegram_broadcasts.txt", output_dir=output_dir)
            
            # 1. Automated Telegram Channel Dispatch (Dispatches top curated batch to avoid spam)
            tg_token = os.getenv("TELEGRAM_BOT_TOKEN")
            tg_channel = os.getenv("TELEGRAM_CHANNEL_ID") or os.getenv("TELEGRAM_CHAT_ID")
            if tg_token and tg_channel:
                dispatch_to_telegram(tg_messages, bot_token=tg_token, channel_id=tg_channel, send_all=False)
                
            # 2. Automated WhatsApp Community Dispatch via Evolution-Go on AWS
            wa_group_id = os.getenv("WHATSAPP_GROUP_ID") or "120363410671332403@g.us"
            wa_api_url = os.getenv("EVOLUTION_API_URL") or "http://65.0.170.65:8080"
            wa_api_key = os.getenv("EVOLUTION_API_KEY") or "FreshersBridgeSecret2026"
            if wa_group_id and wa_api_url:
                dispatch_to_evolution_whatsapp(wa_messages, api_url=wa_api_url, api_key=wa_api_key, recipient=wa_group_id, send_all=False)
    except Exception as e:
        logger.error(f"⚠️ Broadcast formatting / Dispatch error: {e}")

    # Record successful completion for smart cooldown guard
    try:
        os.makedirs(os.path.dirname(state_file), exist_ok=True)
        with open(state_file, "w", encoding="utf-8") as f:
            json.dump({
                "last_completed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "last_completed_ist": ist_now.strftime("%Y-%m-%d %I:%M:%S %p IST"),
                "last_slot": slot_id,
                "jobs_count": len(clean_final_jobs) if 'clean_final_jobs' in locals() else len(final_jobs)
            }, f, indent=2)
        logger.info(f"💾 Updated scraper run state: {state_file} (Slot: {slot_id})")
    except Exception as state_err:
        logger.warning(f"Could not write scraper state file: {state_err}")

    if not all_published_success and total_ingested == 0:
        logger.error("❌ Upload failed completely (0 jobs ingested). Exiting with error so GitHub Actions alerts you.")
        sys.exit(1)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="FreshersBridge Master Job Scraper & AI Ingestion Pipeline")
    parser.add_argument("--ai", action="store_true", default=True, help="Enable Google Gemini 1.5 Flash AI verification & enrichment")
    parser.add_argument("--no-ai", action="store_false", dest="ai", help="Disable AI and use rule-based normalizer")
    parser.add_argument("--force", action="store_true", default=False, help="Force run bypassing the 75-minute cooldown guard")
    args = parser.parse_args()

    run_pipeline(use_ai=args.ai, force=args.force)
