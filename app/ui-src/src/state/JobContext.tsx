import React, { createContext, useContext, useState, useCallback } from 'react';
import { apiGet } from '../api/client';

export interface JobDetails { job_id: string; status?: string; agent?: any; standard?: any; details?: any; adversary?: any; friendly_name?: string; payload?: any; }

interface JobContextShape {
  currentJob?: string;
  setCurrentJob: (id?: string)=>void;
  jobDetails?: JobDetails;
  refreshJobDetails: ()=>Promise<void>;
  log: string[];
  pushLog: (m: string)=>void;
}

const JobContext = createContext<JobContextShape | undefined>(undefined);

export function JobProvider({ children }: { children: React.ReactNode }){
  const [currentJob, setCurrentJob] = useState<string|undefined>();
  const [jobDetails, setJobDetails] = useState<JobDetails|undefined>();
  const [log, setLog] = useState<string[]>([]);

  const pushLog = useCallback((m:string)=>{ setLog(l=>[`${new Date().toISOString()} ${m}`,...l]); },[]);
  const refreshJobDetails = useCallback(async()=>{
    if(!currentJob) return; try { const d = await apiGet<JobDetails>(`/jobs/${currentJob}/details`); setJobDetails(d); pushLog('Details refreshed'); } catch(e:any){ pushLog('Details failed: '+e.message); }
  },[currentJob,pushLog]);

  return <JobContext.Provider value={{ currentJob, setCurrentJob, jobDetails, refreshJobDetails, log, pushLog }}>{children}</JobContext.Provider>
}

export function useJob(){
  const ctx = useContext(JobContext); if(!ctx) throw new Error('useJob must be inside JobProvider'); return ctx;
}
