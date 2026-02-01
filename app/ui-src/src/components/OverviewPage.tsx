import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useJob } from '../state/JobContext';
import { apiGet, apiPost } from '../api/client';

export type AbilityStatus = 'compatible' | 'incompatible' | 'forbidden' | 'not-available';

interface ExecutorInfo {
  name?: string;
  platform?: string;
  command?: string;
  requires_admin?: boolean;
  persistence?: boolean;
  [key: string]: any;
}

interface AbilityCardData {
  id: string;
  ability_id?: string;
  tid: string;
  name: string;
  description: string;
  status: AbilityStatus;
  platforms: string[];
  command: string;
  options: { label: string; enabled: boolean }[];
  raw?: any;
  executors: ExecutorInfo[];
}

interface ExecutorFormState {
  executor: string;
  platform: string;
  command: string;
}

interface CreateAbilityFormState {
  name: string;
  tactic: string;
  technique_id: string;
  technique_name: string;
  description: string;
  executor: string;
  platform: string;
  command: string;
}

type OverviewPayloadRow = {
  tid?: string;
  ability_id?: string;
  name?: string;
  description?: string;
  executor?: any;
  status?: string;
  command?: string;
  deleted?: boolean;
  order?: number;
  [key: string]: any;
};

const STATUS_LABEL: Record<AbilityStatus, string> = {
  compatible: 'Compatible',
  incompatible: 'Incompatible',
  forbidden: 'Forbidden',
  'not-available': 'Not Available',
};

const STATUS_CLASS: Record<AbilityStatus, string> = {
  compatible: 'status-pill success',
  incompatible: 'status-pill warning',
  forbidden: 'status-pill danger',
  'not-available': 'status-pill neutral',
};


function normalizeStatus(source?: string): AbilityStatus {
  if(!source) return 'compatible';
  const value = source.toLowerCase();
  if(value.includes('forbidden')) return 'forbidden';
  if(value.includes('incompatible') || value.includes('not compatible') || value.includes('not-compatible')) return 'incompatible';
  if(value.includes('not available') || value.includes('not-available')) return 'not-available';
  return 'compatible';
}

function normalizeExecutors(raw: any): ExecutorInfo[] {
  if(Array.isArray(raw)) return raw.map((ex: any) => ({ ...ex }));
  if(raw) return [{ ...raw }];
  return [];
}

function extractPlatforms(executors: ExecutorInfo[], fallback?: any): string[] {
  const fromExecutors = executors.flatMap((ex: ExecutorInfo) => {
    const value = ex?.platform || ex?.platforms;
    if(Array.isArray(value)) return value;
    if(typeof value === 'string' && value.trim()) return [value];
    return [];
  });
  if(fromExecutors.length) return Array.from(new Set(fromExecutors));
  if(Array.isArray(fallback)) return fallback as string[];
  if(typeof fallback === 'string' && fallback) return [fallback];
  return [];
}

function buildOverviewPayload(abilities: AbilityCardData[], pendingDelete: Set<string>): OverviewPayloadRow[] {
  return abilities.map((ability: AbilityCardData, index: number) => {
    const raw = ability.raw || {};
    const executorPayload = ability.executors?.length ? ability.executors : raw.executor;
    return {
      ...raw,
      tid: ability.tid,
      ability_id: ability.ability_id || raw.ability_id || ability.id,
      name: ability.name,
      description: ability.description,
      executor: executorPayload,
      status: ability.status,
      command: ability.command,
      platforms: ability.platforms,
      deleted: pendingDelete.has(ability.id) || raw.deleted || false,
      order: index,
    };
  });
}

function formatExecutorLabel(ex: ExecutorInfo, idx: number): string {
  return ex?.name || ex?.platform || `Executor ${idx + 1}`;
}

export function OverviewPage(){
  const { currentJob, pushLog, jobDetails } = useJob();
  const [abilities, setAbilities] = useState<AbilityCardData[]>([]);
  const [loading, setLoading] = useState(false);
  const [loadingMode, setLoadingMode] = useState<'refresh' | 'rebuild' | null>(null);
  const [selectedId, setSelectedId] = useState('');
  const [pendingDelete, setPendingDelete] = useState<Set<string>>(new Set());
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [jsonExpanded, setJsonExpanded] = useState(false);
  const [modalExecutorIndex, setModalExecutorIndex] = useState(0);
  const [saving, setSaving] = useState(false);
  const [executorFormVisible, setExecutorFormVisible] = useState(false);
  const [executorForm, setExecutorForm] = useState<ExecutorFormState>({ executor: '', platform: '', command: '' });
  const [executorSaving, setExecutorSaving] = useState(false);
  const [isCreateAbilityModalOpen, setIsCreateAbilityModalOpen] = useState(false);
  const [createAbilityForm, setCreateAbilityForm] = useState<CreateAbilityFormState>({
    name: '',
    tactic: '',
    technique_id: '',
    technique_name: '',
    description: '',
    executor: '',
    platform: '',
    command: '',
  });
  const [createAbilitySource, setCreateAbilitySource] = useState<AbilityCardData | null>(null);
  const [creatingAbility, setCreatingAbility] = useState(false);
  const [rebuildPending, setRebuildPending] = useState(false);
  const dragIndex = useRef<number | null>(null);
  const [dragOverIndex, setDragOverIndex] = useState<number | null>(null);
  const pendingOverviewPoll = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [hasChanges, setHasChanges] = useState(false);
  const [aiReorderLoading, setAiReorderLoading] = useState(false);
  const [aiModal, setAiModal] = useState<{open:boolean, mode:'create'|'transform', loading:boolean, suggestion:any|null}>({open:false, mode:'create', loading:false, suggestion:null});

  const selectedAbility = useMemo(() => abilities.find((a: AbilityCardData) => a.id === selectedId), [abilities, selectedId]);
  const selectedExecutor = useMemo(() => {
    if(!selectedAbility) return null;
    return selectedAbility.executors?.[modalExecutorIndex] || selectedAbility.executors?.[0] || null;
  }, [selectedAbility, modalExecutorIndex]);
  const selectedCommand = selectedExecutor?.command || selectedAbility?.command || 'No command available.';

  useEffect(() => { fetchOverview(); }, [currentJob]);
  useEffect(() => () => { if(pendingOverviewPoll.current){ clearTimeout(pendingOverviewPoll.current); } }, []);
  useEffect(() => {
    if(isModalOpen && !selectedAbility){
      setIsModalOpen(false);
    }
  }, [isModalOpen, selectedAbility]);

  useEffect(() => {
    if(!isModalOpen){ setJsonExpanded(false); }
  }, [isModalOpen]);

  useEffect(() => {
    if(!selectedAbility){
      setModalExecutorIndex(0);
      return;
    }
    setModalExecutorIndex(0);
  }, [selectedAbility]);

  useEffect(() => {
    if(!selectedAbility || !isModalOpen){
      setExecutorFormVisible(false);
      setExecutorForm({ executor: '', platform: '', command: '' });
    }
  }, [selectedAbility, isModalOpen]);

  async function fetchOverview(forceRebuild = false, isRetry = false){
    if(!currentJob) return;
    if(pendingOverviewPoll.current){
      clearTimeout(pendingOverviewPoll.current);
      pendingOverviewPoll.current = null;
    }
    if(forceRebuild && !isRetry){
      setRebuildPending(true);
    }
    if(!isRetry){
      setLoading(true);
      setLoadingMode(forceRebuild ? 'rebuild' : 'refresh');
    }
    let releaseLoading = true;
    try{
      const path = forceRebuild ? `/jobs/${currentJob}/techniques-overview?rebuild=true` : `/jobs/${currentJob}/techniques-overview`;
      const data = await apiGet<{ technique_overview?: any[]; status?: string }>(path);
      if(data?.status === 'Pending building overview'){
        releaseLoading = false;
        if(!isRetry){ pushLog('Waiting for CALDERA to finish building the overview…'); }
        pendingOverviewPoll.current = setTimeout(() => fetchOverview(false, true), 2500);
        return;
      }
      if(forceRebuild && data?.status === 'Rebuild requested'){
        releaseLoading = false;
        if(!isRetry){ pushLog('Rebuild requested. Waiting for CALDERA to finish building the overview…'); }
        setAbilities([]);
        setPendingDelete(new Set());
        setSelectedId('');
        setIsModalOpen(false);
        setJsonExpanded(false);
        setModalExecutorIndex(0);
        setHasChanges(false);
        setRebuildPending(true);
        pendingOverviewPoll.current = setTimeout(() => fetchOverview(false, true), 2500);
        return;
      }
      const hasOverview = Array.isArray(data?.technique_overview) && data.technique_overview.length > 0;
      if(rebuildPending && !hasOverview && !data?.status){
        releaseLoading = false;
        pendingOverviewPoll.current = setTimeout(() => fetchOverview(false, true), 2500);
        return;
      }
      const mapped: AbilityCardData[] = (data.technique_overview || []).map((row, idx) => {
        const executorList = normalizeExecutors(row.executor);
        const primaryExecutor = executorList[0] || row.executor || {};
        const command = primaryExecutor?.command || row.command || '';
        const platforms = extractPlatforms(executorList, row.platforms);
        return {
          id: row.ability_id || `${row.tid}-${idx}`,
          ability_id: row.ability_id,
          tid: row.tid,
          name: row.name || row.tid,
          description: row.description || row.status || 'Mapped technique from ATT&CK.',
          status: normalizeStatus(row.status),
          platforms,
          command,
          options: [
            { label: 'Requires admin privilege', enabled: !!primaryExecutor?.requires_admin },
            { label: 'Deletes trace files', enabled: false },
            { label: 'Installs persistence', enabled: !!primaryExecutor?.persistence },
            { label: 'Injects malicious code', enabled: false },
          ],
          raw: row,
          executors: executorList,
        };
      });
      setAbilities(mapped);
      setPendingDelete(new Set());
      setSelectedId('');
      setIsModalOpen(false);
      setJsonExpanded(false);
      setModalExecutorIndex(0);
      setHasChanges(false);
      setRebuildPending(false);
    }catch(e:any){ pushLog('Overview fetch failed: '+e.message); }
    finally{
      if(releaseLoading){
        setLoading(false);
        setLoadingMode(null);
      }
    }
  }

  function toggleDelete(id: string){
    setPendingDelete((prev: Set<string>) => {
      const next = new Set(prev);
      if(next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
    setHasChanges(true);
  }

  function openAbilityModal(id: string){
    const ability = abilities.find((ab: AbilityCardData) => ab.id === id);
    if(!ability) return;
    setSelectedId(id);
    setIsModalOpen(true);
  }

  function closeAbilityModal(){
    setIsModalOpen(false);
    setSelectedId('');
  }

  function launchCreateAbilityModal(ability: AbilityCardData){
    const raw = ability.raw || {};
    const fallbackTactic = raw.tactic || raw.tactic_name || 'execution';
    const fallbackTechniqueName = raw.technique_name || ability.name || ability.tid || '';
    const fallbackTechniqueId = ability.tid || raw.technique_id || '';
    setCreateAbilitySource(ability);
    setCreateAbilityForm({
      name: ability.name || '',
      tactic: fallbackTactic,
      technique_id: fallbackTechniqueId,
      technique_name: fallbackTechniqueName,
      description: ability.description || raw.description || '',
      executor: '',
      platform: ability.platforms[0] || '',
      command: '',
    });
    setIsCreateAbilityModalOpen(true);
  }

  function closeCreateAbilityModal(){
    setIsCreateAbilityModalOpen(false);
    setCreateAbilitySource(null);
    setCreateAbilityForm({
      name: '', tactic: '', technique_id: '', technique_name: '', description: '', executor: '', platform: '', command: '',
    });
    setSelectedId('');
  }

  function updateCreateAbilityField(field: keyof CreateAbilityFormState, value: string){
    setCreateAbilityForm((prev: CreateAbilityFormState) => ({ ...prev, [field]: value }));
  }

  async function submitCreateAbility(){
    const requiredFields: Array<keyof CreateAbilityFormState> = ['name', 'technique_id', 'technique_name', 'tactic', 'executor', 'platform', 'command'];
    for(const field of requiredFields){
      if(!createAbilityForm[field]?.trim()){
        pushLog(`${field.replace(/_/g,' ')} is required to create an ability.`);
        return;
      }
    }
    setCreatingAbility(true);
    try{
      await apiPost('/abilities', {
        name: createAbilityForm.name,
        technique_id: createAbilityForm.technique_id,
        technique_name: createAbilityForm.technique_name,
        tactic: createAbilityForm.tactic,
        description: createAbilityForm.description,
        executors: [{
          name: createAbilityForm.executor,
          platform: createAbilityForm.platform,
          command: createAbilityForm.command,
        }],
      });
      pushLog('Ability created in CALDERA. Refreshing overview.');
      closeCreateAbilityModal();
      await fetchOverview(true);
    }catch(e:any){
      pushLog('Create ability failed: ' + e.message);
    }finally{
      setCreatingAbility(false);
    }
  }

  function handleAddExecutorClick(){
    if(!selectedAbility){
      pushLog('Pick an ability before adding an executor.');
      return;
    }
    if(selectedAbility.status !== 'incompatible'){
      pushLog('Additional executors are only needed for incompatible abilities.');
      return;
    }
    if(!selectedAbility.ability_id){
      pushLog('This ability is missing a CALDERA identifier.');
      return;
    }
    setExecutorForm({
      executor: '',
      platform: selectedAbility.platforms[0] || '',
      command: '',
    });
    setExecutorFormVisible(true);
  }

  function updateExecutorField(field: keyof ExecutorFormState, value: string){
    setExecutorForm((prev: ExecutorFormState) => ({ ...prev, [field]: value }));
  }

  async function submitExecutorForm(){
    if(!currentJob || !selectedAbility || !selectedAbility.ability_id){
      pushLog('No job or CALDERA ability id found.');
      return;
    }
    if(!executorForm.executor.trim() || !executorForm.command.trim()){
      pushLog('Executor name and command are required.');
      return;
    }
    setExecutorSaving(true);
    try{
      await apiPost(`/jobs/${currentJob}/abilities/${selectedAbility.ability_id}/executor`, {
        executor: executorForm.executor,
        platform: executorForm.platform,
        command: executorForm.command,
      });
      pushLog(`Executor ${executorForm.executor} added to ${selectedAbility.tid}.`);
      setAbilities((prev: AbilityCardData[]) => prev.map((ab: AbilityCardData) => ab.id === selectedAbility.id
        ? {
            ...ab,
            executors: [...ab.executors, {
              name: executorForm.executor,
              platform: executorForm.platform,
              command: executorForm.command,
            }],
          }
        : ab));
      setExecutorFormVisible(false);
      setExecutorForm({ executor: '', platform: '', command: '' });
      setHasChanges(true);
    }catch(e:any){
      pushLog('Add executor failed: ' + e.message);
    }finally{
      setExecutorSaving(false);
    }
  }

  async function requestAiForMissing(){
    if(!currentJob || !selectedAbility) return;
    setAiModal({open:true, mode:'create', loading:true, suggestion:null});
    try{
      const res = await apiPost<{suggestion:any}>(`/jobs/${currentJob}/techniques/${selectedAbility.tid}/suggest-executor`, {});
      setAiModal({open:true, mode:'create', loading:false, suggestion: res.suggestion});
      pushLog(`AI suggestion ready for ${selectedAbility.tid}`);
    }catch(e:any){
      pushLog('AI suggestion failed: '+e.message);
      setAiModal({open:false, mode:'create', loading:false, suggestion:null});
    }
  }

  async function requestAiForTransform(){
    if(!currentJob || !selectedAbility || !selectedAbility.ability_id) return;
    setAiModal({open:true, mode:'transform', loading:true, suggestion:null});
    try{
      const res = await apiPost<{suggestion:any}>(`/jobs/${currentJob}/abilities/${selectedAbility.ability_id}/suggest-transform`, {});
      setAiModal({open:true, mode:'transform', loading:false, suggestion: res.suggestion});
      pushLog(`AI transform ready for ${selectedAbility.tid}`);
    }catch(e:any){
      pushLog('AI transform failed: '+e.message);
      setAiModal({open:false, mode:'transform', loading:false, suggestion:null});
    }
  }

  async function requestAiReorder(){
    if(!currentJob) return;
    setAiReorderLoading(true);
    try{
      const overview = buildOverviewPayload(abilities, pendingDelete);
      await apiPost(`/jobs/${currentJob}/techniques-overview/reorder-ai`, { overview });
      pushLog('AI suggested a new execution order. Refreshing…');
      await fetchOverview();
    }catch(e:any){
      pushLog('AI reorder failed: '+e.message);
    }finally{
      setAiReorderLoading(false);
    }
  }

  async function applyAiSuggestion(){
    if(!aiModal.suggestion || !currentJob || !selectedAbility) return;
    try{
      if(aiModal.mode === 'create'){
        const sug = aiModal.suggestion;
        // Open the standard Create Ability modal seeded from the selected ability,
        // then overlay LLM-suggested fields so the user can review and edit
        // before anything is sent to CALDERA.
        launchCreateAbilityModal(selectedAbility);
        setCreateAbilityForm(prev => ({
          ...prev,
          name: sug.name || prev.name || `Ability for ${selectedAbility.tid}`,
          tactic: Array.isArray(sug.tactic)
            ? (sug.tactic[0] || prev.tactic || '')
            : (sug.tactic || prev.tactic || (selectedAbility.raw?.tactic || 'execution')),
          technique_id: selectedAbility.tid,
          technique_name:
            sug.technique_name
            || prev.technique_name
            || selectedAbility.raw?.technique_name
            || selectedAbility.name
            || selectedAbility.tid,
          description:
            sug.description
            || sug.rationale
            || prev.description
            || selectedAbility.description
            || `AI suggested executor for ${selectedAbility.tid}`,
          executor: sug.executor || prev.executor || 'sh',
          platform: sug.platform || prev.platform || selectedAbility.platforms[0] || 'linux',
          command: sug.command || prev.command || selectedAbility.command || 'echo placeholder',
        }));
        pushLog(`AI suggestion ready. Review and create ability for ${selectedAbility.tid}.`);
      } else if(aiModal.mode === 'transform' && selectedAbility.ability_id && currentJob){
        const sug = aiModal.suggestion;
        await apiPost(`/jobs/${currentJob}/abilities/${selectedAbility.ability_id}/executor`, {
          executor: sug.executor || 'sh',
          platform: sug.platform || 'linux',
          command: sug.command || ''
        });
        pushLog(`Executor updated via AI for ${selectedAbility.tid}`);
      }
      setAiModal({open:false, mode:aiModal.mode, loading:false, suggestion:null});
      if(aiModal.mode === 'transform'){
        await fetchOverview();
      }
    }catch(e:any){
      pushLog('Apply suggestion failed: '+e.message);
    }
  }

  function handleManualAbilityFocus(){
    const existing = abilities.find((ab: AbilityCardData) => ab.status === 'not-available');
    if(existing){
      setPendingDelete((prev: Set<string>) => { const next = new Set(prev); next.delete(existing.id); return next; });
      setHasChanges(true);
      openAbilityModal(existing.id);
      return;
    }
    const manualId = `manual-${Date.now()}`;
    const newAbility: AbilityCardData = {
      id: manualId,
      ability_id: manualId,
      tid: 'CUSTOM-CMD',
      name: 'Manual Command Placeholder',
      description: 'Provide the exact command the operator should run.',
      status: 'not-available',
      platforms: [] as string[],
      command: '',
      options: [
        { label: 'Requires admin privilege', enabled: false },
        { label: 'Deletes trace files', enabled: false },
        { label: 'Installs persistence', enabled: false },
        { label: 'Injects malicious code', enabled: false },
      ],
      raw: { tid: 'CUSTOM-CMD', name: 'Manual Command Placeholder', source: 'manual' },
      executors: [],
    };
    setAbilities((prev: AbilityCardData[]) => [...prev, newAbility]);
    setPendingDelete((prev: Set<string>) => { const next = new Set(prev); next.delete(newAbility.id); return next; });
    openAbilityModal(newAbility.id);
    setHasChanges(true);
  }

  async function handleSaveAbilities(){
    if(!currentJob) return;
    setSaving(true);
    try{
      const overview = buildOverviewPayload(abilities, pendingDelete);
      await apiPost(`/jobs/${currentJob}/techniques-overview/update`, { overview });
      pushLog('Overview saved to backend.');
      setHasChanges(false);
      await fetchOverview();
    }catch(e:any){
      pushLog('Save overview failed: ' + e.message);
    }finally{
      setSaving(false);
    }
  }


  function handleDragStart(ev: React.DragEvent<HTMLDivElement>, idx: number){
    dragIndex.current = idx;
    ev.dataTransfer.effectAllowed = 'move';
  }

  function handleDragOver(ev: React.DragEvent<HTMLDivElement>, idx: number){
    ev.preventDefault();
    if(dragIndex.current === idx) return;
    setDragOverIndex(idx);
  }

  function handleDragLeave(){
    setDragOverIndex(null);
  }

  function handleDrop(idx: number){
    const from = dragIndex.current;
    dragIndex.current = null;
    setDragOverIndex(null);
    if(from === null || from === idx) return;
    setAbilities((prev: AbilityCardData[]) => {
      const next = [...prev];
      const [moved] = next.splice(from, 1);
      next.splice(idx, 0, moved);
      return next;
    });
    setHasChanges(true);
  }

  function handleDragEnd(){
    dragIndex.current = null;
    setDragOverIndex(null);
  }

  function handleExecutorTabClick(idx: number){
    setModalExecutorIndex(idx);
  }

  const jobStatusLabel = jobDetails?.status || '';
  const normalizedJobStatus = jobStatusLabel.toLowerCase();
  const overviewEmptyMessage = (() => {
    if(!currentJob) return 'Select a job to view mapped techniques.';
    if(normalizedJobStatus.includes('parsing')) return 'System has not finished extracting the Security controls yet. Please wait while parsing completes.';
    if(normalizedJobStatus.includes('mapping')) return 'System is mapping the extracted security controls to techniques. Refresh once mapping completes.';
    return 'No abilities yet. Run mapping or Rebuild to populate this list.';
  })();

  const abilityCards = abilities.map((ability: AbilityCardData, idx: number) => {
    const isDeleted = pendingDelete.has(ability.id);
    const isDropTarget = dragOverIndex === idx;
    const classes = [
      'ability-card-block',
      ability.id === selectedId ? 'selected' : '',
      isDeleted ? 'pending-delete' : '',
      isDropTarget ? 'drop-target' : '',
    ].join(' ').trim();

    return (
      <div
        key={ability.id}
        className={classes}
        draggable
        onDragStart={(ev: React.DragEvent<HTMLDivElement>) => handleDragStart(ev, idx)}
        onDragOver={(ev: React.DragEvent<HTMLDivElement>) => handleDragOver(ev, idx)}
        onDragLeave={handleDragLeave}
        onDrop={() => handleDrop(idx)}
        onDragEnd={handleDragEnd}
      >
        <button className="ability-card-body" type="button" onClick={() => openAbilityModal(ability.id)}>
          <div className="ability-card-icon">{idx + 1}</div>
          <div className="ability-card-copy">
            <p className="ability-card-title">{ability.tid} - {ability.name}</p>
            <p className="ability-card-desc">{ability.description}</p>
          </div>
          <span className={STATUS_CLASS[ability.status]}>{STATUS_LABEL[ability.status]}</span>
          <span className="drag-indicator" title="Drag to reorder">::</span>
        </button>
        <button className="ability-card-delete" type="button" onClick={() => toggleDelete(ability.id)}>
          {isDeleted ? 'Undo' : 'X'}
        </button>
      </div>
    );
  });

  const abilityListEmptyState = rebuildPending ? (
    <div className="empty-state rebuild-empty">
      <p>
        We asked CALDERA to rebuild this overview. Once it finishes, the abilities will appear here.
      </p>
    </div>
  ) : (
    <div className="empty-state">{overviewEmptyMessage}</div>
  );

  const showAbilityModal = !!selectedAbility && isModalOpen && !aiModal.open;

  return (
    <div className="overview-page">
      {aiModal.open && (
        <div className="modal-overlay ai-modal-overlay" onClick={()=>setAiModal({...aiModal, open:false})}>
          <div className="modal" onClick={(ev: React.MouseEvent)=>ev.stopPropagation()}>
            <div className="modal-header">
              <div>
                <p className="panel-kicker">AI suggestion</p>
                <h3>{aiModal.mode === 'create' ? 'Suggest executor for missing technique' : 'Transform executor for target OS'}</h3>
              </div>
              <button className="modal-close" onClick={()=>setAiModal({...aiModal, open:false})} aria-label="Close">×</button>
            </div>
            <div className="modal-body">
              {aiModal.loading && <p className="muted-text">Requesting suggestion…</p>}
              {!aiModal.loading && aiModal.suggestion && (
                <div className="form-grid">
                  {aiModal.suggestion.name && <div className="form-row"><label>Name</label><div>{aiModal.suggestion.name}</div></div>}
                  {aiModal.suggestion.tactic && <div className="form-row"><label>Tactic</label><div>{aiModal.suggestion.tactic}</div></div>}
                  {aiModal.suggestion.platform && <div className="form-row"><label>Platform</label><div>{aiModal.suggestion.platform}</div></div>}
                  {aiModal.suggestion.executor && <div className="form-row"><label>Executor</label><div>{aiModal.suggestion.executor}</div></div>}
                  {aiModal.suggestion.rationale && <div className="form-row"><label>Rationale</label><div>{aiModal.suggestion.rationale}</div></div>}
                </div>
              )}
              {!aiModal.loading && aiModal.suggestion?.command && (
                <div className="form-row">
                  <label>Command</label>
                  <textarea readOnly className="code-block" style={{minHeight:'120px'}} value={aiModal.suggestion.command} />
                </div>
              )}
              {!aiModal.loading && !aiModal.suggestion && <p className="muted-text">No suggestion returned.</p>}
            </div>
            <div className="modal-footer" style={{display:'flex', justifyContent:'flex-end', gap:'0.5rem'}}>
              <button className="btn-secondary" type="button" onClick={()=>setAiModal({...aiModal, open:false})}>Cancel</button>
              <button className="btn-primary" type="button" disabled={aiModal.loading || !aiModal.suggestion} onClick={applyAiSuggestion}>Apply suggestion</button>
            </div>
          </div>
        </div>
      )}
      <header className="overview-header">
        <div>
          <h2>Overview of CALDERA Abilities</h2>
        </div>
        <div className="overview-actions">
          <button className="btn-secondary" type="button" onClick={() => fetchOverview()} disabled={loading}>
            {loading && loadingMode === 'refresh' ? 'Refreshing…' : 'Refresh'}
          </button>
          <button className="btn-secondary" type="button" onClick={() => fetchOverview(true)} disabled={loading}>
            {loading && loadingMode === 'rebuild' ? 'Rebuilding…' : 'Rebuild'}
          </button>
          <button className="btn-primary" type="button" onClick={handleSaveAbilities} disabled={saving || loading || !hasChanges}>
            {saving ? 'Saving…' : 'Save Overview'}
          </button>
        </div>
      </header>

      <div className="overview-columns">
        <section className="overview-panel abilities-panel">
          <div className="panel-heading">
            <div>
              
              <h3>Caldera Abilities Based on Mapped Techniques</h3>
            </div>
            <div style={{display:'flex', gap:'0.5rem', flexWrap:'wrap'}}>
              <button className="btn-secondary" type="button" onClick={requestAiReorder} disabled={aiReorderLoading || loading}>
                {aiReorderLoading ? 'Reordering…' : '🤖 AI reorder'}
              </button>
              <button className="btn-secondary" type="button" onClick={handleManualAbilityFocus}>+ Add Manual Abiliry</button>
            </div>
          </div>
          <div className="abilities-list" role="list">
            {abilityCards.length ? abilityCards : abilityListEmptyState}
          </div>
          <div className="abilities-actions">
            <button className="btn-primary save-abilities-btn" type="button" onClick={handleSaveAbilities} disabled={saving || !hasChanges}>
              {saving ? 'Saving…' : 'Save Overview'}
            </button>
          </div>
        </section>
      </div>

      {showAbilityModal && (
        <div className="modal-overlay" onClick={closeAbilityModal}>
          <div className="modal" onClick={(ev: React.MouseEvent) => ev.stopPropagation()}>
            <div className="modal-header">
              <div>
                <p className="panel-kicker">Ability Details</p>
                <h3 style={{ margin: '.2rem 0' }}>{selectedAbility.name}</h3>
                <p className="muted-text" style={{ margin: 0 }}>{selectedAbility.tid}</p>
              </div>
              <button className="modal-close" onClick={closeAbilityModal} aria-label="Close">×</button>
            </div>
            <div className="modal-body ability-modal-body">
              <div className="ability-modal-meta">
                <span className={STATUS_CLASS[selectedAbility.status]}>{STATUS_LABEL[selectedAbility.status]}</span>
                <div className="os-tags">
                  {(selectedAbility.platforms.length ? selectedAbility.platforms : ['Unknown']).map(os => (
                    <span key={os} className="os-pill">{os}</span>
                  ))}
                </div>
              </div>

              <div className="executor-section">
                <div className="executor-tabs">
                  {selectedAbility.executors.length ? (
                    selectedAbility.executors.map((executor: ExecutorInfo, idx: number) => (
                      <button
                        type="button"
                        key={`${selectedAbility.id}-executor-${idx}`}
                        className={`executor-tab ${idx === modalExecutorIndex ? 'active' : ''}`}
                        onClick={() => handleExecutorTabClick(idx)}
                      >
                        {formatExecutorLabel(executor, idx)}
                      </button>
                    ))
                  ) : (
                    <span className="executor-tab empty">No ability exist in Caldera</span>
                  )}
                  {selectedAbility.status === 'incompatible' && (
                    <button type="button" className="executor-tab add" onClick={handleAddExecutorClick}>+ Add Executor</button>
                  )}
                </div>
                <label className="muted-text" style={{ marginTop: '.35rem' }}>Command Preview</label>
                <div className="code-block executor-command-block">
                  {selectedCommand || 'No command available.'}
                </div>
                {selectedAbility.status === 'incompatible' && (
                  <div className="executor-actions" style={{display:'flex', gap:'0.5rem', marginTop:'0.75rem'}}>
                    <button type="button" className="btn-secondary" onClick={requestAiForTransform}>🤖 AI transform</button>
                    <button type="button" className="btn-secondary" onClick={handleAddExecutorClick}>+ Add manually</button>
                  </div>
                )}
                {selectedAbility.status === 'not-available' && (
                  <div className="executor-actions" style={{display:'flex', gap:'0.5rem', marginTop:'0.75rem'}}>
                    <button type="button" className="btn-primary" onClick={requestAiForMissing}>🤖 AI suggest executor</button>
                    <button type="button" className="btn-secondary" onClick={()=>launchCreateAbilityModal(selectedAbility)}>+ Create manually</button>
                  </div>
                )}
                {executorFormVisible && selectedAbility.status === 'incompatible' && (
                  <div className="add-executor-form">
                    <div className="form-row">
                      <label>Executor Name</label>
                      <input
                        value={executorForm.executor}
                        onChange={(e: React.ChangeEvent<HTMLInputElement>) => updateExecutorField('executor', e.target.value)}
                        placeholder="psh / sh / cmd"
                      />
                    </div>
                    <div className="form-row">
                      <label>Platform</label>
                      <input
                        value={executorForm.platform}
                        onChange={(e: React.ChangeEvent<HTMLInputElement>) => updateExecutorField('platform', e.target.value)}
                        placeholder="windows / linux / darwin"
                      />
                    </div>
                    <div className="form-row">
                      <label>Command</label>
                      <textarea
                        value={executorForm.command}
                        onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) => updateExecutorField('command', e.target.value)}
                        placeholder="Provide executor command"
                      />
                    </div>
                    <div className="form-actions">
                      <button type="button" className="btn-secondary" onClick={() => setExecutorFormVisible(false)} disabled={executorSaving}>Cancel</button>
                      <button type="button" className="btn-primary" onClick={submitExecutorForm} disabled={executorSaving}>
                        {executorSaving ? 'Saving…' : 'Save Executor'}
                      </button>
                    </div>
                  </div>
                )}
              </div>

              {selectedAbility.options?.length ? (
                <div className="ability-flags">
                  <p className="muted-text" style={{ marginBottom: '.35rem' }}>Execution Flags</p>
                  <div className="flag-grid">
                    {selectedAbility.options.map(option => (
                      <span
                        key={`${selectedAbility.id}-${option.label}`}
                        className={`flag-pill ${option.enabled ? 'enabled' : 'disabled'}`}
                      >
                        {option.label}
                      </span>
                    ))}
                  </div>
                </div>
              ) : null}

              <button className="btn-secondary" type="button" onClick={() => setJsonExpanded((val: boolean) => !val)}>
                {jsonExpanded ? 'Hide Full JSON' : 'View Full JSON'}
              </button>
              {jsonExpanded && (
                <div className="json-view" style={{ marginTop: '.75rem' }}>
                  <pre style={{ margin: 0 }}>{JSON.stringify(selectedAbility.raw || selectedAbility, null, 2)}</pre>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {isCreateAbilityModalOpen && (
        <div className="modal-overlay" onClick={closeCreateAbilityModal}>
          <div className="modal" onClick={(ev: React.MouseEvent) => ev.stopPropagation()}>
            <div className="modal-header">
              <div>
                <p className="panel-kicker">Create CALDERA Ability</p>
                <h3 style={{ margin: '.2rem 0' }}>{createAbilitySource?.name || createAbilitySource?.tid || 'New Ability'}</h3>
                <p className="muted-text" style={{ margin: 0 }}>Technique {createAbilitySource?.tid || 'N/A'}</p>
              </div>
              <button className="modal-close" onClick={closeCreateAbilityModal} aria-label="Close">×</button>
            </div>
            <div className="modal-body ability-modal-body">
              <div className="create-ability-form">
                <div className="form-row">
                  <label>Ability Name</label>
                  <input
                    value={createAbilityForm.name}
                    onChange={(e: React.ChangeEvent<HTMLInputElement>) => updateCreateAbilityField('name', e.target.value)}
                  />
                </div>
                <div className="form-row">
                  <label>Tactic</label>
                  <input
                    value={createAbilityForm.tactic}
                    onChange={(e: React.ChangeEvent<HTMLInputElement>) => updateCreateAbilityField('tactic', e.target.value)}
                  />
                </div>
                <div className="form-grid">
                  <div className="form-row">
                    <label>Technique ID</label>
                    <input
                      value={createAbilityForm.technique_id}
                      onChange={(e: React.ChangeEvent<HTMLInputElement>) => updateCreateAbilityField('technique_id', e.target.value)}
                    />
                  </div>
                  <div className="form-row">
                    <label>Technique Name</label>
                    <input
                      value={createAbilityForm.technique_name}
                      onChange={(e: React.ChangeEvent<HTMLInputElement>) => updateCreateAbilityField('technique_name', e.target.value)}
                    />
                  </div>
                </div>
                <div className="form-row">
                  <label>Description</label>
                  <textarea
                    value={createAbilityForm.description}
                    onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) => updateCreateAbilityField('description', e.target.value)}
                    placeholder="Optional context for operators"
                  />
                </div>
                <div className="form-row">
                  <label>Executor Name</label>
                  <input
                    value={createAbilityForm.executor}
                    onChange={(e: React.ChangeEvent<HTMLInputElement>) => updateCreateAbilityField('executor', e.target.value)}
                    placeholder="sh / psh / cmd"
                  />
                </div>
                <div className="form-row">
                  <label>Platform</label>
                  <input
                    value={createAbilityForm.platform}
                    onChange={(e: React.ChangeEvent<HTMLInputElement>) => updateCreateAbilityField('platform', e.target.value)}
                    placeholder="linux / windows / darwin"
                  />
                </div>
                <div className="form-row">
                  <label>Executor Command</label>
                  <textarea
                    value={createAbilityForm.command}
                    onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) => updateCreateAbilityField('command', e.target.value)}
                    placeholder="Provide the full executor command"
                  />
                </div>
                <div className="form-actions">
                  <button type="button" className="btn-secondary" onClick={closeCreateAbilityModal} disabled={creatingAbility}>Cancel</button>
                  <button type="button" className="btn-primary" onClick={submitCreateAbility} disabled={creatingAbility}>
                    {creatingAbility ? 'Creating…' : 'Create Ability'}
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
