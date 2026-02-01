import React, { useEffect, useState } from 'react';
import { apiGet, apiPost } from '../api/client';
import { useJob } from '../state/JobContext';
import { NewJobModal } from './NewJobModal';

interface JobRow { job_id: string; status?: string; created_at?: string; description?: string; friendly_name?: string; }

function statusClass(status?: string){
  const value = (status || '').toLowerCase();
  if(value.includes('complete')) return 'status-pill success';
  if(value.includes('waiting') || value.includes('pending') || value.includes('mapped')) return 'status-pill warning';
  if(value.includes('error') || value.includes('fail')) return 'status-pill danger';
  return 'status-pill neutral';
}

function formatDate(value?: string){
  if(!value) return '—';
  try { return new Date(value).toLocaleDateString(); }
  catch { return value; }
}

export function JobsList(){
  const { setCurrentJob, pushLog } = useJob();
  const [jobs, setJobs] = useState<JobRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  const refresh = async () => {
    setLoading(true);
    try {
      const data = await apiGet<{ jobs: JobRow[] }>("/jobs");
      setJobs(data.jobs);
      setError(null);
      pushLog('Jobs refreshed');
    } catch(e:any){
      const message = e?.message || 'Failed to fetch jobs.';
      setError(message);
      pushLog('Jobs failed: '+message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(()=>{ refresh(); },[]);

  const handleCreateJob = async ({ jobName, standardName, targetOs, notes, file, contextFile }: { jobName: string; standardName: string; targetOs: string; notes: string; file?: File | null; contextFile?: File | null; }) => {
    const fd = new FormData();
    const payload = {
      payload: {
        standard: { standard_name: standardName.trim() },
        target: { os: targetOs ? targetOs.toLowerCase() : 'darwin' }
      },
      details: { note: notes.trim() },
      friendly_name: jobName.trim() || undefined,
    };
    fd.append('payload', JSON.stringify(payload));
    if(file) fd.append('standard_file', file);
    if(contextFile) fd.append('context_file', contextFile);
    setCreating(true);
    setCreateError(null);
    try {
      const r = await apiPost<any>('/jobs/create', fd, false);
      pushLog('Job created '+r.job_id);
      setModalOpen(false);
      await refresh();
      setCurrentJob(r.job_id);
    } catch(e:any){
      const message = e?.message || 'Failed to create job.';
      setCreateError(message);
      pushLog('Create failed: '+message);
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="jobs-page">
      <div className="jobs-hero">
        <div>
          <p className="eyebrow">Mission Overview</p>
          <h2 className="hero-title">Job History</h2>
        </div>
        <div className="hero-actions">
          <button className="btn-secondary" onClick={refresh}>Refresh</button>
          <button className="btn-primary" onClick={()=>setModalOpen(true)}>+ Create New Job</button>
        </div>
      </div>
      <div className="jobs-card">
        {loading && <div className="card-state">Loading jobs…</div>}
        {!loading && error && <div className="card-state error">{error}</div>}
        {!loading && !error && (
          <div className="table-wrapper">
            <table className="jobs-table">
              <thead>
                <tr>
                  <th>Job Name</th>
                  <th>Description</th>
                  <th>Status</th>
                  <th>Created</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map(job => (
                  <tr key={job.job_id} onClick={()=>setCurrentJob(job.job_id)}>
                    <td>
                      <div className="job-title">
                        <span className="job-name">{job.friendly_name || 'Unnamed Job'}</span>
                        <span className="job-id">{job.job_id.slice(0,8)}</span>
                      </div>
                    </td>
                    <td className="muted-text">{job.description || 'No description'}</td>
                    <td><span className={statusClass(job.status)}>{job.status || 'unknown'}</span></td>
                    <td className="muted-text">{formatDate(job.created_at)}</td>
                  </tr>
                ))}
                {jobs.length === 0 && (
                  <tr>
                    <td colSpan={4} className="card-state">No jobs found. Create one to get started.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
      <NewJobModal
        isOpen={modalOpen}
        onClose={()=>{ setModalOpen(false); setCreateError(null); }}
        onSubmit={handleCreateJob}
        submitting={creating}
        error={createError}
      />
    </div>
  );
}
