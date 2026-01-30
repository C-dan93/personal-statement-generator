import PyPDF2
import pdfplumber
import json
from groq import Groq
import os
from typing import Dict, Any, List

def get_groq_client():
    """Get Groq client with API key"""
    groq_api_key = os.getenv("GROQ_API_KEY")
    if not groq_api_key:
        raise ValueError("GROQ_API_KEY not found in environment variables")
    print(f"[DEBUG] Groq API Key loaded: {groq_api_key[:20]}...")
    return Groq(api_key=groq_api_key)

def extract_text_from_pdf(file_path: str) -> str:
    """Extract text from PDF using multiple methods"""
    print(f"[DEBUG] Extracting text from PDF: {file_path}")
    text = ""
    
    # Try pdfplumber first (better for structured PDFs)
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        print(f"[DEBUG] pdfplumber extracted {len(text)} characters")
    except Exception as e:
        print(f"[DEBUG] pdfplumber failed: {e}, trying PyPDF2...")
        
        # Fallback to PyPDF2
        try:
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page in pdf_reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
            print(f"[DEBUG] PyPDF2 extracted {len(text)} characters")
        except Exception as e2:
            print(f"[ERROR] PyPDF2 also failed: {e2}")
            return ""
    
    return text.strip()

def get_extraction_prompt(document_type: str, extract_sections: List[str]) -> str:
    """Get tailored extraction prompt based on document type"""
    
    # Document type specific instructions
    type_instructions = {
        "cv": "This is a CV/Resume. Extract comprehensive information across all sections.",
        "degree": "This is a Degree Certificate. Focus on extracting official education credentials: degree name, institution, honors/classification, graduation date, dissertation/thesis if mentioned.",
        "transcript": "This is an Academic Transcript. Focus on extracting courses taken, grades, GPA, academic honors, and relevant coursework details.",
        "work_experience": "This is a Work Experience Letter or employment document. Focus on extracting job title, company, employment dates, responsibilities, and specific achievements.",
        "reference": "This is a Reference Letter. Focus on extracting the person's strengths, achievements, skills (especially soft skills), and specific examples of excellence mentioned by the referee.",
        "award": "This is an Award or Certificate. Focus on extracting the award/certification name, issuing organization, date received, and significance of the achievement.",
        "other": "Extract any relevant professional information from this document."
    }
    
    instruction = type_instructions.get(document_type, type_instructions["other"])
    
    # Build section-specific extraction requirements
    section_requirements = []
    
    if "personal_info" in extract_sections:
        section_requirements.append("""
  "personal_info": {
    "name": "Full Name",
    "email": "email@example.com",
    "phone": "phone number",
    "location": "City, Country"
  }""")
    
    if "education" in extract_sections:
        section_requirements.append("""
  "education": [
    {
      "institution": "University Name",
      "degree": "Degree Type and Major",
      "graduation_year": "Year",
      "gpa": "GPA if mentioned",
      "achievements": ["relevant achievements"],
      "courses": ["course1", "course2"] // Only for transcripts
    }
  ]""")
    
    if "experience" in extract_sections:
        section_requirements.append("""
  "experience": [
    {
      "company": "Company Name",
      "position": "Job Title",
      "duration": "Start - End Date",
      "description": "Brief description of role and achievements",
      "responsibilities": ["key responsibility 1", "key responsibility 2"]
    }
  ]""")
    
    if "skills" in extract_sections:
        section_requirements.append("""
  "skills": {
    "technical": ["skill1", "skill2"],
    "languages": ["language1", "language2"],
    "soft_skills": ["skill1", "skill2"]
  }""")
    
    if "projects" in extract_sections:
        section_requirements.append("""
  "projects": [
    {
      "name": "Project Name",
      "description": "Brief description",
      "technologies": ["tech1", "tech2"]
    }
  ]""")
    
    if "certifications" in extract_sections:
        section_requirements.append("""
  "certifications": ["cert1", "cert2"]""")
    
    if "achievements" in extract_sections:
        section_requirements.append("""
  "achievements": ["achievement1", "achievement2"]""")
    
    json_structure = "{" + ",".join(section_requirements) + "\n}"
    
    return f"""{instruction}

Extract ONLY the following sections from this document:
{json_structure}

IMPORTANT RULES:
1. Return ONLY valid JSON with no markdown formatting, no code blocks, no explanations
2. Extract ONLY the sections specified above
3. For sections not found in the document, use empty arrays [] or empty objects {{}}
4. Be thorough - extract all relevant details from the document
5. For dates, extract them as written (don't reformat)
6. For achievements/responsibilities, be specific and detailed
"""

def ai_extract_profile(raw_text: str, document_type: str, extract_sections: List[str]) -> Dict[str, Any]:
    """Use Groq AI to intelligently extract structured profile data"""
    
    print(f"[DEBUG] Starting AI extraction for {document_type}")
    print(f"[DEBUG] Target sections: {extract_sections}")
    print(f"[DEBUG] Text length: {len(raw_text)} characters")
    
    # Get Groq client when needed (not at import time)
    groq_client = get_groq_client()
    
    # Get document-type specific prompt
    extraction_instructions = get_extraction_prompt(document_type, extract_sections)
    
    prompt = f"""You are an expert at analyzing professional documents and extracting structured information.

{extraction_instructions}

DOCUMENT TEXT:
{raw_text[:12000]}

Return ONLY the JSON object, nothing else."""

    try:
        print("[DEBUG] Calling Groq API...")
        response = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": f"You extract structured data from {document_type} documents and return only valid JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=2000
        )
        
        extracted_text = response.choices[0].message.content.strip()
        print(f"[DEBUG] AI response received: {extracted_text[:200]}...")
        
        # Remove markdown code blocks if present
        if extracted_text.startswith("```json"):
            extracted_text = extracted_text[7:]
        if extracted_text.startswith("```"):
            extracted_text = extracted_text[3:]
        if extracted_text.endswith("```"):
            extracted_text = extracted_text[:-3]
        
        extracted_text = extracted_text.strip()
        
        # Parse JSON
        profile_data = json.loads(extracted_text)
        
        # Ensure all expected sections exist (even if empty)
        for section in extract_sections:
            if section not in profile_data:
                if section in ["personal_info", "skills"]:
                    profile_data[section] = {}
                else:
                    profile_data[section] = []
        
        print(f"[SUCCESS] AI extraction completed for {document_type}")
        print(f"[DEBUG] Extracted sections: {list(profile_data.keys())}")
        return profile_data
        
    except json.JSONDecodeError as e:
        print(f"[ERROR] JSON parsing error: {e}")
        print(f"[ERROR] Raw response: {extracted_text[:500] if 'extracted_text' in locals() else 'No response'}")
        return create_empty_profile(extract_sections)
    except Exception as e:
        print(f"[ERROR] AI extraction error: {e}")
        return create_empty_profile(extract_sections)

def create_empty_profile(extract_sections: List[str]) -> Dict[str, Any]:
    """Create empty profile structure based on requested sections"""
    profile = {}
    for section in extract_sections:
        if section in ["personal_info", "skills"]:
            profile[section] = {}
        else:
            profile[section] = []
    return profile

def process_document(file_path: str, file_type: str, document_type: str, extract_sections: List[str]) -> Dict[str, Any]:
    """Main function to process uploaded documents"""
    
    print(f"\n[DEBUG] ========== PROCESSING DOCUMENT ==========")
    print(f"[DEBUG] File: {file_path}")
    print(f"[DEBUG] File Type: {file_type}")
    print(f"[DEBUG] Document Type: {document_type}")
    print(f"[DEBUG] Extract Sections: {extract_sections}")
    
    result = {
        "success": False,
        "raw_text": "",
        "profile_data": {},
        "error": None
    }
    
    try:
        # Extract text based on file type
        if file_type == "application/pdf" or file_path.endswith('.pdf'):
            raw_text = extract_text_from_pdf(file_path)
        else:
            # For text files or other formats
            print(f"[DEBUG] Reading as text file")
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                raw_text = f.read()
            print(f"[DEBUG] Read {len(raw_text)} characters")
        
        if not raw_text:
            result["error"] = "No text could be extracted from the document"
            print(f"[ERROR] {result['error']}")
            return result
        
        result["raw_text"] = raw_text
        print(f"[DEBUG] Text extraction successful: {len(raw_text)} characters")
        
        # Use AI to extract structured data based on document type
        profile_data = ai_extract_profile(raw_text, document_type, extract_sections)
        result["profile_data"] = profile_data
        result["success"] = True
        
        print(f"[DEBUG] ========== PROCESSING COMPLETE ==========\n")
        
    except Exception as e:
        result["error"] = str(e)
        print(f"[ERROR] Exception during processing: {e}")
    
    return result