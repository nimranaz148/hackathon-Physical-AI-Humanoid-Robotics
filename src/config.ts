// src/config.ts
// Single place for the backend URL and API key. Every component imports from here,
// so when the backend moves you only change PRODUCTION_API_URL.

// Public URL of the deployed FastAPI backend (Hugging Face Space nimranaz/physical-ai-tutor-backend).
const PRODUCTION_API_URL = 'https://nimranaz-physical-ai-tutor-backend.hf.space';

// Local backend (cd backend && python run.py) used when the site runs on localhost.
const LOCAL_API_URL = 'http://localhost:8000';

const isLocalhost =
  typeof window !== 'undefined' &&
  ['localhost', '127.0.0.1'].includes(window.location.hostname);

export const API_URL = isLocalhost ? LOCAL_API_URL : PRODUCTION_API_URL;

// Must match API_KEY in the backend's environment (backend/.env or Railway variables).
// Note: anything in frontend code is visible to visitors; this only stops casual misuse.
export const API_KEY = 'backend1234';
