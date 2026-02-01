import React from 'react';
import { useJob } from '../state/JobContext';
import { JobsList } from './JobsList';
import { JobDetail } from './JobDetail';
import { LogsDock } from './LogsDock';

export function Layout(){
  const { currentJob, jobDetails } = useJob();
  const statusText = jobDetails?.status ? jobDetails.status : '—';
  return (
    <div className="app-shell">
      <div className="workspace">
        <header className="workspace-header workspace-header--full">
          <div className="header-text">
            <h1>{currentJob ? 'Job Detail' : 'Operations Dashboard'}</h1>
            {currentJob ? (
              <div>
                <span className="hero-subtitle">{jobDetails?.friendly_name || '—'} | {currentJob}</span>
                <span className="status-pill neutral">{statusText}</span>
              </div>
            ) : (
              <span className="muted-text">Monitor workflows, deploy agents, and review mapping.</span>
            )}
          </div>
        </header>
        <div className="workspace-body">
          {!currentJob ? <JobsList /> : <JobDetail />}
        </div>
      </div>
      <LogsDock />
    </div>
  );
}
