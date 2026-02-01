import React, { useEffect, useMemo, useState } from 'react';
import { useJob } from '../state/JobContext';
import { apiPost } from '../api/client';
import { AgentInstruction } from './AgentInstruction';
import { ControlsMappingPage } from './ControlsMappingPage';
import { OverviewPage } from './OverviewPage';
import { AdversaryPage } from './AdversaryPage';

type SectionId = 'overview' | 'instructions' | 'controlsMapping' | 'adversary';
interface SectionConfig { id: SectionId; label: string; }

export function JobDetail(){
  const { currentJob, jobDetails, refreshJobDetails, setCurrentJob, pushLog } = useJob();
  const [status, setStatus] = useState<string>('');
  const [activeSection, setActiveSection] = useState<SectionId>('instructions');
  const [isRunning, setIsRunning] = useState(false);

  const sections = useMemo<SectionConfig[]>(() => ([
    { id: 'instructions', label: 'Agent Deployment' },
    { id: 'controlsMapping', label: 'Controls & Mapping' },
    { id: 'overview', label: 'Overview' },
    { id: 'adversary', label: 'Adversary & Operation' },

  ]), []);

  async function refreshAll(){
    await refreshJobDetails();
  }

  useEffect(()=>{ refreshAll(); },[currentJob]);
  useEffect(()=>{ if(jobDetails?.status) setStatus(jobDetails.status); },[jobDetails]);

  async function runJob(){
    if(!currentJob || isRunning) return;
    setIsRunning(true);
    try{
      await apiPost(`/jobs/run`, { job_id: currentJob });
      pushLog('Run requested');
      await refreshAll();
    }catch(e:any){ pushLog('Run failed: '+e.message); }
    finally { setIsRunning(false); }
  }

  function renderSection(){
    switch(activeSection){
      case 'overview':
        return <OverviewPage />;
      case 'controlsMapping':
        return <ControlsMappingPage onProceedOverview={()=>setActiveSection('overview')} />;
      case 'adversary':
        return <AdversaryPage />;
      default:
        return null;
    }
  }

  return (
    <div className="job-detail job-detail--with-nav">
      <aside className="job-side-nav">
        <div>
          <button className="brand-link" onClick={()=>setCurrentJob(undefined)}>
            <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="brand-icon">
              <path d="M4 12L20 12" />
              <path d="M10 18L4 12L10 6" />
            </svg>
            <div>
              <h3 className="brand-title" style={{ fontSize: '1rem', margin: 0 }}>Jobs History</h3>
            </div>
          </button>
          <nav>
            {sections.map((section: SectionConfig) => (
              <button
                key={section.id}
                className={`sidebar-link${activeSection === section.id ? ' active' : ''}`}
                onClick={() => setActiveSection(section.id as typeof activeSection)}
              >
                {section.label}
              </button>
            ))}
          </nav>
        </div>
        <div className="sidebar-footer">
          <p className="footer-title">Current Job:</p>
          <p className="footer-subtitle">{jobDetails?.friendly_name || 'Unnamed Job'}</p>
          <p className="footer-subtitle" style={{ marginTop: '.25rem' }}>Status: {status || '—'}</p>
        </div>
      </aside>

      <section className="job-detail-content">
        {activeSection === 'instructions' ? (
          <AgentInstruction
            status={status}
            onRunJob={runJob}
            isRunning={isRunning}
            onNavigateControls={() => setActiveSection('controlsMapping')}
          />
        ) : renderSection()}
      </section>
    </div>
  );
}

