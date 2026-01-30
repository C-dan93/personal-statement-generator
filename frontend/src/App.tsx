import { useState, useEffect } from 'react';
import { 
  uploadDocument, 
  replaceDocument,
  getDocuments, 
  deleteDocument,
  createJob, 
  getJobs, 
  deleteJob,
  generateStatement, 
  checkHealth, 
  getProfile,
  rebuildProfile,
  getStatementsForJob, 
  refineStatement,
  getDocumentTypes 
} from './api';
import { ConfirmDialog } from './ConfirmDialog';

interface Document {
  id: number;
  filename: string;
  file_type: string;
  document_type: string;
  document_type_name: string;
  document_type_icon: string;
  uploaded_at: string;
}

interface DocumentType {
  id: string;
  name: string;
  icon: string;
  allow_multiple: boolean;
}

interface Job {
  id: number;
  title: string;
  company: string;
  description: string;
  created_at: string;
}

interface Profile {
  id: number;
  personal_info: {
    name?: string;
    email?: string;
    phone?: string;
    location?: string;
  };
  education: Array<{
    institution: string;
    degree: string;
    graduation_year: string;
    gpa?: string;
    achievements?: string[];
    courses?: string[];
  }>;
  experience: Array<{
    company: string;
    position: string;
    duration: string;
    description: string;
    responsibilities?: string[];
  }>;
  skills: {
    technical?: string[];
    languages?: string[];
    soft_skills?: string[];
  };
  projects: Array<{
    name: string;
    description: string;
    technologies?: string[];
  }>;
  certifications: string[];
  achievements: string[];
  raw_text: string;
  created_at: string;
}

interface Statement {
  id: number;
  text: string;
  version: number;
  feedback: string | null;
  created_at: string;
}

interface ReplacePromptData {
  existingId: number;
  existingFilename: string;
  newFile: File;
  documentType: string;
}

function App() {
  const [activeTab, setActiveTab] = useState<'documents' | 'profile' | 'jobs' | 'generate'>('documents');
  const [documents, setDocuments] = useState<Document[]>([]);
  const [documentTypes, setDocumentTypes] = useState<DocumentType[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState('');

  // Upload state
  const [selectedDocumentType, setSelectedDocumentType] = useState<string>('');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  // Replace prompt state
  const [replacePrompt, setReplacePrompt] = useState<ReplacePromptData | null>(null);

  // Job form state
  const [jobTitle, setJobTitle] = useState('');
  const [jobCompany, setJobCompany] = useState('');
  const [jobDescription, setJobDescription] = useState('');

  // Statement state
  const [selectedJobId, setSelectedJobId] = useState<number | null>(null);
  const [currentStatement, setCurrentStatement] = useState<string>('');
  const [currentStatementId, setCurrentStatementId] = useState<number | null>(null);
  const [currentVersion, setCurrentVersion] = useState<number>(1);
  const [statementHistory, setStatementHistory] = useState<Statement[]>([]);
  const [feedbackText, setFeedbackText] = useState('');
  const [showHistory, setShowHistory] = useState(false);

  // Confirmation dialogs
  const [deleteDocConfirm, setDeleteDocConfirm] = useState<{id: number, filename: string} | null>(null);
  const [deleteJobConfirm, setDeleteJobConfirm] = useState<{id: number, title: string} | null>(null);
  const [rebuildConfirm, setRebuildConfirm] = useState(false);

  // Check backend connection
  useEffect(() => {
    checkHealth()
      .then(() => setIsConnected(true))
      .catch(() => setIsConnected(false));
  }, []);

  // Load data
  useEffect(() => {
    if (isConnected) {
      loadDocumentTypes();
      loadDocuments();
      loadJobs();
      loadProfile();
    }
  }, [isConnected]);

  const loadDocumentTypes = async () => {
    try {
      const data = await getDocumentTypes();
      setDocumentTypes(data.document_types);
      if (data.document_types.length > 0) {
        setSelectedDocumentType(data.document_types[0].id);
      }
    } catch (error) {
      console.error('Error loading document types:', error);
    }
  };

  const loadDocuments = async () => {
    try {
      const data = await getDocuments();
      setDocuments(data.documents);
    } catch (error) {
      console.error('Error loading documents:', error);
    }
  };

  const loadJobs = async () => {
    try {
      const data = await getJobs();
      setJobs(data.jobs);
    } catch (error) {
      console.error('Error loading jobs:', error);
    }
  };

  const loadProfile = async () => {
    try {
      const data = await getProfile();
      setProfile(data.profile);
    } catch (error) {
      console.error('Error loading profile:', error);
    }
  };

  const loadStatementHistory = async (jobId: number) => {
    try {
      const data = await getStatementsForJob(jobId);
      setStatementHistory(data.statements);
    } catch (error) {
      console.error('Error loading statement history:', error);
    }
  };

  const handleFileSelect = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      setSelectedFile(file);
    }
  };

  const handleFileUpload = async () => {
    if (!selectedFile || !selectedDocumentType) {
      setMessage('⚠️ Please select both a file and document type.');
      return;
    }

    setLoading(true);
    setMessage('Processing document with AI... This may take 10-20 seconds.');
    
    try {
      const result = await uploadDocument(selectedFile, selectedDocumentType);
      
      // Check if requires confirmation (replace prompt)
      if (result.requires_confirmation) {
        setReplacePrompt({
          existingId: result.existing_id,
          existingFilename: result.existing_filename,
          newFile: selectedFile,
          documentType: selectedDocumentType
        });
        setMessage('');
        setLoading(false);
        return;
      }
      
      setMessage(`✅ ${result.message}\n\n🤖 AI extracted your profile data!`);
      setSelectedFile(null);
      loadDocuments();
      loadProfile();
      
      // Reset file input
      const fileInput = document.getElementById('file-input') as HTMLInputElement;
      if (fileInput) fileInput.value = '';
      
      // Switch to profile tab to see results
      setTimeout(() => setActiveTab('profile'), 1000);
    } catch (error) {
      setMessage(`❌ Error uploading document: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  const handleReplaceConfirm = async () => {
    if (!replacePrompt) return;

    setLoading(true);
    setMessage('Processing replacement document with AI... This may take 10-20 seconds.');
    
    try {
      const result = await replaceDocument(
        replacePrompt.existingId,
        replacePrompt.newFile,
        replacePrompt.documentType
      );
      
      setMessage(`✅ ${result.message}\n\n🤖 Profile updated with new document!`);
      setSelectedFile(null);
      setReplacePrompt(null);
      loadDocuments();
      loadProfile();
      
      // Reset file input
      const fileInput = document.getElementById('file-input') as HTMLInputElement;
      if (fileInput) fileInput.value = '';
      
      setTimeout(() => setActiveTab('profile'), 1000);
    } catch (error) {
      setMessage(`❌ Error replacing document: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  const handleReplaceKeepBoth = async () => {
    if (!replacePrompt) return;

    setLoading(true);
    setMessage('Processing document with AI... This may take 10-20 seconds.');
    
    try {
      // Upload as new document (force keep both by changing document type to 'other')
      const result = await uploadDocument(replacePrompt.newFile, 'other');
      
      setMessage(`✅ ${result.message}\n\n🤖 Both documents kept!`);
      setSelectedFile(null);
      setReplacePrompt(null);
      loadDocuments();
      loadProfile();
      
      // Reset file input
      const fileInput = document.getElementById('file-input') as HTMLInputElement;
      if (fileInput) fileInput.value = '';
    } catch (error) {
      setMessage(`❌ Error uploading document: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  const handleDeleteDocument = async (id: number) => {
    try {
      const result = await deleteDocument(id);
      setMessage(`✅ ${result.message}`);
      setDeleteDocConfirm(null);
      loadDocuments();
      // Note: Profile is NOT rebuilt (Option A behavior)
    } catch (error) {
      setMessage(`❌ Error deleting document: ${error}`);
    }
  };

  const handleRebuildProfile = async () => {
    setLoading(true);
    setMessage('🔄 Rebuilding profile from all documents... This may take 30-60 seconds.');
    setRebuildConfirm(false);

    try {
      const result = await rebuildProfile();
      setMessage(`✅ ${result.message}\n\nYour profile has been refreshed!`);
      loadProfile();
    } catch (error) {
      setMessage(`❌ Error rebuilding profile: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  const handleCreateJob = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setMessage('');

    try {
      const result = await createJob({
        title: jobTitle,
        company: jobCompany,
        description: jobDescription,
      });
      setMessage(`✅ ${result.message}`);
      setJobTitle('');
      setJobCompany('');
      setJobDescription('');
      loadJobs();
    } catch (error) {
      setMessage(`❌ Error creating job: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  const handleDeleteJob = async (id: number) => {
    try {
      const result = await deleteJob(id);
      setMessage(`✅ ${result.message}`);
      setDeleteJobConfirm(null);
      loadJobs();
    } catch (error) {
      setMessage(`❌ Error deleting job: ${error}`);
    }
  };

  const handleGenerate = async (jobId: number) => {
    setLoading(true);
    setMessage('🤖 Generating personalized statement... This may take 10-15 seconds.');
    setSelectedJobId(jobId);
    setCurrentStatement('');
    setFeedbackText('');
    setShowHistory(false);

    try {
      const result = await generateStatement(jobId);
      setCurrentStatement(result.statement);
      setCurrentStatementId(result.statement_id);
      setCurrentVersion(result.version);
      setMessage(`✅ Statement generated successfully!`);
      
      // Load history
      await loadStatementHistory(jobId);
    } catch (error) {
      setMessage(`❌ Error generating statement: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  const handleRefine = async () => {
    if (!currentStatementId || !feedbackText.trim()) {
      setMessage('⚠️ Please enter feedback before refining.');
      return;
    }

    setLoading(true);
    setMessage('🔄 Refining statement based on your feedback... This may take 10-15 seconds.');

    try {
      const result = await refineStatement(currentStatementId, feedbackText);
      setCurrentStatement(result.statement);
      setCurrentStatementId(result.statement_id);
      setCurrentVersion(result.version);
      setFeedbackText('');
      setMessage(`✅ Statement refined! Now on version ${result.version}.`);
      
      // Reload history
      if (selectedJobId) {
        await loadStatementHistory(selectedJobId);
      }
    } catch (error) {
      setMessage(`❌ Error refining statement: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  const handleCopyStatement = () => {
    navigator.clipboard.writeText(currentStatement);
    setMessage('✅ Statement copied to clipboard!');
  };

  const handleViewVersion = (statement: Statement) => {
    setCurrentStatement(statement.text);
    setCurrentStatementId(statement.id);
    setCurrentVersion(statement.version);
    setMessage(`📖 Viewing version ${statement.version}`);
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-blue-600 text-white p-6 shadow-lg">
        <h1 className="text-3xl font-bold">Personal Statement Generator</h1>
        <p className="text-blue-100 mt-2">
          Backend Status: {isConnected ? '🟢 Connected' : '🔴 Disconnected'}
        </p>
      </header>

      {/* Navigation Tabs */}
      <div className="max-w-6xl mx-auto mt-6 px-4">
        <div className="flex gap-2 border-b border-gray-200">
          <button
            onClick={() => setActiveTab('documents')}
            className={`px-6 py-3 font-medium ${
              activeTab === 'documents'
                ? 'border-b-2 border-blue-600 text-blue-600'
                : 'text-gray-600 hover:text-gray-800'
            }`}
          >
            📄 Upload Documents
          </button>
          <button
            onClick={() => setActiveTab('profile')}
            className={`px-6 py-3 font-medium ${
              activeTab === 'profile'
                ? 'border-b-2 border-blue-600 text-blue-600'
                : 'text-gray-600 hover:text-gray-800'
            }`}
          >
            👤 My Profile
          </button>
          <button
            onClick={() => setActiveTab('jobs')}
            className={`px-6 py-3 font-medium ${
              activeTab === 'jobs'
                ? 'border-b-2 border-blue-600 text-blue-600'
                : 'text-gray-600 hover:text-gray-800'
            }`}
          >
            💼 Job Descriptions
          </button>
          <button
            onClick={() => setActiveTab('generate')}
            className={`px-6 py-3 font-medium ${
              activeTab === 'generate'
                ? 'border-b-2 border-blue-600 text-blue-600'
                : 'text-gray-600 hover:text-gray-800'
            }`}
          >
            ✨ Generate Statement
          </button>
        </div>

        {/* Message Display */}
        {message && (
          <div className="mt-4 p-4 bg-white border border-gray-200 rounded-lg whitespace-pre-wrap">
            {message}
          </div>
        )}

        {/* Content */}
        <div className="mt-6">
          {/* Documents Tab */}
          {activeTab === 'documents' && (
            <div className="bg-white p-6 rounded-lg shadow">
              <h2 className="text-2xl font-bold mb-4">Upload Your Documents</h2>
              <div className="p-4 bg-blue-50 border border-blue-200 rounded-lg mb-6">
                <p className="text-blue-800 font-medium">🤖 AI-Powered Multi-Document Extraction!</p>
                <p className="text-blue-700 text-sm mt-1">
                  Upload multiple documents (CV, degrees, transcripts, work letters, etc.) and AI will intelligently merge them into your profile.
                </p>
              </div>
              
              {/* Upload Form */}
              <div className="space-y-4 mb-6 p-4 border border-gray-200 rounded-lg">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Document Type *
                  </label>
                  <select
                    value={selectedDocumentType}
                    onChange={(e) => setSelectedDocumentType(e.target.value)}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                  >
                    {documentTypes.map((type) => (
                      <option key={type.id} value={type.id}>
                        {type.icon} {type.name}
                      </option>
                    ))}
                  </select>
                  <p className="text-xs text-gray-500 mt-1">
                    Select the type of document you're uploading for better AI extraction
                  </p>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Choose File *
                  </label>
                  <input
                    id="file-input"
                    type="file"
                    onChange={handleFileSelect}
                    disabled={loading}
                    accept=".pdf,.txt,.doc,.docx"
                    className="block w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded file:border-0 file:text-sm file:font-semibold file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100 disabled:opacity-50"
                  />
                </div>

                <button
                  onClick={handleFileUpload}
                  disabled={loading || !selectedFile}
                  className="w-full bg-blue-600 text-white py-3 rounded-lg font-semibold hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {loading ? '⏳ Processing...' : '📤 Upload & Process with AI'}
                </button>
              </div>

              {loading && (
                <div className="mb-6 p-4 bg-yellow-50 border border-yellow-200 rounded-lg">
                  <p className="text-yellow-800">⏳ Processing your document with AI... Please wait 10-20 seconds.</p>
                </div>
              )}

              {/* Uploaded Documents List */}
              <div>
                <h3 className="text-xl font-semibold mb-3">Uploaded Documents ({documents.length})</h3>
                {documents.length === 0 ? (
                  <p className="text-gray-500">No documents uploaded yet.</p>
                ) : (
                  <div className="space-y-2">
                    {documents.map((doc) => (
                      <div key={doc.id} className="p-3 border border-gray-200 rounded-lg flex justify-between items-center hover:bg-gray-50">
                        <div className="flex items-center gap-3 flex-1">
                          <span className="text-2xl">{doc.document_type_icon}</span>
                          <div className="flex-1">
                            <div className="flex items-center gap-2">
                              <p className="font-medium">{doc.filename}</p>
                              <span className="px-2 py-1 bg-blue-100 text-blue-700 text-xs rounded">
                                {doc.document_type_name}
                              </span>
                            </div>
                            <p className="text-sm text-gray-500">
                              Uploaded: {new Date(doc.uploaded_at).toLocaleString()}
                            </p>
                          </div>
                        </div>
                        <button
                          onClick={() => setDeleteDocConfirm({id: doc.id, filename: doc.filename})}
                          className="ml-4 px-3 py-1 text-red-600 hover:bg-red-50 rounded-lg text-sm font-medium"
                        >
                          🗑️ Delete
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Profile Tab */}
          {activeTab === 'profile' && (
            <div className="bg-white p-6 rounded-lg shadow">
              <div className="flex justify-between items-center mb-4">
                <h2 className="text-2xl font-bold">Your Profile</h2>
                {documents.length > 0 && (
                  <button
                    onClick={() => {
                      alert('Button clicked!');
                      setRebuildConfirm(true)}}
                    disabled={loading}
                    className="px-4 py-2 bg-yellow-600 text-white rounded-lg font-semibold hover:bg-yellow-700 disabled:opacity-50 flex items-center gap-2"
                  >
                    🔄 Rebuild Profile
                  </button>
                )}
              </div>

              {!profile ? (
                <div className="p-4 bg-yellow-50 border border-yellow-200 rounded-lg">
                  <p className="text-yellow-800">
                    📄 No profile yet. Upload a document to automatically extract your information!
                  </p>
                </div>
              ) : (
                <div className="space-y-6">
                  {/* Personal Info */}
                  {profile.personal_info && Object.keys(profile.personal_info).length > 0 && (
                    <div className="border border-gray-200 rounded-lg p-4">
                      <h3 className="text-lg font-semibold mb-3 text-blue-600">📋 Personal Information</h3>
                      <div className="grid grid-cols-2 gap-3">
                        {profile.personal_info.name && (
                          <div>
                            <p className="text-sm text-gray-500">Name</p>
                            <p className="font-medium">{profile.personal_info.name}</p>
                          </div>
                        )}
                        {profile.personal_info.email && (
                          <div>
                            <p className="text-sm text-gray-500">Email</p>
                            <p className="font-medium">{profile.personal_info.email}</p>
                          </div>
                        )}
                        {profile.personal_info.phone && (
                          <div>
                            <p className="text-sm text-gray-500">Phone</p>
                            <p className="font-medium">{profile.personal_info.phone}</p>
                          </div>
                        )}
                        {profile.personal_info.location && (
                          <div>
                            <p className="text-sm text-gray-500">Location</p>
                            <p className="font-medium">{profile.personal_info.location}</p>
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  {/* Education */}
                  {profile.education && profile.education.length > 0 && (
                    <div className="border border-gray-200 rounded-lg p-4">
                      <h3 className="text-lg font-semibold mb-3 text-blue-600">🎓 Education</h3>
                      <div className="space-y-3">
                        {profile.education.map((edu, idx) => (
                          <div key={idx} className="border-l-4 border-blue-500 pl-4">
                            <p className="font-semibold">{edu.institution}</p>
                            <p className="text-gray-700">{edu.degree}</p>
                            <p className="text-sm text-gray-500">
                              {edu.graduation_year} {edu.gpa && `• GPA: ${edu.gpa}`}
                            </p>
                            {edu.achievements && edu.achievements.length > 0 && (
                              <ul className="mt-2 text-sm text-gray-600 list-disc list-inside">
                                {edu.achievements.map((ach, i) => (
                                  <li key={i}>{ach}</li>
                                ))}
                              </ul>
                            )}
                            {edu.courses && edu.courses.length > 0 && (
                              <div className="mt-2">
                                <p className="text-sm font-medium text-gray-700">Relevant Courses:</p>
                                <p className="text-sm text-gray-600">{edu.courses.join(', ')}</p>
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Experience */}
                  {profile.experience && profile.experience.length > 0 && (
                    <div className="border border-gray-200 rounded-lg p-4">
                      <h3 className="text-lg font-semibold mb-3 text-blue-600">💼 Work Experience</h3>
                      <div className="space-y-4">
                        {profile.experience.map((exp, idx) => (
                          <div key={idx} className="border-l-4 border-green-500 pl-4">
                            <p className="font-semibold">{exp.position}</p>
                            <p className="text-gray-700">{exp.company}</p>
                            <p className="text-sm text-gray-500">{exp.duration}</p>
                            <p className="text-gray-600 mt-2">{exp.description}</p>
                            {exp.responsibilities && exp.responsibilities.length > 0 && (
                              <ul className="mt-2 text-sm text-gray-600 list-disc list-inside">
                                {exp.responsibilities.map((resp, i) => (
                                  <li key={i}>{resp}</li>
                                ))}
                              </ul>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Skills */}
                  {profile.skills && Object.keys(profile.skills).length > 0 && (
                    <div className="border border-gray-200 rounded-lg p-4">
                      <h3 className="text-lg font-semibold mb-3 text-blue-600">🛠️ Skills</h3>
                      <div className="space-y-3">
                        {profile.skills.technical && profile.skills.technical.length > 0 && (
                          <div>
                            <p className="text-sm font-medium text-gray-700 mb-2">Technical Skills</p>
                            <div className="flex flex-wrap gap-2">
                              {profile.skills.technical.map((skill, idx) => (
                                <span key={idx} className="px-3 py-1 bg-blue-100 text-blue-700 rounded-full text-sm">
                                  {skill}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}
                        {profile.skills.languages && profile.skills.languages.length > 0 && (
                          <div>
                            <p className="text-sm font-medium text-gray-700 mb-2">Languages</p>
                            <div className="flex flex-wrap gap-2">
                              {profile.skills.languages.map((lang, idx) => (
                                <span key={idx} className="px-3 py-1 bg-green-100 text-green-700 rounded-full text-sm">
                                  {lang}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}
                        {profile.skills.soft_skills && profile.skills.soft_skills.length > 0 && (
                          <div>
                            <p className="text-sm font-medium text-gray-700 mb-2">Soft Skills</p>
                            <div className="flex flex-wrap gap-2">
                              {profile.skills.soft_skills.map((skill, idx) => (
                                <span key={idx} className="px-3 py-1 bg-purple-100 text-purple-700 rounded-full text-sm">
                                  {skill}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  {/* Projects */}
                  {profile.projects && profile.projects.length > 0 && (
                    <div className="border border-gray-200 rounded-lg p-4">
                      <h3 className="text-lg font-semibold mb-3 text-blue-600">🚀 Projects</h3>
                      <div className="space-y-3">
                        {profile.projects.map((proj, idx) => (
                          <div key={idx} className="border-l-4 border-purple-500 pl-4">
                            <p className="font-semibold">{proj.name}</p>
                            <p className="text-gray-600">{proj.description}</p>
                            {proj.technologies && proj.technologies.length > 0 && (
                              <div className="mt-2 flex flex-wrap gap-1">
                                {proj.technologies.map((tech, i) => (
                                  <span key={i} className="px-2 py-1 bg-gray-100 text-gray-700 rounded text-xs">
                                    {tech}
                                  </span>
                                ))}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Certifications */}
                  {profile.certifications && profile.certifications.length > 0 && (
                    <div className="border border-gray-200 rounded-lg p-4">
                      <h3 className="text-lg font-semibold mb-3 text-blue-600">📜 Certifications</h3>
                      <ul className="list-disc list-inside space-y-1">
                        {profile.certifications.map((cert, idx) => (
                          <li key={idx} className="text-gray-700">{cert}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* Achievements */}
                  {profile.achievements && profile.achievements.length > 0 && (
                    <div className="border border-gray-200 rounded-lg p-4">
                      <h3 className="text-lg font-semibold mb-3 text-blue-600">🏆 Achievements</h3>
                      <ul className="list-disc list-inside space-y-1">
                        {profile.achievements.map((ach, idx) => (
                          <li key={idx} className="text-gray-700">{ach}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {/* Jobs Tab */}
          {activeTab === 'jobs' && (
            <div className="bg-white p-6 rounded-lg shadow">
              <h2 className="text-2xl font-bold mb-4">Add Job Description</h2>
              
              <form onSubmit={handleCreateJob} className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Job Title *
                  </label>
                  <input
                    type="text"
                    value={jobTitle}
                    onChange={(e) => setJobTitle(e.target.value)}
                    required
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                    placeholder="e.g., Software Engineer"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Company (Optional)
                  </label>
                  <input
                    type="text"
                    value={jobCompany}
                    onChange={(e) => setJobCompany(e.target.value)}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                    placeholder="e.g., Google"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Job Description *
                  </label>
                  <textarea
                    value={jobDescription}
                    onChange={(e) => setJobDescription(e.target.value)}
                    required
                    rows={6}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                    placeholder="Paste the full job description here..."
                  />
                </div>

                <button
                  type="submit"
                  disabled={loading}
                  className="w-full bg-blue-600 text-white py-3 rounded-lg font-semibold hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {loading ? 'Saving...' : 'Save Job Description'}
                </button>
              </form>

              <div className="mt-8">
                <h3 className="text-xl font-semibold mb-3">Saved Jobs ({jobs.length})</h3>
                {jobs.length === 0 ? (
                  <p className="text-gray-500">No job descriptions saved yet.</p>
                ) : (
                  <div className="space-y-3">
                    {jobs.map((job) => (
                      <div key={job.id} className="p-4 border border-gray-200 rounded-lg hover:bg-gray-50">
                        <div className="flex justify-between items-start">
                          <div className="flex-1">
                            <h4 className="font-semibold text-lg">{job.title}</h4>
                            {job.company && (
                              <p className="text-gray-600">{job.company}</p>
                            )}
                            <p className="text-sm text-gray-500 mt-1">
                              Added: {new Date(job.created_at).toLocaleString()}
                            </p>
                          </div>
                          <button
                            onClick={() => setDeleteJobConfirm({id: job.id, title: job.title})}
                            className="ml-4 px-3 py-1 text-red-600 hover:bg-red-50 rounded-lg text-sm font-medium"
                          >
                            🗑️ Delete
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Generate Tab */}
          {activeTab === 'generate' && (
            <div className="bg-white p-6 rounded-lg shadow">
              <h2 className="text-2xl font-bold mb-4">Generate Personal Statement</h2>
              
              {!profile ? (
                <div className="p-4 bg-yellow-50 border border-yellow-200 rounded-lg">
                  <p className="text-yellow-800">
                    ⚠️ Please upload a document first to create your profile (go to "Upload Documents" tab)
                  </p>
                </div>
              ) : jobs.length === 0 ? (
                <div className="p-4 bg-yellow-50 border border-yellow-200 rounded-lg">
                  <p className="text-yellow-800">
                    ⚠️ Please add at least one job description first (go to "Job Descriptions" tab)
                  </p>
                </div>
              ) : (
                <div className="space-y-6">
                  {/* Job Selection */}
                  {!currentStatement && (
                    <div>
                      <p className="text-gray-600 mb-4">
                        Select a job to generate a personalized statement based on your profile.
                      </p>
                      
                      <div className="space-y-3">
                        {jobs.map((job) => (
                          <div key={job.id} className="p-4 border border-gray-200 rounded-lg flex justify-between items-center">
                            <div>
                              <h4 className="font-semibold">{job.title}</h4>
                              {job.company && <p className="text-gray-600 text-sm">{job.company}</p>}
                            </div>
                            <button
                              onClick={() => handleGenerate(job.id)}
                              disabled={loading}
                              className="bg-green-600 text-white px-6 py-2 rounded-lg font-semibold hover:bg-green-700 disabled:opacity-50"
                            >
                              Generate
                            </button>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Generated Statement Display */}
                  {currentStatement && (
                    <div className="space-y-4">
                      <div className="flex justify-between items-center">
                        <h3 className="text-xl font-semibold">
                          Generated Statement (Version {currentVersion})
                        </h3>
                        <div className="flex gap-2">
                          <button
                            onClick={handleCopyStatement}
                            className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 text-sm font-medium"
                          >
                            📋 Copy
                          </button>
                          <button
                            onClick={() => setShowHistory(!showHistory)}
                            className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 text-sm font-medium"
                          >
                            📚 {showHistory ? 'Hide' : 'Show'} History ({statementHistory.length})
                          </button>
                          <button
                            onClick={() => {
                              setCurrentStatement('');
                              setCurrentStatementId(null);
                              setSelectedJobId(null);
                              setFeedbackText('');
                              setShowHistory(false);
                            }}
                            className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 text-sm font-medium"
                          >
                            ← Back to Jobs
                          </button>
                        </div>
                      </div>

                      {/* Statement Text */}
                      <div className="p-6 border border-gray-300 rounded-lg bg-gray-50">
                        <p className="text-gray-800 leading-relaxed whitespace-pre-wrap">
                          {currentStatement}
                        </p>
                      </div>

                      {/* Feedback Section */}
                      <div className="border border-blue-200 rounded-lg p-4 bg-blue-50">
                        <h4 className="font-semibold text-blue-900 mb-2">🔄 Refine This Statement</h4>
                        <p className="text-sm text-blue-700 mb-3">
                          Provide feedback to improve the statement. Be specific about what you want to change.
                        </p>
                        <textarea
                          value={feedbackText}
                          onChange={(e) => setFeedbackText(e.target.value)}
                          placeholder="E.g., 'Add more emphasis on my leadership experience' or 'Make it more concise' or 'Include my project management certification'"
                          rows={3}
                          className="w-full px-4 py-2 border border-blue-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent mb-3"
                        />
                        <button
                          onClick={handleRefine}
                          disabled={loading || !feedbackText.trim()}
                          className="w-full bg-blue-600 text-white py-2 rounded-lg font-semibold hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
                        >
                          {loading ? '🔄 Refining...' : '✨ Refine Statement'}
                        </button>
                      </div>

                      {/* Version History */}
                      {showHistory && statementHistory.length > 0 && (
                        <div className="border border-gray-200 rounded-lg p-4">
                          <h4 className="font-semibold mb-3">📚 Version History</h4>
                          <div className="space-y-3">
                            {statementHistory.map((stmt) => (
                              <div
                                key={stmt.id}
                                className={`p-3 border rounded-lg cursor-pointer transition ${
                                  stmt.id === currentStatementId
                                    ? 'border-blue-500 bg-blue-50'
                                    : 'border-gray-200 hover:border-gray-300'
                                }`}
                                onClick={() => handleViewVersion(stmt)}
                              >
                                <div className="flex justify-between items-start mb-2">
                                  <div>
                                    <span className="font-medium text-gray-900">Version {stmt.version}</span>
                                    {stmt.id === currentStatementId && (
                                      <span className="ml-2 px-2 py-1 bg-blue-600 text-white text-xs rounded">
                                        Current
                                      </span>
                                    )}
                                  </div>
                                  <span className="text-xs text-gray-500">
                                    {new Date(stmt.created_at).toLocaleString()}
                                  </span>
                                </div>
                                {stmt.feedback && (
                                  <p className="text-sm text-gray-600 italic mb-2">
                                    Feedback: "{stmt.feedback}"
                                  </p>
                                )}
                                <p className="text-sm text-gray-700 line-clamp-2">
                                  {stmt.text.substring(0, 150)}...
                                </p>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Confirmation Dialogs */}
      <ConfirmDialog
        isOpen={!!deleteDocConfirm}
        title="Delete Document?"
        message={`Are you sure you want to delete "${deleteDocConfirm?.filename}"?\n\nNote: This will not remove information already in your profile. Use "Rebuild Profile" to refresh your profile after deleting documents.`}
        onConfirm={() => deleteDocConfirm && handleDeleteDocument(deleteDocConfirm.id)}
        onCancel={() => setDeleteDocConfirm(null)}
        confirmText="Delete"
        cancelText="Cancel"
        dangerous={true}
      />

      <ConfirmDialog
        isOpen={!!deleteJobConfirm}
        title="Delete Job?"
        message={`Are you sure you want to delete "${deleteJobConfirm?.title}"?\n\nThis will also delete all generated statements for this job.`}
        onConfirm={() => deleteJobConfirm && handleDeleteJob(deleteJobConfirm.id)}
        onCancel={() => setDeleteJobConfirm(null)}
        confirmText="Delete Everything"
        cancelText="Cancel"
        dangerous={true}
      />

      <ConfirmDialog
        isOpen={rebuildConfirm}
        title="Rebuild Profile?"
        message={`This will rebuild your profile from scratch using all ${documents.length} uploaded documents.\n\nThis will:\n• Remove duplicate information\n• Fix any errors\n• Take 30-60 seconds\n\nYour documents will not be deleted.\n\nContinue?`}
        onConfirm={handleRebuildProfile}
        onCancel={() => setRebuildConfirm(false)}
        confirmText="Rebuild Profile"
        cancelText="Cancel"
        dangerous={false}
      />

      {replacePrompt && (
        <div className="fixed inset-0 bg-black bg-opacity-50 z-40 flex items-center justify-center p-4">
          <div className="bg-white rounded-lg shadow-xl p-6 max-w-md w-full">
            <h3 className="text-lg font-semibold mb-3">Replace Existing Document?</h3>
            <p className="text-gray-600 mb-2">
              You already have a document of this type: <strong>{replacePrompt.existingFilename}</strong>
            </p>
            <p className="text-sm text-gray-500 mb-6">
              Would you like to replace it with the new document, or keep both?
            </p>
            <div className="space-y-3">
              <button
                onClick={handleReplaceConfirm}
                className="w-full bg-blue-600 text-white py-2 rounded-lg font-semibold hover:bg-blue-700"
              >
                Replace Existing Document
              </button>
              <button
                onClick={handleReplaceKeepBoth}
                className="w-full bg-green-600 text-white py-2 rounded-lg font-semibold hover:bg-green-700"
              >
                Keep Both Documents
              </button>
              <button
                onClick={() => setReplacePrompt(null)}
                className="w-full bg-gray-200 text-gray-700 py-2 rounded-lg font-semibold hover:bg-gray-300"
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
