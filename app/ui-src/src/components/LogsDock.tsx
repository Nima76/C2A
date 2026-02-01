import React, { useState } from 'react';
import { useJob } from '../state/JobContext';

export function LogsDock(){
  const { log } = useJob();
  const [collapsed, setCollapsed] = useState(true);
  return (
    <div className={`logs-dock${collapsed? ' collapsed':''}`}>
      <div className="logs-dock-header">
        <div className="row small-gap">
          <strong>Logs</strong>
          <span className="badge">{log.length}</span>
        </div>
        <button className="ghost" onClick={()=>setCollapsed(!collapsed)}>{collapsed? 'Expand' : 'Collapse'}</button>
      </div>
      {!collapsed && (
        <div className="logs-dock-body">
          {log.length===0 && <div className="muted">No logs yet.</div>}
          {log.map((l: string, i: number)=> <div key={i}>{l}</div>)}
        </div>
      )}
    </div>
  );
}
