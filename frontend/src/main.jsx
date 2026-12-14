import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import App from './App';
import './styles.css';

// Mount the component tree in the element declared by index.html.
// In development, StrictMode runs an extra effect setup and cleanup cycle to reveal missing cleanup.
createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
