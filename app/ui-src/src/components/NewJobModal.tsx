import React, { useState } from 'react';

interface NewJobModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (data: {
    jobName: string;
    standardName: string;
    targetOs: string;
    notes: string;
    file?: File | null;
    contextFile?: File | null;
  }) => Promise<void>;
  submitting: boolean;
  error?: string | null;
}

export function NewJobModal({ isOpen, onClose, onSubmit, submitting, error }: NewJobModalProps){
  const [jobName, setJobName] = useState('');
  const [standardName, setStandardName] = useState('');
  const [targetOs, setTargetOs] = useState('Linux');
  const [notes, setNotes] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [contextFile, setContextFile] = useState<File | null>(null);

  if(!isOpen) return null;

  async function handleSubmit(ev: React.FormEvent){
    ev.preventDefault();
    await onSubmit({ jobName, standardName, targetOs, notes, file, contextFile });
  }

  return (
    <div className="modal-overlay" role="dialog" aria-modal="true">
      <div className="modal-card">
        <div className="modal-header">
          <h3>Create New Job</h3>
          <button className="icon-btn" onClick={onClose} aria-label="Close">✕</button>
        </div>
        {error && <div className="alert-error">{error}</div>}
        <form className="modal-form" onSubmit={handleSubmit}>
          <label className="modal-field">
            <span>Job Name</span>
            <input value={jobName} onChange={e => setJobName(e.target.value)} placeholder="Enter a name for this job" />
          </label>
          <label className="modal-field">
            <span>Standard Name</span>
            <input value={standardName} onChange={e => setStandardName(e.target.value)} placeholder="IEC 62443 3-3" required />
          </label>
          <label className="modal-field">
            <span>Target OS</span>
            <select value={targetOs} onChange={e => setTargetOs(e.target.value)}>
              <option>Linux</option>
              <option>Windows</option>
              <option>macOS</option>
            </select>
          </label>
          <label className="modal-field">
            <span>Notes &amp; Description</span>
            <textarea rows={4} value={notes} onChange={e => setNotes(e.target.value)} placeholder="Optional description of the job" />
          </label>
          <label className="modal-field file-field">
            <span>Upload Standard File</span>
            <input type="file" onChange={e => setFile(e.target.files?.[0] || null)} />
            <p className="file-hint">{file ? file.name : 'No file selected'}</p>
          </label>
          <label className="modal-field file-field">
            <span>Upload Context File (TXT)</span>
            <input type="file" accept=".txt" onChange={e => setContextFile(e.target.files?.[0] || null)} />
            <p className="file-hint">{contextFile ? contextFile.name : 'No context file selected'}</p>
          </label>
          <div className="modal-actions">
            <button type="button" className="btn-secondary" onClick={onClose} disabled={submitting}>Cancel</button>
            <button type="submit" className="btn-primary" disabled={submitting}>{submitting ? 'Creating…' : 'Create Job'}</button>
          </div>
        </form>
      </div>
    </div>
  );
}
