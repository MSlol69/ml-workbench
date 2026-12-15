import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router';

import App from './App';
import './styles/theme.css';
import './styles/layout.css';
import './styles/components.css';
import './styles/workspace.css';
import './styles/configuration.css';
import './styles/experiments.css';

// Mount the component tree in the element declared by index.html.
// In development, StrictMode runs an extra effect setup and cleanup cycle to reveal missing cleanup.
createRoot(document.getElementById('root')).render(
  <StrictMode>
    {/* Keep URL navigation outside the provider so normal browser history works. */}
    <BrowserRouter><App /></BrowserRouter>
  </StrictMode>,
);
