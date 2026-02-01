import React from 'react';
import { createRoot } from 'react-dom/client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { JobProvider } from './state/JobContext';
import { Layout } from './components/Layout';
import './styles.css';

const qc = new QueryClient();
const rootEl = document.getElementById('root');
if(rootEl){
  const root = createRoot(rootEl);
  root.render(
    <React.StrictMode>
      <QueryClientProvider client={qc}>
        <JobProvider>
          <Layout />
        </JobProvider>
      </QueryClientProvider>
    </React.StrictMode>
  );
}
