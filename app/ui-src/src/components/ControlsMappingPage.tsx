import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useJob } from '../state/JobContext';
import { apiGet, apiPost } from '../api/client';

interface Technique {
  tid?: string;
  name?: string;
  description?: string;
  domain?: string;
  type?: string;
  source?: string;
  reason?: string;
}

interface Control { id?: string; name?: string; description?: string; mapped?: Technique[]; }

interface ControlsMappingPageProps {
  onProceedOverview?: () => void;
}

export function ControlsMappingPage({ onProceedOverview }: ControlsMappingPageProps){
  const { currentJob, pushLog, jobDetails, refreshJobDetails } = useJob();
  const [controls, setControls] = useState<Record<string, Control>>({});
  const [selectedKey, setSelectedKey] = useState<string>('');
  const [pendingDelete, setPendingDelete] = useState<Set<string>>(new Set());
  const [pendingTechDelete, setPendingTechDelete] = useState<Set<string>>(new Set());
  const [showAddControl, setShowAddControl] = useState(false);
  const [newControl, setNewControl] = useState({ key: '', name: '', description: '' });
  const [controlError, setControlError] = useState<string>('');
  const [newTechnique, setNewTechnique] = useState({ tid: '', name: '', reason: '' });
  const [loading, setLoading] = useState(false);
  const [savingAction, setSavingAction] = useState<'map' | 'save' | null>(null);
  const [viewMode, setViewMode] = useState<'controls' | 'techniques'>('controls');
  const [techModalOpen, setTechModalOpen] = useState(false);
  const [techDetail, setTechDetail] = useState<{
    tid: string;
    name?: string;
    description?: string;
    domain?: string;
    type?: string;
    source?: string;
    reason?: string;
    control: string;
  } | null>(null);

  const controlEntries = useMemo<[string, Control][]>(() => Object.entries(controls) as [string, Control][], [controls]);
  const selectedControl = selectedKey ? controls[selectedKey] : undefined;
  const selectedTechniques: Technique[] = Array.isArray(selectedControl?.mapped)
    ? (selectedControl?.mapped as Technique[])
    : [];

  const getTechniqueId = useCallback((controlKey: string, index: number, tech?: Technique) => {
    const safeKey = controlKey || `ctrl-${index}`;
    const tid = (tech?.tid || '').trim();
    if(tid) return `${safeKey}::${tid}`;
    return `${safeKey}::idx-${index}`;
  }, []);

  useEffect(() => { refreshControls(); }, [currentJob]);
  useEffect(() => { if(currentJob) refreshJobDetails(); }, [currentJob, refreshJobDetails]);

  useEffect(() => {
    if(selectedKey && controls[selectedKey]) return;
    const first = Object.keys(controls)[0] || '';
    setSelectedKey(first);
  }, [controls, selectedKey]);

  async function refreshControls(){
    if(!currentJob) return;
    setLoading(true);
    try{
      const data = await apiGet<{controls: Record<string, Control>}>(`/jobs/${currentJob}/controls`);
      const incoming = data.controls || {};
      setControls(incoming);
      setSelectedKey(Object.keys(incoming)[0] || '');
      setPendingDelete(new Set());
      setPendingTechDelete(new Set());
    }catch(e:any){
      pushLog('Controls mapping load failed: '+e.message);
    }finally{ setLoading(false); }
  }

  function toggleDelete(key: string){
    setPendingDelete((prev: Set<string>) => {
      const next = new Set(prev);
      if(next.has(key)) next.delete(key); else next.add(key);
      return next;
    });
  }

  function toggleTechniqueDelete(id: string){
    if(!id) return;
    setPendingTechDelete((prev: Set<string>) => {
      const next = new Set(prev);
      if(next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  }

  function handleAddControl(ev: React.FormEvent){
    ev.preventDefault();
    const key = newControl.key.trim();
    if(!key){
      setControlError('Control key required');
      pushLog('Control key required');
      return;
    }
    if(!/^[A-Za-z0-9_]+$/.test(key)){
      setControlError('Control key must use only letters, numbers, and underscore.');
      pushLog('Control key must use only letters, numbers, and underscore.');
      return;
    }
    setControlError('');
    setControls((prev: Record<string, Control>) => ({
      ...prev,
      [key]: {
        // id: key,
        name: newControl.name || key,
        description: newControl.description || 'Custom security control',
        mapped: [],
      },
    }));
    setSelectedKey(key);
    setPendingDelete((prev: Set<string>) => { const next = new Set(prev); next.delete(key); return next; });
    setNewControl({ key: '', name: '', description: '' });
    setShowAddControl(false);
  }

  function handleAddTechnique(ev: React.FormEvent){
    ev.preventDefault();
    if(!selectedKey){ pushLog('Select a control first'); return; }
    const tid = newTechnique.tid.trim();
    if(!tid){ pushLog('Technique ID required'); return; }
    let insertedTechId = '';
    setControls((prev: Record<string, Control>) => {
      const copy = { ...prev } as Record<string, Control>;
      const base = copy[selectedKey] || { mapped: [] };
      const mapped = Array.isArray(base.mapped) ? [...base.mapped] : [];
      const existingIndex = mapped.findIndex(t => (t.tid||'') === tid);
      if(existingIndex >= 0){
        insertedTechId = getTechniqueId(selectedKey, existingIndex, mapped[existingIndex]);
      }else{
        mapped.push({
          tid,
          name: newTechnique.name || tid,
          type: 'technique',
          domain: 'ICS',
          source: 'user input',
          reason: newTechnique.reason || undefined,
        });
        insertedTechId = getTechniqueId(selectedKey, mapped.length - 1, mapped[mapped.length - 1]);
      }
      copy[selectedKey] = { ...base, mapped };
      return copy;
    });
    if(insertedTechId){
      setPendingTechDelete((prev: Set<string>) => { const next = new Set(prev); next.delete(insertedTechId); return next; });
    }
    // Give the user immediate feedback; persistence happens via Save Techniques.
    pushLog(`Technique ${tid} added to control ${selectedKey}.`);
    setNewTechnique({ tid: '', name: '', reason: '' });
  }

  function openTechModal(key: string){
    setSelectedKey(key);
    setTechModalOpen(true);
  }

  function closeTechModal(){
    setTechModalOpen(false);
    setNewTechnique({ tid: '', name: '', reason: '' });
  }

  function handleBackdropClick(ev: React.MouseEvent<HTMLDivElement>){
    if(ev.target === ev.currentTarget){
      closeTechModal();
    }
  }

  function buildSanitizedControls(){
    const next: Record<string, Control> = {};
    for(const [key, ctrl] of Object.entries(controls) as [string, Control][]){
      if(pendingDelete.has(key)) continue;
      const mapped = Array.isArray(ctrl.mapped)
        ? (ctrl.mapped as Technique[]).filter((t: Technique, idx: number) => !pendingTechDelete.has(getTechniqueId(key, idx, t)))
        : [];
      next[key] = { ...ctrl, mapped };
    }
    return next;
  }

  async function handleMapToAttack(){
    if(!currentJob){ pushLog('Select a job before mapping.'); return; }
    const payload = buildSanitizedControls();
    setSavingAction('map');
    try{
      await apiPost(`/jobs/${currentJob}/controls/update`, { controls: payload });
      await apiPost(`/jobs/${currentJob}/mapping/update`, { controls: payload});
      await apiPost(`/jobs/${currentJob}/controls/send-to-mapper`, {});
      pushLog('Controls sent to mapper');
      setControls(payload);
      setPendingDelete(new Set());
      setPendingTechDelete(new Set());
      await refreshJobDetails();
    }catch(e:any){
      pushLog('Map to ATT&CK failed: '+e.message);
    }finally{ setSavingAction(null); }
  }

  async function handleSaveTechniques(){
    if(!currentJob){ pushLog('Select a job before saving.'); return; }
    const payload = buildSanitizedControls();
    setSavingAction('save');
    try{
      await apiPost(`/jobs/${currentJob}/mapping/update`, { controls: payload});
      pushLog('Techniques saved to backend');
      setControls(payload);
      setPendingDelete(new Set());
      setPendingTechDelete(new Set());
    }catch(e:any){
      pushLog('Save techniques failed: '+e.message);
    }finally{ setSavingAction(null); }
  }

  const flattenedTechniques = useMemo(() => {
    const rows: Array<{
      id: string;
      control: string;
      controlKey: string;
      tid: string;
      name?: string;
      description?: string;
      domain?: string;
      type?: string;
      source?: string;
      reason?: string;
      isPending: boolean;
    }> = [];
    for(const [key, ctrl] of controlEntries){
      if(pendingDelete.has(key)) continue;
      const mapped = Array.isArray(ctrl.mapped) ? ctrl.mapped : [];
      mapped.forEach((tech: Technique, idx: number) => {
        const id = getTechniqueId(key, idx, tech);
        const displayTid = tech.tid || `tech-${idx+1}`;
        rows.push({
          id,
          controlKey: key,
          control: ctrl.name || key,
          tid: displayTid,
          name: tech.name,
          description: tech.description,
          domain: tech.domain,
          type: tech.type,
          source: tech.source,
          reason: tech.reason,
          isPending: pendingTechDelete.has(id),
        });
      });
    }
    return rows;
  }, [controlEntries, getTechniqueId, pendingDelete, pendingTechDelete]);

  const canProceed = ((jobDetails?.status || '').toLowerCase().includes('mapped'));
  const isTechListEmpty = flattenedTechniques.length === 0;
  const pendingCount = pendingDelete.size + pendingTechDelete.size;
  const jobStatusLabel = jobDetails?.status || 'Unknown';
  const isSaving = savingAction !== null;
  const normalizedStatus = jobStatusLabel.toLowerCase();
  const controlsEmptyMessage = (() => {
    if(!currentJob) return 'Select a job to view extracted security controls.';
    if(normalizedStatus.includes('parsing')){
      return 'System is still extracting the controls from the uploaded standard.';
    }
    return 'No controls available yet. Trigger parsing or add a control manually.';
  })();
  const techniquesEmptyMessage = (() => {
    if(!currentJob) return 'Select a job to view mapped techniques.';
    if(normalizedStatus.includes('parsing')){
      return 'System has not extracted the controls yet, so techniques are unavailable.';
    }
    if(normalizedStatus.includes('mapping')){
      return 'System is mapping the extracted security controls to ATT&CK techniques. Check back shortly.';
    }
    return 'No techniques available. Run mapping once controls are ready.';
  })();

  return (
    <div className="controls-mapping-page">
      <header className="controls-mapping-header">
        <div>
          <h2>Security Controls & Mapped Techniqeus</h2>
          <p className="header-status">{`Current status: ${jobStatusLabel}`}</p>
        </div>
      </header>

      <div className="controls-toolbar">
        <div className="view-toggle" role="group" aria-label="View mode">
          <button
            type="button"
            className={viewMode === 'controls' ? 'toggle active' : 'toggle'}
            onClick={()=>setViewMode('controls')}
          >Controls</button>
          <button
            type="button"
            className={viewMode === 'techniques' ? 'toggle active' : 'toggle'}
            onClick={()=>setViewMode('techniques')}
          >Techniques</button>
        </div>
        <div className="toolbar-actions">
          <button className="btn-secondary" onClick={refreshControls} disabled={loading}>{loading ? 'Refreshing…' : 'Refresh'}</button>
          <button className="btn-secondary" onClick={()=>setShowAddControl((s: boolean)=>!s)}>
            {showAddControl ? 'Cancel Manual Control' : '+ Add Manual Control'}
          </button>
          <button className="btn-secondary" onClick={handleSaveTechniques} disabled={isSaving || !currentJob}>
            {savingAction === 'save' ? 'Saving…' : 'Save Techniques'}
          </button>
          <button className="btn-primary" onClick={handleMapToAttack} disabled={isSaving || (!controlEntries.length) || !currentJob}>
            {savingAction === 'map' ? 'Mapping…' : 'Map to ATT&CK'}
          </button>
        </div>
      </div>

      {showAddControl && (
        <form className="add-control-form" onSubmit={handleAddControl}>
          <input
            placeholder="Control key (e.g. CTRL_4)"
            value={newControl.key}
            onChange={e=>{ setNewControl({...newControl, key: e.target.value}); setControlError(''); }}
          />
          <input
            placeholder="Title"
            value={newControl.name}
            onChange={e=>{ setNewControl({...newControl, name: e.target.value}); setControlError(''); }}
          />
          <textarea
            placeholder="Description"
            value={newControl.description}
            onChange={e=>{ setNewControl({...newControl, description: e.target.value}); setControlError(''); }}
          />
          {controlError && <div className="form-error">{controlError}</div>}
          <button className="btn-primary" type="submit">Save Control</button>
        </form>
      )}

      {viewMode === 'controls' && (
        <section className="controls-panel full-width">
          <div className="panel-heading">
            <div>
              <p className="panel-kicker">Extracted security controls</p>
              <h3>{controlEntries.length} Security Controls</h3>
            </div>
            {pendingDelete.size > 0 && <span className="pending-indicator">{pendingDelete.size} pending removal</span>}
          </div>

          <ul className="controls-list full-width">
            {controlEntries.map(([key, ctrl], idx) => {
              const isDeleted = pendingDelete.has(key);
              return (
                <li key={key} className={`control-item${isDeleted ? ' pending-delete' : ''}`}>
                  <button type="button" className="control-body" onClick={()=>openTechModal(key)}>
                    <span className="control-index">{idx+1}</span>
                    <div className="control-copy">
                      <p className="control-title">{ctrl.name || key}</p>
                      <p className="control-desc">{ctrl.description || 'No description provided.'}</p>
                      <p className="control-meta">{(ctrl.mapped || []).length} mapped techniques</p>
                    </div>
                  </button>
                  <button className="control-delete" onClick={(e: React.MouseEvent<HTMLButtonElement>)=>{ e.stopPropagation(); toggleDelete(key); }}>
                    {isDeleted ? 'Undo' : 'Remove'}
                  </button>
                </li>
              );
            })}
            {controlEntries.length === 0 && (
              <li className="empty-state">{controlsEmptyMessage}</li>
            )}
          </ul>
        </section>
      )}

      {viewMode === 'techniques' && (
        <section className="techniques-panel full-width">
          <div className="panel-heading">
            <div>
              <p className="panel-kicker">Mapped Techniques</p>
              <h3>{flattenedTechniques.length} Mapped Techniques</h3>
            </div>
            {pendingTechDelete.size > 0 && <span className="pending-indicator">{pendingTechDelete.size} pending removal</span>}
          </div>
          {isTechListEmpty ? (
            <div className="empty-state">{techniquesEmptyMessage}</div>
          ) : (
            <div className="techniques-table" role="table">
              <div className="techniques-table-header" role="row">
                <span role="columnheader">ID</span>
                <span role="columnheader">Technique</span>
                <span role="columnheader">Control / Actions</span>
              </div>
              {flattenedTechniques.map(row => {
                const isRemoved = pendingTechDelete.has(row.id);
                return (
                  <div
                    key={row.id}
                    className={`techniques-table-row${isRemoved ? ' pending-delete' : ''}`}
                    role="row"
                    onClick={() => setTechDetail(row)}
                  >
                    <span role="cell" className="tech-row-tid">{row.tid}</span>
                    <span role="cell">{row.name || row.description || '—'}</span>
                    <span role="cell" className="tech-row-actions">
                      <span className="tech-row-control">{row.control}</span>
                      <button
                        type="button"
                        className="tech-row-action-btn"
                        onClick={(e)=>{ e.stopPropagation(); toggleTechniqueDelete(row.id); }}
                      >
                        {isRemoved ? 'Undo' : 'Remove'}
                      </button>
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      )}

      <div className="controls-mapping-footer">
        <div className="footer-meta">
          <p>Job status: {jobStatusLabel}</p>
          {pendingCount > 0 && <p>{pendingCount} unsaved edits</p>}
        </div>
        <button className="btn-primary proceed-btn" type="button" onClick={onProceedOverview} disabled={!canProceed}>
          Proceed to Overview →
        </button>
      </div>

      {techModalOpen && selectedControl && (
        <div className="tech-modal-backdrop" role="dialog" aria-modal="true" onClick={handleBackdropClick}>
          <div className="tech-modal">
            <header className="tech-modal-header">
              <div>
                <p className="panel-kicker">Control</p>
                <h3>{selectedControl.name || selectedKey}</h3>
                <p>{selectedControl.description}</p>
              </div>
              <button className="btn-secondary" onClick={closeTechModal}>Close</button>
            </header>
            <section className="tech-modal-body">
              <h4>Mapped Techniques</h4>
              <div className="tech-list" role="list">
                {selectedTechniques.length === 0 && <div className="empty-state">No mapping yet. Add a technique below.</div>}
                {selectedTechniques.map((tech, idx) => {
                  const techId = getTechniqueId(selectedKey, idx, tech);
                  const tid = tech.tid || `tech-${idx+1}`;
                  const isRemoved = pendingTechDelete.has(techId);
                  return (
                    <div key={techId} className={`tech-pill${isRemoved ? ' pending-delete' : ''}`}>
                      <div>
                        <p className="tech-id">{tid}</p>
                        <p className="tech-name">{tech.name || 'Unnamed Technique'}</p>
                        {tech.description && <p className="tech-desc">{tech.description}</p>}
                      </div>
                      <button className="pill-action" type="button" onClick={()=>toggleTechniqueDelete(techId)}>
                        {isRemoved ? 'Undo' : 'Remove'}
                      </button>
                    </div>
                  );
                })}
              </div>

              <form className="add-tech-form" onSubmit={handleAddTechnique}>
                <input placeholder="Technique ID" value={newTechnique.tid} onChange={e=>setNewTechnique({...newTechnique, tid: e.target.value})} />
                <input placeholder="Technique name" value={newTechnique.name} onChange={e=>setNewTechnique({...newTechnique, name: e.target.value})} />
                <input placeholder="Reason (why this technique applies)" value={newTechnique.reason} onChange={e=>setNewTechnique({...newTechnique, reason: e.target.value})} />
                <button className="btn-primary" type="submit">+ Add Technique</button>
              </form>
            </section>
          </div>
        </div>
      )}

      {techDetail && (
        <div className="tech-modal-backdrop" role="dialog" aria-modal="true" onClick={()=>setTechDetail(null)}>
          <div className="tech-modal" onClick={e=>e.stopPropagation()}>
            <header className="tech-modal-header">
              <div>
                <p className="panel-kicker">Technique details</p>
                <h3>Name: {techDetail.name || null}</h3>
                <p className="tech-id">Tid: {techDetail.tid}</p>
                <p className="tech-row-control"><strong>Requirement:</strong> {techDetail.control}</p>
              </div>
              <button className="btn-secondary" onClick={()=>setTechDetail(null)}>Close</button>
            </header>
            <section className="tech-modal-body">
              {techDetail.domain && (
                <p className="tech-meta"><strong>Domain:</strong> {techDetail.domain}</p>
              )}
              {techDetail.type && (
                <p className="tech-meta"><strong>Type:</strong> {techDetail.type}</p>
              )}
              {techDetail.source && (
                <p className="tech-meta"><strong>Source:</strong> {techDetail.source}</p>
              )}
              {techDetail.reason && (
                <p className="tech-desc"><strong>Reason:</strong> {techDetail.reason}</p>
              )}
              {!techDetail.reason && techDetail.description && (
                <p className="tech-desc">{techDetail.description}</p>
              )}
            </section>
          </div>
        </div>
      )}
    </div>
  );
}
