import React, { useMemo } from 'react';
import { useJob } from '../state/JobContext';

const DEFAULT_STEPS = [
  'Copy the command.',
  'Execute the command on the target system.',
  'Monitor agent status on the dashboard.',
];

interface AgentInstructionProps {
  status?: string;
  onRunJob?: () => Promise<void> | void;
  onNavigateControls?: () => void;
  isRunning?: boolean;
}

export function AgentInstruction({ status, onRunJob, onNavigateControls, isRunning }: AgentInstructionProps){
  const { jobDetails } = useJob();
  const agent = (jobDetails?.agent || {}) as any;
  const instruction: string = (agent?.instruction || jobDetails?.instruction || '').trim();
  const steps: string[] = useMemo(() => {
    if(Array.isArray((jobDetails as any)?.instructions) && (jobDetails as any).instructions.length > 0){
      return (jobDetails as any).instructions;
    }
    return DEFAULT_STEPS;
  }, [jobDetails]);

  const normalizedStatus = (status || '').toLowerCase();
  const isWaiting = normalizedStatus.includes('waiting');
  const isParsed = normalizedStatus.includes('parsed');
  const buttonLabel = isParsed ? 'Proceed to Controls →' : 'Run the Job';
  const buttonDisabled = !instruction || ((!isWaiting && !isParsed) || (isWaiting && isRunning));

  async function copy(){
    if(!instruction) return;
    try { await navigator.clipboard.writeText(instruction); } catch {}
  }

  async function handleCta(){
    if(!instruction || buttonDisabled) return;
    if(isParsed){
      onNavigateControls?.();
      return;
    }
    if(isWaiting){
      await onRunJob?.();
    }
  }

  return (
    <section className="deploy-section">
      <h2 className="deploy-title">Deploy Agent (OPTIONAL)</h2>

      <div className="deploy-card">
        <div className="deploy-card__label">Execution Command</div>
        <div className="deploy-command">
          <pre className="deploy-command__text">{instruction || 'No command available. Please generate an instruction from CALDERA.'}</pre>
          <button className="btn-secondary" onClick={copy} disabled={!instruction}>Copy Command</button>
        </div>
        <p className="deploy-note">Ensure the command is executed from an elevated terminal on the target host.</p>
      </div>

      <div className="deploy-instructions">
        <h4>Instructions</h4>
        <ol>
          {steps.map((step, idx) => (
            <li key={idx}>{step}</li>
          ))}
        </ol>
      </div>

      <button className="btn-primary deploy-cta" disabled={buttonDisabled} onClick={handleCta}>
        {isRunning && isWaiting ? 'Sending…' : buttonLabel}
      </button>
    </section>
  );
}
