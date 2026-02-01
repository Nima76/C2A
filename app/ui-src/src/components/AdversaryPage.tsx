import React, { useEffect, useState } from 'react';
import { useJob } from '../state/JobContext';
import { apiPatch, apiPost } from '../api/client';

export function AdversaryPage() {
  const { currentJob, jobDetails, refreshJobDetails, pushLog } = useJob();
  const [selectedPlanner, setSelectedPlanner] = useState<string>('');
  const [selectedSource, setSelectedSource] = useState<string>('');
  const [selectedObjective, setSelectedObjective] = useState<string>('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (jobDetails?.details?.operation_config) {
      setSelectedPlanner(jobDetails.details.operation_config.planner_id || '');
      setSelectedSource(jobDetails.details.operation_config.source_id || '');
      setSelectedObjective(jobDetails.details.operation_config.objective_id || '');
    }
  }, [jobDetails]);

  const saveConfig = async () => {
    if (!currentJob) return;
    try {
      await apiPatch(`/jobs/${currentJob}/operation-config`, { 
        planner_id: selectedPlanner, 
        source_id: selectedSource,
        objective_id: selectedObjective
      });
      pushLog('Operation config saved');
      refreshJobDetails();
    } catch (e: any) {
      pushLog('Failed to save config: ' + e.message);
    }
  };

  const createAdversary = async () => {
    if (!currentJob) return;
    setLoading(true);
    try {
      await saveConfig();
      await apiPost(`/jobs/${currentJob}/create-adversary`, {});
      pushLog('Adversary creation requested');

      for (let i = 0; i < 5; i++) {
        await new Promise(r => setTimeout(r, 1000));
        await refreshJobDetails();
      }
    } catch (e: any) {
      pushLog('Failed to create adversary: ' + e.message);
    } finally {
      setLoading(false);
    }
  };

  const approveJob = async () => {
    if (!currentJob) return
    setLoading(true);
    try {
      await apiPost(`/jobs/${currentJob}/approve`, {});
      pushLog('Job has been approved');
      refreshJobDetails();
    } catch (e: any) {
      pushLog("Failed to approve job: " + e.message);
    } finally {
      setLoading(false);
    }
  }

  const status = jobDetails?.status || '';
  const operationRunning = status === 'executing' || status === 'started' || status === 'submitted';

  return (
    <div style={{padding:'1.5rem', display:'flex', flexDirection:'column', gap:'1.5rem'}}>
      <div style={{borderBottom:'1px solid var(--border)', paddingBottom:'.5rem'}}>
        <h3 style={{fontSize:'1.25rem', fontWeight:'bold', margin:0}}>Adversary & Operation</h3>
      </div>
      

      <div className="row small-gap">
        <button className="btn-primary" 
           style={{
             background: (loading || operationRunning) ? '#ccc' : '#5aa9ff',
             cursor: (loading || operationRunning) ? 'not-allowed' : 'pointer',
           }}
          onClick={createAdversary}
          disabled={loading || operationRunning}
        >
          <span>Create / Update Adversary</span>
        </button>

      </div>

      {jobDetails?.adversary && jobDetails.adversary.adversary_id && (
        <div style={{
          background: 'linear-gradient(180deg, var(--panel), var(--panel-2))',
          border: '1px solid var(--border)',
          borderRadius: '12px',
          boxShadow: '0 4px 16px var(--shadow)',
          display: 'flex',
          flexDirection: 'column',
          marginTop: '2rem',
          padding: 0,
          overflow: 'hidden',
          gap: 0
        }}>
          <div style={{background:'rgba(255,255,255,0.05)', padding:'1rem 1.5rem', borderBottom:'1px solid var(--border)', display:'flex', alignItems:'center', gap:'.75rem'}}>
            <div style={{height:'2.5rem', width:'2.5rem', borderRadius:'50%', background:'rgba(59, 130, 246, 0.2)', display:'flex', alignItems:'center', justifyContent:'center', fontSize:'1.25rem'}}>
              🛡️
            </div>
            <div>
              <h4 style={{margin:0, fontSize:'1.1rem', fontWeight:'bold', color:'var(--text)'}}>Adversary Profile</h4>
              <p style={{margin:0, fontSize:'.85rem', color:'var(--muted)'}}>Active configuration details</p>
            </div>
          </div>
          
          <div style={{padding:'1.5rem', display:'grid', gridTemplateColumns:'repeat(auto-fit, minmax(200px, 1fr))', gap:'1.5rem'}}>
            <div style={{display:'flex', flexDirection:'column'}}>
              <span style={{fontSize:'.75rem', fontWeight:600, color:'var(--muted)', textTransform:'uppercase', letterSpacing:'0.05em', marginBottom:'.25rem'}}>Adversary ID</span>
              <span style={{fontFamily:'monospace', fontSize:'.9rem', color:'var(--text)', background:'rgba(0,0,0,0.2)', padding:'.5rem', borderRadius:'4px', border:'1px solid var(--border)', wordBreak:'break-all'}}>
                {jobDetails.adversary.adversary_id}
              </span>
            </div>
            
            <div style={{display:'flex', flexDirection:'column'}}>
              <span style={{fontSize:'.75rem', fontWeight:600, color:'var(--muted)', textTransform:'uppercase', letterSpacing:'0.05em', marginBottom:'.25rem'}}>Name</span>
              <span style={{fontSize:'1.1rem', fontWeight:500, color:'var(--text)'}}>
                {jobDetails.adversary.name}
              </span>
            </div>
            
            <div style={{display:'flex', flexDirection:'column'}}>
              <span style={{fontSize:'.75rem', fontWeight:600, color:'var(--muted)', textTransform:'uppercase', letterSpacing:'0.05em', marginBottom:'.25rem'}}>Abilities Count</span>
              <div style={{display:'flex', alignItems:'center', gap:'.5rem'}}>
                <span style={{fontSize:'1.5rem', fontWeight:'bold', color:'var(--accent)'}}>
                  {jobDetails.adversary.ability_ids?.length || 0}
                </span>
                <span style={{fontSize:'.9rem', color:'var(--muted)'}}>abilities</span>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
