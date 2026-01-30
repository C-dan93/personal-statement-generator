from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
import sqlite3
import json
import os
import shutil
from datetime import datetime

# Load environment variables FIRST - CRITICAL!
from dotenv import load_dotenv
load_dotenv()

# Now import document_parser (it will find the API key)
from document_parser import process_document

app = FastAPI(title="Personal Statement Generator API")

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database setup
DB_PATH = "database.db"
UPLOAD_DIR = "uploads"

# Create uploads directory
os.makedirs(UPLOAD_DIR, exist_ok=True)

def init_db():
    """Initialize SQLite database with required tables"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # User documents table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            file_type TEXT NOT NULL,
            document_type TEXT NOT NULL,
            file_path TEXT NOT NULL,
            content TEXT NOT NULL,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Job descriptions table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS job_descriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            company TEXT,
            description TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # User profiles table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id INTEGER,
            personal_info JSON,
            education JSON,
            experience JSON,
            skills JSON,
            projects JSON,
            certifications JSON,
            achievements JSON,
            raw_text TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (document_id) REFERENCES user_documents(id)
        )
    """)
    
    # Generated statements table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS generated_statements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER,
            statement_text TEXT NOT NULL,
            version INTEGER DEFAULT 1,
            feedback TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (job_id) REFERENCES job_descriptions(id)
        )
    """)
    
    conn.commit()
    conn.close()

# Initialize database on startup
init_db()

# Document type configuration
DOCUMENT_TYPES = {
    "cv": {
        "name": "CV/Resume",
        "icon": "📄",
        "extract_sections": ["personal_info", "education", "experience", "skills", "projects", "certifications", "achievements"],
        "allow_multiple": False
    },
    "degree": {
        "name": "Degree Certificate",
        "icon": "🎓",
        "extract_sections": ["education", "certifications"],
        "allow_multiple": True
    },
    "transcript": {
        "name": "Academic Transcript",
        "icon": "📊",
        "extract_sections": ["education"],
        "allow_multiple": False
    },
    "work_experience": {
        "name": "Work Experience Letter",
        "icon": "💼",
        "extract_sections": ["experience", "achievements"],
        "allow_multiple": True
    },
    "reference": {
        "name": "Reference Letter",
        "icon": "📝",
        "extract_sections": ["experience", "achievements", "skills"],
        "allow_multiple": True
    },
    "award": {
        "name": "Award/Certificate",
        "icon": "🏆",
        "extract_sections": ["certifications", "achievements"],
        "allow_multiple": True
    },
    "other": {
        "name": "Other",
        "icon": "📋",
        "extract_sections": ["personal_info", "education", "experience", "skills", "projects", "certifications", "achievements"],
        "allow_multiple": True
    }
}

# Pydantic models
class JobDescription(BaseModel):
    title: str
    company: Optional[str] = None
    description: str

class GenerateStatementRequest(BaseModel):
    job_id: int

class RefineStatementRequest(BaseModel):
    statement_id: int
    feedback: str

class ProfileUpdate(BaseModel):
    personal_info: Optional[dict] = None
    education: Optional[list] = None
    experience: Optional[list] = None
    skills: Optional[dict] = None
    projects: Optional[list] = None
    certifications: Optional[list] = None
    achievements: Optional[list] = None

# API Endpoints
@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "online",
        "message": "Personal Statement Generator API",
        "version": "3.1.0"
    }

@app.get("/api/health")
async def health_check():
    """Detailed health check"""
    groq_configured = bool(os.getenv("GROQ_API_KEY"))
    return {
        "status": "healthy",
        "database": "connected" if os.path.exists(DB_PATH) else "not found",
        "groq_api": "configured" if groq_configured else "not configured",
        "timestamp": datetime.now().isoformat()
    }

@app.get("/api/document-types")
async def get_document_types():
    """Get available document types"""
    return {
        "document_types": [
            {
                "id": key,
                "name": value["name"],
                "icon": value["icon"],
                "allow_multiple": value["allow_multiple"]
            }
            for key, value in DOCUMENT_TYPES.items()
        ]
    }

@app.post("/api/documents/upload")
async def upload_document(file: UploadFile = File(...), document_type: str = Form(...)):
    """Upload and process user documents with AI extraction"""
    try:
        # Validate document type
        if document_type not in DOCUMENT_TYPES:
            raise HTTPException(status_code=400, detail=f"Invalid document type: {document_type}")
        
        doc_config = DOCUMENT_TYPES[document_type]
        
        # Check if document type already exists (for single-instance types)
        if not doc_config["allow_multiple"]:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT id, filename FROM user_documents WHERE document_type = ?", (document_type,))
            existing = cursor.fetchone()
            conn.close()
            
            if existing:
                return {
                    "success": False,
                    "requires_confirmation": True,
                    "message": f"You already have a {doc_config['name']} uploaded ({existing[1]}). Replace it?",
                    "existing_id": existing[0],
                    "existing_filename": existing[1]
                }
        
        # Save file to disk
        file_path = os.path.join(UPLOAD_DIR, file.filename)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Process document with AI
        result = process_document(file_path, file.content_type, document_type, doc_config["extract_sections"])
        
        if not result["success"]:
            raise HTTPException(status_code=500, detail=result.get("error", "Processing failed"))
        
        # Save to database
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Save document
        cursor.execute(
            "INSERT INTO user_documents (filename, file_type, document_type, file_path, content) VALUES (?, ?, ?, ?, ?)",
            (file.filename, file.content_type, document_type, file_path, result["raw_text"])
        )
        doc_id = cursor.lastrowid
        
        # Get or create profile
        cursor.execute("SELECT id FROM user_profiles ORDER BY created_at DESC LIMIT 1")
        profile_row = cursor.fetchone()
        
        profile_data = result["profile_data"]
        
        if profile_row:
            # Update existing profile (merge)
            profile_id = profile_row[0]
            cursor.execute("""
                SELECT personal_info, education, experience, skills, projects, certifications, achievements
                FROM user_profiles WHERE id = ?
            """, (profile_id,))
            existing = cursor.fetchone()
            
            # Merge logic
            merged_data = merge_profile_data(existing, profile_data)
            
            cursor.execute("""
                UPDATE user_profiles 
                SET personal_info = ?, education = ?, experience = ?, skills = ?, 
                    projects = ?, certifications = ?, achievements = ?, 
                    raw_text = raw_text || ? || ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (
                json.dumps(merged_data.get("personal_info", {})),
                json.dumps(merged_data.get("education", [])),
                json.dumps(merged_data.get("experience", [])),
                json.dumps(merged_data.get("skills", {})),
                json.dumps(merged_data.get("projects", [])),
                json.dumps(merged_data.get("certifications", [])),
                json.dumps(merged_data.get("achievements", [])),
                "\n\n--- From " + file.filename + " ---\n",
                result["raw_text"],
                profile_id
            ))
        else:
            # Create new profile
            cursor.execute("""
                INSERT INTO user_profiles 
                (document_id, personal_info, education, experience, skills, projects, certifications, achievements, raw_text)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                doc_id,
                json.dumps(profile_data.get("personal_info", {})),
                json.dumps(profile_data.get("education", [])),
                json.dumps(profile_data.get("experience", [])),
                json.dumps(profile_data.get("skills", {})),
                json.dumps(profile_data.get("projects", [])),
                json.dumps(profile_data.get("certifications", [])),
                json.dumps(profile_data.get("achievements", [])),
                result["raw_text"]
            ))
            profile_id = cursor.lastrowid
        
        conn.commit()
        conn.close()
        
        return {
            "success": True,
            "message": f"Document '{file.filename}' processed successfully",
            "document_id": doc_id,
            "profile_id": profile_id,
            "profile_data": profile_data
        }
    except Exception as e:
        print(f"[ERROR] Upload failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/documents/replace/{existing_id}")
async def replace_document(existing_id: int, file: UploadFile = File(...), document_type: str = Form(...)):
    """Replace an existing document"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get old file path
        cursor.execute("SELECT file_path FROM user_documents WHERE id = ?", (existing_id,))
        old_file = cursor.fetchone()
        
        if old_file:
            # Delete old file
            try:
                os.remove(old_file[0])
            except:
                pass
            
            # Delete old database record
            cursor.execute("DELETE FROM user_documents WHERE id = ?", (existing_id,))
            conn.commit()
        
        conn.close()
        
        # Upload new file (reuse upload endpoint logic)
        return await upload_document(file, document_type)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def merge_profile_data(existing, new_data):
    """Intelligently merge new profile data with existing"""
    if not existing:
        return new_data
    
    # Parse existing data
    existing_data = {
        "personal_info": json.loads(existing[0]) if existing[0] else {},
        "education": json.loads(existing[1]) if existing[1] else [],
        "experience": json.loads(existing[2]) if existing[2] else [],
        "skills": json.loads(existing[3]) if existing[3] else {},
        "projects": json.loads(existing[4]) if existing[4] else [],
        "certifications": json.loads(existing[5]) if existing[5] else [],
        "achievements": json.loads(existing[6]) if existing[6] else []
    }
    
    merged = {}
    
    # Merge personal info (update with any new fields)
    merged["personal_info"] = {**existing_data["personal_info"], **new_data.get("personal_info", {})}
    
    # Merge lists (append new items, avoid exact duplicates)
    for key in ["education", "experience", "projects", "certifications", "achievements"]:
        existing_items = existing_data.get(key, [])
        new_items = new_data.get(key, [])
        
        # Simple append (AI should handle deduplication in extraction)
        merged[key] = existing_items + new_items
    
    # Merge skills (combine arrays)
    existing_skills = existing_data.get("skills", {})
    new_skills = new_data.get("skills", {})
    merged["skills"] = {}
    
    for skill_type in ["technical", "languages", "soft_skills"]:
        existing_list = existing_skills.get(skill_type, [])
        new_list = new_skills.get(skill_type, [])
        # Remove duplicates while preserving order
        combined = existing_list + [item for item in new_list if item not in existing_list]
        if combined:
            merged["skills"][skill_type] = combined
    
    return merged

@app.delete("/api/documents/{document_id}")
async def delete_document(document_id: int):
    """Delete a document"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get file path
        cursor.execute("SELECT file_path, filename FROM user_documents WHERE id = ?", (document_id,))
        doc = cursor.fetchone()
        
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")
        
        file_path, filename = doc
        
        # Delete file from disk
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            print(f"[WARNING] Could not delete file: {e}")
        
        # Delete from database
        cursor.execute("DELETE FROM user_documents WHERE id = ?", (document_id,))
        conn.commit()
        conn.close()
        
        return {
            "success": True,
            "message": f"Document '{filename}' deleted successfully"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/documents")
async def get_documents():
    """Get all uploaded documents"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, filename, file_type, document_type, uploaded_at 
        FROM user_documents 
        ORDER BY uploaded_at DESC
    """)
    docs = cursor.fetchall()
    conn.close()
    
    return {
        "documents": [
            {
                "id": doc[0],
                "filename": doc[1],
                "file_type": doc[2],
                "document_type": doc[3],
                "document_type_name": DOCUMENT_TYPES.get(doc[3], {}).get("name", doc[3]),
                "document_type_icon": DOCUMENT_TYPES.get(doc[3], {}).get("icon", "📄"),
                "uploaded_at": doc[4]
            }
            for doc in docs
        ]
    }

@app.get("/api/profile")
async def get_profile():
    """Get the latest user profile"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, personal_info, education, experience, skills, projects, certifications, achievements, raw_text, created_at
        FROM user_profiles 
        ORDER BY created_at DESC 
        LIMIT 1
    """)
    profile = cursor.fetchone()
    conn.close()
    
    if not profile:
        return {"profile": None}
    
    return {
        "profile": {
            "id": profile[0],
            "personal_info": json.loads(profile[1]) if profile[1] else {},
            "education": json.loads(profile[2]) if profile[2] else [],
            "experience": json.loads(profile[3]) if profile[3] else [],
            "skills": json.loads(profile[4]) if profile[4] else {},
            "projects": json.loads(profile[5]) if profile[5] else [],
            "certifications": json.loads(profile[6]) if profile[6] else [],
            "achievements": json.loads(profile[7]) if profile[7] else [],
            "raw_text": profile[8],
            "created_at": profile[9]
        }
    }

@app.put("/api/profile/{profile_id}")
async def update_profile(profile_id: int, profile_data: ProfileUpdate):
    """Update user profile"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    update_fields = []
    values = []
    
    if profile_data.personal_info is not None:
        update_fields.append("personal_info = ?")
        values.append(json.dumps(profile_data.personal_info))
    if profile_data.education is not None:
        update_fields.append("education = ?")
        values.append(json.dumps(profile_data.education))
    if profile_data.experience is not None:
        update_fields.append("experience = ?")
        values.append(json.dumps(profile_data.experience))
    if profile_data.skills is not None:
        update_fields.append("skills = ?")
        values.append(json.dumps(profile_data.skills))
    if profile_data.projects is not None:
        update_fields.append("projects = ?")
        values.append(json.dumps(profile_data.projects))
    if profile_data.certifications is not None:
        update_fields.append("certifications = ?")
        values.append(json.dumps(profile_data.certifications))
    if profile_data.achievements is not None:
        update_fields.append("achievements = ?")
        values.append(json.dumps(profile_data.achievements))
    
    if not update_fields:
        return {"success": False, "message": "No fields to update"}
    
    update_fields.append("updated_at = CURRENT_TIMESTAMP")
    values.append(profile_id)
    
    query = f"UPDATE user_profiles SET {', '.join(update_fields)} WHERE id = ?"
    cursor.execute(query, values)
    conn.commit()
    conn.close()
    
    return {"success": True, "message": "Profile updated successfully"}

@app.post("/api/profile/rebuild")
async def rebuild_profile():
    """Rebuild profile from all uploaded documents"""
    try:
        print("[DEBUG] ========== REBUILDING PROFILE ==========")
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Delete existing profile
        cursor.execute("DELETE FROM user_profiles")
        conn.commit()
        print("[DEBUG] Deleted existing profile")
        
        # Get all documents
        cursor.execute("SELECT id, file_path, file_type, document_type FROM user_documents ORDER BY uploaded_at ASC")
        documents = cursor.fetchall()
        
        if not documents:
            conn.close()
            return {
                "success": False,
                "message": "No documents found to rebuild profile from"
            }
        
        print(f"[DEBUG] Found {len(documents)} documents to process")
        
        # Process each document
        for doc in documents:
            doc_id, file_path, file_type, document_type = doc
            
            if document_type not in DOCUMENT_TYPES:
                print(f"[WARNING] Unknown document type: {document_type}, skipping")
                continue
            
            doc_config = DOCUMENT_TYPES[document_type]
            extract_sections = doc_config["extract_sections"]
            
            print(f"[DEBUG] Processing document ID {doc_id}: {file_path}")
            
            # Process document
            result = process_document(file_path, file_type, document_type, extract_sections)
            
            if not result["success"]:
                print(f"[WARNING] Failed to process document ID {doc_id}: {result.get('error')}")
                continue
            
            profile_data = result["profile_data"]
            
            # Check if profile exists
            cursor.execute("SELECT id FROM user_profiles ORDER BY created_at DESC LIMIT 1")
            profile_row = cursor.fetchone()
            
            if profile_row:
                # Update existing profile (merge)
                profile_id = profile_row[0]
                cursor.execute("""
                    SELECT personal_info, education, experience, skills, projects, certifications, achievements
                    FROM user_profiles WHERE id = ?
                """, (profile_id,))
                existing = cursor.fetchone()
                
                # Merge logic
                merged_data = merge_profile_data(existing, profile_data)
                
                cursor.execute("""
                    UPDATE user_profiles 
                    SET personal_info = ?, education = ?, experience = ?, skills = ?, 
                        projects = ?, certifications = ?, achievements = ?, 
                        raw_text = raw_text || ? || ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (
                    json.dumps(merged_data.get("personal_info", {})),
                    json.dumps(merged_data.get("education", [])),
                    json.dumps(merged_data.get("experience", [])),
                    json.dumps(merged_data.get("skills", {})),
                    json.dumps(merged_data.get("projects", [])),
                    json.dumps(merged_data.get("certifications", [])),
                    json.dumps(merged_data.get("achievements", [])),
                    "\n\n--- From Document ID " + str(doc_id) + " ---\n",
                    result["raw_text"],
                    profile_id
                ))
                print(f"[DEBUG] Merged document ID {doc_id} into profile")
            else:
                # Create new profile
                cursor.execute("""
                    INSERT INTO user_profiles 
                    (document_id, personal_info, education, experience, skills, projects, certifications, achievements, raw_text)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    doc_id,
                    json.dumps(profile_data.get("personal_info", {})),
                    json.dumps(profile_data.get("education", [])),
                    json.dumps(profile_data.get("experience", [])),
                    json.dumps(profile_data.get("skills", {})),
                    json.dumps(profile_data.get("projects", [])),
                    json.dumps(profile_data.get("certifications", [])),
                    json.dumps(profile_data.get("achievements", [])),
                    result["raw_text"]
                ))
                print(f"[DEBUG] Created new profile from document ID {doc_id}")
            
            conn.commit()
        
        conn.close()
        
        print("[DEBUG] ========== REBUILD COMPLETE ==========\n")
        
        return {
            "success": True,
            "message": f"Profile rebuilt successfully from {len(documents)} documents"
        }
        
    except Exception as e:
        print(f"[ERROR] Profile rebuild failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/jobs")
async def create_job(job: JobDescription):
    """Save a job description"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO job_descriptions (title, company, description) VALUES (?, ?, ?)",
        (job.title, job.company, job.description)
    )
    conn.commit()
    job_id = cursor.lastrowid
    conn.close()
    
    return {
        "success": True,
        "message": "Job description saved",
        "job_id": job_id
    }

@app.get("/api/jobs")
async def get_jobs():
    """Get all job descriptions"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, company, description, created_at FROM job_descriptions ORDER BY created_at DESC")
    jobs = cursor.fetchall()
    conn.close()
    
    return {
        "jobs": [
            {
                "id": job[0],
                "title": job[1],
                "company": job[2],
                "description": job[3],
                "created_at": job[4]
            }
            for job in jobs
        ]
    }

@app.delete("/api/jobs/{job_id}")
async def delete_job(job_id: int):
    """Delete a job and all its statements"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get job title for response
        cursor.execute("SELECT title FROM job_descriptions WHERE id = ?", (job_id,))
        job = cursor.fetchone()
        
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        job_title = job[0]
        
        # Delete all statements for this job
        cursor.execute("DELETE FROM generated_statements WHERE job_id = ?", (job_id,))
        
        # Delete job
        cursor.execute("DELETE FROM job_descriptions WHERE id = ?", (job_id,))
        
        conn.commit()
        conn.close()
        
        return {
            "success": True,
            "message": f"Job '{job_title}' and all its statements deleted successfully"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/generate")
async def generate_statement(request: GenerateStatementRequest):
    """Generate personal statement using AI"""
    try:
        # Get job description
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT title, company, description FROM job_descriptions WHERE id = ?", (request.job_id,))
        job = cursor.fetchone()
        
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        job_title, job_company, job_description = job
        
        # Get user profile
        cursor.execute("""
            SELECT personal_info, education, experience, skills, projects, certifications, achievements
            FROM user_profiles 
            ORDER BY created_at DESC 
            LIMIT 1
        """)
        profile = cursor.fetchone()
        
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found. Please upload a document first.")
        
        # Parse profile data
        personal_info = json.loads(profile[0]) if profile[0] else {}
        education = json.loads(profile[1]) if profile[1] else []
        experience = json.loads(profile[2]) if profile[2] else []
        skills = json.loads(profile[3]) if profile[3] else {}
        projects = json.loads(profile[4]) if profile[4] else []
        certifications = json.loads(profile[5]) if profile[5] else []
        achievements = json.loads(profile[6]) if profile[6] else []
        
        # Generate statement using AI
        from groq import Groq
        groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        
        # Build comprehensive profile summary
        profile_summary = f"""
APPLICANT PROFILE:

Personal Information:
Name: {personal_info.get('name', 'N/A')}
Email: {personal_info.get('email', 'N/A')}
Location: {personal_info.get('location', 'N/A')}

Education:
{chr(10).join([f"- {edu.get('degree', '')} from {edu.get('institution', '')} ({edu.get('graduation_year', '')})" + (f", GPA: {edu['gpa']}" if edu.get('gpa') else "") for edu in education]) if education else "Not specified"}

Work Experience:
{chr(10).join([f"- {exp.get('position', '')} at {exp.get('company', '')} ({exp.get('duration', '')})" + (f"{chr(10)}  {exp.get('description', '')}" if exp.get('description') else "") for exp in experience]) if experience else "Not specified"}

Skills:
Technical: {', '.join(skills.get('technical', [])) if skills.get('technical') else 'Not specified'}
Languages: {', '.join(skills.get('languages', [])) if skills.get('languages') else 'Not specified'}
Soft Skills: {', '.join(skills.get('soft_skills', [])) if skills.get('soft_skills') else 'Not specified'}

Projects:
{chr(10).join([f"- {proj.get('name', '')}: {proj.get('description', '')}" for proj in projects]) if projects else "Not specified"}

Certifications:
{chr(10).join([f"- {cert}" for cert in certifications]) if certifications else "Not specified"}

Achievements:
{chr(10).join([f"- {ach}" for ach in achievements]) if achievements else "Not specified"}
"""
        
        prompt = f"""You are an expert career counselor and professional writer specializing in creating compelling personal statements.

Write a professional, personalized statement for the following job application. The statement should:
1. Be tailored specifically to the job requirements
2. Highlight the most relevant experiences and skills
3. Show genuine enthusiasm and fit for the role
4. Be well-structured with clear paragraphs
5. Be professional yet personable in tone
6. Be approximately 300-400 words
7. Include specific examples and achievements

JOB DETAILS:
Position: {job_title}
Company: {job_company if job_company else 'Not specified'}

Job Description:
{job_description[:2000]}

{profile_summary}

Write a compelling personal statement that demonstrates why this candidate is an excellent fit for this position. Focus on the most relevant qualifications and experiences. Make it engaging and authentic.

IMPORTANT: Write ONLY the personal statement text, no introductions, no "Here is the statement:", no explanations - just the statement itself."""

        print("[DEBUG] Generating statement with AI...")
        response = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": "You are a professional career counselor who writes compelling, personalized job application statements."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=1000
        )
        
        statement_text = response.choices[0].message.content.strip()
        print(f"[SUCCESS] Statement generated: {len(statement_text)} characters")
        
        # Save statement to database
        cursor.execute("""
            INSERT INTO generated_statements (job_id, statement_text, version)
            VALUES (?, ?, 1)
        """, (request.job_id, statement_text))
        conn.commit()
        statement_id = cursor.lastrowid
        conn.close()
        
        return {
            "success": True,
            "statement_id": statement_id,
            "statement": statement_text,
            "job_title": job_title,
            "company": job_company,
            "version": 1
        }
        
    except Exception as e:
        print(f"[ERROR] Statement generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/refine")
async def refine_statement(request: RefineStatementRequest):
    """Refine a statement based on user feedback"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get original statement
        cursor.execute("""
            SELECT statement_text, job_id, version 
            FROM generated_statements 
            WHERE id = ?
        """, (request.statement_id,))
        result = cursor.fetchone()
        
        if not result:
            raise HTTPException(status_code=404, detail="Statement not found")
        
        original_statement, job_id, current_version = result
        
        # Get job details
        cursor.execute("SELECT title, company, description FROM job_descriptions WHERE id = ?", (job_id,))
        job = cursor.fetchone()
        job_title, job_company, job_description = job
        
        # Generate refined statement
        from groq import Groq
        groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        
        prompt = f"""You are refining a personal statement based on user feedback.

ORIGINAL STATEMENT:
{original_statement}

USER FEEDBACK:
{request.feedback}

JOB POSITION: {job_title} at {job_company if job_company else 'the company'}

Please rewrite the statement incorporating the user's feedback while:
1. Maintaining professionalism and quality
2. Keeping it approximately the same length (300-400 words)
3. Addressing the specific feedback points
4. Preserving the strong elements of the original
5. Making it even more compelling

Write ONLY the refined statement, no explanations."""

        print("[DEBUG] Refining statement based on feedback...")
        response = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": "You are a professional editor refining personal statements based on feedback."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=1000
        )
        
        refined_statement = response.choices[0].message.content.strip()
        print(f"[SUCCESS] Statement refined: {len(refined_statement)} characters")
        
        # Save refined version
        new_version = current_version + 1
        cursor.execute("""
            INSERT INTO generated_statements (job_id, statement_text, version, feedback)
            VALUES (?, ?, ?, ?)
        """, (job_id, refined_statement, new_version, request.feedback))
        conn.commit()
        new_statement_id = cursor.lastrowid
        conn.close()
        
        return {
            "success": True,
            "statement_id": new_statement_id,
            "statement": refined_statement,
            "version": new_version,
            "job_title": job_title
        }
        
    except Exception as e:
        print(f"[ERROR] Statement refinement failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/statements/{job_id}")
async def get_statements_for_job(job_id: int):
    """Get all statement versions for a job"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, statement_text, version, feedback, created_at
        FROM generated_statements
        WHERE job_id = ?
        ORDER BY version DESC
    """, (job_id,))
    statements = cursor.fetchall()
    conn.close()
    
    return {
        "statements": [
            {
                "id": stmt[0],
                "text": stmt[1],
                "version": stmt[2],
                "feedback": stmt[3],
                "created_at": stmt[4]
            }
            for stmt in statements
        ]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)