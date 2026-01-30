# Personal Statement Generator

AI-powered application that generates personalized job application statements from your profile documents.

## Features

- 📄 **Multi-Document Upload** - Upload CV, degrees, transcripts, work experience letters
- 🤖 **AI Profile Extraction** - Automatically extracts and structures your information
- 💼 **Job Management** - Save multiple job descriptions
- ✨ **AI Statement Generation** - Creates tailored personal statements for each job
- 🔄 **Iterative Refinement** - Provide feedback to improve generated statements
- 📚 **Version History** - Track all statement versions
- 🔄 **Profile Rebuild** - Clean and refresh your profile from all documents

## Tech Stack

**Frontend:**
- React + TypeScript
- Vite
- Tailwind CSS
- Axios

**Backend:**
- Python 3.13
- FastAPI
- SQLite
- Groq AI API (llama-3.3-70b-versatile)

**Document Processing:**
- PyPDF2
- pdfplumber

## Setup Instructions

### Prerequisites
- Python 3.13+
- Node.js 24+
- Groq API Key (free tier available at https://console.groq.com)

### Backend Setup

1. Navigate to backend directory:
```bash
cd backend
```

2. Create virtual environment:
```bash
python -m venv venv
```

3. Activate virtual environment:
```bash
# Windows
venv\Scripts\activate

# Mac/Linux
source venv/bin/activate
```

4. Install dependencies:
```bash
pip install -r requirements.txt
```

5. Create `.env` file:
```
GROQ_API_KEY=your_api_key_here
```

6. Run server:
```bash
python main.py
```

Backend runs on: http://localhost:8000

### Frontend Setup

1. Navigate to frontend directory:
```bash
cd frontend
```

2. Install dependencies:
```bash
npm install
```

3. Run development server:
```bash
npm run dev
```

Frontend runs on: http://localhost:5173

## Usage

1. **Upload Documents**: Upload your CV, degrees, transcripts, and other documents
2. **View Profile**: Check your automatically extracted profile
3. **Add Jobs**: Save job descriptions you're applying to
4. **Generate Statement**: Select a job and generate a personalized statement
5. **Refine**: Provide feedback to improve the statement (e.g., "make it longer", "add more about my leadership")
6. **Copy & Apply**: Copy your final statement and use it in applications

## Document Types Supported

- 📄 CV/Resume
- 🎓 Degree Certificate
- 📊 Academic Transcript
- 💼 Work Experience Letter
- 📝 Reference Letter
- 🏆 Award/Certificate
- 📋 Other

## API Endpoints

- `GET /` - Health check
- `GET /api/health` - Detailed status
- `GET /api/document-types` - Get available document types
- `POST /api/documents/upload` - Upload document
- `GET /api/documents` - List documents
- `DELETE /api/documents/{id}` - Delete document
- `GET /api/profile` - Get profile
- `POST /api/profile/rebuild` - Rebuild profile from all documents
- `POST /api/jobs` - Create job
- `GET /api/jobs` - List jobs
- `DELETE /api/jobs/{id}` - Delete job
- `POST /api/generate` - Generate statement
- `POST /api/refine` - Refine statement
- `GET /api/statements/{job_id}` - Get statement history

## Project Structure
```
personal-statement-generator/
├── backend/
│   ├── main.py                 # FastAPI server
│   ├── document_parser.py      # AI extraction logic
│   ├── requirements.txt        # Python dependencies
│   ├── .env                    # Environment variables (not in git)
│   ├── database.db            # SQLite database (not in git)
│   └── uploads/               # Uploaded files (not in git)
├── frontend/
│   ├── src/
│   │   ├── App.tsx            # Main React component
│   │   ├── api.ts             # API service layer
│   │   ├── ConfirmDialog.tsx  # Confirmation dialog component
│   │   └── ...
│   ├── package.json
│   └── ...
└── README.md
```

## Known Issues

- Dialog buttons may be hidden by long job descriptions - delete or scroll to see buttons

## Future Enhancements

- [ ] Word document (.docx) support
- [ ] Export statements to PDF
- [ ] Multiple statement templates
- [ ] Statement length customization
- [ ] Profile editing UI
- [ ] Document preview before upload

## License

MIT

## Author

Chinemerem Okpara